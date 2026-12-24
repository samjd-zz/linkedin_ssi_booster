"""Regression tests for review-only Spanish lyric guardrails."""

import logging

import pytest

from services.rei_toei._lyric_prompts import _spanish_mix_instruction
from services.rei_toei._models import Lyrics, SongConcept
from services.rei_toei._spanish_review import warn_spanish_lyric_review
from services.rei_toei._suno_blocks import _build_suno_lyric_blocks, _normalize_freeform_suno_reply


@pytest.mark.parametrize("line", [
    "Cruzo Canada Educación Park",
    "El parque queda rodeada de árboles",
    "Rodeada de árboles junto al parque",
])
def test_suspicious_spanish_lines_are_flagged_without_rewriting(
    line: str, caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING):
        warn_spanish_lyric_review(line)
    assert line in caplog.text
    assert "review" in caplog.text.lower()


@pytest.mark.parametrize("line", [
    "I walk through Canada Education Park",
    "Camino por Parque Educativo Canadá",
    "El parque está rodeado de árboles",
    "La ciudad rodeada de árboles junto al parque",
    "[Canada Educación Park]",
])
def test_unproblematic_or_annotated_lines_are_not_flagged(
    line: str, caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING):
        warn_spanish_lyric_review(line)
    assert not caplog.records


@pytest.mark.parametrize("freeform", [False, True])
def test_review_warning_reaches_both_formatting_paths(
    freeform: bool, caplog: pytest.LogCaptureFixture,
) -> None:
    line = "Cruzo Canada Educación Park"
    with caplog.at_level(logging.WARNING):
        if freeform:
            result = _normalize_freeform_suno_reply(f"[Verse 1]\n{line}")
        else:
            concept = SongConcept(
                song_id="1", title="Park", theme="home", mood="calm", bpm=140,
                genre_tags=[], narrative_arc="home", evidence_ids=[], generated_at="2026-01-01",
                lyric_language="english",
            )
            lyrics = Lyrics(verse_1=line, verse_2="", chorus="", bridge="", evidence_ids=[])
            result = "\n".join(_build_suno_lyric_blocks(concept, lyrics))
    assert line in result
    assert "mixed-language landmark" in caplog.text


def test_spanish_prompt_requests_consistent_names_and_agreement() -> None:
    instruction = _spanish_mix_instruction({"English": 0.75, "Spanish": 0.25})
    assert "place names wholly in English" in instruction
    assert "adjectives to their intended referents" in instruction
