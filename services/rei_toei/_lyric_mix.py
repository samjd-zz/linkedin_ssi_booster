"""Coverage and approximate line ratios for Rei's Spanish lyric modes."""

import re
from collections.abc import Iterable, Mapping

from services._language_detection import identify_language
from services.rei_toei._lyric_checks import _KANA_RE
from services.rei_toei._lyric_romaji import _JAPANESE_CHAR_RE, _is_stage_cue_phrase

MIN_MIX_LINES = 2
_MIX_TOLERANCE = 0.20
_LATIN_LANGUAGES = {"en": "English", "es": "Spanish"}
_LYRIC_ANNOTATION_RE = re.compile(r"\[[^\[\]]*\]|\([^()]*\)|\uff08[^\uff08\uff09]*\uff09")


def _sung_language_text(raw: str) -> str:
    line = raw.strip()
    chant = re.match(r"^\[chant\]\s+(.+)", line, re.I)
    if chant:
        line = chant.group(1).strip().strip("()（）")
    elif line.startswith(("[", "(", "\uff08")):
        return ""
    return _LYRIC_ANNOTATION_RE.sub("", line).strip()


def spanish_lyric_fields(payload: Mapping[str, object]) -> list[str]:
    """Find high-confidence Spanish sung lines, ignoring stage and learner cues."""
    fields = []
    for field, text in payload.items():
        if not isinstance(text, str):
            continue
        for raw in text.splitlines():
            line = _sung_language_text(raw)
            if len(line.split()) >= 3 and not _is_stage_cue_phrase(line) and identify_language(line) == "es":
                fields.append(field)
                break
    return fields


def has_sung_japanese(text: str) -> bool:
    """Check actual sung text, excluding bracketed pronunciation and stage cues."""
    for raw in text.splitlines():
        if _JAPANESE_CHAR_RE.search(_sung_language_text(raw)):
            return True
    return False


def require_japanese_hooks(inserted: int, target_ratio: float) -> None:
    """Do not present an English-only song as bilingual after translation failure."""
    if target_ratio > 0 and not inserted:
        raise ValueError("Japanese hook translation failed; no Japanese lyrics were produced")


def _spanish_mix_counts(
    sung_lines: Iterable[str], targets: Mapping[str, float],
) -> tuple[dict[str, int], dict[str, set[str]], bool]:
    counts = dict.fromkeys(targets, 0)
    distinct: dict[str, set[str]] = {language: set() for language in targets}
    for raw_line in sung_lines:
        line = raw_line.strip()
        if not line or line.startswith(("[", "(", "\uff08")) or _is_stage_cue_phrase(line):
            continue
        line = _LYRIC_ANNOTATION_RE.sub("", line).strip()
        signature = re.sub(r"[\W_]+", " ", line).strip().casefold()
        if _JAPANESE_CHAR_RE.search(line):
            if "Japanese" not in targets:
                return counts, distinct, True
            language = "Japanese" if _KANA_RE.search(line) and len(signature) >= 4 else ""
        else:
            code = identify_language(line) if len(signature.split()) >= 3 else None
            language = _LATIN_LANGUAGES.get(code or "", "")
        if language in counts:
            counts[language] += 1
            distinct[language].add(signature)
    return counts, distinct, False


def spanish_mix_feedback(sung_lines: Iterable[str], targets: Mapping[str, float]) -> str:
    """Return a targeted revision, or empty text if coverage and ratios pass."""
    counts, distinct, unexpected_script = _spanish_mix_counts(sung_lines, targets)
    if unexpected_script:
        return "use English and Spanish only; remove Japanese or Chinese script from sung lines"

    missing = [language for language in targets if len(distinct[language]) < MIN_MIX_LINES]
    if missing:
        return f"add at least {MIN_MIX_LINES} distinct sung lines in {', '.join(missing)}"

    total = sum(counts.values())
    tolerance = max(_MIX_TOLERANCE, 1.0 / total)
    # Keep an exact tolerance-boundary mix from failing due to float noise.
    drift = [
        f"{language} {counts[language] / total:.0%} (target {target:.0%})"
        for language, target in targets.items()
        if round(abs(counts[language] / total - target), 10) > tolerance
    ]
    return f"bring the sung-line shares closer to target: {', '.join(drift)}" if drift else ""
