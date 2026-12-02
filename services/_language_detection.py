"""Offline language detection for spaCy model routing."""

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
    if len(text.strip()) < 20:
        return False
    return _detect_spanish(text[:2000])


@lru_cache(maxsize=2048)
def _detect_spanish(text: str) -> bool:
    detector = _detector_factory().create()
    detector.append(text)
    try:
        probabilities = detector.get_probabilities()
    except LangDetectException as exc:
        logger.debug("Language detection could not classify text: %s", exc)
        return False
    return bool(probabilities and probabilities[0].lang == "es" and probabilities[0].prob >= 0.9)
