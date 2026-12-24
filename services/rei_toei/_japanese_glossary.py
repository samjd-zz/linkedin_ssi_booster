"""Canonical Japanese spellings for Rei Toei and Chilliwack proper nouns."""

JAPANESE_PROPER_NAME_GLOSSARY = {
    "Rei Toei": "レイ・トーエイ",
    "Chilliwack": "チリワック",
    "Yale Road": "エール通り",
    "Main Street": "メインストリート",
    "Woolly Dog Alley": "ウーリー・ドッグ・アレイ",
    "Thunderbird Lane": "サンダーバード・レーン",
    "District 1881": "ディストリクト1881",
    "Sasquatch Alley": "サスカッチ・アレイ",
}

_JAPANESE_PROPER_NAME_REPAIRS = {
    "Rei Toei": {"レイトオトギ": "レイ・トーエイ"},
    "Chilliwack": {"チリワク": "チリワック"},
    "Yale Road": {"レール通り": "エール通り"},
}


def canonicalize_japanese_proper_names(text: str, source_text: str | None = None) -> str:
    """Repair known incorrect readings before Japanese lyrics are assembled."""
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
    return text
