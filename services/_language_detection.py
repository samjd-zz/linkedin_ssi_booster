"""Deterministic offline language identification."""

import logging
from functools import lru_cache

from langdetect import DetectorFactory, PROFILES_DIRECTORY
from langdetect.lang_detect_exception import LangDetectException

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _detector_factory() -> DetectorFactory:
    factory = DetectorFactory()
    factory.load_profile(PROFILES_DIRECTORY)
    factory.seed = 0
    return factory


def detect_spanish(text: str) -> bool:
    """Detect Spanish conservatively; ambiguous or short inputs remain English."""
    return len(text.strip()) >= 20 and identify_language(text) == "es"


def identify_language(text: str) -> str | None:
    """Return a high-confidence language code, or None for ambiguous text."""
    return _identify_language(text[:2000])


@lru_cache(maxsize=2048)
def _identify_language(text: str) -> str | None:
    detector = _detector_factory().create()
    detector.append(text)
    try:
        probabilities = detector.get_probabilities()
    except LangDetectException as exc:
        logger.debug("Language detection could not classify text: %s", exc)
        return None
    return probabilities[0].lang if probabilities and probabilities[0].prob >= 0.9 else None
