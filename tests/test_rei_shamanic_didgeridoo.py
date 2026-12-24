"""Didgeridoo direction reaches shamanic lyric prompts and Suno output."""

import copy
from dataclasses import replace

import pytest

from services.rei_toei import _suno_tags
from services.rei_toei._loaders import load_rei_domain_knowledge, load_rei_persona
from services.rei_toei._lyric_prompts import build_lyric_prompts
from services.rei_toei._models import Lyrics, SongConcept
from services.rei_toei._stage_policy import load_stage_policy
from services.rei_toei._suno_pipeline import assemble_suno_prompt
from services.rei_toei._suno_tags import _build_rich_suno_tags


@pytest.mark.parametrize("song_id", ["shamanic", "misty-spirit-rise", "different-seed"])
def test_shamanic_tags_frontload_ritual_anchors_across_optional_selections(song_id: str) -> None:
    domain = copy.deepcopy(load_rei_domain_knowledge())
    domain.lyrical_structure["stage_cues"]["active_profile"] = "shamanic_psytrance"
    style = load_stage_policy(domain.lyrical_structure).style
    concept = SongConcept(
        song_id=song_id, title="Misty Spirit Rise", theme="mist", mood="dreamlike",
        bpm=138, genre_tags=["cyberpop hooks"], narrative_arc="Night becomes dawn",
        evidence_ids=[], generated_at="2026-12-14", lyric_language="english",
    )

    tags = _build_rich_suno_tags(concept, domain, style.template or "", delivery="spacious vocals", style=style)
    phrases = tags.lower().split(", ")
    assert phrases[:3] == ["shamanic tribal psytrance", "138 bpm", "deep wooden didgeridoo drone"]
    assert "cyberpop hooks" not in tags.lower()
    assert "cyberpop" not in phrases
    assert len(tags) <= 220


def test_shamanic_legacy_hooks_are_softened_after_instrumentation() -> None:
    domain = copy.deepcopy(load_rei_domain_knowledge())
    domain.lyrical_structure["stage_cues"]["active_profile"] = "shamanic_psytrance"
    style = replace(load_stage_policy(domain.lyrical_structure).style, optional_tags=("cyberpop hooks",))
    assert style.template is not None
    domain.technical_metaphor_library = {}
    domain.genre_production_techniques = {}
    domain.suno_prompt_templates[style.template] = (
        "cyberpop hooks, Shamanic tribal psytrance, {bpm} bpm, deep wooden didgeridoo drone, "
        "deep bassline, organic percussion"
    )
    concept = SongConcept(
        song_id="legacy", title="Night Signal", theme="night", mood="dreamlike", bpm=138,
        genre_tags=[], narrative_arc="Night becomes dawn", evidence_ids=[],
        generated_at="2026-12-14", lyric_language="english",
    )

    tags = _build_rich_suno_tags(concept, domain, style.template or "", style=style).lower()
    phrases = tags.split(", ")
    assert "cyberpop hooks" not in tags
    assert phrases.count("subtle cyberpop vocal echoes") == 1
    assert phrases.index("deep bassline") < phrases.index("subtle cyberpop vocal echoes")
    assert phrases.index("organic percussion") < phrases.index("subtle cyberpop vocal echoes")


def test_shamanic_anchors_survive_tight_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    domain = copy.deepcopy(load_rei_domain_knowledge())
    domain.lyrical_structure["stage_cues"]["active_profile"] = "shamanic_psytrance"
    style = load_stage_policy(domain.lyrical_structure).style
    concept = SongConcept(
        song_id="budget", title="Night Signal", theme="night", mood="dreamlike", bpm=151,
        genre_tags=[], narrative_arc="Night becomes dawn", evidence_ids=[],
        generated_at="2026-12-14", lyric_language="english",
    )
    monkeypatch.setattr(_suno_tags, "_SUNO_STYLE_TAG_CHAR_LIMIT", 90)

    tags = _build_rich_suno_tags(concept, domain, style.template or "", delivery="spacious vocals", style=style)
    assert tags.lower().split(", ")[:3] == [
        "shamanic tribal psytrance", "151 bpm", "deep wooden didgeridoo drone",
    ]
    assert len(tags) <= 90


def test_shamanic_didgeridoo_is_guided_but_not_a_required_cue() -> None:
    domain = copy.deepcopy(load_rei_domain_knowledge())
    domain.lyrical_structure["stage_cues"]["active_profile"] = "shamanic_psytrance"
    policy = load_stage_policy(domain.lyrical_structure)
    concept = SongConcept(
        song_id="shamanic", title="Night Signal", theme="night", mood="dreamlike",
        bpm=138, genre_tags=[], narrative_arc="Night becomes dawn", evidence_ids=[],
        generated_at="2026-12-14", lyric_language="english",
    )
    system, user = build_lyric_prompts(
        concept, load_rei_persona(), domain, None, lyric_language="english",
        generation_language="english", translate_mode=False, japanese_target_percent=0,
    )

    prompt = system + user
    for term in ("didgeridoo", "circular breathing", "tongue articulation",
                 "[Solo Didgeridoo Intro]", "[Didgeridoo and Percussion Drop]"):
        assert term in prompt
    assert all("didgeridoo" not in cue.lower() for rule in policy.sections for cue in rule.cues)


def test_shamanic_didgeridoo_survives_suno_style_and_instrumental_cues() -> None:
    domain = copy.deepcopy(load_rei_domain_knowledge())
    domain.lyrical_structure["stage_cues"]["active_profile"] = "shamanic_psytrance"
    concept = SongConcept(
        song_id="shamanic", title="Night Signal", theme="night", mood="dreamlike",
        bpm=138, genre_tags=[], narrative_arc="Night becomes dawn", evidence_ids=[],
        generated_at="2026-12-14", lyric_language="english",
    )
    lyrics = Lyrics(
        intro="[Solo Didgeridoo Intro]", verse_1="A fire crosses the empty sky",
        pre_chorus="We listen to the evening wind",
        chorus="The light returns\nWe carry it home",
        verse_2="A shadow opens to the dawn",
        bridge="The morning calls us home\nWe leave the night behind",
        breakdown="",
        drop="[Didgeridoo and Percussion Drop]\n[Didgeridoo Breakdown]\n[Circular Breathing Rhythm]\n[Didgeridoo Solo]",
        solo="",
        outro="The house is warm again", evidence_ids=[],
    )

    result = assemble_suno_prompt(concept, lyrics, domain)

    assert result.suno_prompt.lower().split(", ")[:3] == [
        "shamanic tribal psytrance", "138 bpm", "deep wooden didgeridoo drone",
    ]
    assert "deep wooden didgeridoo drone" in result.suno_prompt.lower()
    assert "circular breathing rhythm" in result.suno_prompt.lower()
    assert len(result.suno_prompt) <= 220
    for cue in ("Solo Didgeridoo Intro", "Didgeridoo Breakdown",
                "Circular Breathing Rhythm", "Didgeridoo and Percussion Drop", "Didgeridoo Solo"):
        assert f"[{cue}]" in result.lyrics
    assert result.lyrics.rstrip().endswith("[Long Fade Out]")


def test_shamanic_optional_vocal_and_psytrance_cues_reach_suno() -> None:
    domain = copy.deepcopy(load_rei_domain_knowledge())
    domain.lyrical_structure["stage_cues"]["active_profile"] = "shamanic_psytrance"
    policy = load_stage_policy(domain.lyrical_structure)
    concept = SongConcept(
        song_id="shamanic-cues", title="Night Signal", theme="night", mood="dreamlike",
        bpm=138, genre_tags=[], narrative_arc="Night becomes dawn", evidence_ids=[],
        generated_at="2026-12-14", lyric_language="english",
    )
    system, user = build_lyric_prompts(
        concept, load_rei_persona(), domain, None, lyric_language="english",
        generation_language="english", translate_mode=False, japanese_target_percent=0,
    )
    cues = (
        "Atmospheric Whispers", "Atmospheric Vocals", "Deep Vocal Chants",
        "Layered Vocal Chants", "Distant Vocal Chants",
        "Tribal Drums", "Hypnotic Synths", "Rolling Psytrance Bass", "Pre-Drop Riser",
    )
    for cue in cues:
        assert f"[{cue}]" in system + user
        assert all(cue not in rule.cues for rule in policy.sections)

    lyrics = Lyrics(
        intro="[Atmospheric Synths]",
        verse_1="[Atmospheric Whispers]\nThe evening opens wide",
        pre_chorus="We listen to the evening wind",
        chorus="[Layered Vocal Chants]\nThe light returns\nWe carry it home",
        verse_2="[Atmospheric Vocals]\nA shadow opens to the dawn",
        bridge="[Deep Vocal Chants]\nThe morning calls us home\nWe leave the night behind",
        breakdown="[Gradual Percussion Rise]\n[Brief Silence]",
        drop="[Tribal Drums]\n[Hypnotic Synths]\n[Rolling Psytrance Bass]",
        solo="[Atmospheric Synth Solo]\n[Extended Instrumental Passage]",
        outro="[Distant Vocal Chants]\nThe house is warm again",
        evidence_ids=[],
    )

    result = assemble_suno_prompt(concept, lyrics, domain).lyrics

    for cue in cues[:-1]:
        assert f"[{cue}]" in result
    assert "[Pre-Drop Riser]" not in result
    assert "[Atmospheric Whispers]\nThe evening opens wide" in result
