"""Words Suno rejects as sensitive content, rewritten in every Rei song field."""

import logging
import re
from typing import TypeVar, cast

logger = logging.getLogger(__name__)

# Lowercase blocked stem -> neutral replacement. Every occurrence is rewritten, so
# inflections and Patois spellings ("skanking", "skankin'") are covered too.
SUNO_BLOCKED_WORDS: dict[str, str] = {"skank": "dance"}

# Reggae's offbeat guitar or keys "skank" keeps its musical meaning. Only spaces,
# tabs, and hyphens join the phrase so separate lyric lines are never merged.
_INSTRUMENT = r"guitars?|chords?|keys|organs?|pianos?"
_SKANK_INSTRUMENT_RE = re.compile(
    rf"\b(?:offbeat[ \t]+)?(?:(?P<before>{_INSTRUMENT})[ \t-]+skank\w*(?:(?<=in)')?"
    rf"|skank\w*[ \t-]+(?P<after>{_INSTRUMENT})\b)",
    re.IGNORECASE,
)
_BLOCKED_RE = re.compile(
    "|".join(map(re.escape, sorted(SUNO_BLOCKED_WORDS, key=len, reverse=True))), re.IGNORECASE
)

_T = TypeVar("_T")


def _match_case(source: str, replacement: str) -> str:
    if source.isupper():
        return replacement.upper()
    if source.istitle():
        return replacement.title()
    return replacement[:1].upper() + replacement[1:] if source[:1].isupper() else replacement


def _replace_instrument_phrase(match: re.Match[str]) -> str:
    instrument = (match["before"] or match["after"]).lower()
    return _match_case(match[0], f"offbeat {instrument}")


def _replace_word(match: re.Match[str]) -> str:
    replacement = _match_case(match[0], SUNO_BLOCKED_WORDS[match[0].lower()])
    following = match.string[match.end():match.end() + 1].lower()
    # dance + ing/ed/er/y -> dancing/danced/dancer/dancy
    if following and following in "eiy" and replacement[-1:].lower() == "e":
        return replacement[:-1]
    return replacement


def scrub_suno_text(text: str) -> str:
    """Rewrite Suno-blocked words, keeping their musical meaning and letter case."""
    scrubbed, phrases = _SKANK_INSTRUMENT_RE.subn(_replace_instrument_phrase, text)
    scrubbed, words = _BLOCKED_RE.subn(_replace_word, scrubbed)
    if phrases or words:
        logger.info("Rewrote %d Suno-blocked word(s) in Rei song text.", phrases + words)
    return scrubbed


def scrub_suno_value(value: _T) -> _T:
    """Scrub a string or the strings nested in lists and dicts; other values pass through."""
    if isinstance(value, str):
        return cast(_T, scrub_suno_text(value))
    if isinstance(value, list):
        return cast(_T, [scrub_suno_value(item) for item in value])
    if isinstance(value, dict):
        return cast(_T, {key: scrub_suno_value(item) for key, item in value.items()})
    return value
