"""Progressive psytrance keeps an extended instrumental arc without extra model calls."""

import copy
import json
from unittest.mock import MagicMock

import pytest

from services.rei_toei._loaders import load_rei_domain_knowledge, load_rei_persona
from services.rei_toei._lyric_prompts import build_lyric_prompts
from services.rei_toei._models import SongConcept, Theme
from services.rei_toei._stage_policy import load_stage_policy
from services.rei_toei._suno_concept import generate_song_concept
from services.rei_toei._suno_pipeline import assemble_suno_prompt, compose_lyrics
from services.rei_toei._suno_tags import _build_rich_suno_tags


@pytest.fixture(autouse=True)
def _lyric_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REI_LYRIC_LANGUAGE", "english")
    monkeypatch.setenv("REI_BILINGUAL_LANGUAGE", "japanese")
    monkeypatch.setenv("REI_JAPANESE_LYRIC_PROBABILITY", "0.25")
    monkeypatch.setenv("REI_SPANISH_LYRIC_PROBABILITY", "0.25")


@pytest.mark.parametrize(("suggestion", "expected"), [(134, 138), (160, 145)])
def test_progressive_concept_clamps_initial_tempo(suggestion: int, expected: int) -> None:
    domain = copy.deepcopy(load_rei_domain_knowledge())
    domain.lyrical_structure["stage_cues"]["active_profile"] = "progressive_psytrance"
    model = MagicMock()
    model._chat.return_value = json.dumps({
        "title": "First Light", "mood": "hopeful", "bpm": suggestion,
        "genre_tags": ["cyberpop"], "narrative_arc": "Night becomes day",
    })
    theme = Theme(id="dawn", name="the dawn", technical_concepts=[],
                  evidence_ids=[], frequency=1, recency_score=1)

    concept = generate_song_concept(theme, load_rei_persona(), domain, ollama=model)

    assert concept.bpm == expected
    assert concept.genre_tags == ["progressive psytrance"]


def test_progressive_style_accents_vary_by_song_without_changing_tempo_or_genre() -> None:
    domain = copy.deepcopy(load_rei_domain_knowledge())
    domain.lyrical_structure["stage_cues"]["active_profile"] = "progressive_psytrance"
    style = load_stage_policy(domain.lyrical_structure).style
    assert style.template and style.dense_delivery
    concept = SongConcept(
        song_id="progressive", title="First Light", theme="the dawn", mood="hopeful",
        bpm=145, genre_tags=[], narrative_arc="Night becomes day", evidence_ids=[],
        generated_at="2026-12-14",
    )
    seen: set[str] = set()
    for index in range(256):
        concept.song_id = f"progressive-{index}"
        tags = _build_rich_suno_tags(concept, domain, style.template, style.dense_delivery, style)
        assert tags == _build_rich_suno_tags(concept, domain, style.template, style.dense_delivery, style)
        assert len(tags) <= 220
        assert tags.startswith(f"145 bpm, {style.dense_delivery}, ")
        assert tags.lower().count("bpm") == tags.lower().count("progressive psytrance") == 1
        accents = set(tags.split(", ")) & set(style.optional_tags)
        assert 1 <= len(accents) <= 2
        seen.update(accents)
    assert "driving rolling 1/16th sub-bass" in seen
    assert seen == set(style.optional_tags) - {"138 BPM"}
    assert concept.genre_tags == ["progressive psytrance"]


def test_extended_progressive_sections_recovered_from_short_draft() -> None:
    domain = copy.deepcopy(load_rei_domain_knowledge())
    domain.lyrical_structure["stage_cues"]["active_profile"] = "progressive_psytrance"
    concept = SongConcept(
        song_id="progressive", title="First Light", theme="the dawn", mood="hopeful",
        bpm=140, genre_tags=[], narrative_arc="Night becomes day", evidence_ids=[],
        generated_at="2026-12-14", lyric_language="english",
    )
    draft = {
        "verse_1": "The last stars fade above the trees\nThe first light warms the open sky",
        "chorus": "We follow morning through the night\nA brighter path comes into view",
        "verse_2": "The river carries yesterday away\nOur footsteps meet the rising sun",
        "bridge": "The shadows loosen as we rise\nA new horizon fills our eyes",
        "drop": "[Punchy 909 Kicks]\n[Driving Rolling 1/16th Sub-Bass]",
        "outro": "The quiet dawn becomes our home",
    }
    ollama = MagicMock()
    ollama._chat.return_value = json.dumps(draft)

    lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=ollama)
    prompt = assemble_suno_prompt(concept, lyrics, domain)

    assert ollama._chat.call_count == 1
    assert prompt.metadata["concept_bpm"] == 140
    headings = ("[Intro]", "[Verse 1]", "[Chorus]", "[Verse 2]", "[Bridge]",
                "[Breakdown]", "[Drop]", "[Solo]", "[Outro]")
    assert [prompt.lyrics.index(heading) for heading in headings] == sorted(
        prompt.lyrics.index(heading) for heading in headings
    )
    for cue in ("Extended Instrumental Intro", "Gradual Filter Rise",
                "Progressive Psytrance Drop", "Extended Instrumental Passage", "Long Fade Out"):
        assert prompt.lyrics.count(f"[{cue}]") == 1
    assert "The quiet dawn becomes our home" in prompt.lyrics

    system, user = build_lyric_prompts(
        concept, load_rei_persona(), domain, None, lyric_language="trilingual",
        generation_language="trilingual", translate_mode=False, japanese_target_percent=25,
        spanish_mix_targets={"English": 0.5, "Japanese": 0.25, "Spanish": 0.25},
    )
    assert "language changes room to breathe" in system + user
    assert "breakdown (required)" in user and "solo (required)" in user
    for cue in ("[Punchy 909 Kicks]", "[Driving Rolling 1/16th Sub-Bass]"):
        assert cue in system + user
        assert prompt.lyrics.count(cue) == 1
    assert "[Balinese Kecak Chants]" in system + user
    assert "[Balinese Kecak Chants]" not in prompt.lyrics
    assert "[138 BPM]" not in system + user
    assert "[Ultra-Quality Studio Mix]" not in system + user
