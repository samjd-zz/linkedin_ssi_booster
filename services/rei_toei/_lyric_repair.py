"""Targeted repairs for multilingual drafts without replacing the whole song."""

import json
import logging
import re
from collections.abc import Mapping
from itertools import combinations
from typing import TYPE_CHECKING, Any, Literal

from services.rei_toei._lyric_checks import _bilingual_mix_stats
from services.rei_toei._lyric_mix import MIN_MIX_LINES, _MIX_TOLERANCE, _spanish_mix_counts, _sung_language_text
from services.rei_toei._lyric_romaji import _JAPANESE_CHAR_RE
from services.rei_toei._models import SongConcept
from services.rei_toei._prompt_log import rei_chat
from services.rei_toei._stage_policy import StagePolicy
from services.rei_toei._suno_json import _normalize_lyric_payload, _parse_llm_json_payload
from services.rei_toei._suno_lyric_cues import SUNG_CHANT_GUIDANCE, format_repair_chant, has_sung_chant

if TYPE_CHECKING:
    from services.ollama_service import OllamaService

logger = logging.getLogger(__name__)


class LyricRepair:
    """Keep the last draft while asking for missing sections or language lines."""

    def __init__(
        self, concept: SongConcept, policy: StagePolicy, *, generation_language: str | None = None,
        spanish_lyric_production: Mapping[str, Any] | None = None,
    ) -> None:
        self.concept = concept
        self.policy = policy
        self.generation_language = generation_language or concept.lyric_language
        self.spanish_lyric_production = dict(spanish_lyric_production or {})
        self._draft: dict[str, Any] | None = None
        self._fields: dict[str, str] = {}
        self._line_counts: dict[str, int] = {}
        self._replacement_languages: dict[str, str] = {}
        self._foreign_source = ""
        self._append = False
        self._last_rejection = ""
        self.reason = ""

    def _language_guidance(self) -> str:
        mode = self.concept.lyric_language
        language = self.concept.bilingual_language
        spanish_guidance = (
            "\nSpanish lyric production guidance: "
            + json.dumps(self.spanish_lyric_production, ensure_ascii=False)
            if self.spanish_lyric_production else ""
        )
        if mode == "trilingual" or (mode == "bilingual" and language == "spanish"):
            spanish_guidance += (
                " Keep place names wholly in English or consistently translated into Spanish, "
                "and match adjectives to their intended referents."
            )
        japanese_guidance = (
            " Use modern Japanese orthography and full Katakana for foreign proper names."
        )
        if self.generation_language == "english":
            guidance = "Write new sung lyrics in English only; preserve existing lines when explicitly requested."
            if mode == "bilingual" and language == "patois":
                return guidance + " Patois revoicing happens after the English draft is complete."
            if mode == "bilingual" and language == "japanese":
                return guidance + " Japanese hook translation happens after the English draft is complete."
            return guidance
        if mode == "bilingual" and language == "japanese":
            return "Use only English and Japanese; do not introduce Spanish or other languages." + japanese_guidance
        if mode == "bilingual" and language == "spanish":
            return (
                "Use only English and Spanish; do not introduce Japanese, Chinese, or Romaji."
                + spanish_guidance
            )
        if mode == "trilingual":
            return "Use only English, Japanese, and Spanish." + japanese_guidance + spanish_guidance
        if mode == "japanese":
            return "Write sung lyrics primarily in Japanese, using natural kana and kanji." + japanese_guidance
        return ""

    def sections(self, draft: dict[str, Any], missing: list[str]) -> None:
        self._draft = dict(draft)
        self._fields = {field: "intro" if field == "intro_verse" else field for field in missing}
        self.reason = f"Missing required fields: {', '.join(missing)}"
        self._replacement_languages = {}
        self._append = False

    def chant(self, draft: dict[str, Any], field: str) -> None:
        self._draft = dict(draft)
        self._fields = {"chant": field}
        self._replacement_languages = {}
        self._append = True

    def spanish_leakage(self, draft: dict[str, Any], fields: list[str]) -> None:
        self.foreign_lines(draft, fields, "Spanish", "English")

    def foreign_lines(self, draft: dict[str, Any], fields: list[str], source: str, target: str) -> None:
        self._draft = dict(draft)
        self._fields = {field: field for field in fields}
        self._replacement_languages = dict.fromkeys(fields, f"foreign:{target}")
        self._foreign_source = source
        self.reason = f"Unexpected {source} sung lyrics"
        self._append = False

    def japanese_mix(
        self, draft: dict[str, Any], gate_view: dict[str, Any], target: float, reason: str,
    ) -> bool:
        stats = _bilingual_mix_stats(gate_view)
        minimum = 2 if stats["total"] >= 8 else 1
        missing = [
            language for language, count in (
                ("Japanese", stats["japanese_only"] + stats["mixed"]),
                ("English", stats["english_only"] + stats["mixed"]),
            ) if count < minimum
        ]
        targets = {"English": 1.0 - target, "Japanese": target}
        feedback = (
            f"add at least {MIN_MIX_LINES} distinct sung lines in {', '.join(missing)}"
            if missing else "bring the sung-line shares closer to target:"
        )
        if self.languages(draft, feedback, gate_view, targets):
            self.reason = reason
            return True
        destination = "Japanese" if stats["effective_japanese_ratio"] < target else "English"
        source = "english_only" if destination == "Japanese" else "japanese_only"
        candidates = [
            (int(_bilingual_mix_stats({rule.field: text})[source]), rule.field)
            for rule in self.policy.sections if rule.content == "sung"
            and isinstance(text := gate_view.get(rule.field), str)
        ]
        if not candidates or max(candidates)[0] == 0:
            return False
        field = max(candidates)[1]
        self._draft = dict(draft)
        self._fields = {field: field}
        self._replacement_languages = {field: destination}
        self._append = False
        self.reason = reason
        return True

    def languages(
        self, draft: dict[str, Any], feedback: str, gate_view: dict[str, Any],
        targets: Mapping[str, float],
    ) -> bool:
        prefix = f"add at least {MIN_MIX_LINES} distinct sung lines in "
        if feedback.startswith(prefix):
            requested = feedback.removeprefix(prefix).split(", ")
            preferred = {"English": "verse_1", "Japanese": "verse_2", "Spanish": "chorus"}
            available = [rule.field for rule in self.policy.sections if rule.content == "sung"]
            if not available or any(language not in preferred for language in requested):
                return False
            self._fields = {
                language.lower(): preferred[language] if preferred[language] in available else available[0]
                for language in requested
            }
            self._line_counts = dict.fromkeys(self._fields, MIN_MIX_LINES)
            self._replacement_languages = {}
            self._append = True
        elif feedback.startswith("bring the sung-line shares closer to target:"):
            lines = [
                line for rule in self.policy.sections if rule.content == "sung"
                and isinstance(text := gate_view.get(rule.field), str) for line in text.splitlines()
            ]
            counts, _, unexpected = _spanish_mix_counts(lines, targets)
            if unexpected:
                return False
            replacements = _ratio_replacement_plan(gate_view, self.policy, targets)
            if not replacements:
                total = sum(counts.values())
                if total:
                    source = max(targets, key=lambda language: counts[language] / total - targets[language])
                    destination = min(targets, key=lambda language: counts[language] / total - targets[language])
                    candidates = [
                        (_spanish_mix_counts(text.splitlines(), targets)[0][source], rule.field)
                        for rule in self.policy.sections if rule.content == "sung"
                        and isinstance(text := gate_view.get(rule.field), str)
                    ]
                    if candidates and max(candidates)[0] > 0 and source != destination:
                        replacements = {max(candidates)[1]: destination}
            if not replacements:
                return False
            self._fields = {field: field for field in replacements}
            self._replacement_languages = replacements
            self._append = False
        elif feedback.startswith("use English and Spanish only; remove Japanese or Chinese"):
            affected = [
                rule.field for rule in self.policy.sections if rule.content == "sung"
                and isinstance(text := gate_view.get(rule.field), str)
                and any(_JAPANESE_CHAR_RE.search(_sung_language_text(line)) for line in text.splitlines())
            ]
            if not affected:
                return False
            self.foreign_lines(draft, affected, "Japanese or Chinese", "English")
            return True
        else:
            return False
        self._draft = dict(draft)
        self.reason = f"Lyric language mix constraint violated: {feedback}"
        if target := _missing_chant_target(self.policy, gate_view):
            self._fields["chant"] = target
        return True

    def request(
        self, ollama: "OllamaService", system: str, user: str,
        format: Literal["json"] | dict[str, Any],
    ) -> str:
        if self._draft is None:
            return rei_chat(ollama, system, user, stage="Lyric draft", max_tokens=4096, format=format)

        draft, fields, append = self._draft, self._fields, self._append
        instructions = []
        for key, field in fields.items():
            rule = self.policy.rule(field)
            if rule is None:
                raise ValueError(f"Unknown repair section: {field}")
            if key == "chant":
                instructions.append(
                    f"- chant: Write one original, singable chant for {rule.label}, "
                    "grounded in the theme and story. Return just the words to sing on one line."
                )
            elif key == "intro_verse":
                instruction = (
                    "- intro_verse: Write only the missing sung opening lines, one per line. "
                    f"They will follow [{self.policy.intro_verse_label}]. "
                    "Do not repeat or replace the existing instrumental intro or add a header."
                )
                instructions.append(instruction)
            elif field in self._replacement_languages:
                language = self._replacement_languages[field]
                if language.startswith("foreign:") and rule.content == "instrumental":
                    instruction = (
                        f"- {field}: Remove {self._foreign_source} text and keep only bracketed "
                        "instrumental directions. Preserve the configured cues. Return the entire section."
                    )
                elif language.startswith("foreign:"):
                    instruction = (
                        f"- {field}: Replace only {self._foreign_source} sung lines with natural "
                        f"{language.removeprefix('foreign:')} lyrics. "
                        "Keep all other lyrics, headers, pronunciation cues, "
                        "vocal cues, and stage directions unchanged. Return the entire section."
                    )
                else:
                    instruction = (
                        f"- {field}: Rewrite this entire section in {language}, keeping the same number "
                        "of sung lines and the same meaning, story role, and emotional progression. "
                        "Preserve its section headers, pronunciation cues, vocal cues, and bracketed "
                        "stage directions. Do not translate or repeat the old lines elsewhere."
                    )
                if field == "intro" and self.policy.intro_verse_label:
                    instruction += f" Preserve [{self.policy.intro_verse_label}] and any existing stage cues."
                instructions.append(instruction)
            elif append:
                instruction = (
                    f"- {key}: Write {self._line_counts[key]} distinct original {key.capitalize()} "
                    f"sung {'line' if self._line_counts[key] == 1 else 'lines'} "
                    f"for {rule.label}, separated by \\n. Use complete phrases, without "
                    "language labels, cues, or translations."
                )
                if key == "japanese":
                    instruction += " Use Japanese kana and kanji, not Romaji or Chinese."
                instructions.append(instruction)
            else:
                instruction = f"- {key}: {rule.guidance()}"
                if rule.content == "sung":
                    instruction += (
                        " Develop the theme with concrete images and complete thoughts. "
                        "For verses aim for at least four varied lines; for other sung sections "
                        "write several distinct lines as appropriate to the arrangement."
                    )
                if field == "intro" and self.policy.intro_verse_label:
                    if self.policy.intro_primer:
                        instruction += f" Include {self.policy.intro_primer} after the opening header."
                    instruction += f" Add [{self.policy.intro_verse_label}] and actual sung opening lines."
                instructions.append(instruction)
        context = "\n".join(
            f"{field}: {draft.get(field, '')}" for field in dict.fromkeys(fields.values())
        )
        prompt = (
            f"REVISION REQUIRED: Repair only the requested parts of this song. Title: {self.concept.title}\n"
            f"Theme: {self.concept.theme}\nStory: {self.concept.narrative_arc}\n{self.policy.style.guidance()}\n"
            f"Language policy: {self._language_guidance()} A requested section or line may use just one allowed language.\n"
            f"Existing sections:\n{context}\n\n"
            "Return only a JSON object with exactly these keys and string values. "
            "Write ordinary lyrics as plain text, one phrase in one language per line, separated by \\n. "
            "Do not add backslashes before punctuation; escape only valid JSON characters. "
            "Keep delivery directions on separate bracketed lines and instrumental sections free of words to sing. "
            "Do not copy existing lyrics or instructions; retain required section headers and vocal cues. "
            + ("Return only plain words in the chant field, without parentheses; Rei adds the [Chant] cue."
               if "chant" in fields else SUNG_CHANT_GUIDANCE)
            + "\n" + "\n".join(instructions)
        )
        prompt += f"\nFill each empty value in this JSON object: {json.dumps(dict.fromkeys(fields, ''))}"
        if self._last_rejection:
            prompt += f"\nPrevious reply rejected: {self._last_rejection}. Return only the filled object."
        schema = {
            "type": "object",
            "properties": {key: {"type": "string"} for key in fields},
            "required": list(fields),
            "additionalProperties": False,
        }
        if self._replacement_languages:
            replacements = ", ".join(
                f"{field} in {language}" for field, language in self._replacement_languages.items()
            )
            logger.info("Repairing lyric mix by rewriting sections: %s.", replacements)
        else:
            kind = "chant" if fields.keys() == {"chant"} else "languages" if append else "sections"
            logger.info("Repairing lyric %s: %s.", kind, ", ".join(fields))
        return rei_chat(
            ollama,
            "You are Rei Toei. Write only the requested original song lyrics.", prompt,
            stage="Lyric repair", max_tokens=2048 if len(fields) > 2 else 1024, format=schema,
        )

    def merge(self, raw: str) -> str:
        if self._draft is None:
            return raw
        draft, fields, append = self._draft, self._fields, self._append
        partial = _normalize_lyric_payload(_parse_llm_json_payload(raw))
        if "intro_verse" in fields and isinstance(partial.get("intro"), str):
            label = self.policy.intro_verse_label
            match = re.search(rf"\[{re.escape(label or '')}\]\s*(.+)", partial["intro"], re.IGNORECASE | re.DOTALL)
            if label and match:
                partial["intro_verse"] = match.group(1).strip()
        if partial.keys() - fields.keys():
            allowed = {rule.field for rule in self.policy.sections} | fields.keys()
            if partial.keys() - allowed:
                raise ValueError(f"Unexpected repair keys; use only: {', '.join(fields)}")
            partial = {key: value for key, value in partial.items() if key in fields}
        combined = "chant" in fields and len(fields) > 1
        if not partial or (not combined and partial.keys() != fields.keys()):
            raise ValueError(f"Missing required fields in repair: {', '.join(fields)}")
        updates: dict[str, str] = {}
        errors: list[str] = []
        for key, value in partial.items():
            try:
                updates[key] = _repair_text(key, value, language_lines=append and key != "chant")
            except ValueError as exc:
                errors.append(str(exc))
        if errors:
            reason = "; ".join(errors)
            if not combined or not updates:
                raise ValueError(reason)
            logger.warning("Keeping repaired %s; rejected part: %s.", ", ".join(updates), reason)
        for key, field in fields.items():
            if key not in updates:
                continue
            if key == "intro_verse":
                label = self.policy.intro_verse_label
                if not label:
                    raise ValueError("Intro verse repair requires an intro verse label")
                text = re.sub(rf"^\s*\[{re.escape(label)}\]\s*", "", updates[key], flags=re.IGNORECASE)
                existing = draft.get(field)
                existing = re.sub(rf"\s*\[{re.escape(label)}\]\s*$", "", existing, flags=re.IGNORECASE) if isinstance(existing, str) else ""
                draft[field] = f"{existing.rstrip()}\n[{label}]\n{text}" if existing else f"[{label}]\n{text}"
            elif append or key == "chant":
                existing = draft.get(field)
                draft[field] = f"{existing.rstrip()}\n{updates[key]}" if isinstance(existing, str) else updates[key]
            else:
                draft[field] = updates[key]
        self._draft = None
        self._last_rejection = ""
        self.reason = ""
        return json.dumps(draft, ensure_ascii=False)

    def retry_rejected(self, reason: str) -> bool:
        if self._draft is None:
            return False
        self._last_rejection = reason
        return True


def _repair_text(key: str, value: Any, *, language_lines: bool) -> str:
    if language_lines and isinstance(value, list) and all(isinstance(line, str) and line.strip() for line in value):
        value = "\n".join(line.strip() for line in value)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Repair field {key} must contain nonempty lyric text")
    if key == "chant":
        return format_repair_chant(value)
    if language_lines:
        language = key.capitalize()
        counts, _, unexpected = _spanish_mix_counts(value.splitlines(), {language: 1.0})
        if not counts[language] or unexpected:
            raise ValueError(f"Write distinct, complete {language} sung lines, one per line without cues")
    return value


def retry_pending_repair(repair: LyricRepair | None, attempt: int, maximum: int, reason: str) -> bool:
    if not repair or not repair.retry_rejected(reason):
        return False
    logger.warning(
        "Ollama lyric repair %s/%s was rejected: %s. "
        "Keeping the draft and retrying the repair (attempt %s/%s).",
        attempt, maximum, reason, attempt + 1, maximum,
    )
    return True


def _missing_chant_target(policy: StagePolicy, gate_view: dict[str, Any]) -> str | None:
    if policy.name != "shamanic_psytrance" or any(
        has_sung_chant(text)
        for rule in policy.sections if rule.content == "sung"
        and isinstance(text := gate_view.get(rule.field), str)
    ):
        return None
    return next(rule.field for rule in policy.sections if rule.content == "sung" and rule.required)


def retry_missing_chant(
    repair: LyricRepair | None, draft: dict[str, Any], gate_view: dict[str, Any],
    policy: StagePolicy, attempt: int, maximum: int,
) -> bool:
    target = _missing_chant_target(policy, gate_view)
    if target is None:
        return False
    if attempt >= maximum:
        raise ValueError(f"Shamanic lyrics require a sung chant. {SUNG_CHANT_GUIDANCE}")
    if repair is None:
        raise ValueError("Shamanic chant repair is unavailable")
    logger.warning("Shamanic lyric draft has no sung chant on attempt %s. Retrying.", attempt)
    repair.chant(draft, target)
    return True


def _ratio_replacement_plan(
    gate_view: Mapping[str, Any], policy: StagePolicy, targets: Mapping[str, float],
) -> dict[str, str]:
    """Choose whole sung sections to rewrite from an overrepresented language."""
    sections: dict[str, tuple[dict[str, int], dict[str, set[str]]]] = {}
    total_counts = dict.fromkeys(targets, 0)
    for rule in policy.sections:
        text = gate_view.get(rule.field)
        if rule.content != "sung" or not isinstance(text, str):
            continue
        counts, distinct, unexpected = _spanish_mix_counts(text.splitlines(), targets)
        if unexpected:
            return {}
        sections[rule.field] = counts, distinct
        for language, count in counts.items():
            total_counts[language] += count

    total = sum(total_counts.values())
    if not total:
        return {}
    tolerance = max(_MIX_TOLERANCE, 1.0 / total)
    errors = {language: total_counts[language] / total - target for language, target in targets.items()}
    sources = [language for language, error in errors.items() if error > tolerance]
    destinations = [language for language, error in errors.items() if error < -tolerance]
    if not sources or not destinations:
        return {}
    source = max(sources, key=errors.__getitem__)
    destination = min(destinations, key=errors.__getitem__)
    candidates = [field for field, (counts, _) in sections.items() if counts[source] > 0]
    if not candidates:
        return {}

    options: list[tuple[tuple[float, ...], tuple[str, ...]]] = []
    for size in range(1, len(candidates) + 1):
        for fields in combinations(candidates, size):
            remaining_distinct = {
                language: set().union(*(
                    distinct[language] for field, (_, distinct) in sections.items() if field not in fields
                ))
                for language in targets if language != destination
            }
            if any(len(values) < MIN_MIX_LINES for values in remaining_distinct.values()):
                continue
            converted_lines = sum(sum(sections[field][0].values()) for field in fields)
            if converted_lines < MIN_MIX_LINES:
                continue
            revised_counts = dict(total_counts)
            for field in fields:
                field_counts = sections[field][0]
                for language, count in field_counts.items():
                    revised_counts[language] -= count
                revised_counts[destination] += sum(field_counts.values())
            revised_total = sum(revised_counts.values())
            if not revised_total:
                continue
            revised_shares = {
                language: revised_counts[language] / revised_total for language in targets
            }
            max_error = max(abs(revised_shares[language] - targets[language]) for language in targets)
            total_error = sum(abs(revised_shares[language] - targets[language]) for language in targets)
            options.append((
                (0.0 if max_error <= tolerance else 1.0, float(size), float(converted_lines),
                 max_error, total_error),
                fields,
            ))
    if not options:
        return {}
    _, selected = min(options)
    return {field: destination for field in selected}
