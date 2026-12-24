"""Canonical Japanese spellings for Rei Toei and Chilliwack proper nouns."""

import re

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
    for incorrect, canonical in repairs.items():
        text = text.replace(incorrect, canonical)
    lines = []
    for line in text.splitlines(keepends=True):
        pieces = _ANNOTATION_RE.split(line)
        if _JAPANESE_SCRIPT_RE.search("".join(pieces[::2])):
            for index in range(0, len(pieces), 2):
                pieces[index] = _transliterate_embedded_names(pieces[index])
        lines.append("".join(pieces))
    return "".join(lines)
