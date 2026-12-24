"""Assemble normalised Suno lyric blocks from structured or freeform lyrics."""

import logging
import re
from typing import List, Optional

from services.rei_toei._lyric_checks import _backfill_missing_romaji_cues
from services.rei_toei._lyric_layout import normalize_sung_layout
from services.rei_toei._lyric_repetition import expand_word_count_markers
from services.rei_toei._lyric_romaji import _verify_and_correct_romaji_lines
from services.rei_toei._japanese_glossary import canonicalize_japanese_proper_names
from services.rei_toei._models import Lyrics, SongConcept
from services.rei_toei._romaji_brackets import bracket_bare_romaji_lines
from services.rei_toei._spanish_review import warn_spanish_lyric_review
from services.rei_toei._suno_cleanup import (
    split_inline_glosses,
    split_intro_block,
    strip_emoji_lines,
    strip_leading_semicolons,
    bracket_parenthetical_direction_cues,
    split_inline_stage_cues,
    tag_instrument_cues,
    tidy_vocalization_cues,
    unbracket_romaji_glosses,
)
from services.rei_toei._suno_json import _normalize_serialized_lyric_text, strip_lyric_metadata
from services.rei_toei._suno_lyric_cues import format_suno_chants
from services.rei_toei._suno_quality import bracket_solo_directions, ensure_suno_quality, order_outro_fades
from services.rei_toei._suno_quality import remove_required_cues, normalize_profile_cues
from services.rei_toei._stage_policy import (
    FIELD_LABELS, StagePolicy, load_stage_policy, normalize_lyric_cues, normalize_section_chant_cues,
)
from services.rei_toei._suno_sections import (
    _normalize_suno_section,
    _PROMPT_SCHEMA_LEAKAGE_RE,
    _strip_intro_header_instructions,
)

logger = logging.getLogger(__name__)

_FREEFORM_METADATA_RE = re.compile(
    r"(?im)^[ \t]*(?:\*\*)?(?:Suno Prompt|Style Tags|Genre Tags|Tags)"
    r"\s*(?:\*\*)?\s*:(?:\*\*)?"
)


def _append_normalized_section(
    lyric_blocks: List[str],
    text: Optional[str],
    label: str,
    *,
    uppercase_body: bool = False,
    instrumental: bool | None = None,
    required_cues: tuple[str, ...] = (),
    infer_extra_romaji: bool = True,
    allow_romaji: bool = True,
    preserve_ragga_adlibs: bool = False,
    parenthesize_vocalizations: bool = True,
) -> str:
    """Normalize and append a Suno lyric section when it has content."""
    text = _strip_intro_header_instructions(strip_lyric_metadata(_normalize_serialized_lyric_text(text or "")))
    if instrumental is None:
        instrumental = label.casefold() == "solo"
    if not instrumental:
        text = canonicalize_japanese_proper_names(text)
        warn_spanish_lyric_review(text)
        text = normalize_lyric_cues(
            text, section_headers=re.compile(rf"^\s*\[{re.escape(label)}\]", re.IGNORECASE),
        )
    # Emoji go first so Romaji cues generated below never copy them.
    text = split_inline_stage_cues(
        bracket_parenthetical_direction_cues(
            strip_leading_semicolons(strip_emoji_lines(text or ""))
        )
    )
    had_content = bool(text.strip())
    if instrumental:
        expand_word_count_markers(text, sung=False)
        text = _PROMPT_SCHEMA_LEAKAGE_RE.sub("", _normalize_serialized_lyric_text(text))
        text = re.sub(rf"^\s*\[{re.escape(label)}\]\s*", "", text, count=1, flags=re.IGNORECASE)
        block = bracket_solo_directions(text, label=label)
        if block:
            lyric_blocks.append(block)
        return block
    text = tidy_vocalization_cues(
        text, intro=label.casefold() == "instrumental build",
        preserve_ragga_adlibs=preserve_ragga_adlibs,
        parenthesize_vocalizations=parenthesize_vocalizations,
    )
    block = _normalize_suno_section(text, label, uppercase_body=uppercase_body, allow_romaji=allow_romaji)
    block = remove_required_cues(block, required_cues)
    if not block and required_cues and had_content:
        block = f"[{label}]"
    if block:
        payload = {"section": block}
        if allow_romaji:
            bracket_bare_romaji_lines(payload, infer_extra_romaji=infer_extra_romaji)
            corrected = _verify_and_correct_romaji_lines(payload)
            if corrected:
                logger.info("Corrected %d formatted Romaji cue(s) in %s.", corrected, label)
            _backfill_missing_romaji_cues(payload)
            # Move glosses last so they cannot leave behind orphaned Romaji.
            block = unbracket_romaji_glosses(split_inline_glosses(payload["section"]))
        is_instrumental_build = label.casefold() == "instrumental build"
        if is_instrumental_build:
            block = tidy_vocalization_cues(
                block, intro=True, preserve_ragga_adlibs=preserve_ragga_adlibs,
                parenthesize_vocalizations=parenthesize_vocalizations,
            )
        block = tag_instrument_cues(
            block,
            production_directions=label.casefold()
            in {"drop", "outro", "instrumental build"},
        )
        if not is_instrumental_build:
            block = tidy_vocalization_cues(
                block, preserve_ragga_adlibs=preserve_ragga_adlibs,
                parenthesize_vocalizations=parenthesize_vocalizations,
            )
        block = normalize_sung_layout(block, preserve_ragga_adlibs=preserve_ragga_adlibs)
        if is_instrumental_build:
            build, intro_verse = split_intro_block(block)
            block = f"{build}\n\n{intro_verse}" if intro_verse else build
        if required_cues:
            header, _, body = block.partition("\n")
            block = "\n".join([header, *(f"[{cue}]" for cue in required_cues), body]).rstrip()
        lyric_blocks.append(block)
    return block


def _normalize_freeform_suno_reply(reply: str, policy: StagePolicy | None = None) -> str:
    """Clean recognizable song sections without rewriting surrounding prose."""
    policy = policy or load_stage_policy()
    reply = normalize_section_chant_cues(reply)
    headers = list(policy.header_pattern().finditer(reply))
    if not headers:
        return reply
    metadata = _FREEFORM_METADATA_RE.search(reply, headers[0].end())
    end = metadata.start() if metadata else len(reply)
    headers = [header for header in headers if header.start() < end]

    blocks: List[str] = []
    for index, header in enumerate(headers):
        next_start = headers[index + 1].start() if index + 1 < len(headers) else end
        label = header.group("label")
        field = policy.aliases()[label.casefold()]
        rule = policy.rule("intro" if field == "intro_verse" else field)
        if rule is None:
            continue
        label = "Intro Verse" if field == "intro_verse" else FIELD_LABELS[field]
        body = normalize_profile_cues(
            reply[header.end():next_start].strip("\r\n"), rule.field, policy, strict=True,
        )
        if not _append_normalized_section(
            blocks, body, label,
            instrumental=rule.content == "instrumental",
            required_cues=rule.cues,
            preserve_ragga_adlibs=policy.name == "jungle_ragga",
        ):
            blocks.append(f"[{label}]")
        if field == "outro":
            header, _, outro = blocks[-1].partition("\n")
            ordered = order_outro_fades(outro)
            blocks[-1] = f"{header}\n{ordered}".rstrip()

    formatted = "\n\n".join(blocks)
    if any(policy.aliases()[header["label"].casefold()] in {"chorus", "verse_1", "verse_2"}
           for header in headers):
        formatted = ensure_suno_quality(formatted, policy)
    formatted = format_suno_chants(formatted)
    suffix = reply[end:]
    return reply[:headers[0].start()] + formatted + ("\n\n" if suffix else "") + suffix


def _build_suno_lyric_blocks(
    concept: SongConcept, lyrics: Lyrics, policy: StagePolicy | None = None,
) -> List[str]:
    """Compile each generated lyric section once in Suno song order."""
    policy = policy or load_stage_policy()
    lyric_blocks: List[str] = []
    language = concept.lyric_language.strip().lower()
    for rule in policy.sections:
        text = getattr(lyrics, rule.field)
        if text:
            text = canonicalize_japanese_proper_names(text)
        _append_normalized_section(
            lyric_blocks,
            normalize_profile_cues(policy.canonicalize(text), rule.field, policy, strict=True)
            if text else text,
            FIELD_LABELS[rule.field],
            uppercase_body=rule.field == "chorus" and policy.style.uppercase_chorus
            and language == "english",
            instrumental=rule.content == "instrumental",
            required_cues=rule.cues,
            # Accented Spanish lines can resemble phonetic guesses to the fallback.
            infer_extra_romaji=language != "trilingual",
            allow_romaji=not (language == "bilingual" and concept.bilingual_language == "patois"),
            preserve_ragga_adlibs=policy.name == "jungle_ragga",
            parenthesize_vocalizations=not (language == "bilingual" and concept.bilingual_language == "patois"),
        )
    return lyric_blocks
