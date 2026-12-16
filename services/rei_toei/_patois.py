"""Music-only Patois line allocation and validation for the jungle/DnB profile."""

from __future__ import annotations

import json
import logging
import random
import re
import unicodedata
from collections.abc import Callable
from dataclasses import replace
from typing import TYPE_CHECKING, Any

from services._language_detection import detect_spanish
from services.rei_toei._lyric_checks import chorus_line_deficit
from services.rei_toei._models import Lyrics, LyricCompositionError, ReiDomainKnowledge, SongConcept
from services.rei_toei._patois_spelling import PATOIS_ORTHOGRAPHY_GUIDANCE, normalize_patois_orthography
from services.rei_toei._prompt_log import rei_chat
from services.rei_toei._ragga_adlibs import is_ragga_adlib
from services.rei_toei._song_structure import _is_repeat, borrowed_lines, sung_line_signatures
from services.rei_toei._stage_policy import StagePolicy, normalize_lyric_cues
from services.rei_toei._suno_json import _has_prompt_schema_leakage, _parse_llm_json_payload, strip_lyric_metadata
from services.rei_toei._suno_lyric_cues import _normalize_sung_chants

if TYPE_CHECKING:
    from services.ollama_service import OllamaService

logger = logging.getLogger(__name__)
MAX_PATOIS_ATTEMPTS = 5
MAX_DRAFT_LINE_REPAIR_ATTEMPTS = 2
MAX_LYRICS_CHARS = 5000
_TAG_RE = re.compile(r"\[([^\[\]]+)\]")
_CHANT_RE = re.compile(r"^\[Chant\]\s*", re.IGNORECASE)
_PAREN_RE = re.compile(r"[()（）]")
# Strong lexical signals only: Japanese particles overlap English and Patois.
_ROMAJI_RE = re.compile(
    r"\b(?:romaji|furigana|watashi(?:tachi)?|anata|kokoro|hikari|sekai|"
    r"arigatou|arigato|konnichiwa|sayonara|ohayou|oyasumi|"
    r"yume|sakura|kimi|kizuna|yoake)\b|[āīūēō]",
    re.IGNORECASE,
)


def patois_music_guidance(domain: ReiDomainKnowledge) -> str:
    """Read this capability from the music domain, not the chat/learning persona."""
    return str(domain.patois_lyric_production.get("guidance", ""))


def validate_patois_text(text: str, policy: StagePolicy) -> None:
    """Reject non-Latin scripts, pronunciation cues and non-musical formatting."""
    if any(char.isalpha() and "LATIN" not in unicodedata.name(char, "") for char in text):
        raise ValueError("Patois/English music must not contain Japanese or other non-Latin scripts")
    if _ROMAJI_RE.search(text):
        raise ValueError("Patois/English music must not contain Romaji or pronunciation cues")
    allowed = _allowed_tags(policy)
    for line in text.splitlines():
        if any(char in line for char in "()（）") and not (
            policy.name == "jungle_ragga" and is_ragga_adlib(line)
        ):
            raise ValueError("Patois/English music must not contain parenthetical echoes or directions")
        tags = _TAG_RE.findall(line)
        if any(tag.casefold() not in allowed for tag in tags):
            raise ValueError(f"Patois/English music contains an unapproved stage or pronunciation cue: {tags}")
        words = _TAG_RE.sub("", line).strip()
        if "[" in words or "]" in words:
            raise ValueError("Patois/English music contains an incomplete stage cue")
        if tags and words and not _CHANT_RE.match(line.strip()):
            raise ValueError("Put stage directions on their own lines, not inside sung lyrics")
        if len(words.split()) >= 5 and detect_spanish(words):
            raise ValueError("Patois/English music must not contain Spanish lyrics")


def _allowed_tags(policy: StagePolicy) -> set[str]:
    allowed = {rule.label.casefold() for rule in policy.sections}
    allowed.update(label for label, field in policy.aliases().items() if policy.rule(field))
    allowed.update(cue.casefold() for rule in policy.sections for cue in rule.cues)
    allowed.update(cue.casefold() for cue in policy.optional_cues)
    allowed.update(alias.casefold() for alias in policy.style.cue_aliases)
    allowed.update({"chant", "repeat", "repeat x2", "pulsing"})
    return allowed


def _line_error(line: str, policy: StagePolicy) -> str | None:
    try:
        validate_patois_text(line, policy)
    except ValueError as exc:
        return str(exc)
    return None


def _repair_layout(line: str, policy: StagePolicy) -> list[str]:
    """Fix a rejected line's layout without changing its sung words.

    Approved cues move onto their own line, inline section labels and unapproved
    bracketed cues are dropped (Suno would not sing them). Parentheses are
    unwrapped except in ragga mode, where they are preserved for validation.
    """
    if policy.name == "jungle_ragga" and _PAREN_RE.search(line):
        return [line]
    text = _PAREN_RE.sub(" ", line).strip()
    prefix = "[Chant] " if _CHANT_RE.match(text) else ""
    allowed, labels, cues = _allowed_tags(policy), set(policy.aliases()), []

    def keep_cue(match: re.Match[str]) -> str:
        tag = " ".join(match.group(1).split())
        if tag.casefold() in allowed and tag.casefold() not in labels:
            cues.append(f"[{tag}]")
        return " "

    body = _TAG_RE.sub(keep_cue, _CHANT_RE.sub("", text))
    words = " ".join(body.replace("[", " ").replace("]", " ").split())
    return cues + ([prefix + words] if words else [])


def _bare_line(value: Any, original: str, copy_error: str) -> str:
    # Small models sometimes echo the request object back inside the string.
    if isinstance(value, str) and value.lstrip().startswith("{"):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            pass
    if isinstance(value, dict):
        value = value.get("text")
    if not isinstance(value, str) or not any(char.isalpha() for char in value):
        raise ValueError("Every replacement must be a nonempty string")
    value = value.strip()
    if len(value.splitlines()) != 1 or any(char in value for char in "[]{}"):
        raise ValueError("Every replacement must be one bare sung line, not tags or JSON")
    if not strip_lyric_metadata(value):
        raise ValueError("Replace the line with sung lyrics, not song metadata")
    if value.casefold() == original.casefold():
        raise ValueError(copy_error)
    return value


def _rewrite_lines(
    ollama: OllamaService, system: str, context: str, requested: dict[str, dict[str, str]],
    accept: Callable[[str, Any], None], attempts: int, label: str,
) -> dict[str, str]:
    """Ask only for still-rejected line IDs; return the errors of lines never accepted."""
    pending, feedback = dict(requested), ""
    errors: dict[str, str] = {}
    for attempt in range(1, attempts + 1):
        schema = {
            "type": "object",
            "properties": {key: {"type": "string"} for key in pending},
            "required": list(pending), "additionalProperties": False,
        }
        response = rei_chat(
            ollama,
            system, f"{context}\n{json.dumps(pending, ensure_ascii=False)}{feedback}",
            stage=label, max_tokens=4096, format=schema,
        )
        try:
            replies = _parse_llm_json_payload(response)
        except ValueError as exc:
            replies, errors = {}, dict.fromkeys(pending, str(exc))
        else:
            errors = {}
            for key in list(pending):
                if key not in replies:
                    errors[key] = "Return exactly the requested line IDs"
                    continue
                try:
                    accept(key, replies[key])
                except ValueError as exc:
                    errors[key] = str(exc)
                else:
                    del pending[key]
        if not pending:
            return {}
        logger.warning(
            "%s %d/%d rejected %d line(s): %s", label, attempt, attempts, len(pending),
            next(iter(errors.values())),
        )
        feedback = "\nREVISION REQUIRED: " + "; ".join(
            f"{key}: {error}" for key, error in errors.items()
        ) + (
            ". Return one JSON object with only the requested line IDs as keys and one "
            "rewritten lyric line as each string value. Do not return an array, a quoted "
            "string, markdown, or explanatory prose."
        )
    return errors


def repair_patois_chants(payload: dict[str, Any], policy: StagePolicy) -> None:
    """Normalize chant words locally and keep them out of instrumental sections."""
    for rule in policy.sections:
        text = payload.get(rule.field)
        if not isinstance(text, str):
            continue
        normalized = _normalize_sung_chants(text)
        if normalized != text:
            logger.info("Repaired Patois chant layout in %s without a model call.", rule.field)
        payload[rule.field] = normalized
        if rule.content != "instrumental":
            continue
        chants, kept = [], []
        for line in normalized.splitlines():
            if _CHANT_RE.match(line.strip()) and _CHANT_RE.sub("", line.strip()).strip():
                chants.append(line.strip())
            else:
                kept.append(line)
        if not chants:
            continue
        index = policy.sections.index(rule)
        candidates = (*policy.sections[index + 1:], *reversed(policy.sections[:index]))
        target = next((item.field for item in candidates if item.content == "sung"), None)
        if target is None:
            raise ValueError(f"Cannot move {rule.field} chants: profile has no sung section")
        existing = payload.get(target)
        payload[target] = "\n".join([*chants, existing] if isinstance(existing, str) and existing else chants)
        body = "\n".join(kept)
        payload[rule.field] = "\n".join([
            *kept, *(f"[{cue}]" for cue in rule.cues if f"[{cue}]".casefold() not in body.casefold()),
        ])
        logger.warning("Moved %d sung chant(s) from instrumental %s to %s.", len(chants), rule.field, target)


def repair_patois_lyrics(lyrics: Lyrics, policy: StagePolicy) -> Lyrics:
    """Repair final chant layout without mutating the caller's lyrics."""
    payload = {rule.field: getattr(lyrics, rule.field) for rule in policy.sections}
    for rule in policy.sections:
        value = payload[rule.field]
        if rule.content == "sung" and isinstance(value, str):
            payload[rule.field] = normalize_lyric_cues(value, section_headers=policy.header_pattern())
    repair_patois_chants(payload, policy)
    return replace(lyrics, **{
        field: policy.normalize_vocal_cues(text) if isinstance(text, str) else text
        for field, text in payload.items()
    })


def repair_patois_draft(
    payload: dict[str, Any], policy: StagePolicy, ollama: OllamaService, concept: SongConcept,
    *, check_borrowed: bool = True,
) -> None:
    """Repair rejected English-draft lines in place, keeping every valid line.

    Layout problems are fixed locally; only lines that still fail (Japanese,
    Romaji or Spanish text), plus lines copied from earlier sections beyond the
    profile's allowance, are sent back for an English rewrite. Raises
    ``LyricCompositionError`` when a language line remains unrepairable.
    """
    repair_patois_chants(payload, policy)
    slots: dict[str, tuple[str, int, str, str, str | None]] = {}
    requested: dict[str, dict[str, str]] = {}
    fixed = 0
    for field, value in list(payload.items()):
        if not isinstance(value, str):
            continue
        lines: list[str] = []
        for line in value.splitlines():
            if _line_error(line, policy) is None:
                lines.append(line)
            else:
                repaired = _repair_layout(line, policy)
                fixed += repaired != [line]
                lines.extend(repaired)
        if lines == value.splitlines():
            continue
        rule = policy.rule(field)
        if rule and rule.content == "instrumental" and rule.cues and not any(line.strip() for line in lines):
            lines = [f"[{rule.cues[0]}]"]
        payload[field] = "\n".join(lines)
    copied = borrowed_lines(payload) if check_borrowed else []
    borrowed = (
        {(field, signature): source for field, source, signature in copied}
        if len(copied) > policy.style.max_borrowed_lines else {}
    )
    for field, value in payload.items():
        if not isinstance(value, str):
            continue
        for index, line in enumerate(value.splitlines()):
            error = _line_error(line, policy)
            signature = sung_line_signatures(line)
            source = None if error or not signature else borrowed.get((field, signature[0]))
            if source:
                error = f"Copies a {source} line; write a new line that moves the story forward"
            if error:
                key = f"line_{len(slots)}"
                body = _CHANT_RE.sub("", line.strip())
                slots[key] = (field, index, body, "[Chant] " if _CHANT_RE.match(line.strip()) else "", source)
                requested[key] = {"section": field, "text": body, "problem": error}
    if fixed:
        logger.info("Repaired the layout of %d Patois/English draft line(s) in place.", fixed)
    if not requested:
        return
    lines_by_field = {slot[0]: payload[slot[0]].splitlines() for slot in slots.values()}

    def accept(key: str, value: Any) -> None:
        field, index, original, prefix, source = slots[key]
        line = _bare_line(value, original, "Rewrite the line instead of copying it")
        validate_patois_text(line, policy)
        if source:
            earlier = lines_by_field.get(source) or str(payload.get(source, "")).splitlines()
            if any(_is_repeat(sig, sung_line_signatures("\n".join(earlier))) for sig in sung_line_signatures(line)):
                raise ValueError(f"Still copies a {source} line")
        lines_by_field[field][index] = prefix + line

    errors = _rewrite_lines(
        ollama,
        "You are Rei Toei, repairing an English jungle/DnB lyric draft before Patois revoicing. "
        "Rewrite ONLY the requested lines in natural English, fixing each line's stated problem "
        "while keeping its section's story role and rhythm. No Japanese, Romaji, Spanish, tags, "
        "parentheses or explanations. Return one JSON object mapping each requested ID to ONE "
        "bare sung line as a plain string, not an object.",
        f"Theme: {concept.theme}\nDraft:\n{json.dumps(payload, ensure_ascii=False)}\n"
        "Repair these English lines:",
        requested, accept, MAX_DRAFT_LINE_REPAIR_ATTEMPTS, "Draft line repair",
    )
    if hard := {key: error for key, error in errors.items() if slots[key][4] is None}:
        raise LyricCompositionError(f"Could not repair {len(hard)} draft line(s): {next(iter(hard.values()))}. No song was generated.")
    payload.update({field: "\n".join(lines) for field, lines in lines_by_field.items()})
    logger.info(
        "Rewrote %d draft line(s) in English without requesting a new draft.", len(requested) - len(errors),
    )


def apply_patois_lines(
    payload: dict[str, Any], probability: float, ollama: OllamaService,
    concept: SongConcept, domain: ReiDomainKnowledge, policy: StagePolicy,
    *, quality_warnings: list[str] | None = None,
) -> None:
    """Replace a randomly selected, rounded share of sung lines; never add echoes."""
    sections = {
        rule.field: text.splitlines()
        for rule in policy.sections if rule.content == "sung"
        and isinstance(text := payload.get(rule.field), str)
    }
    slots: list[tuple[str, int, str, str]] = []
    for field, lines in sections.items():
        for index, line in enumerate(lines):
            body = _CHANT_RE.sub("", line.strip())
            if policy.name == "jungle_ragga" and is_ragga_adlib(body):
                continue
            if _TAG_RE.sub("", body).strip():
                prefix = "[Chant] " if _CHANT_RE.match(line.strip()) else ""
                slots.append((field, index, body, prefix))
    count = int(len(slots) * probability + 0.5)
    if not count:
        from services.rei_toei._patois_quality import review_patois_quality
        if quality_warnings is None:
            review_patois_quality(payload, ollama, concept, policy, set())
        else:
            review_patois_quality(payload, ollama, concept, policy, set(), quality_warnings=quality_warnings)
        return
    selected = sorted(random.sample(range(len(slots)), count))
    requested = {
        f"line_{index}": {"section": slots[index][0], "text": slots[index][2]}
        for index in selected
    }
    system = (
        "You are Rei Toei, writing Jamaican Patois music for jungle/DnB. "
        "Rewrite ONLY the requested English sung lines in natural Jamaican Patois. "
        "Keep each line's theme, scene and rhythmic purpose, with distinct imagery. "
        "Use complete grounded thoughts for verses/bridge and punchy hooks/MC chants. "
        "This is music composition, not language teaching. No lessons, glosses, "
        "vocabulary lists, grammar explanations, pronunciation cues, or caricature. "
        "Use authentic Jamaican Patois vocabulary and grammar such as pon, di, fi, yaad, "
        "riddim, massive, soundbwoy, and ina. Do not invent phonetic misspellings of "
        "English words such as konkreet, rahmble, or sillence; preserve proper names. "
        "Use only Jamaican Patois: no Japanese, Romaji, Spanish, or added English echoes. "
        "Return one JSON object mapping each requested ID to ONE bare sung line as a plain "
        "string, not an object (no tags, parentheses, explanations, or extra lines). "
        + PATOIS_ORTHOGRAPHY_GUIDANCE + patois_music_guidance(domain)
    )
    prompt = (
        f"Theme: {concept.theme}\nNarrative: {concept.narrative_arc}\n"
        f"Full English music draft:\n{json.dumps(payload, ensure_ascii=False)}\n"
        "Rewrite these lines:"
    )
    candidate = {field: list(lines) for field, lines in sections.items()}

    def accept(key: str, value: Any) -> None:
        field, line_index, original, prefix = slots[int(key.removeprefix("line_"))]
        replacement = _bare_line(value, original, "Rewrite the selected line in Patois instead of copying English")
        replacement = normalize_patois_orthography(replacement)
        validate_patois_text(replacement, policy)
        if _has_prompt_schema_leakage({field: replacement}):
            raise ValueError("Return finished lyrics, not schema instructions")
        if any(
            _CHANT_RE.sub("", other.strip()).casefold() == replacement.casefold()
            for index, other in enumerate(candidate[field]) if index != line_index
        ):
            raise ValueError("Keep every line in a section distinct")
        candidate[field][line_index] = prefix + replacement

    errors = _rewrite_lines(ollama, system, prompt, requested, accept, MAX_PATOIS_ATTEMPTS, "Patois rewrite")
    if errors:
        raise LyricCompositionError(
            f"Patois rewrite failed after {MAX_PATOIS_ATTEMPTS} attempts: "
            f"{next(iter(errors.values()))}. No song was generated."
        )
    revised = {**payload, **{field: "\n".join(lines) for field, lines in candidate.items()}}
    if chorus_line_deficit(revised.get("chorus"), policy) is not None:
        raise LyricCompositionError("Patois rewrite left too few distinct chorus lines. No song was generated.")
    if sum(len(value) for value in revised.values() if isinstance(value, str)) > MAX_LYRICS_CHARS:
        raise LyricCompositionError("Patois lyrics exceed the 5000-character Suno limit; shorten the song")
    from services.rei_toei._patois_quality import review_patois_quality
    revoiced = {(slots[index][0], slots[index][1]) for index in selected}
    review_patois_quality(revised, ollama, concept, policy, revoiced, sections,
                          **({"quality_warnings": quality_warnings} if quality_warnings is not None else {}))
    payload.update(revised)
    logger.info("Revoiced %d/%d sung lines in Patois (target %.2f).", len(revoiced), len(slots), probability)


def format_patois_song(text: str, policy: StagePolicy) -> str:
    """Keep sung chants plain and put all stage/section tags on their own lines."""
    validate_patois_text(text, policy)
    text = re.sub(r"(?im)^(\[Chant\])[ \t]+(?=\S)", r"\1\n", text)
    text = re.sub(r"\][ \t]+(?=\[)", "]\n", text)
    if len(text) > MAX_LYRICS_CHARS:
        raise LyricCompositionError("Patois lyrics exceed the 5000-character Suno limit; shorten the song")
    return text
