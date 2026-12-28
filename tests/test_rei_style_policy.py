"""Selected styles govern concept generation, draft checks and final Suno output."""

import copy
import json
from dataclasses import asdict
from unittest.mock import MagicMock
from typing import Any

import pytest

from services.rei_toei._loaders import load_rei_domain_knowledge, load_rei_persona
from services.rei_toei._lyric_checks import chorus_line_deficit
from services.rei_toei._lyric_prompts import build_lyric_prompts
from services.rei_toei._lyric_repair import LyricRepair
from services.rei_toei._models import Lyrics, ReiDomainKnowledge, SongConcept, Theme
from services.rei_toei._song_structure import missing_required_sections
from services.rei_toei._song_tidy import tidy_song_sections
from services.rei_toei._stage_policy import load_stage_policy
from services.rei_toei._style_policy import apply_song_style, parse_style_policy
from services.rei_toei._suno_blocks import _normalize_freeform_suno_reply
from services.rei_toei._suno_concept import generate_song_concept
from services.rei_toei._suno_pipeline import assemble_suno_prompt, compose_lyrics
from services.rei_toei._suno_quality import ensure_suno_quality, normalize_profile_cues
from services.rei_toei._suno_tags import _build_rich_suno_tags

PROFILES = [
    "cyberpop", "cyberpunk", "dubstep", "acoustic", "rock", "psytrance", "shamanic_psytrance", "progressive_psytrance",
    "jungle_dnb", "jungle_ragga", "psychedelic_rock", "progressive_rock", "hip_hop", "ambient",
]


@pytest.fixture
def domain() -> ReiDomainKnowledge:
    result = copy.deepcopy(load_rei_domain_knowledge())
    result.lyrical_structure["stage_cues"]["active_profile"] = "psychedelic_rock"
    return result


@pytest.fixture
def concept() -> SongConcept:
    return SongConcept(
        song_id="style", title="Red Wax Traces", theme="a mysterious room", mood="dreamlike",
        bpm=140, genre_tags=["industrial techno", "cyberpop", "glitch synthesis"],
        narrative_arc="A secret is revealed", evidence_ids=[], generated_at="2026-11-07",
        lyric_language="english",
    )


def _draft() -> dict[str, str]:
    return {
        "intro": "[Psychedelic Guitar Intro ;]",
        "verse_1": "A red mark stains the window\nYour shadow waits behind the door",
        "chorus": "Follow the fading light\nTell me what the silence means",
        "verse_2": "The garden opens after rain\nWe carry every secret home",
        "bridge": "I leave the broken key behind\nThe room becomes a memory",
        "solo": "[Epic Guitar Solo]",
        "breakdown": "[Psychedelic Breakdown ;]",
        "outro": "The morning finds us on the shore",
    }


def _lyrics(draft: dict[str, str]) -> Lyrics:
    return Lyrics(evidence_ids=[], **draft)


@pytest.mark.parametrize("name", PROFILES)
def test_every_shipped_style_controls_output(
    domain: ReiDomainKnowledge, concept: SongConcept, name: str, monkeypatch: pytest.MonkeyPatch,
) -> None:
    if name == "jungle_dnb":
        monkeypatch.setenv("REI_JAPANESE_LYRIC_PROBABILITY", "0")
    domain.lyrical_structure["stage_cues"]["active_profile"] = name
    policy = load_stage_policy(domain.lyrical_structure)
    assert policy.style.optional_tags
    assert policy.optional_cues
    concept.genre_tags = [*policy.style.genre_tags, "glitch synthesis"]
    draft = _draft()
    if name == "jungle_ragga":
        draft["intro"] = "[Tape Echo]\nThe room wakes"
        draft["drop"] = "The bass rolls through the yard"
        draft["solo"] = ""
        draft["breakdown"] = "[Reggae Dub Chords]"
    prompt = assemble_suno_prompt(concept, _lyrics(draft), domain)

    assert prompt.metadata["template_used"] == policy.style.template
    assert prompt.metadata["stage_cue_profile"] == name
    assert prompt.metadata["style_tags_length"] <= 220
    expected_tags = list(policy.style.genre_tags)
    assert prompt.metadata["genre_tags"] == expected_tags
    assert "glitch synthesis" not in prompt.suno_prompt
    assert concept.genre_tags == expected_tags
    if name == "dubstep":
        drop = policy.rule("drop")
        assert policy.style.bpm_range == (138, 150, 140)
        assert drop is not None and drop.required and drop.content == "instrumental"
        assert "Modulated Bass Drop" in policy.optional_cues
    if name != "cyberpop":
        if name != "cyberpunk":
            assert "warehouse kick" not in prompt.suno_prompt.lower()
        assert "vocaloid" not in prompt.metadata["vocal_delivery"]
        assert "bitcrushed synths" not in prompt.metadata["suno_description_prompt"]


@pytest.mark.parametrize("name", PROFILES)
def test_concept_uses_only_profile_genre_tags(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch, name: str,
) -> None:
    domain.lyrical_structure["stage_cues"]["active_profile"] = name
    style = load_stage_policy(domain.lyrical_structure).style
    monkeypatch.setenv("REI_TOEI_DEFAULT_GENRE", "environment-only-genre")
    model_tags = ["industrial_techno", "cyberpop", "ai_vocaloid", "glitch_technology"]
    ollama = MagicMock()
    ollama._chat.return_value = json.dumps({
        "title": "Red Wax Traces", "mood": "dreamlike", "bpm": 300,
        "genre_tags": model_tags, "narrative_arc": "A secret unfolds.",
    })
    theme = Theme(id="room", name="a mysterious room", technical_concepts=["mystery"],
                  evidence_ids=[], frequency=1, recency_score=1)

    recent_titles = ["Echoes Beneath the Neon", "Whispers in the Protocol"]
    generated = generate_song_concept(
        theme, load_rei_persona(), domain, ollama=ollama, recent_titles=recent_titles,
    )

    assert generated.genre_tags == list(style.genre_tags)
    assert style.bpm_range is not None
    assert generated.bpm == style.bpm_range[1]
    system, user = ollama._chat.call_args.args[:2]
    assert ", ".join(style.genre_tags) in system
    assert style.arrangement not in system
    assert ", ".join(style.genre_tags) in user
    assert "Choose a fresh, genre-aware story lens" in system
    assert "Technical metaphors are optional" in system
    assert "Suggested mood (optional starting point)" in user
    assert "Recent titles to avoid repeating" in user
    assert "Echoes Beneath the Neon" in user
    assert "Echoes of..." in user
    if name == "cyberpop":
        assert "playful_technical" in user
        assert "Chiptune Melody" in user
        assert "do not include it by default" in user
        assert "Chiptune Melody" not in generated.genre_tags
    if name != "cyberpop":
        assert "environment-only-genre" not in user
        assert "Think cyberpop" not in user
    if "cyberpop" not in style.genre_tags:
        assert "Chiptune Melody" not in user


@pytest.mark.parametrize("generated", [
    ["industrial_techno", "cyberpop", "glitch_technology"],
    ["ragga jungle", "acid breaks", "psytrance"],
])
def test_profile_ignores_generated_genre_tags_and_is_idempotent(
    domain: ReiDomainKnowledge, concept: SongConcept, generated: list[str],
) -> None:
    domain.lyrical_structure["stage_cues"]["active_profile"] = "cyberpop"
    style = load_stage_policy(domain.lyrical_structure).style
    concept.genre_tags = generated

    apply_song_style(concept, style)
    expected = list(style.genre_tags)
    assert concept.genre_tags == expected

    apply_song_style(concept, style)
    assert concept.genre_tags == expected


def test_final_tags_remove_template_mood_and_genre_fragments(
    domain: ReiDomainKnowledge, concept: SongConcept,
) -> None:
    domain.lyrical_structure["stage_cues"]["active_profile"] = "cyberpop"
    style = load_stage_policy(domain.lyrical_structure).style
    concept.mood = "playful_technical"
    assert style.template is not None
    tags = _build_rich_suno_tags(concept, domain, style.template, style=style)
    phrases = tags.lower().split(", ")

    assert len(tags) <= 220
    assert phrases[0] == "140 bpm"
    assert "cyberpop" not in phrases
    assert "ai vocaloid" not in phrases
    assert "playful technical" not in phrases
    assert sum("cyberpop" in phrase for phrase in phrases) == 1
    assert sum("ai vocaloid" in phrase for phrase in phrases) == 1


def test_profile_style_tags_use_sound_descriptors_not_mixing_instructions(
    domain: ReiDomainKnowledge, concept: SongConcept,
) -> None:
    domain.lyrical_structure["stage_cues"]["active_profile"] = "cyberpop"
    style = load_stage_policy(domain.lyrical_structure).style
    assert style.template is not None
    tags = _build_rich_suno_tags(concept, domain, style.template, style=style).lower()

    assert set(style.optional_tags) & set(tags.split(", "))
    assert "analog clipping" not in tags
    assert "sidechain compression" not in tags
    assert "multiband filtering" not in tags


@pytest.mark.parametrize("language", ["trilingual", "bilingual"])
def test_spanish_drafting_and_repairs_include_selected_musical_direction(
    domain: ReiDomainKnowledge, concept: SongConcept, language: str,
) -> None:
    domain.lyrical_structure["stage_cues"]["active_profile"] = "shamanic_psytrance"
    policy = load_stage_policy(domain.lyrical_structure)
    targets = (
        {"English": 0.5, "Japanese": 0.25, "Spanish": 0.25}
        if language == "trilingual" else {"English": 0.75, "Spanish": 0.25}
    )
    system, user = build_lyric_prompts(
        concept, load_rei_persona(), domain, None, lyric_language=language,
        generation_language=language, translate_mode=False,
        japanese_target_percent=25, spanish_mix_targets=targets,
    )
    assert policy.style.arrangement in system + user
    assert "Keep instrumental cues consistent" in system + user
    assert "2-6 words" in system + user
    assert "real sung lines" in user
    assert "pre_chorus (required)" in user and "[Pre-Chorus]" in user
    assert "breakdown (required)" in user and "[Build-Up]" in user
    assert "rests and space between language changes" in system + user

    spanish_core_unit = domain.spanish_lyric_production["prosody"]["core_unit"]
    assert "Spanish lyric production guidance" in system
    assert spanish_core_unit in system

    concept.lyric_language = language
    concept.bilingual_language = "spanish"
    repair = LyricRepair(
        concept, policy, spanish_lyric_production=domain.spanish_lyric_production,
    )
    repair.sections({"intro": "[Intro]"}, ["pre_chorus", "breakdown"])
    ollama = MagicMock()
    repair.request(ollama, system, user, "json")

    assert policy.style.arrangement in ollama._chat.call_args.args[1]
    assert "Keep instrumental cues consistent" in ollama._chat.call_args.args[1]
    assert spanish_core_unit in " ".join(map(str, ollama._chat.call_args.args))


def test_cyberpop_keeps_142_default_allows_170_and_uses_selected_template_tempo(
    domain: ReiDomainKnowledge, concept: SongConcept,
) -> None:
    domain.lyrical_structure["stage_cues"]["active_profile"] = "cyberpop"
    style = load_stage_policy(domain.lyrical_structure).style

    assert style.bpm_range == (130, 170, 142)
    concept.bpm = 142
    apply_song_style(concept, style, initial_tempo=True)
    assert concept.bpm == 142

    concept.bpm = 175
    apply_song_style(concept, style, initial_tempo=True)
    assert concept.bpm == 170

    concept.bpm = 142
    result = assemble_suno_prompt(concept, _lyrics(_draft()), domain)

    assert result.metadata["concept_bpm"] == 142
    assert result.metadata["bpm"] == 142
    assert "142 bpm" in result.suno_prompt
    assert "144 bpm" not in result.suno_prompt


def test_shamanic_psytrance_profile_formats_spanish_bilingual_song(
    domain: ReiDomainKnowledge, concept: SongConcept, monkeypatch: pytest.MonkeyPatch,
) -> None:
    domain.lyrical_structure["stage_cues"]["active_profile"] = "shamanic_psytrance"
    monkeypatch.setenv("REI_SPANISH_LYRIC_PROBABILITY", "0.25")
    concept.lyric_language = "bilingual"
    concept.bilingual_language = "spanish"
    concept.bpm = 160
    policy = load_stage_policy(domain.lyrical_structure)
    apply_song_style(concept, policy.style, initial_tempo=True)
    lyrics = Lyrics(
        intro="[Atmospheric Synths]\n[Extended Tribal Intro]",
        verse_1="Rain taps against the window\nA candle waits inside the room",
        pre_chorus="We breathe before the morning\nThe light begins to grow",
        chorus="Mi corazón vuelve a latir bajo la lluvia\nAbre la ventana para que entre la mañana",
        verse_2="The puddles catch the sunlight\nShe opens every curtain",
        bridge="The morning calls us home\nWe leave the night behind",
        outro="The house is warm again",
        drop="[Deep Bass Drop]",
        breakdown="[Gradual Percussion Rise]\n[Filter Sweep]",
        solo="[Atmospheric Synth Solo]\n[Extended Instrumental Passage]",
        evidence_ids=[],
    )

    result = assemble_suno_prompt(concept, lyrics, domain)

    assert missing_required_sections(asdict(lyrics), policy) == []
    assert result.metadata["stage_cue_profile"] == "shamanic_psytrance"
    assert result.metadata["template_used"] == "shamanic_psytrance_template"
    assert result.metadata["concept_bpm"] == 138
    assert result.metadata["bilingual_language"] == "spanish"
    assert all(term in result.suno_prompt.lower() for term in (
        "138 bpm", "shamanic tribal psytrance", "deep wooden didgeridoo drone",
        "extended mix", "shamanic vocal chants", "deep bassline", "atmospheric synths",
    ))
    assert "cyberpop hooks" not in result.suno_prompt.lower()
    assert "[Deep Bass Drop]" in result.lyrics
    assert "Mi corazón vuelve a latir bajo la lluvia" in result.lyrics
    assert "Rain taps against the window" in result.lyrics
    headings = ["Intro", "Verse 1", "Pre-Chorus", "Chorus", "Verse 2", "Bridge",
                "Build-Up", "Drop", "Solo", "Outro"]
    positions = [result.lyrics.index(f"[{heading}]") for heading in headings]
    assert positions == sorted(positions)
    assert "[Breakdown]" not in result.lyrics
    for body in ("", "[Pre-Chorus]\n[Build-Up]"):
        missing = missing_required_sections({"pre_chorus": body, "breakdown": body}, policy)
        assert {"intro", "pre_chorus", "breakdown", "solo"} <= set(missing)


def test_dense_rock_lyrics_can_exceed_initial_range_without_electronic_delivery(
    domain: ReiDomainKnowledge, concept: SongConcept,
) -> None:
    draft = _draft()
    long_line = "Every single syllable is carried through this enormous overflowing story of the distant horizon"
    for field in ("verse_1", "verse_2", "chorus", "bridge", "outro"):
        draft[field] = long_line
    result = assemble_suno_prompt(concept, _lyrics(draft), domain)

    assert result.metadata["bpm"] > 140
    assert result.metadata["concept_bpm"] == 140
    assert result.metadata["vocal_delivery"] == "flowing expressive rock phrasing"
    assert "vocaloid" not in result.suno_prompt
    assert "club propulsion" not in result.suno_prompt
    assert "Every single syllable" in result.lyrics


def test_required_cues_and_aliases_are_canonical_and_idempotent(
    domain: ReiDomainKnowledge, concept: SongConcept,
) -> None:
    draft = _draft()
    draft["intro"] += "\n[Psychedelic Guitar Intro]\n[Organ Swell]"
    draft["solo"] += "\n[Psychedelic Guitar Solo]"
    draft["breakdown"] += "\n[Psychedelic Breakdown]"
    policy = load_stage_policy(domain.lyrical_structure)
    tidy_song_sections(draft, policy)
    result = assemble_suno_prompt(concept, _lyrics(draft), domain).lyrics

    for cue in ("Psychedelic Guitar Intro", "Psychedelic Guitar Solo", "Psychedelic Breakdown"):
        assert result.count(f"[{cue}]") == 1
    assert "[Epic Guitar Solo]" not in result
    assert "[Organ Swell]" in result
    assert " ;]" not in result
    assert ensure_suno_quality(result, policy) == result


@pytest.mark.parametrize("solo", ["[Epic Guitar Solo]", "(Epic Guitar Solo)"])
def test_freeform_uses_same_cue_cleanup_and_keeps_real_lyrics(
    domain: ReiDomainKnowledge, solo: str,
) -> None:
    policy = load_stage_policy(domain.lyrical_structure)
    raw = f"[Verse 1]\nThe garden opens\n[Solo]\n{solo}\n[Psychedelic Guitar Solo ;]"
    formatted = _normalize_freeform_suno_reply(raw, policy)
    assert formatted.count("[Psychedelic Guitar Solo]") == 1
    assert "Epic Guitar Solo" not in formatted
    assert "The garden opens" in formatted
    assert _normalize_freeform_suno_reply(formatted, policy) == formatted


def test_sung_cue_cleanup_preserves_romaji_and_allowlists_stage_cues(domain: ReiDomainKnowledge) -> None:
    policy = load_stage_policy(domain.lyrical_structure)
    allowed_cue = policy.optional_cues[0]
    text = f"星が光る\n[hoshi no hikari]\n[Hammond Organ]\n[Blinking Lights]\n[{allowed_cue}]"
    result = normalize_profile_cues(text, "verse_1", policy, strict=True)
    assert result == f"星が光る\n[hoshi no hikari]\n[{allowed_cue}]"


def test_style_quality_drives_prompt_retry_and_preserves_english_casing(
    domain: ReiDomainKnowledge, concept: SongConcept,
) -> None:
    profile = domain.lyrical_structure["stage_cues"]["profiles"]["psychedelic_rock"]
    profile["style"]["quality"]["min_chorus_lines"] = 3
    first = _draft()
    second = {**first, "chorus": first["chorus"] + "\nWe follow what the dawn reveals"}
    ollama = MagicMock()
    ollama._chat.side_effect = [json.dumps(first), json.dumps(second)]
    lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=ollama)

    assert ollama._chat.call_count == 2
    assert "at least 3" in ollama._chat.call_args_list[1].args[1]
    assert "Follow the fading light" in assemble_suno_prompt(concept, lyrics, domain).lyrics
    assert "THE CHORUS MUST BE ENTIRELY UPPERCASE" not in ollama._chat.call_args_list[0].args[0]
    assert "Epic Guitar Solo" not in ollama._chat.call_args_list[0].args[1]


def test_profile_can_allow_bridge_reprises_without_tidy_removing_them(
    domain: ReiDomainKnowledge, concept: SongConcept,
) -> None:
    profile = domain.lyrical_structure["stage_cues"]["profiles"]["psychedelic_rock"]
    profile["style"]["quality"].update(max_borrowed_lines=2, remove_bridge_echoes=False)
    draft = _draft()
    draft["bridge"] = draft["chorus"] + "\nThe garden door swings open"
    ollama = MagicMock()
    ollama._chat.return_value = json.dumps(draft)

    lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=ollama)

    assert ollama._chat.call_count == 1
    assert draft["chorus"] in lyrics.bridge
    profile["style"]["quality"]["remove_bridge_echoes"] = True
    tidy_song_sections(draft, load_stage_policy(domain.lyrical_structure))
    assert "Follow the fading light" not in draft["bridge"]
    assert "The garden door swings open" in draft["bridge"]


def test_bridge_warning_uses_style_target(
    domain: ReiDomainKnowledge, concept: SongConcept, caplog: pytest.LogCaptureFixture,
) -> None:
    ollama = MagicMock()
    ollama._chat.return_value = json.dumps(_draft())
    compose_lyrics(concept, load_rei_persona(), domain, ollama=ollama)
    assert "Bridge has fewer" not in caplog.text


@pytest.mark.parametrize("minimum", [1, 2, 4])
def test_chorus_gate_uses_configured_threshold(domain: ReiDomainKnowledge, minimum: int) -> None:
    profile = domain.lyrical_structure["stage_cues"]["profiles"]["psychedelic_rock"]
    profile["style"]["quality"]["min_chorus_lines"] = minimum
    policy = load_stage_policy(domain.lyrical_structure)
    assert chorus_line_deficit("One sung line", policy) == (None if minimum == 1 else 1)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("genre_tags", []), ("genre_tags", "rock"), ("template", ""),
        ("bpm", {"min": 140, "max": 80, "default": 110}),
        ("bpm", {"min": True, "max": 140, "default": 110}),
        ("quality", {"min_chorus_lines": 0}), ("quality", {"min_bridge_lines": -1}),
        ("quality", {"verse_repeat_threshold": float("nan")}),
        ("quality", {"uppercase_chorus": "false"}),
        ("density", {"base_bpm": 200, "max_bpm": 100}),
        ("density", {"unknown": 123}), ("cue_aliases", []),
        ("cue_aliases", {"Epic Guitar Solo": "Unknown Cue"}),
    ],
)
def test_invalid_style_settings_fail_fast(domain: ReiDomainKnowledge, key: str, value: Any) -> None:
    raw = domain.lyrical_structure["stage_cues"]["profiles"]["psychedelic_rock"]["style"]
    raw[key] = value
    with pytest.raises(ValueError, match="style"):
        load_stage_policy(domain.lyrical_structure)


def test_missing_template_fails_before_model_request(domain: ReiDomainKnowledge) -> None:
    domain.suno_prompt_templates.pop("psychedelic_rock_template")
    ollama = MagicMock()
    theme = Theme(id="t", name="room", technical_concepts=[], evidence_ids=[],
                  frequency=1, recency_score=1)
    with pytest.raises(ValueError, match="template"):
        generate_song_concept(theme, load_rei_persona(), domain, ollama=ollama)
    ollama._chat.assert_not_called()


@pytest.mark.parametrize("template", ["", "{unknown}", "{"])
def test_invalid_template_fails_before_model_request(
    domain: ReiDomainKnowledge, template: str,
) -> None:
    domain.suno_prompt_templates["psychedelic_rock_template"] = template
    ollama = MagicMock()
    theme = Theme(id="t", name="room", technical_concepts=[], evidence_ids=[],
                  frequency=1, recency_score=1)
    with pytest.raises(ValueError, match="template"):
        generate_song_concept(theme, load_rei_persona(), domain, ollama=ollama)
    ollama._chat.assert_not_called()


def test_legacy_profile_keeps_independent_genre_and_default_quality(
    domain: ReiDomainKnowledge, concept: SongConcept,
) -> None:
    raw = domain.lyrical_structure["stage_cues"]["profiles"]["psychedelic_rock"]
    raw.pop("style")
    policy = load_stage_policy(domain.lyrical_structure)
    original_tags = list(concept.genre_tags)
    result = assemble_suno_prompt(concept, _lyrics(_draft()), domain)
    assert result.metadata["template_used"] == "cyberpunk_electro_template"
    assert concept.genre_tags == original_tags
    assert policy.style.min_bridge_lines == 4
    assert parse_style_policy(None, "style").genre_tags == ()


@pytest.mark.parametrize("profile", ["cyberpop", "psychedelic_rock"])
def test_lyric_prompt_requests_newline_separated_lines_and_full_chorus(
    domain: ReiDomainKnowledge, concept: SongConcept, profile: str,
) -> None:
    domain.lyrical_structure["stage_cues"]["active_profile"] = profile
    system_prompt, user_prompt = build_lyric_prompts(
        concept, load_rei_persona(), domain, None,
        lyric_language="english", generation_language="english",
        translate_mode=False, japanese_target_percent=0,
    )
    assert "] ; sung lines" not in user_prompt
    assert "Start with [Chorus]. Write sung lines, one per line." in user_prompt
    assert "header, then" not in user_prompt
    assert "Never join lines with ';'" in user_prompt
    assert "4-8 sung lines built on" in user_prompt
    assert "At least 2 lines must be distinct" in user_prompt
    assert "never repeat it back-to-back" in user_prompt
    assert "Character Cap" not in user_prompt
    assert "Vary line lengths naturally" in system_prompt
    assert "Verse and Bridge lines should usually be complete, image-rich thoughts" in system_prompt
    assert "usually use about 5-10 words per line" in system_prompt
    assert "within about two syllables" not in system_prompt
    assert "most verse and bridge lines should be full, image-rich thoughts" in user_prompt.lower()
    assert "usually write about 5-10 words per line" in user_prompt.lower()


def test_copied_character_limit_is_schema_leakage() -> None:
    from services.rei_toei._suno_json import _has_prompt_schema_leakage

    assert _has_prompt_schema_leakage({"chorus": "[Chorus]\nRISE UP\nMax 400 characters."})
    assert _has_prompt_schema_leakage({
        "chorus": "[Chorus] header, then sung lines, one per line. Write every Chorus lyric in uppercase.\nRISE UP"
    })
    assert not _has_prompt_schema_leakage({"chorus": "[Chorus]\nRISE UP\nWE MAX OUT THE NIGHT"})
    assert _has_prompt_schema_leakage({"intro": "[Instrumental Build]\nheader\n(Ahh ahh ahh)"})
    assert _has_prompt_schema_leakage({"solo": "[Solo]\n[header]\n[Modulated Bass Solo]"})
    assert _has_prompt_schema_leakage({"intro": "[Instrumental Build] header"})
    assert not _has_prompt_schema_leakage({"verse_1": "Read the header of my heart"})


@pytest.mark.parametrize(
    ("chorus", "deficit"),
    [
        ("[Chorus]\nDATA CONVERGENCE\nDATA CONVERGENCE", 1),
        ("[Chorus]\nDATA CONVERGENCE\ndata convergence!", 1),
        ("[Chorus]\nDATA CONVERGENCE\nWE BECOME THE LIGHT\nDATA CONVERGENCE", None),
    ],
)
def test_chorus_gate_counts_distinct_lines(domain: ReiDomainKnowledge, chorus: str, deficit: int | None) -> None:
    domain.lyrical_structure["stage_cues"]["active_profile"] = "cyberpop"
    assert chorus_line_deficit(chorus, load_stage_policy(domain.lyrical_structure)) == deficit
