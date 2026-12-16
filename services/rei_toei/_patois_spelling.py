"""Narrow spelling hints for known lyric-generation artifacts."""

import logging
import re
from collections.abc import Callable
from difflib import SequenceMatcher

_ARTIFACT_RE = re.compile(
    r"(?<![\w])(?:konkreet|rahmble|sillence|shifft|patarn|eh-cho|mountan|(?<=\bfi )fii)(?![\w])",
    re.IGNORECASE,
)
_HYPHEN_RE = re.compile(r"(?<![\w])([A-Za-z]{5,})-([A-Za-z]{5,})(?![\w])")
_WORD_RE = re.compile(r"(?<![\w])[A-Za-z]{4,}(?![\w])")
_DOUBLE_RE = re.compile(r"([a-z])\1")
logger = logging.getLogger(__name__)

PATOIS_ORTHOGRAPHY_GUIDANCE = "Use di, wid and an' instead of da/de, wit and an in Patois lines. "
_PATOIS_FORMS = {"da": "di", "de": "di", "wit": "wid", "an": "an'"}
_PATOIS_VARIANTS = re.compile(r"(?<![\w'’])(?:da|de|wit|an)(?![\w'’])", re.IGNORECASE)


def normalize_patois_orthography(text: str) -> str:
    """Standardize standalone words in a Patois revoice, not in English lyrics."""
    def replace(match: re.Match[str]) -> str:
        word = match[0]
        normalized = _PATOIS_FORMS[word.casefold()]
        return normalized.upper() if word.isupper() else normalized.capitalize() if word.istitle() else normalized

    return _PATOIS_VARIANTS.sub(replace, text)


def suspicious_spelling(
    text: str, protected_context: str = "",
    protected_names: Callable[[str], set[str]] | None = None,
) -> str | None:
    """Find known artifacts and conservative English spelling anomalies."""
    def protected(word: str) -> bool:
        if re.search(rf"(?<!\w){re.escape(word)}(?!\w)", protected_context, re.IGNORECASE):
            return True
        return protected_names is not None and any(
            re.search(rf"(?<!\w){re.escape(word)}(?!\w)", name, re.IGNORECASE)
            for name in protected_names(text)
        )

    for match in _ARTIFACT_RE.finditer(text):
        word = match.group()
        if not re.search(rf"(?<!\w){re.escape(word)}(?!\w)", protected_context, re.IGNORECASE):
            return word
    for match in _HYPHEN_RE.finditer(text):
        first, second = (part.casefold() for part in match.groups())
        if (
            first[:2] == second[:2] and not first.startswith(second) and not second.startswith(first)
            and SequenceMatcher(None, first, second).ratio() >= 0.7
            and not protected(match.group())
        ):
            return match.group()
    doubled = [match.group() for match in _WORD_RE.finditer(text) if _DOUBLE_RE.search(match.group().casefold())]
    if not doubled:
        return None
    from services.spacy_nlp import _load_model

    nlp = _load_model("en_core_web_md")
    vocab = getattr(nlp, "vocab", None)
    if vocab is None or not len(vocab.vectors):
        logger.warning("Patois spelling check: English vocabulary unavailable; skipping doubled-letter checks.")
        return None
    for word in doubled:
        lower = word.casefold()
        if vocab.has_vector(lower):
            continue
        for match in _DOUBLE_RE.finditer(lower):
            corrected = lower[:match.start()] + lower[match.start() + 1:]
            if vocab.has_vector(corrected) and not protected(word):
                return word
    return None
