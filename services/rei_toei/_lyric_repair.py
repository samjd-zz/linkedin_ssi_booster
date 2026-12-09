"""Targeted repairs for multilingual drafts without replacing the whole song."""

import json
import logging
from collections.abc import Mapping
from itertools import combinations
from typing import TYPE_CHECKING, Any, Literal

from services.rei_toei._lyric_mix import MIN_MIX_LINES, _MIX_TOLERANCE, _spanish_mix_counts
from services.rei_toei._models import SongConcept
from services.rei_toei._stage_policy import StagePolicy
from services.rei_toei._suno_json import _normalize_lyric_payload, _parse_llm_json_payload
from services.rei_toei._suno_lyric_cues import has_sung_chant

if TYPE_CHECKING:
    from services.ollama_service import OllamaService

logger = logging.getLogger(__name__)


class LyricRepair:
    """Keep the last draft while asking for missing sections or language lines."""

    def __init__(self, concept: SongConcept, policy: StagePolicy) -> None:
        self.concept = concept
        self.policy = policy
        self._draft: dict[str, Any] | None = None
        self._fields: dict[str, str] = {}
        self._line_counts: dict[str, int] = {}
        self._replacement_languages: dict[str, str] = {}
        self._append = False
        self._chant = False

    def sections(self, draft: dict[str, Any], missing: list[str]) -> None:
        fields = ["intro" if field == "intro_verse" else field for field in missing]
        self._draft = dict(draft)
        self._fields = {field: field for field in fields}
        self._replacement_languages = {}
        self._append = False
        self._chant = False

    def chant(self, draft: dict[str, Any], field: str) -> None:
        self._draft = dict(draft)
        self._fields = {"chant": field}
        self._replacement_languages = {}
        self._append = True
        self._chant = True

    def languages(
        self, draft: dict[str, Any], feedback: str, gate_view: dict[str, Any],
        targets: Mapping[str, float],
    ) -> bool:
        self._chant = False
        prefix = f"add at least {MIN_MIX_LINES} distinct sung lines in "
        if feedback.startswith(prefix):
            requested = {language: MIN_MIX_LINES for language in feedback.removeprefix(prefix).split(", ")}
        elif feedback.startswith("bring the sung-line shares closer to target:"):
            lines = (
                line for rule in self.policy.sections if rule.content == "sung"
                and isinstance(text := gate_view.get(rule.field), str) for line in text.splitlines()
            )
            _, _, unexpected = _spanish_mix_counts(lines, targets)
            if unexpected:
                return False
            replacements = _ratio_replacement_plan(gate_view, self.policy, targets)
            if not replacements:
                return False
            self._draft = dict(draft)
            self._fields = {field: field for field in replacements}
            self._replacement_languages = replacements
            self._append = False
            return True
        else:
            return False
        preferred = {"English": "verse_1", "Japanese": "verse_2", "Spanish": "chorus"}
        available = [rule.field for rule in self.policy.sections if rule.content == "sung"]
        if not requested or not available or any(language not in preferred for language in requested):
            return False
        self._draft = dict(draft)
        self._fields = {
            language.lower(): preferred[language] if preferred[language] in available else available[0]
            for language in requested
        }
        self._line_counts = {language.lower(): count for language, count in requested.items()}
        self._replacement_languages = {}
        self._append = True
        return True

    def request(
        self, ollama: "OllamaService", system: str, user: str,
        format: Literal["json"] | dict[str, Any],
    ) -> str:
        if self._draft is None:
            return ollama._chat(system, user, max_tokens=4096, format=format)

        draft, fields, append = self._draft, self._fields, self._append
        instructions = []
        for key, field in fields.items():
            rule = self.policy.rule(field)
            if rule is None:
                raise ValueError(f"Unknown repair section: {field}")
            if field in self._replacement_languages:
                language = self._replacement_languages[field]
                instruction = (
                    f"- {field}: Rewrite this entire section in {language}, keeping the same number "
                    "of sung lines and the same meaning, story role, and emotional progression. "
                    "Preserve its section headers, pronunciation cues, vocal cues, and bracketed "
                    "stage directions. Do not translate or repeat the old lines elsewhere."
                )
                if field == "intro" and self.policy.intro_verse_label:
                    instruction += f" Preserve [{self.policy.intro_verse_label}] and any existing stage cues."
                instructions.append(instruction)
            elif self._chant:
                instruction = (
                    f"- {key}: Write one original, singable chant for {rule.label}, "
                    "grounded in the theme and story. Return [Chant] (sung words), "
                    "with actual words inside the parentheses, not a description."
                )
                instructions.append(instruction)
            elif append:
                instruction = (
                    f"- {key}: Write {self._line_counts[key]} distinct original {key.capitalize()} "
                    f"sung {'line' if self._line_counts[key] == 1 else 'lines'} "
                    f"for {rule.label}, one line at a time, without language labels or translations."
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
            f"Repair only the requested parts of this song. Title: {self.concept.title}\n"
            f"Theme: {self.concept.theme}\nStory: {self.concept.narrative_arc}\n{self.policy.style.guidance()}\n"
            f"Existing sections:\n{context}\n\n"
            "Return only a JSON object with exactly these keys and string values. "
            "Write ordinary lyrics as plain text, one phrase in one language per line, separated by \\n. "
            "Do not add backslashes before punctuation; escape only valid JSON characters. "
            "Keep delivery directions on separate bracketed lines and instrumental sections free of words to sing. "
            "Do not copy existing lyrics or instructions; "
            "retain required section headers and vocal cues. For sung chants, put [Chant] "
            "followed by the actual sung words in parentheses on the same line.\n"
            + "\n".join(instructions)
        )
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
            kind = "chant" if self._chant else "languages" if append else "sections"
            logger.info("Repairing lyric %s: %s.", kind, ", ".join(fields))
        return ollama._chat(
            "You are Rei Toei. Write only the requested original song lyrics.", prompt,
            max_tokens=2048 if len(fields) > 2 else 1024, format=schema,
        )

    def merge(self, raw: str) -> str:
        if self._draft is None:
            return raw
        draft, fields, append = self._draft, self._fields, self._append
        partial = _normalize_lyric_payload(_parse_llm_json_payload(raw))
        if set(self.policy.required_fields).issubset(partial):
            self._draft = None
            return json.dumps(partial, ensure_ascii=False)
        if set(partial) != set(fields) or any(
            not isinstance(partial[key], str) or not partial[key].strip() for key in fields
        ):
            raise ValueError(f"Lyric repair must return nonempty strings for: {', '.join(fields)}")
        for key, field in fields.items():
            if append:
                existing = draft.get(field)
                draft[field] = f"{existing.rstrip()}\n{partial[key]}" if isinstance(existing, str) else partial[key]
            else:
                draft[field] = partial[key]
        self._draft = None
        return json.dumps(draft, ensure_ascii=False)

    @property
    def pending(self) -> bool:
        return self._draft is not None


def retry_pending_repair(repair: LyricRepair | None, attempt: int, maximum: int, reason: str) -> bool:
    if not repair or not repair.pending:
        return False
    logger.warning(
        "Ollama lyric repair %s/%s was rejected: %s. "
        "Keeping the draft and retrying the repair (attempt %s/%s).",
        attempt, maximum, reason, attempt + 1, maximum,
    )
    return True


def retry_missing_chant(
    repair: LyricRepair | None, draft: dict[str, Any], gate_view: dict[str, Any],
    policy: StagePolicy, attempt: int, maximum: int,
) -> bool:
    if policy.name != "shamanic_psytrance" or any(
        has_sung_chant(text)
        for rule in policy.sections if rule.content == "sung"
        and isinstance(text := gate_view.get(rule.field), str)
    ):
        return False
    if attempt >= maximum:
        raise ValueError("Shamanic lyrics require a sung chant in [Chant] (words) format")
    if repair is None:
        raise ValueError("Shamanic chant repair is unavailable")
    logger.warning("Shamanic lyric draft has no sung chant on attempt %s. Retrying.", attempt)
    target = next(rule.field for rule in policy.sections if rule.content == "sung" and rule.required)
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
