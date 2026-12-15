"""Recover phrasing from Latin-script lyrics without rewriting their words."""

import re

from services.rei_toei._lyric_romaji import _JAPANESE_CHAR_RE
from services.rei_toei._ragga_adlibs import is_ragga_adlib
from services.rei_toei._lyric_repetition import is_repeated_sung_line
from services.rei_toei._suno_cleanup import _INSTRUMENT_CUE_TAGS, _is_vocalization
from services.rei_toei._suno_lyric_cues import _SUNG_INTERJECTIONS, is_production_direction
from services.rei_toei._suno_sections import _PROMPT_SCHEMA_LEAKAGE_RE

_PARENS = re.compile(r"[(（]([^()（）]+)[)）](?P<punctuation>[,.;:!?]*)")
_DELIVERY = {"whispered": "Whispered", "whisper": "Whisper", "spoken": "Spoken"}
_INLINE_DELIVERY = re.compile(r"(\[(?:whispered|whisper|spoken)\])", re.I)
_LANGUAGE_LABELS = {"english", "spanish", "español", "inglés", "japanese"}
_PHRASE_BREAK = re.compile(r"(?<=[.!?…])\s+(?=[^\W\d_]|[¡¿])|(?<=,)\s+(?=[A-ZÁÉÍÓÚÜÑ¡¿])")
_ABBREVIATION = re.compile(r"(?:\b[A-Za-z]|\b(?:Mr|Mrs|Ms|Dr|Sr|Sra|St|vs))\.$", re.I)


def _phrases(text: str) -> list[str]:
    if text.isupper() and len(text.split()) <= 6:
        return [text]  # Keep short, emphatic chorus hooks together.
    phrases: list[str] = []
    start = 0
    for boundary in _PHRASE_BREAK.finditer(text):
        lead = text[start:boundary.start()]
        if lead.endswith(","):
            # A capitalized second clause can signal a lost newline. Don't split
            # short repetitions, lists, or ordinary short comma phrases.
            following = re.split(r"[,!.?…]", text[boundary.end():], maxsplit=1)[0]
            left, right = len(lead.split()), len(following.split())
            if text.isupper() or min(left, right) < 3 or left + right < 8:
                continue
        elif _ABBREVIATION.search(lead):
            continue
        phrases.append(lead)
        start = boundary.end()
    return [*phrases, text[start:]]


def _unwrap(match: re.Match[str]) -> str:
    words = match[1].strip()
    label = words.casefold()
    if cue := _DELIVERY.get(label):
        return f"\n[{cue}]\n"
    if label in _LANGUAGE_LABELS:
        return "\n"
    repeats_lyric = is_repeated_sung_line(words, match.string[:match.start()].strip())
    if (label in _INSTRUMENT_CUE_TAGS or _is_vocalization(words)
            or set(re.findall(r"\w+", label)) <= _SUNG_INTERJECTIONS
            or _PROMPT_SCHEMA_LEAKAGE_RE.search(match[0]) or re.match(r"\d+ times\b|\w+:", label)
            or (is_production_direction(words) and not repeats_lyric)):
        return match[0]
    return f"\n{words}{match['punctuation']}\n"


def normalize_sung_layout(text: str, *, preserve_ragga_adlibs: bool = False) -> str:
    """Unwrap sung asides and split packed phrases, not tags or learner cues."""
    lines: list[str] = []
    for raw in text.splitlines():
        if preserve_ragga_adlibs and is_ragga_adlib(raw):
            lines.append(raw.strip())
            continue
        if not raw.strip():
            lines.append("")
            continue
        # Japanese, its reading and its meaning form a learner block. Leave
        # that layout to the Romaji formatter rather than rephrasing a gloss.
        follows_japanese = lines and _JAPANESE_CHAR_RE.search(lines[-1])
        follows_reading = len(lines) >= 2 and lines[-1].startswith("[") and _JAPANESE_CHAR_RE.search(lines[-2])
        note = _PARENS.fullmatch(raw.strip())
        if (_JAPANESE_CHAR_RE.search(raw) or (follows_reading and not _PARENS.search(raw))
                or ((follows_japanese or follows_reading) and note and note[1].casefold() not in _DELIVERY)):
            lines.append(raw)
            continue
        for segment in _INLINE_DELIVERY.split(raw):
            if "[" in segment:
                lines.append(segment.strip())
                continue
            for part in _PARENS.sub(_unwrap, segment).splitlines():
                part = part.strip()
                if part:
                    lines.extend([part] if any(mark in part for mark in "[(（") else _phrases(part))
    return "\n".join(lines)
