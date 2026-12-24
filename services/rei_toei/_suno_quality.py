"""Deterministic repairs for required song sections and instrumental directions."""

from __future__ import annotations

import logging
import re

from services.rei_toei._lyric_repetition import expand_word_count_markers
from services.rei_toei._lyric_romaji import (
    _is_explicit_romaji_cue,
    _is_stage_cue_phrase,
)
from services.rei_toei._ragga_adlibs import is_ragga_adlib
from services.rei_toei._suno_cleanup import (
    _is_vocalization,
    bracket_chaos_cues,
    split_intro_block,
    strip_sung_bass_drop_cues,
    tag_instrument_cues,
)
from services.rei_toei._suno_lyric_cues import is_production_direction
from services.rei_toei._stage_policy import FIELD_LABELS, StagePolicy, load_stage_policy

logger = logging.getLogger(__name__)

_SOLO_HEADER_RE = re.compile(r"^\s*\[Solo\][ \t]*\n?", re.IGNORECASE)
_BRACKETED_DIRECTIONS_RE = re.compile(r"(?:\[[^\[\]]+\]\s*)+")
_FADE_CUE_RE = re.compile(
    r"\[(?P<cue>[^\[\]\n]*\bfade(?:[\s-]+out\b|(?=\s*\]))[^\[\]\n]*)\]",
    re.IGNORECASE,
)
_PRESERVED_LYRIC_MARKERS = {
    "chant", "mc toasting", "dub delay vocal", "pulsing", "repeat", "repeat x2",
}


def bracket_solo_directions(text: str | None, *, label: str = "Solo") -> str:
    """Make every instrumental-section line a direction, without nested brackets."""
    body = _SOLO_HEADER_RE.sub("", tag_instrument_cues(text or ""), count=1)
    lines: list[str] = []
    for line in body.splitlines():
        stripped = line.strip()
        if not stripped:
            lines.append(stripped)
            continue
        if _BRACKETED_DIRECTIONS_RE.fullmatch(stripped):
            inner = stripped[1:-1].strip()
            balanced = _close_unmatched_parentheses(inner)
            lines.append(f"[{balanced}]" if balanced != inner else stripped)
            continue
        instruction = stripped.strip("()（）").replace("[", " ").replace("]", " ")
        instruction = " ".join(instruction.split())
        if instruction:
            lines.append(f"[{_close_unmatched_parentheses(instruction)}]")
    body = "\n".join(lines).strip()
    return f"[{label}]\n{body}" if body else ""


def _close_unmatched_parentheses(text: str) -> str:
    """Close unmatched parenthetical openers in an instrumental direction."""
    closing = {"(": ")", "（": "）"}
    stack: list[str] = []
    for character in text:
        if character in closing:
            stack.append(character)
        elif stack and closing[stack[-1]] == character:
            stack.pop()
    return text + "".join(closing[opener] for opener in reversed(stack))


def _is_sung(line: str) -> bool:
    stripped = line.strip()
    return bool(stripped) and stripped[0] not in "[(（" and any(char.isalpha() for char in stripped)


def _existing_hook(sections: list[tuple[str, str]]) -> str:
    candidates = [section for section in sections if section[0].casefold() == "chorus"]
    candidates.extend(
        section for section in sections
        if section[0].casefold().startswith("verse")
    )
    for _, body in candidates:
        lines = body.splitlines()
        for index, line in enumerate(lines):
            if not _is_sung(line):
                continue
            hook = [line.strip()]
            for cue in lines[index + 1:]:
                stripped = cue.strip()
                if not _BRACKETED_DIRECTIONS_RE.fullmatch(stripped):
                    break
                if _is_stage_cue_phrase(stripped.strip("[]")):
                    break
                hook.append(stripped)
            return "\n".join(hook)
    raise ValueError("Cannot repair Intro Verse: the song has no sung chorus or verse hook")


def remove_required_cues(text: str, cues: tuple[str, ...]) -> str:
    """Remove configured cue duplicates, including inline or parenthesized variants."""
    for cue in cues:
        escaped = r"(?:heavy\s+)?bass\s+drop" if cue.casefold() == "heavy bass drop" else re.escape(cue)
        text = re.sub(rf"[\[(（]\s*{escaped}[\s;；]*[\])）]", "", text, flags=re.IGNORECASE)
        text = re.sub(rf"(?im)^[ \t]*{escaped}[ \t]*$", "", text)
    return "\n".join(line.rstrip() for line in text.splitlines()).strip()


def order_outro_fades(body: str) -> str:
    """Keep distinct fade cues after vocals, or first in an instrumental outro."""
    fades: dict[str, str] = {}

    def collect(match: re.Match[str]) -> str:
        cue = match["cue"].strip()
        fades.setdefault(cue.casefold(), f"[{cue}]")
        return ""

    lines: list[str] = []
    for line in body.splitlines():
        cleaned, count = _FADE_CUE_RE.subn(collect, line)
        if count:
            cleaned = cleaned.strip()
        if cleaned or not count:
            lines.append(cleaned.rstrip())
    if not fades:
        return body
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    remaining = "\n".join(lines)
    sung = False
    for line in lines:
        lyric = re.sub(r"\[[^\[\]]+\]", "", line).strip()
        if _is_sung(lyric) or is_ragga_adlib(lyric):
            sung = True
            break
        if lyric.startswith(("(", "（")) and lyric.endswith((")", "）")):
            words = lyric.strip("()（）").strip()
            if _is_sung(words) and not is_production_direction(words) and not _is_stage_cue_phrase(words):
                sung = True
                break
    parts = (remaining, *fades.values()) if sung else (*fades.values(), remaining)
    return "\n".join(part for part in parts if part)


def normalize_profile_cues(
    text: str, field: str, policy: StagePolicy, *, strict: bool = False,
) -> str:
    """Canonicalize cues, preserving pronunciation brackets in sung sections."""
    rule = policy.rule(field)
    if rule is None:
        return text
    known = {cue.casefold(): cue for cue in (*rule.cues, *policy.optional_cues)}
    aliases = {
        alias.casefold(): known[target.casefold()]
        for alias, target in policy.style.cue_aliases.items()
        if target.casefold() in known
    }
    if not strict:
        def replace(match: re.Match[str]) -> str:
            key = match["cue"].strip().rstrip(";；").strip().casefold()
            canonical = aliases.get(key) or known.get(key)
            return f"[{canonical}]" if canonical else match[0]

        text = re.sub(r"\[(?P<cue>[^\[\]]+)\]", replace, text)
        if aliases or known:
            text = "\n".join(
                f"[{cue}]" if (cue := aliases.get(line.strip().casefold()) or known.get(line.strip().casefold())) else line
                for line in text.split("\n")
            )
        if field != "drop" or rule.content != "instrumental":
            return text

        allowed = {**known, **aliases, "drop": "Drop", rule.label.casefold(): rule.label}
        lines: list[str] = []
        for line in text.splitlines():
            if _BRACKETED_DIRECTIONS_RE.fullmatch(line.strip()):
                names = re.findall(r"\[([^\[\]]+)\]", line)
            else:
                names = [line.strip().removeprefix("(").removesuffix(")")]
            for name in names:
                name = name.strip()
                if cue := allowed.get(name.casefold()):
                    lines.append(f"[{cue}]")
                elif not re.search(r"[\[\]()（）]", name) and is_production_direction(name):
                    lines.append(f"[{name}]")
                elif name:
                    logger.debug("Omitting non-direction text from instrumental Drop: %s", name)
        return "\n".join(lines)

    label = rule.label.casefold()
    cue_limit = 2 if field in {"solo", "breakdown"} else None
    kept_cues: set[str] = set()
    lines: list[str] = []
    source_lines = text.splitlines()

    def cue_for(name: str) -> str | None:
        cue = name.strip().rstrip(";；").strip()
        key = cue.casefold()
        configured = aliases.get(key) or known.get(key)
        if configured:
            return configured
        if field == "outro" and _FADE_CUE_RE.fullmatch(f"[{cue}]"):
            return cue
        return None

    required_cues = {cue.casefold() for cue in rule.cues}

    def add_cue(name: str) -> str:
        cue = cue_for(name)
        if not cue:
            return ""
        key = cue.casefold()
        if key in kept_cues:
            return ""
        projected = kept_cues | {key}
        if cue_limit is not None and len(projected | required_cues) > cue_limit:
            return ""
        kept_cues.add(key)
        return f"[{cue}]"

    for index, line in enumerate(source_lines):
        stripped = line.strip()
        if not stripped:
            if rule.content == "sung":
                lines.append(line)
            continue
        if stripped.casefold() == label:
            lines.append(f"[{rule.label}]")
            continue
        chant = re.fullmatch(r"\[chant\s*:\s*(?P<words>.+)\]", stripped, re.IGNORECASE)
        if rule.content == "sung" and chant:
            lines.extend(("[Chant]", chant["words"].strip()))
            continue

        bracketed = list(re.finditer(r"\[(?P<cue>[^\[\]]+)\]", line))
        if bracketed:
            rebuilt = line
            for match in reversed(bracketed):
                name = match["cue"].strip().rstrip(";；").strip()
                cue = cue_for(name)
                if cue and rule.content == "sung":
                    replacement = f"[{cue}]"
                elif cue:
                    replacement = add_cue(name)
                elif rule.content == "sung":
                    if name.casefold() in _PRESERVED_LYRIC_MARKERS:
                        replacement = f"[{name.title()}]"
                        if name.casefold() == "mc toasting":
                            replacement = "[MC Toasting]"
                        elif name.casefold() == "dub delay vocal":
                            replacement = "[Dub Delay Vocal]"
                        elif name.casefold() == "repeat x2":
                            replacement = "[Repeat x2]"
                    else:
                        preceding = next(
                            (candidate.strip() for candidate in reversed(source_lines[:index])
                             if candidate.strip()),
                            "",
                        )
                        same_line_japanese = bool(
                            re.search(r"[\u3040-\u30ff\u3400-\u9fff]", line[:match.start()])
                        )
                        prior_line_japanese = bool(
                            re.search(r"[\u3040-\u30ff\u3400-\u9fff]", preceding)
                        )
                        is_learning_cue = (
                            (same_line_japanese or prior_line_japanese)
                            and _is_explicit_romaji_cue(name)
                            and not is_production_direction(name)
                            and not _is_stage_cue_phrase(name)
                        )
                        preceding_romaji = any(
                            _is_explicit_romaji_cue(previous["cue"].strip())
                            and not is_production_direction(previous["cue"].strip())
                            and not _is_stage_cue_phrase(previous["cue"].strip())
                            for previous in re.finditer(r"\[(?P<cue>[^\[\]]+)\]", line[:match.start()])
                        )
                        is_english_gloss = (
                            (same_line_japanese or prior_line_japanese)
                            and preceding_romaji
                            and is_learning_cue
                        )
                        replacement = f"\n{name}" if is_english_gloss else match[0] if is_learning_cue else ""
                    if not replacement:
                        logger.debug("Omitting non-schema cue from %s: %s", rule.label, name)
                else:
                    replacement = ""
                rebuilt = rebuilt[:match.start()] + replacement + rebuilt[match.end():]
            rebuilt = re.sub(r"[ \t]{2,}", " ", rebuilt).strip()
            if rebuilt and (rule.content == "sung" or "[" in rebuilt):
                lines.append(rebuilt)
            continue

        cue = cue_for(stripped.removeprefix("(").removesuffix(")"))
        if cue:
            rendered = add_cue(cue)
            if rendered:
                lines.append(rendered)
        elif rule.content == "sung":
            lines.append(line)
        else:
            logger.debug("Omitting non-schema cue from %s: %s", rule.label, stripped)
    return "\n".join(lines)


def _without_opening_vocalizations(body: str, primer: str | None, *, ragga: bool = False) -> str:
    lines = []
    opening = True
    for line in body.splitlines():
        value = line.strip()
        if ragga and is_ragga_adlib(value):
            lines.append(line)
            continue
        if opening and (
            (primer and value.casefold() == primer.casefold())
            or (value.startswith("(") and _is_vocalization(value.strip("()")))
        ):
            continue
        if _is_sung(value):
            opening = False
        lines.append(line)
    return "\n".join(lines).strip()


def ensure_suno_quality(text: str, policy: StagePolicy | None = None) -> str:
    """Repair configured section labels, intro primer, and mandatory stage cues."""
    policy = policy or load_stage_policy()
    headers = list(policy.header_pattern().finditer(text))
    if not headers:
        intro = policy.rule("intro")
        if intro and intro.required and intro.content == "sung":
            _existing_hook([])
        return text
    payload: dict[str, str] = {}
    opening_verse = ""
    aliases = policy.aliases()
    for index, header in enumerate(headers):
        end = headers[index + 1].start() if index + 1 < len(headers) else len(text)
        field = aliases[header["label"].casefold()]
        rule = policy.rule("intro" if field == "intro_verse" else field)
        if rule is None:
            continue
        body = normalize_profile_cues(
            bracket_chaos_cues(text[header.end():end].strip()), rule.field, policy, strict=True,
        )
        body = expand_word_count_markers(body, sung=rule.content == "sung")
        if rule.content != "instrumental":
            body = strip_sung_bass_drop_cues(body)
        if field == "intro_verse":
            opening_verse = "\n".join(filter(None, (
                opening_verse, _without_opening_vocalizations(body, policy.intro_primer),
            )))
            continue
        payload[field] = "\n".join(filter(None, (payload.get(field, ""), body)))

    intro = policy.rule("intro")
    if intro and intro.required and intro.content == "sung" and not any(
        _is_sung(line) or (policy.name == "jungle_ragga" and is_ragga_adlib(line))
        for line in (payload.get("intro", "") + "\n" + opening_verse).splitlines()
    ):
        hook = _existing_hook([(FIELD_LABELS[field], body) for field, body in payload.items()])
        opening_verse = "\n".join(filter(None, (opening_verse, hook)))
        logger.warning("Suno quality repair: filled %s from an existing lyric hook", policy.intro_verse_label or intro.label)

    blocks: list[str] = []
    for rule in policy.sections:
        body = payload.get(rule.field, "")
        if rule.field == "intro" and not policy.intro_verse_label:
            body = "\n".join(filter(None, (body, opening_verse)))
            opening_verse = ""
        if not body and not (rule.required and rule.cues) and not (rule.field == "intro" and opening_verse):
            continue
        body = tag_instrument_cues(body)
        body = normalize_profile_cues(body, rule.field, policy, strict=True)
        for cue in rule.cues:
            if f"[{cue}]".casefold() not in body.casefold():
                logger.warning("Suno quality repair: added [%s] in %s", cue, rule.label)
        body = remove_required_cues(body, rule.cues)
        if rule.field == "intro":
            body = _without_opening_vocalizations(body, policy.intro_primer, ragga=policy.name == "jungle_ragga")
        repeat = ""
        if rule.content == "sung" and (body == "[Repeat x2]" or body.startswith("[Repeat x2]\n")):
            repeat, _, body = body.partition("\n")
        body = "\n".join(filter(None, (repeat, *(f"[{cue}]" for cue in rule.cues), body))).strip()
        if rule.field == "outro":
            body = order_outro_fades(body)
        if rule.content == "instrumental":
            block = bracket_solo_directions(body, label=rule.label)
        else:
            block = f"[{rule.label}]\n{body}".rstrip()
        if rule.field == "intro":
            if policy.intro_verse_label and rule.content == "sung":
                if opening_verse:
                    block += f"\n\n[{policy.intro_verse_label}]\n{opening_verse}"
                else:
                    build, verse = split_intro_block(block)
                    block = build + (f"\n\n{verse.replace('[Intro Verse]', f'[{policy.intro_verse_label}]', 1)}" if verse else "")
            if policy.intro_primer:
                header, _, tail = block.partition("\n")
                block = f"{header}\n{policy.intro_primer}\n{tail}".rstrip()
        if block:
            blocks.append(block)
    return policy.normalize_vocal_cues("\n\n".join(blocks))
