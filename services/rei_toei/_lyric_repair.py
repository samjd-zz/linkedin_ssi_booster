"""Targeted repairs for multilingual drafts without replacing the whole song."""

import json
import logging
from collections.abc import Mapping
from itertools import product
from typing import TYPE_CHECKING, Any, Literal

from services.rei_toei._lyric_mix import MIN_MIX_LINES, _MIX_TOLERANCE, _spanish_mix_counts
from services.rei_toei._models import SongConcept
from services.rei_toei._stage_policy import StagePolicy
from services.rei_toei._suno_json import _normalize_lyric_payload, _parse_llm_json_payload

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
        self._append = False

    def sections(self, draft: dict[str, Any], missing: list[str]) -> None:
        fields = ["intro" if field == "intro_verse" else field for field in missing]
        self._draft = dict(draft)
        self._fields = {field: field for field in fields}
        self._append = False

    def languages(
        self, draft: dict[str, Any], feedback: str, gate_view: dict[str, Any],
        targets: Mapping[str, float],
    ) -> bool:
        prefix = f"add at least {MIN_MIX_LINES} distinct sung lines in "
        if feedback.startswith(prefix):
            requested = {language: MIN_MIX_LINES for language in feedback.removeprefix(prefix).split(", ")}
        elif feedback.startswith("bring the sung-line shares closer to target:"):
            lines = (
                line for rule in self.policy.sections if rule.content == "sung"
                and isinstance(text := gate_view.get(rule.field), str) for line in text.splitlines()
            )
            counts, _, unexpected = _spanish_mix_counts(lines, targets)
            if unexpected:
                return False
            requested = _ratio_additions(counts, targets)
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
            if append:
                instruction = (
                    f"- {key}: Write {self._line_counts[key]} distinct original {key.capitalize()} "
                    f"sung {'line' if self._line_counts[key] == 1 else 'lines'} "
                    f"for {rule.label}, one line at a time, without labels or translations."
                )
                if key == "japanese":
                    instruction += " Use Japanese kana and kanji, not Romaji or Chinese."
                instructions.append(instruction)
            else:
                instruction = f"- {key}: {rule.guidance()}"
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
            f"Story: {self.concept.narrative_arc}\n{self.policy.style.guidance()}\n"
            f"Existing sections:\n{context}\n\n"
            "Return only a JSON object with exactly these keys and string values. "
            "Separate lyric lines with \\n. Do not copy existing lyrics or instructions; "
            "retain required section headers and vocal cues.\n"
            + "\n".join(instructions)
        )
        schema = {
            "type": "object",
            "properties": {key: {"type": "string"} for key in fields},
            "required": list(fields),
            "additionalProperties": False,
        }
        logger.info("Repairing lyric %s: %s.", "languages" if append else "sections", ", ".join(fields))
        return ollama._chat(
            "You are Rei Toei. Write only the requested original song lyrics.", prompt,
            max_tokens=1024, format=schema,
        )

    def merge(self, raw: str) -> str:
        if self._draft is None:
            return raw
        draft, fields, append = self._draft, self._fields, self._append
        self._draft = None
        partial = _normalize_lyric_payload(_parse_llm_json_payload(raw))
        if set(self.policy.required_fields).issubset(partial):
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
        return json.dumps(draft, ensure_ascii=False)


def _ratio_additions(counts: Mapping[str, int], targets: Mapping[str, float]) -> dict[str, int]:
    """Find a small line addition that brings every counted share within tolerance."""
    languages = list(targets)
    total = sum(counts.values())
    for added in range(1, 13):
        candidates = []
        for values in product(range(added + 1), repeat=len(languages)):
            if sum(values) != added:
                continue
            new_total = total + added
            tolerance = max(_MIX_TOLERANCE, 1.0 / new_total)
            differences = [
                abs((counts[language] + value) / new_total - targets[language])
                for language, value in zip(languages, values)
            ]
            if all(round(difference, 10) <= tolerance for difference in differences):
                candidates.append((sum(differences), values))
        if candidates:
            _, values = min(candidates)
            return {language: value for language, value in zip(languages, values) if value}
    return {}
