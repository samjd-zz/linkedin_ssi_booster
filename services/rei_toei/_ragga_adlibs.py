"""Short sound-system vocal ad-libs allowed by the ragga profile."""

import re

_ADLIB_WORDS = frozenset({
    "booyaka", "rewind", "pull", "up", "selecta", "selector", "rudeboy",
    "soundboy", "big", "wheel", "reload", "it", "bap", "fire", "hey", "yo",
})
RAGGA_ADLIB_GUIDANCE = (
    "Optional sound-system ad-libs may appear in parentheses on their own line, "
    "at most five words, using booyaka, rewind, pull up, pull it up, selecta, selector, "
    "rudeboy, soundboy, big up, wheel up, reload, brrrrap, bap, fire, hey or yo. "
    "Do not put stage directions, translations or full lyric lines in parentheses."
)


def is_ragga_adlib(line: str) -> bool:
    """Accept one standalone parenthetical of up to five sound-system words."""
    match = re.fullmatch(r"\(\s*([A-Za-z\s,!.?'…-]+)\s*\)", line.strip())
    if not match:
        return False
    words = re.findall(r"[A-Za-z]+", match.group(1).casefold())
    return bool(words) and len(words) <= 5 and all(
        word in _ADLIB_WORDS or re.fullmatch(r"br{2,}a+p+", word)
        for word in words
    )
