"""Flag narrowly recognizable Spanish lyric issues without changing their meaning."""

import logging
import re

from services.rei_toei._lyric_mix import _sung_language_text

logger = logging.getLogger(__name__)

_HYBRID_PARK = re.compile(r"\b[A-Z][\wÀ-ÿ'-]*(?:\s+[A-Z][\wÀ-ÿ'-]*)*\s+Educaci[oó]n\s+Park\b")
_PARK = re.compile(r"\b(?:el\s+)?parque\b", re.IGNORECASE)
_RODEADA = re.compile(r"\brodeadas?\b", re.IGNORECASE)
_FEMININE_REFERENT = re.compile(r"\b(?:la|una)\s+[\wáéíóúñ]+\s+rodeadas?\b", re.IGNORECASE)


def warn_spanish_lyric_review(text: str) -> None:
    """Warn about likely hybrid landmark names or ambiguous park agreement."""
    for raw in text.splitlines():
        line = _sung_language_text(raw)
        if _HYBRID_PARK.search(line):
            logger.warning("Possible mixed-language landmark name; review Spanish lyric: %s", line)
        if _PARK.search(line) and _RODEADA.search(line) and not _FEMININE_REFERENT.search(line):
            logger.warning("Possible Spanish park gender-agreement issue; review lyric: %s", line)
