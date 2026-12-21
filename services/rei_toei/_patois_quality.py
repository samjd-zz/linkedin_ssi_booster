"""Review English/Patois lyrics and repair only clearly defective lines."""

from __future__ import annotations

import json
import logging
import re
from collections import Counter
from typing import TYPE_CHECKING, Any

from services.rei_toei._lyric_checks import chorus_line_deficit
from services.rei_toei._models import LyricCompositionError, SongConcept
from services.rei_toei._patois_spelling import (
    PATOIS_ORTHOGRAPHY_GUIDANCE, normalize_patois_orthography, suspicious_spelling,
)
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
_CONTEXTUAL_WORDS = {"flues", "swashes"}


def _spelling_issue(text: str, concept: SongConcept) -> str | None:
    return suspicious_spelling(text, concept.theme, _proper_names)


class PatoisQualityReviewError(LyricCompositionError):
    """The quality reviewer could not provide a usable assessment."""


def _review(
    ollama: OllamaService, concept: SongConcept, lines: dict[str, dict[str, str]],
) -> dict[str, str]:
    from services.spacy_nlp import _load_model

    nlp = _load_model("en_core_web_md")
    vocab = getattr(nlp, "vocab", None)
    if vocab is None or not len(vocab.vectors):
        raise PatoisQualityReviewError("Patois quality review requires the local en_core_web_md vocabulary. No song was generated.")
    theme_words = {word.casefold() for word in _WORD_RE.findall(concept.theme)}
    checked: dict[str, str] = {}
    candidates: dict[str, dict[str, str]] = {}
    locations: dict[str, tuple[str, str]] = {}
    for key, line in lines.items():
        text = line["text"]
        if _NAME_RE.fullmatch(text.strip()):
            checked[key] = "isolated_name"
            continue
        protected = theme_words | {
            word.casefold() for name in _NAME_RE.findall(text) for word in _WORD_RE.findall(name)
        }
        for word in dict.fromkeys(_WORD_RE.findall(text)):
            folded = word.casefold().replace("’", "'")
            stem = folded.removesuffix("'s")
            if len(word) < 4 or stem in protected or (
                folded not in _CONTEXTUAL_WORDS and (vocab.has_vector(folded) or vocab.has_vector(stem))
            ):
                continue
            candidate_id = f"c{len(candidates) + 1}"
            candidates[candidate_id] = {"word": word, "line": f"{key} ({line['register']}): {text}"}
            locations[candidate_id] = (key, word)
    if not candidates:
        return checked

    schema = {
        "type": "object",
        "properties": {"typos": {"type": "array", "items": {"type": "string", "enum": list(candidates)}}},
        "required": ["typos"], "additionalProperties": False,
    }
    system = (
        "Proofread only the supplied candidate words for clear spelling errors in these English/Jamaican "
        "Patois lyrics. The candidates are machine hints, not confirmed errors. Do not flag intentional "
        "dialect (e.g. soundbwoy, riddim, yaad, inna), sound effects or proper names. Judge each candidate "
        'in its line, including real words used by mistake (e.g. flues for flows in a river lyric, '
        'but not chimney flues). Return a JSON object with one key "typos" whose value is an array of the candidate '
        'IDs for clear errors only, e.g. {"typos":["c2"]}. Use {"typos":[]} if none. Do not return words, '
        "corrections or explanations."
    )
    prompt = json.dumps(candidates, ensure_ascii=False)
    feedback = ""
    for attempt in range(1, _MAX_REVIEW_ATTEMPTS + 1):
        response = rei_chat(
            ollama, system, prompt + feedback, stage="Patois quality review",
            max_tokens=32 + 8 * len(candidates), format=schema,
        )
        try:
            result = _parse_llm_json_payload(response)
            ids = result.get("typos") if result else []
            if (result and set(result) != {"typos"}) or not isinstance(ids, list):
                raise ValueError('Return {"typos": [...]} with candidate IDs only')
            if any(not isinstance(item, str) or item not in locations for item in ids):
                raise ValueError("Use only candidate IDs supplied in the request")
        except ValueError as exc:
            logger.warning("Patois quality review %d/%d returned an invalid response: %s", attempt, _MAX_REVIEW_ATTEMPTS, exc)
            feedback = f"\nREVISION REQUIRED: {exc}. Return only the specified JSON object."
            continue
        for candidate_id in ids:
            key, word = locations[candidate_id]
            checked.setdefault(key, f"garbled: {word}")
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


def _precheck_spelling(
    sections: dict[str, list[str]], revoiced: set[tuple[str, int]],
    originals: dict[str, list[str]], ollama: OllamaService, concept: SongConcept,
    policy: StagePolicy, quality_warnings: list[str] | None,
) -> tuple[set[tuple[str, int]], set[tuple[str, int]]]:
    from services.rei_toei._patois import _bare_line, _rewrite_lines, validate_patois_text

    slots: dict[str, tuple[str, int, str, str]] = {}
    requested: dict[str, dict[str, str]] = {}
    restored: set[tuple[str, int]] = set()
    unresolved: set[tuple[str, int]] = set()
    for field, section_lines in sections.items():
        for index, line in enumerate(section_lines):
            chant = re.match(r"^(\s*\[Chant\]\s*)(.*)$", line, re.IGNORECASE)
            prefix, body = (chant.group(1), chant.group(2)) if chant else ("", line)
            if any(char in body for char in "[]()（）"):
                continue
            suspect = _spelling_issue(body, concept)
            if not suspect:
                continue
            position = (field, index)
            original = originals.get(field, [])
            if position in revoiced and index < len(original) and not _spelling_issue(original[index], concept):
                section_lines[index] = original[index]
                revoiced.remove(position)
                restored.add(position)
                logger.info("Restored English %s line %d after a spelling artifact.", field, index + 1)
                continue
            key = f"line_{len(slots)}"
            slots[key] = (field, index, body, prefix)
            requested[key] = {"section": field, "text": body, "problem": f"suspicious spelling: {suspect}"}

    if not requested:
        return restored, unresolved

    def accept(key: str, value: Any) -> None:
        field, index, original, prefix = slots[key]
        replacement = _bare_line(value, original, "Correct the suspicious spelling instead of copying it")
        if (field, index) in revoiced:
            replacement = normalize_patois_orthography(replacement)
        validate_patois_text(replacement, policy)
        if suspect := _spelling_issue(replacement, concept):
            raise ValueError(f"Correct the suspicious spelling {suspect}")
        suspect = _spelling_issue(original, concept)
        if (field, index) in revoiced:
            bad_words = {word.casefold() for word in _WORD_RE.findall(suspect or "")}
            before = Counter(word.casefold() for word in _WORD_RE.findall(original) if word.casefold() not in bad_words)
            after = Counter(word.casefold() for word in _WORD_RE.findall(replacement))
            if before - after:
                raise ValueError("Preserve the other Patois words exactly")
        for name in _proper_names(original):
            if name.casefold() == (suspect or "").casefold():
                continue
            if not re.search(rf"(?<!\w){re.escape(name)}(?!\w)", replacement):
                raise ValueError(f"Preserve the proper name {name} exactly")
        sections[field][index] = prefix + replacement

    errors = _rewrite_lines(
        ollama,
        "Repair only the requested lyric lines. Correct the indicated spelling without inventing "
        "facts; preserve meaning, proper names, Patois vocabulary, and musical role. Return one "
        "JSON object mapping each line ID to one bare lyric line.",
        f"Theme: {concept.theme}\nRepair these lines:", requested, accept,
        _MAX_LINE_REPAIR_ATTEMPTS, "Patois spelling repair",
    )
    if errors and quality_warnings is None:
        raise LyricCompositionError(f"Patois spelling repair failed: {next(iter(errors.values()))}. No song was generated.")
    for key, error in errors.items():
        field, index, _, _ = slots[key]
        unresolved.add((field, index))
        message = f"{field} line {index + 1}: {sections[field][index]} (suspicious spelling; {error})"
        assert quality_warnings is not None
        quality_warnings.append(message)
        logger.warning("Patois preview requires manual review: %s", message)
    return restored, unresolved


def _validated_sections(
    payload: dict[str, Any], sections: dict[str, list[str]], policy: StagePolicy,
) -> dict[str, Any]:
    from services.rei_toei._patois import MAX_LYRICS_CHARS

    revised = {**payload, **{field: "\n".join(value) for field, value in sections.items()}}
    if revised != payload:
        if chorus_line_deficit(payload.get("chorus"), policy) is None:
            if chorus_line_deficit(revised.get("chorus"), policy) is not None:
                raise LyricCompositionError("Patois quality repair left too few distinct chorus lines.")
        if sum(len(value) for value in revised.values() if isinstance(value, str)) > MAX_LYRICS_CHARS:
            raise LyricCompositionError("Patois quality repair exceeded the 5000-character Suno limit.")
    return revised


def review_patois_quality(
    payload: dict[str, Any], ollama: OllamaService, concept: SongConcept, policy: StagePolicy,
    revoiced: set[tuple[str, int]], originals: dict[str, list[str]] | None = None,
    *, quality_warnings: list[str] | None = None,
) -> None:
    """Review eligible lyrics, retaining untouched lines and protected cue text."""
    from services.rei_toei._patois import _bare_line, _rewrite_lines, validate_patois_text

    sections = {
        rule.field: text.splitlines()
        for rule in policy.sections if rule.content == "sung"
        and isinstance(text := payload.get(rule.field), str)
    }
    restored, unresolved = _precheck_spelling(
        sections, revoiced, originals or {}, ollama, concept, policy, quality_warnings,
    )
    slots: dict[str, tuple[str, int]] = {}
    for field, section_lines in sections.items():
        for index, line in enumerate(section_lines):
            stripped = line.strip()
            if (field, index) in unresolved:
                continue
            if (field, index) in restored:
                stripped = re.sub(r"^\[Chant\]\s*", "", stripped, flags=re.IGNORECASE)
            if not stripped or any(char in stripped for char in "[]()（）"):
                continue
            slots[f"line_{len(slots)}"] = (field, index)
    if not slots:
        payload.update(_validated_sections(payload, sections, policy))
        return

    ignored: set[tuple[str, str, str]] = set()

    def warn(message: str) -> None:
        assert quality_warnings is not None
        quality_warnings.append(message)
        logger.warning("Patois preview requires manual review: %s", message)

    for round_number in range(_MAX_REPAIR_ROUNDS + 1):
        _validated_sections(payload, sections, policy)
        lines = {
            key: {
                "section": field, "text": re.sub(
                    r"^\s*\[Chant\]\s*", "", sections[field][index], flags=re.IGNORECASE,
                ) if (field, index) in restored else sections[field][index],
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
        previous: tuple[str, str] | None = None
        for key, line in lines.items():
            words = _WORD_RE.findall(line["text"])
            if not words:
                previous = None
                continue
            ending = words[-1].casefold()
            position = (line["section"], ending)
            if position == previous:
                issues.setdefault(key, f"repeated end-word: {ending}; choose a different last word")
            previous = position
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
            original = lines[key]["text"]
            replacement = _bare_line(value, original, "Rewrite the defective line instead of copying it")
            if (field, index) in revoiced:
                replacement = normalize_patois_orthography(replacement)
            validate_patois_text(replacement, policy)
            if suspect := _spelling_issue(replacement, concept):
                raise ValueError(f"Correct the suspicious spelling {suspect}")
            garbled_word = ""
            if issues[key].startswith("garbled: "):
                garbled_word = issues[key].removeprefix("garbled: ").casefold()
                if garbled_word in {word.casefold() for word in _WORD_RE.findall(replacement)}:
                    raise ValueError(f"Correct the garbled word {garbled_word}")
                if (field, index) in revoiced:
                    before = Counter(
                        word.casefold() for word in _WORD_RE.findall(original)
                        if word.casefold() != garbled_word
                    )
                    after = Counter(word.casefold() for word in _WORD_RE.findall(replacement))
                    if before - after:
                        raise ValueError("Preserve the other Patois words exactly")
            for name in _proper_names(original):
                if name.casefold() == garbled_word:
                    continue
                if not re.search(rf"(?<!\w){re.escape(name)}(?!\w)", replacement):
                    raise ValueError(f"Preserve the proper name {name} exactly")
            prefix = re.match(r"^\s*\[Chant\]\s*", sections[field][index], re.IGNORECASE)
            sections[field][index] = (prefix.group() if prefix else "") + replacement

        errors = _rewrite_lines(
            ollama,
            "Repair only the requested English/Patois lyric lines. Preserve each line's meaning, "
            "language or dialect, valid Patois slang, musical role, and every proper name exactly. "
            "Never return [Chant] or other tags. In Patois lines only: " + PATOIS_ORTHOGRAPHY_GUIDANCE +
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

    payload.update(_validated_sections(payload, sections, policy))
