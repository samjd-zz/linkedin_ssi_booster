"""Canonical Japanese spellings for Rei Toei and Chilliwack proper nouns."""

import logging
import re

from services.rei_toei._lyric_romaji import (
    _generate_hepburn_romaji,
    _is_adjacent_romaji_cue,
    _japanese_lyric_phrase,
    _match_inline_romaji_cue,
)

logger = logging.getLogger(__name__)

JAPANESE_PROPER_NAME_GLOSSARY = {
    "Rei Toei": "レイ・トーエイ",
    "Chilliwack": "チリワック",
    "Yale Road": "エール通り",
    "Main Street": "メインストリート",
    "Woolly Dog Alley": "ウーリー・ドッグ・アレイ",
    "Thunderbird Lane": "サンダーバード・レーン",
    "District 1881": "ディストリクト1881",
    "Sasquatch Alley": "サスカッチ・アレイ",
    "Fraser Valley": "フレーザーバレー",
    "Fraser River": "フレーザー川",
    "Fraser": "フレーザー",
    "Sardis Ridge": "サーディス・リッジ",
    "Cultus Lake": "カルタス湖",
    "District 81": "ディストリクト81",
}

# Reviewed readings for Rei's local landmarks and repeated production vocabulary.
# These win over general-purpose transliteration when Japanese lines are rendered.
JAPANESE_READING_OVERRIDES = {
    "カルタス湖": "karutasu ko",
    "チリワック": "chiriwakku",
    "ディストリクト81": "disutorikuto hachi-ichi",
    "残響": "zankyou",
    "エコー": "ekoo",
    "鼓動": "kodou",
    "穏やかな": "odayakana",
    "息づくホログラム": "ikizuku horoguramu",
    "思い出の囁き": "omoide no sasayaki",
    "夜明けの光": "yoake no hikari",
    "新しき朝": "atarashiki asa",
}

_JAPANESE_SCRIPT_RE = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uff66-\uff9f]")
_ANNOTATION_RE = re.compile(r"(\[[^\[\]\n]*\]|\([^()\n]*\)|（[^（）\n]*）)")
_LATIN_NAMES = {name.casefold(): spelling for name, spelling in JAPANESE_PROPER_NAME_GLOSSARY.items()}
_LATIN_NAME_RE = re.compile(
    r"(?<![A-Za-z0-9])(?:"
    + "|".join(re.escape(name) for name in sorted(JAPANESE_PROPER_NAME_GLOSSARY, key=len, reverse=True))
    + r")(?![A-Za-z0-9])",
    re.IGNORECASE,
)
_JAPANESE_PROPER_NAME_REPAIRS = {
    "Rei Toei": {"レイトオトギ": "レイ・トーエイ"},
    "Chilliwack": {"チリワク": "チリワック"},
    "Yale Road": {"レール通り": "エール通り"},
}
_SARDIS_HYBRID_RE = re.compile(r"サリス[ \t・]*Ridge\b", re.IGNORECASE)
_ARCHAIC_VERBS = {
    "合ふ": "合う", "思ふ": "思う", "言ふ": "言う", "歌ふ": "歌う",
    "笑ふ": "笑う", "買ふ": "買う", "逢ふ": "逢う", "問ふ": "問う",
    "誓ふ": "誓う", "見へる": "見える", "消へる": "消える",
}
_UNKNOWN_NAME_RE = re.compile(
    r"(?<![A-Za-z0-9])(?P<before>[A-Z][A-Za-zÀ-ž'-]+(?:[ \t]+[A-Z][A-Za-zÀ-ž'-]+)*)"
    r"(?=[ \t]*[\u3040-\u30ff\u3400-\u9fff])"
    r"|[\u3040-\u30ff\u3400-\u9fff][ \t]+(?P<after>[A-Z][A-Za-zÀ-ž'-]+)"
)
_SUSPECT_ARCHAIC_RE = re.compile(r"[\u3400-\u9fff]ふ(?=$|[、。！？\s])|[\u3400-\u9fff]へる")
_BRACKETED_READING_RE = re.compile(r"^(?P<lead>\s*\[)(?P<reading>[^\[\]]+)(?P<tail>\].*)$")


def _transliterate_embedded_names(segment: str) -> str:
    def replace(match: re.Match[str]) -> str:
        before = segment[:match.start()].rstrip()
        after = segment[match.end():]
        following = after.lstrip()
        japanese_follows = bool(
            following and _JAPANESE_SCRIPT_RE.match(following)
            and (
                not after[0].isspace()
                or following.startswith(("から", "まで", "で", "が", "を", "は", "へ", "に", "と", "の", "も"))
            )
        )
        japanese_precedes = bool(before and _JAPANESE_SCRIPT_RE.match(before[-1]))
        if japanese_follows or (
            japanese_precedes and (not following or not re.match(r"[A-Za-z]", following))
        ):
            return _LATIN_NAMES[match.group().casefold()]
        return match.group()

    return _LATIN_NAME_RE.sub(replace, segment)


def canonicalize_japanese_proper_names(text: str, source_text: str | None = None) -> str:
    """Repair known readings and transliterate known names in Japanese lyric lines."""
    if source_text:
        repairs = {
            incorrect: canonical
            for source, mapping in _JAPANESE_PROPER_NAME_REPAIRS.items()
            if source.casefold() in source_text.casefold()
            for incorrect, canonical in mapping.items()
        }
    else:
        repairs = {
            incorrect: canonical
            for mapping in _JAPANESE_PROPER_NAME_REPAIRS.values()
            for incorrect, canonical in mapping.items()
        }
    lines: list[str] = []
    pending: tuple[str, str] | None = None
    for raw_line in text.splitlines(keepends=True):
        line = raw_line.rstrip("\r\n")
        ending = raw_line[len(line):]
        if pending and _is_adjacent_romaji_cue(pending[0], line):
            match = _BRACKETED_READING_RE.fullmatch(line)
            reading = _generate_hepburn_romaji(_japanese_lyric_phrase(pending[1]))
            if match and reading:
                line = f"{match['lead']}{reading}{match['tail']}"
        pending = None
        original = line
        pieces = _ANNOTATION_RE.split(line)
        if _JAPANESE_SCRIPT_RE.search("".join(pieces[::2])):
            for index in range(0, len(pieces), 2):
                part = pieces[index]
                for incorrect, canonical in repairs.items():
                    part = part.replace(incorrect, canonical)
                part = _SARDIS_HYBRID_RE.sub(JAPANESE_PROPER_NAME_GLOSSARY["Sardis Ridge"], part)
                for old, modern in _ARCHAIC_VERBS.items():
                    part = part.replace(old, modern)
                part = _transliterate_embedded_names(part)
                for match in _UNKNOWN_NAME_RE.finditer(part):
                    name = match["before"] or match["after"]
                    if not name.isupper():
                        logger.warning("Unresolved Latin name %r in Japanese lyric; review its pronunciation.", name)
                if _SUSPECT_ARCHAIC_RE.search(part):
                    logger.warning("Possibly historical Japanese spelling in lyric; review: %s", part.strip())
                pieces[index] = part
        line = "".join(pieces)
        if line != original:
            inline = _match_inline_romaji_cue(original)
            if inline:
                reading = _generate_hepburn_romaji(_japanese_lyric_phrase(line))
                old_reading = inline.group("romaji")
                if reading:
                    for left, right in (("[", "]"), ("(", ")"), ("（", "）")):
                        cue = f"{left}{old_reading}{right}"
                        if cue in line:
                            line = line.replace(cue, f"{left}{reading}{right}", 1)
                            break
                    else:
                        if line.startswith(old_reading):
                            line = reading + line[len(old_reading):]
            else:
                pending = (original, line)
        lines.append(line + ending)
    return "".join(lines)
