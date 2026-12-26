"""Suno-blocked words are rewritten before any Rei song text can reach Suno."""

import asyncio
import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from services.rei_toei import _suno_client
from services.rei_toei._models import SunoPrompt
from services.rei_toei._suno_blocklist import SUNO_BLOCKED_WORDS, scrub_suno_text, scrub_suno_value
from services.rei_toei._suno_submission import submit_to_suno

_DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "avatar"


@pytest.mark.parametrize(("text", "expected"), [
    ("90s ragga jungle, reggae guitar skank, dub siren", "90s ragga jungle, reggae offbeat guitar, dub siren"),
    ("[Reggae Guitar Skank]", "[Reggae Offbeat Guitar]"),
    ("[Skank Guitar]", "[Offbeat Guitar]"),
    ("Offbeat guitar skank", "Offbeat guitar"),
    ("di guitar skankin' all night", "di offbeat guitar all night"),
    ("Skank to di riddim", "Dance to di riddim"),
    ("We keep skankin' all night", "We keep dancin' all night"),
    ("EVERYBODY SKANKING", "EVERYBODY DANCING"),
    ("Di crowd skanked and skanks", "Di crowd danced and dances"),
    ("Strum the guitar\nSkank to di riddim", "Strum the guitar\nDance to di riddim"),
    ("Ska and reggae stay untouched", "Ska and reggae stay untouched"),
])
def test_scrub_keeps_meaning_case_and_line_breaks(text: str, expected: str) -> None:
    assert scrub_suno_text(text) == expected


def test_scrub_value_rewrites_nested_strings_only() -> None:
    value = {"genre_tags": ["ragga jungle", "Skank"], "bpm": 174, "warnings": None}

    assert scrub_suno_value(value) == {"genre_tags": ["ragga jungle", "Dance"], "bpm": 174, "warnings": None}


@pytest.mark.parametrize("name", ["rei_toei_domain_knowledge.json", "rei_toei_persona_graph.json"])
def test_shipped_rei_song_data_has_no_blocked_words(name: str) -> None:
    text = (_DATA_DIR / name).read_text(encoding="utf-8").lower()

    assert [word for word in SUNO_BLOCKED_WORDS if word in text] == []


@pytest.mark.parametrize(("lyrics", "expected_prompt"), [
    ("[Verse 1]\nWe skank till di morning", "[Verse 1]\nWe dance till di morning"),
    ("", "A dancing yard"),
])
def test_suno_http_payload_never_contains_blocked_words(
    monkeypatch: pytest.MonkeyPatch, lyrics: str, expected_prompt: str,
) -> None:
    async def inline_to_thread(func, /, *args, **kwargs):
        return func(*args, **kwargs)

    monkeypatch.setattr(asyncio, "to_thread", inline_to_thread)
    request = MagicMock(return_value=(200, {"code": 200, "data": {"taskId": "task"}}))
    monkeypatch.setattr(_suno_client, "_request_json", request)
    prompt = SunoPrompt(
        song_id="song", title="Skank Protocol", suno_prompt="174 bpm, reggae guitar skank", lyrics=lyrics,
        metadata={"suno_description_prompt": "A skanking yard", "negative_tags": "skank pop"},
        evidence_ids=[], generated_at="2026-12-14",
    )

    asyncio.run(submit_to_suno(prompt, api_key="test-key"))

    payload = request.call_args.args[3]
    assert "skank" not in json.dumps(payload).lower()
    assert payload["title"] == "Dance Protocol"
    assert payload["style"] == "174 bpm, reggae offbeat guitar"
    assert payload["prompt"] == expected_prompt
