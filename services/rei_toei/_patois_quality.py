"""Review English/Patois lyrics and repair only clearly defective lines."""

from __future__ import annotations

import logging
import re
from collections import Counter
from typing import TYPE_CHECKING, Any

from services.rei_toei._lyric_checks import chorus_line_deficit
from services.rei_toei._models import LyricCompositionError, SongConcept
from services.rei_toei._prompt_log import rei_chat
from services.rei_toei._stage_policy import StagePolicy
from services.rei_toei._suno_json import _parse_llm_json_payload

if TYPE_CHECKING:
    from services.ollama_service import OllamaService

logger = logging.getLogger(__name__)
_NAME_RE = re.compile(r"\b(?:[A-Z][a-z]+(?:[A-Z][A-Za-z0-9]+)+|(?:[A-Z][a-z]+\s+)+[A-Z]{2,})\b")
_WORD_RE = re.compile(r"[A-Za-z]+(?:['’][A-Za-z]+)?")
_MAX_REVIEW_ATTEMPTS = 2
_MAX_LINE_REPAIR_ATTEMPTS = 3
_MAX_REPAIR_ROUNDS = 2
_ISSUE_TYPES = {"garbled", "isolated_name"}


class PatoisQualityReviewError(LyricCompositionError):
    """The quality reviewer could not provide a usable assessment."""


def _review(
    ollama: OllamaService, concept: SongConcept, lines: dict[str, dict[str, str]],
) -> dict[str, str]:
    properties = {key: {"type": "string"} for key in lines}
    schema = {"type": "object", "properties": properties, "additionalProperties": False}
    system = (
        "You are a careful proofreader for English and Jamaican Patois lyrics. Identify clear "
        "spelling errors and isolated proper names used as stray labels. Preserve Patois dialect, "
        "names and poetic phrasing. Vocabulary warnings are only hints: never flag a word just "
        "because it is unknown. Return only JSON mapping each defective line ID to garbled or "
        "isolated_name. For a garbled Patois line return the exact misspelled word instead of "
        "garbled, so all other dialect words can be preserved. English words like data, bass, "
        "and sound are valid in mixed lyrics; do not flag them merely for being English. "
        "Return {} if none."
    )
    from services.spacy_nlp import _load_model

    nlp = _load_model("en_core_web_md")
    vocab = getattr(nlp, "vocab", None)
    if vocab is None or not len(vocab.vectors):
        logger.warning("Patois quality review: English vocabulary unavailable; reviewing without spelling hints.")
    descriptions = []
    warnings: dict[str, list[str]] = {}
    for key, line in lines.items():
        words = _WORD_RE.findall(line["text"])
        unknown = [
            word for word in words if len(word) >= 4 and vocab is not None
            and len(vocab.vectors) and not _NAME_RE.fullmatch(word)
            and not vocab.has_vector(word.lower())
        ]
        warnings[key] = unknown
        hint = f" [vocabulary warning: {', '.join(unknown)}]" if unknown else ""
        descriptions.append(f"{key} ({line['register']}): {line['text']}{hint}")
    prompt = (
        f"Theme: {concept.theme}\nNarrative: {concept.narrative_arc}\n"
        "Review each numbered line:\n" + "\n".join(descriptions) + "\n\nJSON issues:"
    )
    feedback = ""
    for attempt in range(1, _MAX_REVIEW_ATTEMPTS + 1):
        response = rei_chat(ollama, system, prompt + feedback, stage="Patois quality review", max_tokens=4096, format=schema)
        try:
            result = _parse_llm_json_payload(response)
            issues = result.get("issues") if set(result) == {"issues"} else result
            if not isinstance(issues, dict):
                raise ValueError("Return a JSON object mapping line IDs to issues")
            checked: dict[str, str] = {}
            for key, value in issues.items():
                key = f"line_{key}" if key.isdigit() else key
                if key not in lines or not isinstance(value, str):
                    raise ValueError("Use only the provided line IDs and issue types")
                if value not in _ISSUE_TYPES:
                    reported = value.strip()
                    if not reported or reported.casefold() not in lines[key]["text"].casefold():
                        raise ValueError("Use the issue types garbled or isolated_name")
                    if lines[key]["register"] == "Patois" and not _WORD_RE.fullmatch(reported):
                        raise ValueError("Identify one exact problematic word in each Patois line")
                    if _WORD_RE.fullmatch(reported) and reported.casefold() not in {
                        word.casefold() for word in _WORD_RE.findall(lines[key]["text"])
                    }:
                        raise ValueError("Identify a complete word from the original line")
                    suspect = (
                        reported if _WORD_RE.fullmatch(reported)
                        else next((word for word in warnings[key] if word.casefold() in reported.casefold()), "")
                    )
                    value = f"garbled: {suspect}" if suspect else "garbled"
                if value == "garbled" and lines[key]["register"] == "Patois":
                    raise ValueError("Identify one exact problematic word in each Patois line")
                if value == "isolated_name" and not _NAME_RE.fullmatch(lines[key]["text"].strip()):
                    raise ValueError("isolated_name applies only to a standalone proper name")
                checked[key] = value
        except ValueError as exc:
            logger.warning("Patois quality review %d/%d returned an invalid response: %s", attempt, _MAX_REVIEW_ATTEMPTS, exc)
            feedback = f"\nREVISION REQUIRED: {exc}. Return only the specified JSON object."
            continue
        for key, line in lines.items():
            if line["section"] == "intro" and _NAME_RE.fullmatch(line["text"].strip()):
                checked[key] = "isolated_name"
        return checked
    raise PatoisQualityReviewError("Patois quality review failed: invalid review response. No song was generated.")


def _proper_names(text: str) -> set[str]:
    from services.spacy_nlp import _load_model

    names = set(_NAME_RE.findall(text))
    nlp = _load_model("en_core_web_md")
    if nlp is not None:
        names.update(
            entity.text for entity in nlp(text).ents
            if entity.label_ in {"PERSON", "ORG", "GPE", "LOC", "PRODUCT", "EVENT"}
            and entity.text[:1].isupper()
            and all(word[:1].isupper() or word.casefold() in {"of", "the", "and", "de"}
                    for word in entity.text.split())
        )
    return names


def review_patois_quality(
    payload: dict[str, Any], ollama: OllamaService, concept: SongConcept, policy: StagePolicy,
    revoiced: set[tuple[str, int]], *, quality_warnings: list[str] | None = None,
) -> None:
    """Review eligible lyrics, retaining untouched lines and protected cue text."""
    from services.rei_toei._patois import MAX_LYRICS_CHARS, _bare_line, _rewrite_lines, validate_patois_text

    sections = {
        rule.field: text.splitlines()
        for rule in policy.sections if rule.content == "sung"
        and isinstance(text := payload.get(rule.field), str)
    }
    slots: dict[str, tuple[str, int]] = {}
    for field, lines in sections.items():
        for index, line in enumerate(lines):
            stripped = line.strip()
            if not stripped or any(char in stripped for char in "[]()（）"):
                continue
            slots[f"line_{len(slots)}"] = (field, index)
    if not slots:
        return

    ignored: set[tuple[str, str, str]] = set()

    def warn(message: str) -> None:
        assert quality_warnings is not None
        quality_warnings.append(message)
        logger.warning("Patois preview requires manual review: %s", message)

    for round_number in range(_MAX_REPAIR_ROUNDS + 1):
        lines = {
            key: {
                "section": field, "text": sections[field][index],
                "register": "Patois" if (field, index) in revoiced else "English",
            }
            for key, (field, index) in slots.items()
        }
        try:
            issues = _review(ollama, concept, lines)
        except PatoisQualityReviewError:
            if quality_warnings is None:
                raise
            warn("Quality review could not be completed; inspect all lyrics.")
            break
        issues = {
            key: reason for key, reason in issues.items()
            if (key, reason, lines[key]["text"]) not in ignored
        }
        if not issues:
            break
        if round_number == _MAX_REPAIR_ROUNDS:
            if quality_warnings is None:
                raise LyricCompositionError("Patois quality review found unresolved lyric defects. No song was generated.")
            for key, reason in issues.items():
                warn(f"{lines[key]['section']} line {slots[key][1] + 1}: {lines[key]['text']} ({reason}; unresolved)")
            break

        requested = {key: {**lines[key], "problem": reason} for key, reason in issues.items()}

        def accept(key: str, value: Any) -> None:
            field, index = slots[key]
            original = sections[field][index]
            replacement = _bare_line(value, original, "Rewrite the defective line instead of copying it")
            validate_patois_text(replacement, policy)
            if issues[key].startswith("garbled: "):
                bad_word = issues[key].removeprefix("garbled: ").casefold()
                if bad_word in {word.casefold() for word in _WORD_RE.findall(replacement)}:
                    raise ValueError(f"Correct the garbled word {bad_word}")
                if (field, index) in revoiced:
                    before = Counter(word.casefold() for word in _WORD_RE.findall(original) if word.casefold() != bad_word)
                    after = Counter(word.casefold() for word in _WORD_RE.findall(replacement))
                    if before - after:
                        raise ValueError("Preserve the other Patois words exactly")
            for name in _proper_names(original):
                if not re.search(rf"(?<!\w){re.escape(name)}(?!\w)", replacement):
                    raise ValueError(f"Preserve the proper name {name} exactly")
            sections[field][index] = replacement

        errors = _rewrite_lines(
            ollama,
            "Repair only the requested English/Patois lyric lines. Preserve each line's meaning, "
            "language or dialect, valid Patois slang, musical role, and every proper name exactly. "
            "Put an isolated name into a natural sung phrase without removing the name. "
            "Correct clearly garbled wording without inventing facts. Return one JSON object "
            "mapping each requested ID to one bare lyric line, without tags or explanations. "
            'Example: {"line_0": {"text": "MoonForge", "problem": "isolated_name"}} '
            'becomes {"line_0": "MoonForge carries the sound"}. Never return a list of IDs.',
            f"Theme: {concept.theme}\nNarrative: {concept.narrative_arc}\nRepair these lines:",
            requested, accept, _MAX_LINE_REPAIR_ATTEMPTS, "Patois quality repair",
        )
        if errors:
            if quality_warnings is None:
                raise LyricCompositionError(f"Patois quality repair failed: {next(iter(errors.values()))}. No song was generated.")
            for key, error in errors.items():
                reason, line = issues[key], lines[key]["text"]
                warn(f"{lines[key]['section']} line {slots[key][1] + 1}: {line} ({reason}; {error})")
                ignored.add((key, reason, line))
        repaired = len(requested) - len(errors)
        if repaired:
            logger.info("Repaired %d Patois quality issue(s) in place.", repaired)

    revised = {**payload, **{field: "\n".join(value) for field, value in sections.items()}}
    if round_number and chorus_line_deficit(payload.get("chorus"), policy) is None:
        if chorus_line_deficit(revised.get("chorus"), policy) is not None:
            raise LyricCompositionError("Patois quality repair left too few distinct chorus lines.")
    if round_number and sum(len(value) for value in revised.values() if isinstance(value, str)) > MAX_LYRICS_CHARS:
        raise LyricCompositionError("Patois quality repair exceeded the 5000-character Suno limit.")
    payload.update(revised)
