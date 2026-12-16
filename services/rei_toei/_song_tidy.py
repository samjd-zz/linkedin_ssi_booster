"""Deterministic tidy-ups on a composed lyric payload before translation and assembly."""

from __future__ import annotations

import logging
import re
from dataclasses import replace
from typing import Any, Dict

from services.rei_toei._lyric_layout import normalize_sung_layout
from services.rei_toei._lyric_repetition import expand_payload_word_count_markers
from services.rei_toei._lyric_romaji import _JAPANESE_CHAR_RE, _is_stage_cue_phrase
from services.rei_toei._models import Lyrics
from services.rei_toei._romaji_brackets import _looks_like_romaji_line
from services.rei_toei._suno_cleanup import (
    bracket_chaos_cues,
    bracket_parenthetical_direction_cues,
    strip_emoji_lines,
    strip_leading_semicolons,
    strip_punctuation_placeholders,
    strip_sung_bass_drop_cues,
    split_inline_stage_cues,
    tidy_vocalization_cues,
    tag_instrument_cues,
)
from services.rei_toei._suno_lyric_cues import _is_chant_cue_lead, is_production_direction
from services.rei_toei._suno_json import strip_lyric_metadata
from services.rei_toei._suno_quality import bracket_solo_directions, normalize_profile_cues
from services.rei_toei._stage_policy import FIELD_LABELS, StagePolicy, load_stage_policy

# "PULSE CODE (PULSE CODE)": an echo of the line in parentheses, which Suno sings.
_ECHO_RE = re.compile(r"^(?P<lead>.*\S)\s*[(（](?P<echo>[^()（）]+)[)）]\s*$")
# Own-line drop cues: "(bass drop)", "[Heavy Bass Drop]", "[Synthesizer Drop]".
_DROP_CUE_RE = re.compile(r"^[\[(（][^\[\]()（）]*\bdrop\b[^\[\]()（）]*[\])）]$", re.IGNORECASE)
_SIGNATURE_RE = re.compile(r"[^\w\u3040-\u30ff\u3400-\u9fff]+")
_TRAILING_COMMA_CHARS = "、，, "
DROP_FIELDS = frozenset({"drop"})
SUNG_LYRIC_FIELDS = frozenset({
    "intro", "verse_1", "pre_chorus", "chorus", "verse_2", "bridge", "drop",
    "breakdown", "outro",
})
logger = logging.getLogger(__name__)


def clean_lyrics_metadata(lyrics: Lyrics, policy: StagePolicy) -> Lyrics:
    """Clean enabled lyric fields without changing the caller's object."""
    fields = {rule.field: getattr(lyrics, rule.field) for rule in policy.sections}
    return replace(lyrics, **{
        field: strip_lyric_metadata(text) if isinstance(text, str) else text
        for field, text in fields.items()
    })


def relocate_breakdown_lyrics(payload: Dict[str, Any], policy: StagePolicy) -> None:
    """Move lyric-like lines out of an instrumental Breakdown to a sung section."""
    rule = policy.rule("breakdown")
    text = payload.get("breakdown")
    if not rule or rule.content != "instrumental" or not isinstance(text, str):
        return
    known = {value.casefold() for value in (rule.label, *rule.cues, *policy.optional_cues)}
    known.update(policy.aliases())
    keep, lyrics = [], []
    parts = re.sub(r"(\[[^\[\]\n]+\])", r"\n\1\n", text).splitlines()
    for line in parts:
        stripped = line.strip()
        if not stripped:
            continue
        bracketed = stripped.startswith("[") and stripped.endswith("]") and stripped.count("[") == 1
        words = stripped[1:-1].strip() if bracketed else stripped
        if bracketed and lyrics and _JAPANESE_CHAR_RE.search(lyrics[-1]) and _looks_like_romaji_line(words):
            lyrics.append(stripped)
            continue
        is_direction = (
            not words or words.casefold() in known or _is_stage_cue_phrase(words)
            or is_production_direction(words) or stripped.startswith(("(", "（"))
        )
        if not is_direction and (not bracketed or _JAPANESE_CHAR_RE.search(words) or len(re.findall(r"\w+", words)) >= 3):
            lyrics.append(words)
        else:
            keep.append(line)
    if not lyrics:
        return
    index = policy.sections.index(rule)
    candidates = (*policy.sections[index + 1:], *reversed(policy.sections[:index]))
    target = next((item.field for item in candidates if item.content == "sung"), None)
    if target is None:
        raise ValueError("Cannot move Breakdown lyrics: profile has no sung section")
    existing = payload.get(target)
    payload[target] = "\n".join([*lyrics, existing] if isinstance(existing, str) and existing else lyrics)
    remaining = "\n".join(keep)
    missing_cues = [f"[{cue}]" for cue in rule.cues if f"[{cue}]".casefold() not in remaining.casefold()]
    payload["breakdown"] = "\n".join([*keep, *missing_cues])
    logger.warning("Moved %d lyric line(s) from instrumental Breakdown to %s.", len(lyrics), target)


def relocated_breakdown_lyrics(lyrics: Lyrics, policy: StagePolicy) -> Lyrics:
    payload = {rule.field: getattr(lyrics, rule.field) for rule in policy.sections}
    relocate_breakdown_lyrics(payload, policy)
    return replace(lyrics, **payload)


def _signature(line: str) -> str:
    return _SIGNATURE_RE.sub(" ", line).strip().lower()


def strip_echo_parenthetical(line: str) -> str:
    """Drop a parenthetical that only repeats the end of its own line."""
    match = _ECHO_RE.match(line)
    if not match or _is_chant_cue_lead(match.group("lead")):
        return line
    lead, echo = _signature(match.group("lead")), _signature(match.group("echo"))
    if echo and (lead == echo or lead.endswith(" " + echo)):
        return line[: len(line) - len(line.lstrip())] + match.group("lead").strip()
    return line


def _is_sung(line: str) -> bool:
    stripped = line.strip()
    return bool(stripped) and stripped[0] not in "[(（"


def tidy_song_sections(
    payload: Dict[str, Any], policy: StagePolicy | None = None, *, patois_mode: bool = False,
) -> None:
    """Tidy lyric cues, emoji, echoes, bridge repetition, and dangling punctuation."""
    policy = policy or load_stage_policy()
    ragga = policy.name == "jungle_ragga"
    expand_payload_word_count_markers(payload, policy)
    for field, value in payload.items():
        if not isinstance(value, str):
            continue
        rule = policy.rule(field)
        value = strip_punctuation_placeholders(
            strip_leading_semicolons(strip_emoji_lines(policy.canonicalize(value)))
        )
        if field in SUNG_LYRIC_FIELDS or field == "solo":
            value = split_inline_stage_cues(
                bracket_parenthetical_direction_cues(bracket_chaos_cues(value))
            )
        lines = []
        for line in value.splitlines():
            if (
                field not in DROP_FIELDS and _DROP_CUE_RE.match(line.strip())
                and not (rule and line.strip("[]() ").casefold() in {cue.casefold() for cue in rule.cues})
            ):
                continue
            line = strip_echo_parenthetical(line)
            if _is_sung(line) and _JAPANESE_CHAR_RE.search(line):
                line = line.rstrip(_TRAILING_COMMA_CHARS)
            lines.append(line)
        text = "\n".join(lines)
        if field in SUNG_LYRIC_FIELDS:
            text = strip_sung_bass_drop_cues(text)
            text = tag_instrument_cues(
                text, production_directions=field in {"intro", "drop", "outro"},
            )
            text = tidy_vocalization_cues(
                text, intro=field == "intro", preserve_ragga_adlibs=ragga,
                parenthesize_vocalizations=not patois_mode,
            )
            if rule and rule.content == "sung":
                text = normalize_sung_layout(text, preserve_ragga_adlibs=ragga)
        payload[field] = (
            bracket_solo_directions(
                re.sub(rf"^\s*\[{re.escape(FIELD_LABELS[field])}\]\s*", "", text, count=1, flags=re.IGNORECASE),
                label=FIELD_LABELS[field],
            ) if rule and rule.content == "instrumental" else text
        )
        payload[field] = policy.normalize_vocal_cues(normalize_profile_cues(payload[field], field, policy))

    chorus = payload.get("chorus")
    bridge = payload.get("bridge")
    bridge_rule = policy.rule("bridge")
    if (
        not policy.style.remove_bridge_echoes or not bridge_rule
        or bridge_rule.content != "sung"
        or not isinstance(chorus, str) or not isinstance(bridge, str)
    ):
        return
    chorus_lines = {_signature(line) for line in chorus.splitlines() if _is_sung(line)}
    kept = [
        line for line in bridge.splitlines()
        if not (_is_sung(line) and _signature(line) in chorus_lines)
    ]
    if any(_is_sung(line) for line in kept):
        payload["bridge"] = "\n".join(kept)
