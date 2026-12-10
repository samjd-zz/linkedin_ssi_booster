"""Music-only Patois line allocation and validation for the jungle/DnB profile."""

from __future__ import annotations

import json
import logging
import random
import re
import unicodedata
from typing import TYPE_CHECKING, Any

from services._language_detection import detect_spanish
from services.rei_toei._lyric_checks import chorus_line_deficit
from services.rei_toei._models import LyricCompositionError, ReiDomainKnowledge, SongConcept
from services.rei_toei._stage_policy import StagePolicy
from services.rei_toei._suno_json import _has_prompt_schema_leakage, _parse_llm_json_payload

if TYPE_CHECKING:
    from services.ollama_service import OllamaService

logger = logging.getLogger(__name__)
MAX_PATOIS_ATTEMPTS = 3
MAX_LYRICS_CHARS = 5000
_TAG_RE = re.compile(r"\[([^\[\]]+)\]")
_CHANT_RE = re.compile(r"^\[Chant\]\s*", re.IGNORECASE)
# Strong lexical signals only: Japanese particles overlap English and Patois.
_ROMAJI_RE = re.compile(
    r"\b(?:romaji|furigana|watashi(?:tachi)?|anata|kokoro|hikari|sekai|"
    r"arigatou|arigato|konnichiwa|sayonara|ohayou|oyasumi|"
    r"yume|sakura|kimi|kizuna|yoake)\b|[āīūēō]",
    re.IGNORECASE,
)


def patois_music_guidance(domain: ReiDomainKnowledge) -> str:
    """Read this capability from the music domain, not the chat/learning persona."""
    return str(domain.lyrical_structure.get("jungle_patois", {}).get("guidance", ""))


def validate_patois_text(text: str, policy: StagePolicy) -> None:
    """Reject non-Latin scripts, pronunciation cues and non-musical formatting."""
    if any(char.isalpha() and "LATIN" not in unicodedata.name(char, "") for char in text):
        raise ValueError("Patois/English music must not contain Japanese or other non-Latin scripts")
    if _ROMAJI_RE.search(text):
        raise ValueError("Patois/English music must not contain Romaji or pronunciation cues")
    if any(char in text for char in "()（）"):
        raise ValueError("Patois/English music must not contain parenthetical echoes or directions")
    allowed = {rule.label.casefold() for rule in policy.sections}
    allowed.update(label for label, field in policy.aliases().items() if policy.rule(field))
    allowed.update(cue.casefold() for rule in policy.sections for cue in rule.cues)
    allowed.update(cue.casefold() for cue in policy.optional_cues)
    allowed.add("chant")
    for line in text.splitlines():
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


def apply_patois_lines(
    payload: dict[str, Any], probability: float, ollama: OllamaService,
    concept: SongConcept, domain: ReiDomainKnowledge, policy: StagePolicy,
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
            if _TAG_RE.sub("", body).strip():
                prefix = "[Chant] " if _CHANT_RE.match(line.strip()) else ""
                slots.append((field, index, body, prefix))
    count = int(len(slots) * probability + 0.5)
    if not count:
        return
    selected = sorted(random.sample(range(len(slots)), count))
    requested = {
        f"line_{index}": {"section": slots[index][0], "text": slots[index][2]}
        for index in selected
    }
    schema = {
        "type": "object",
        "properties": {key: {"type": "string"} for key in requested},
        "required": list(requested), "additionalProperties": False,
    }
    system = (
        "You are Rei Toei, writing Jamaican Patois music for jungle/DnB. "
        "Rewrite ONLY the requested English sung lines in natural Jamaican Patois. "
        "Keep each line's theme, scene and rhythmic purpose, with distinct imagery. "
        "Use complete grounded thoughts for verses/bridge and punchy hooks/MC chants. "
        "This is music composition, not language teaching. No lessons, glosses, "
        "vocabulary lists, grammar explanations, pronunciation cues, or caricature. "
        "Use only Jamaican Patois: no Japanese, Romaji, Spanish, or added English echoes. "
        "Return one JSON object mapping each requested ID to ONE bare sung line "
        "(no tags, parentheses, explanations, or extra lines). "
        + patois_music_guidance(domain)
    )
    prompt = (
        f"Theme: {concept.theme}\nNarrative: {concept.narrative_arc}\n"
        f"Full English music draft:\n{json.dumps(payload, ensure_ascii=False)}\n"
        f"Rewrite these lines:\n{json.dumps(requested, ensure_ascii=False)}"
    )
    feedback = ""
    for attempt in range(1, MAX_PATOIS_ATTEMPTS + 1):
        response = ollama._chat(system, prompt + feedback, max_tokens=4096, format=schema)
        try:
            replacements = _parse_llm_json_payload(response)
            if replacements.keys() != requested.keys():
                raise ValueError("Return exactly the requested line IDs")
            candidate = {field: list(lines) for field, lines in sections.items()}
            for index in selected:
                field, line_index, original, prefix = slots[index]
                replacement = replacements[f"line_{index}"]
                if not isinstance(replacement, str) or not any(char.isalpha() for char in replacement):
                    raise ValueError("Every Patois replacement must be a nonempty string")
                replacement = replacement.strip()
                if len(replacement.splitlines()) != 1 or any(c in replacement for c in "[]"):
                    raise ValueError("Every Patois replacement must be one bare sung line")
                if replacement.casefold() == original.casefold():
                    raise ValueError("Rewrite the selected line in Patois instead of copying English")
                validate_patois_text(replacement, policy)
                candidate[field][line_index] = prefix + replacement
            revised = {**payload, **{field: "\n".join(lines) for field, lines in candidate.items()}}
            if _has_prompt_schema_leakage(revised):
                raise ValueError("Return finished lyrics, not schema instructions")
            if chorus_line_deficit(revised.get("chorus"), policy) is not None:
                raise ValueError("Keep the required distinct chorus lines")
            if sum(len(value) for value in revised.values() if isinstance(value, str)) > MAX_LYRICS_CHARS:
                raise ValueError("Patois lyrics exceed the 5000-character Suno limit")
        except (ValueError, KeyError) as exc:
            logger.warning("Patois rewrite %d/%d rejected: %s", attempt, MAX_PATOIS_ATTEMPTS, exc)
            feedback = f"\nREVISION REQUIRED: {exc}. Return all requested line IDs again."
            if attempt == MAX_PATOIS_ATTEMPTS:
                raise LyricCompositionError(
                    f"Patois rewrite failed after {attempt} attempts: {exc}. No song was generated."
                ) from exc
            continue
        payload.update(revised)
        logger.info("Revoiced %d/%d sung lines in Patois (target %.2f).", count, len(slots), probability)
        return


def format_patois_song(text: str, policy: StagePolicy) -> str:
    """Keep sung chants plain and put all stage/section tags on their own lines."""
    validate_patois_text(text, policy)
    text = re.sub(r"(?im)^(\[Chant\])[ \t]+(?=\S)", r"\1\n", text)
    text = re.sub(r"\][ \t]+(?=\[)", "]\n", text)
    if len(text) > MAX_LYRICS_CHARS:
        raise LyricCompositionError("Patois lyrics exceed the 5000-character Suno limit; shorten the song")
    return text
