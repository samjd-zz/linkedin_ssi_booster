"""Domain-driven mandatory sections, instrumental cues, and intro primers."""

import copy
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from services.rei_toei import _loaders
from services.rei_toei._lyric_prompts import build_lyric_prompts
from services.rei_toei._lyric_repair import LyricRepair
from services.rei_toei._models import Lyrics, ReiDomainKnowledge, SongConcept
from services.rei_toei._song_structure import missing_required_sections, missing_sections_feedback
from services.rei_toei._song_tidy import relocate_breakdown_lyrics
from services.rei_toei._solo_options import build_solo_style_guidance
from services.rei_toei._stage_policy import StagePolicy, load_stage_policy
from services.rei_toei._suno_blocks import _normalize_freeform_suno_reply
from services.rei_toei._suno_pipeline import assemble_suno_prompt, compose_lyrics
from services.rei_toei._suno_quality import ensure_suno_quality, normalize_profile_cues
from services.rei_toei._suno_tags import (
    _build_rich_suno_tags,
    _select_genre_techniques,
    _select_suno_template_key,
)

pytestmark = pytest.mark.usefixtures("cyberpop_stage_defaults")


@pytest.fixture
def domain() -> ReiDomainKnowledge:
    domain = copy.deepcopy(_loaders.load_rei_domain_knowledge())
    domain.lyrical_structure["stage_cues"]["active_profile"] = "cyberpop"
    return domain


@pytest.fixture
def concept() -> SongConcept:
    return SongConcept(
        song_id="policy", title="Candle", theme="a room after a storm", mood="quiet",
        bpm=100, genre_tags=["cyberpop"], narrative_arc="Darkness gives way to warmth",
        evidence_ids=[], generated_at="2026-11-05", lyric_language="english",
    )


def _select(domain: ReiDomainKnowledge, name: str) -> StagePolicy:
    domain.lyrical_structure["stage_cues"]["active_profile"] = name
    return load_stage_policy(domain.lyrical_structure)


def test_shamanic_psytrance_profile_routes_english_and_spanish(domain: ReiDomainKnowledge) -> None:
    policy = _select(domain, "shamanic_psytrance")

    assert "en/es English/Spanish lane" in policy.style.arrangement
    assert "complementary story or emotional beats" in policy.style.arrangement


def test_sung_outro_fades_follow_lyrics_across_profiles(domain: ReiDomainKnowledge) -> None:
    profiles = domain.lyrical_structure["stage_cues"]["profiles"]
    for name in profiles:
        policy = _select(domain, name)
        rule = policy.rule("outro")
        if rule is None or rule.content != "sung":
            continue
        raw = (
            "[Verse 1]\nThe morning arrives\n"
            "[Outro]\n[Instrumental Fade Out]\n星が光る\n[hoshi ga hikaru]\n"
            "The night is over\n[Instrumental Fade Out]"
        )

        result = ensure_suno_quality(raw, policy)
        outro = result.split(f"[{rule.label}]\n", 1)[1]

        assert outro.count("[Instrumental Fade Out]") == 1, name
        assert "星が光る\n[hoshi ga hikaru]" in outro, name
        trailing = outro.split("The night is over\n", 1)[1].splitlines()
        assert "[Instrumental Fade Out]" in trailing, name
        assert all(line.startswith("[") and "fade" in line.casefold() for line in trailing), name
        assert ensure_suno_quality(result, policy) == result, name


@pytest.mark.parametrize("profile", ["cyberpunk", "shamanic_psytrance", "progressive_psytrance", "ambient"])
def test_outro_required_fade_is_last_or_below_header_without_lyrics(
    domain: ReiDomainKnowledge, profile: str,
) -> None:
    policy = _select(domain, profile)
    rule = policy.rule("outro")
    assert rule is not None
    fade = next(cue for cue in rule.cues if "fade" in cue.casefold())
    lyrics = "\nThe night is over" if rule.content == "sung" else ""
    raw = f"[Verse 1]\nMorning arrives\n[Outro]\n[{fade}]{lyrics}\n[{fade}]"

    result = ensure_suno_quality(raw, policy)

    assert result.split(f"[{rule.label}]\n", 1)[1] == (
        f"The night is over\n[{fade}]" if lyrics else f"[{fade}]"
    )


def test_freeform_outro_without_other_sections_moves_fade(domain: ReiDomainKnowledge) -> None:
    policy = _select(domain, "cyberpunk")
    raw = "[Outro]\n[Fade Out]\nThe night is over\n[Fade Out]"

    assert _normalize_freeform_suno_reply(raw, policy) == (
        "[Outro]\nThe night is over\n[Fade Out]"
    )


def test_outro_prompt_guides_fades_after_vocals(domain: ReiDomainKnowledge) -> None:
    policy = _select(domain, "cyberpunk")

    prompt = policy.prompt_guidance()

    assert "place fade-out cues after all sung lines" in prompt
    assert "Start with [Outro] [Fade Out]" not in prompt
    assert "Include configured cues: [Fade Out]" in prompt


@pytest.mark.parametrize("profile", ["cyberpunk", "shamanic_psytrance", "progressive_psytrance"])
def test_suno_assembly_places_required_outro_fade_after_lyrics(
    domain: ReiDomainKnowledge, concept: SongConcept, profile: str,
) -> None:
    policy = _select(domain, profile)
    rule = policy.rule("outro")
    assert rule is not None
    fade = next(cue for cue in rule.cues if "fade" in cue.casefold())
    lyrics = Lyrics(
        verse_1="Morning arrives", chorus="We carry on\nThe light returns",
        verse_2="The sun is rising", bridge="The shadows leave",
        outro=f"[{fade}]\n[Instrumental Fade Out]\nThe night is over\n"
              f"[{fade}]\n[Instrumental Fade Out]",
        evidence_ids=[],
    )

    formatted = assemble_suno_prompt(concept, lyrics, domain).lyrics

    assert formatted.split("[Outro]\n", 1)[1] == (
        f"The night is over\n[{fade}]\n[Instrumental Fade Out]"
    )


def test_suno_assembly_keeps_instrumental_outro_fades_under_header(
    domain: ReiDomainKnowledge, concept: SongConcept,
) -> None:
    _select(domain, "ambient")
    lyrics = Lyrics(
        verse_1="Morning arrives", chorus="", verse_2="", bridge="", evidence_ids=[],
        outro="[Instrumental Fade Out]\n[Fade Out]\n[Instrumental Fade Out]",
    )

    formatted = assemble_suno_prompt(concept, lyrics, domain).lyrics

    assert formatted.split("[Outro]\n", 1)[1] == "[Fade Out]\n[Instrumental Fade Out]"


def _draft() -> dict[str, str]:
    return {
        "verse_1": "[Verse 1]\nRain taps against the window\nA candle waits",
        "chorus": "[Chorus]\nHOLD THE DOOR FOR MORNING\nWE WILL FIND OUR WAY",
        "verse_2": "[Verse 2]\nThe puddles catch the sunlight\nShe opens every curtain",
        "outro": "[Outro]\nThe house is warm again",
    }


def _compose_profile_draft(domain: ReiDomainKnowledge, concept: SongConcept) -> Lyrics:
    draft = dict(
        _draft(), intro="[Atmospheric Pads]\nThe room waits",
        bridge="The window opens to the sky", drop="The air begins to dance",
        solo="[Distorted Synth Solo]", breakdown="[Ambient Interlude]",
    )
    ollama = MagicMock()
    ollama._chat.return_value = json.dumps(draft)
    return compose_lyrics(concept, _loaders.load_rei_persona(), domain, ollama=ollama)


def test_instrumental_breakdown_lyrics_move_to_sung_outro_before_validation(
    domain: ReiDomainKnowledge, concept: SongConcept,
) -> None:
    _select(domain, "cyberpunk")
    draft = dict(
        _draft(), intro="[Dark Synth Pulse]\n[Intro Verse]\nThe room waits for dawn",
        bridge="The window opens to the sky\nWe step into the light",
        drop="[Distorted Bass Drop]\nThe air begins to dance",
        solo="[Distorted Synth Solo]",
        breakdown="[Glitch Breakdown]\n[Raw pulse, digital surge]\nNeural code, new curse\n"
                  "[Legibility lost, risks high]\n[Audit fail, AI's key]\n[Soft synth swell]",
    )
    ollama = MagicMock()
    ollama._chat.return_value = json.dumps(draft)

    lyrics = compose_lyrics(concept, _loaders.load_rei_persona(), domain, ollama=ollama)
    formatted = assemble_suno_prompt(concept, lyrics, domain).lyrics

    assert ollama._chat.call_count == 1
    assert "[Glitch Breakdown]" in formatted
    assert "[Soft synth swell]" not in formatted
    breakdown = formatted.split("[Breakdown]", 1)[1].split("[Outro]", 1)[0]
    for line in ("Raw pulse, digital surge", "Neural code, new curse",
                 "Legibility lost, risks high", "Audit fail, AI's key"):
        assert line not in breakdown
        assert formatted.split("[Outro]", 1)[1].count(line) == 1
        assert f"[{line}]" not in formatted


def test_direct_assembly_also_moves_instrumental_breakdown_lyrics(
    domain: ReiDomainKnowledge, concept: SongConcept,
) -> None:
    _select(domain, "cyberpunk")
    lyrics = _compose_profile_draft(domain, concept)
    lyrics.breakdown = "[Glitch Breakdown]\n[Legibility lost, risks high]"
    original_outro = lyrics.outro

    formatted = assemble_suno_prompt(concept, lyrics, domain).lyrics

    assert "[Legibility lost, risks high]" not in formatted
    assert "Legibility lost, risks high" in formatted.split("[Outro]", 1)[1]
    assert lyrics.outro == original_outro


def test_breakdown_moves_japanese_lyrics_with_their_romaji_cue(domain: ReiDomainKnowledge) -> None:
    policy = _select(domain, "cyberpunk")
    draft = {
        "breakdown": "[Glitch Breakdown]\n[雨が窓をたたく]\n[ame ga mado o tataku]",
        "outro": "The night fades",
    }

    relocate_breakdown_lyrics(draft, policy)

    assert draft["breakdown"] == "[Glitch Breakdown]"
    assert draft["outro"] == "雨が窓をたたく\n[ame ga mado o tataku]\nThe night fades"


def test_foreign_language_repair_keeps_instrumental_section_unsung(
    domain: ReiDomainKnowledge, concept: SongConcept,
) -> None:
    policy = _select(domain, "cyberpunk")
    repair = LyricRepair(concept, policy)
    repair.foreign_lines({"solo": "[脉冲加速，激活核心]"}, ["solo"], "Chinese", "Japanese")
    ollama = MagicMock()

    repair.request(ollama, "system", "prompt", "json")

    prompt = ollama._chat.call_args.args[1]
    assert "Remove Chinese text and keep only bracketed instrumental directions" in prompt
    assert "with natural Japanese lyrics" not in prompt


@pytest.mark.parametrize(
    "name", [
        "cyberpop", "cyberpunk", "acoustic", "rock", "psytrance", "shamanic_psytrance", "progressive_psytrance", "jungle_dnb",
        "psychedelic_rock", "progressive_rock", "hip_hop", "ambient",
    ],
)
def test_shipped_profiles_validate(domain: ReiDomainKnowledge, name: str) -> None:
    policy = _select(domain, name)
    assert policy.name == name
    assert any(rule.required and rule.content == "sung" for rule in policy.sections)


@pytest.mark.parametrize(
    "name",
    [
        "cyberpop", "cyberpunk", "dubstep", "acoustic", "rock", "psytrance",
        "shamanic_psytrance", "progressive_psytrance", "jungle_ragga", "jungle_dnb",
        "psychedelic_rock", "progressive_rock", "hip_hop", "ambient",
    ],
)
def test_every_profile_has_detailed_arrangement_guidance_in_lyric_prompt(
    domain: ReiDomainKnowledge, concept: SongConcept, name: str,
) -> None:
    policy = _select(domain, name)
    arrangement = policy.style.arrangement

    system, _ = build_lyric_prompts(
        concept, _loaders.load_rei_persona(), domain, None,
        lyric_language="english", generation_language="english",
        translate_mode=False, japanese_target_percent=30,
    )

    assert len(arrangement) >= 700
    assert arrangement.count(".") >= 4
    assert arrangement in system


def test_jungle_dnb_guidance_respects_selected_bilingual_language(
    domain: ReiDomainKnowledge, concept: SongConcept, monkeypatch: pytest.MonkeyPatch,
) -> None:
    _select(domain, "jungle_dnb")
    monkeypatch.setenv("REI_LYRIC_LANGUAGE", "bilingual")
    monkeypatch.setenv("REI_BILINGUAL_LANGUAGE", "patois")
    monkeypatch.delenv("REI_ALLOW_PATOIS_JUNGLE_DNB", raising=False)
    concept.lyric_language = "bilingual"
    concept.bilingual_language = "patois"
    system, prompt = build_lyric_prompts(
        concept, _loaders.load_rei_persona(), domain, None,
        lyric_language="bilingual", generation_language="bilingual",
        translate_mode=False, japanese_target_percent=30,
    )

    assert concept.bilingual_language == "japanese"
    assert "English/Japanese" in system + prompt
    assert "English/Patois" not in system + prompt
    assert "ragga vocal chops" not in system + prompt


def test_psytrance_profile_is_optional_and_uses_psychedelic_rock_cues(
    domain: ReiDomainKnowledge,
) -> None:
    assert domain.lyrical_structure["stage_cues"]["active_profile"] == "cyberpop"
    policy = _select(domain, "psytrance")

    assert policy.intro_primer is None and policy.intro_verse_label is None
    assert policy.required_fields == (
        "verse_1", "chorus", "verse_2", "bridge", "drop", "solo", "outro",
    )
    intro = policy.rule("intro")
    drop = policy.rule("drop")
    solo = policy.rule("solo")
    breakdown = policy.rule("breakdown")
    assert intro is not None and drop is not None and solo is not None and breakdown is not None
    assert intro.cues == ("Psychedelic Synth Rise",)
    assert drop.content == "instrumental"
    assert drop.cues == ("Psytrance Bass Drop",)
    assert solo.cues == ("Psychedelic Guitar Solo",)
    assert breakdown.content == "instrumental"
    assert breakdown.required is False
    assert "Filter Sweep" in policy.prompt_guidance()


def test_psytrance_profile_formats_instrumental_cues(
    domain: ReiDomainKnowledge, concept: SongConcept,
) -> None:
    _select(domain, "psytrance")
    lyrics = Lyrics(
        verse_1="The horizon bends", chorus="WE FOLLOW THE SPIRAL",
        verse_2="The pulse returns", bridge="The walls dissolve",
        evidence_ids=[], intro="[Psychedelic Synth Rise]", drop="[Psytrance Bass Drop]",
        solo="[Psychedelic Guitar Solo]", outro="The dawn comes alive",
    )

    result = assemble_suno_prompt(concept, lyrics, domain)

    for cue in ("Psychedelic Synth Rise", "Psytrance Bass Drop", "Psychedelic Guitar Solo"):
        assert result.lyrics.count(f"[{cue}]") == 1
    assert result.metadata["stage_cue_profile"] == "psytrance"


def test_progressive_psytrance_profile_uses_gradual_build_without_guitar_solo(
    domain: ReiDomainKnowledge,
) -> None:
    policy = _select(domain, "progressive_psytrance")

    assert policy.required_fields == (
        "intro", "verse_1", "chorus", "verse_2", "bridge", "breakdown", "drop", "solo", "outro",
    )
    intro = policy.rule("intro")
    drop = policy.rule("drop")
    breakdown = policy.rule("breakdown")
    assert intro is not None and drop is not None and breakdown is not None
    assert intro.required is True
    assert intro.cues == ("Progressive Psytrance Intro", "Extended Instrumental Intro")
    assert drop.content == "instrumental"
    assert drop.cues == ("Progressive Psytrance Drop",)
    assert breakdown.required is True
    assert breakdown.cues == ("Progressive Breakdown", "Gradual Filter Rise")
    solo = policy.rule("solo")
    assert solo is not None and solo.content == "instrumental"
    assert solo.cues == ("Evolving Synth Passage", "Extended Instrumental Passage")
    assert "Long-Form Build" in policy.prompt_guidance()


def test_progressive_psytrance_profile_formats_progressive_cues(
    domain: ReiDomainKnowledge, concept: SongConcept,
) -> None:
    _select(domain, "progressive_psytrance")
    lyrics = Lyrics(
        verse_1="The horizon opens", chorus="WE FOLLOW THE SLOWING LIGHT",
        verse_2="The pulse unfolds", bridge="The layers rise",
        evidence_ids=[], intro="[Progressive Psytrance Intro]",
        drop="[Progressive Psytrance Drop]", breakdown="[Progressive Breakdown]",
        solo="[Evolving Synth Passage]", outro="The dawn arrives",
    )

    result = assemble_suno_prompt(concept, lyrics, domain)

    for cue in ("Progressive Psytrance Intro", "Extended Instrumental Intro", "Progressive Psytrance Drop",
                "Progressive Breakdown", "Gradual Filter Rise", "Evolving Synth Passage",
                "Extended Instrumental Passage", "Long Fade Out"):
        assert result.lyrics.count(f"[{cue}]") == 1
    assert result.lyrics.index("[Breakdown]") < result.lyrics.index("[Drop]") < result.lyrics.index("[Solo]")
    assert result.metadata["stage_cue_profile"] == "progressive_psytrance"


@pytest.mark.parametrize(
    "genre_tag",
    ["progressive psytrance", "progressive-psytrance", "progressive psy-trance"],
)
def test_progressive_psytrance_tags_select_progressive_template_and_production(
    domain: ReiDomainKnowledge,
    concept: SongConcept,
    genre_tag: str,
) -> None:
    concept.genre_tags = [genre_tag]

    template = _select_suno_template_key(concept)
    tags = _build_rich_suno_tags(concept, domain, template)
    techniques = _select_genre_techniques(concept, domain)

    assert template == "progressive_psytrance_template"
    assert "progressive psytrance" in tags.lower()
    assert any("rolling offbeat bassline" in phrase.lower() for phrase in techniques)
    assert not any("guitar" in phrase.lower() for phrase in techniques)


def test_jungle_dnb_profile_has_breakbeat_drop_and_optional_breakdown(
    domain: ReiDomainKnowledge,
) -> None:
    assert domain.lyrical_structure["stage_cues"]["active_profile"] == "cyberpop"
    policy = _select(domain, "jungle_dnb")

    assert policy.required_fields == (
        "intro", "verse_1", "chorus", "verse_2", "bridge", "drop", "outro",
    )
    intro = policy.rule("intro")
    drop = policy.rule("drop")
    breakdown = policy.rule("breakdown")
    assert intro is not None and drop is not None and breakdown is not None
    assert intro.required is True
    assert intro.cues == ("Jungle Breakbeat Intro",)
    assert drop.content == "instrumental"
    assert drop.cues == ("Jungle Breakbeat Drop",)
    assert breakdown.content == "instrumental"
    assert breakdown.required is False
    assert "Amen Break Fill" in policy.prompt_guidance()


@pytest.mark.parametrize(
    ("name", "intro"),
    [("jungle_dnb", "[Jungle Breakbeat Intro]"), ("jungle_ragga", "The sound wakes up the yard")],
)
def test_jungle_intro_is_required_in_prompt_and_draft(
    domain: ReiDomainKnowledge, name: str, intro: str,
) -> None:
    policy = _select(domain, name)
    draft = dict(_draft(), bridge="The rhythm finds its way", drop="[Bass Drop]\nThe speakers shake")

    assert "intro (required)" in policy.prompt_guidance()
    assert missing_required_sections(draft, policy) == ["intro"]
    draft["intro"] = "[Intro]"
    assert missing_required_sections(draft, policy) == ["intro"]
    draft["intro"] = intro
    assert missing_required_sections(draft, policy) == []


def test_jungle_dnb_profile_formats_breakbeat_stage_cues(
    domain: ReiDomainKnowledge, concept: SongConcept, monkeypatch: pytest.MonkeyPatch,
) -> None:
    _select(domain, "jungle_dnb")
    monkeypatch.setenv("REI_JAPANESE_LYRIC_PROBABILITY", "0")
    lyrics = Lyrics(
        verse_1="The night begins to move", chorus="WE RIDE THE BREAK",
        verse_2="The bassline bends", bridge="The rhythm splits in two",
        evidence_ids=[], intro="[Jungle Breakbeat Intro]",
        drop="[Jungle Breakbeat Drop]", breakdown="[Half-Time Breakdown]",
        outro="The drums fade into dawn",
    )

    result = assemble_suno_prompt(concept, lyrics, domain)

    for cue in ("Jungle Breakbeat Intro", "Jungle Breakbeat Drop", "Half-Time Breakdown"):
        assert result.lyrics.count(f"[{cue}]") == 1
    assert result.metadata["stage_cue_profile"] == "jungle_dnb"


@pytest.mark.parametrize("genre_tag", ["jungle", "dnb", "drum and bass", "drum & bass"])
def test_jungle_dnb_tags_use_the_matching_style_template_and_production(
    domain: ReiDomainKnowledge, concept: SongConcept, genre_tag: str,
) -> None:
    concept.genre_tags = [genre_tag]

    template = _select_suno_template_key(concept)
    tags = _build_rich_suno_tags(concept, domain, template)
    techniques = _select_genre_techniques(concept, domain)

    assert template == "jungle_dnb_template"
    assert "chopped Amen-style breakbeats" in tags
    assert "Amen-style" in tags
    assert any("Reese bass" in phrase for phrase in techniques)


@pytest.mark.parametrize(
    ("profile_name", "intro_cue", "solo_cue", "breakdown_cue", "optional_cue"),
    [
        (
            "psychedelic_rock", "Psychedelic Guitar Intro", "Psychedelic Guitar Solo",
            "Psychedelic Breakdown", "Feedback Swell",
        ),
        (
            "progressive_rock", "Progressive Instrumental Intro", "Progressive Instrumental Solo",
            "Metric Shift Breakdown", "Polyrhythmic Passage",
        ),
    ],
)
def test_rock_style_stage_profiles_add_their_cues_without_changing_default(
    domain: ReiDomainKnowledge,
    concept: SongConcept,
    profile_name: str,
    intro_cue: str,
    solo_cue: str,
    breakdown_cue: str,
    optional_cue: str,
) -> None:
    assert domain.lyrical_structure["stage_cues"]["active_profile"] == "cyberpop"
    _select(domain, profile_name)
    lyrics = Lyrics(
        verse_1="The horizon bends", chorus="WE FOLLOW THE SPIRAL",
        verse_2="The pulse returns", bridge="The walls dissolve",
        evidence_ids=[], intro=f"[{intro_cue}]", solo=f"[{solo_cue}]",
        breakdown=f"[{breakdown_cue}]", outro="The dawn comes alive",
    )

    result = assemble_suno_prompt(concept, lyrics, domain)

    for cue in (intro_cue, solo_cue, breakdown_cue):
        assert result.lyrics.count(f"[{cue}]") == 1
    assert optional_cue in load_stage_policy(domain.lyrical_structure).prompt_guidance()
    assert result.metadata["stage_cue_profile"] == profile_name


@pytest.mark.parametrize(
    ("genre_tag", "template", "descriptor"),
    [
        ("psychedelic rock", "psychedelic_rock_template", "fuzz guitar"),
        ("psychedelic-rock", "psychedelic_rock_template", "fuzz guitar"),
        ("psych-rock", "psychedelic_rock_template", "fuzz guitar"),
        ("progressive rock", "progressive_rock_template", "asymmetric meters"),
        ("progressive-rock", "progressive_rock_template", "asymmetric meters"),
        ("prog-rock", "progressive_rock_template", "asymmetric meters"),
    ],
)
def test_rock_genre_tags_select_the_matching_style_template_and_production(
    domain: ReiDomainKnowledge,
    concept: SongConcept,
    genre_tag: str,
    template: str,
    descriptor: str,
) -> None:
    concept.genre_tags = [genre_tag, "cyberpop"]

    selected_template = _select_suno_template_key(concept)
    tags = _build_rich_suno_tags(concept, domain, selected_template)
    techniques = _select_genre_techniques(concept, domain)

    assert selected_template == template
    assert descriptor in " ".join(techniques).lower()
    assert template.removesuffix("_template").replace("_", " ") in tags.lower()


def test_explicit_acoustic_profile_does_not_require_electronic_sections(domain: ReiDomainKnowledge) -> None:
    policy = _select(domain, "acoustic")
    assert missing_required_sections(_draft(), policy) == []
    assert policy.intro_primer is None and policy.intro_verse_label is None


def test_cyberpunk_assembly_uses_dark_production_cues(
    domain: ReiDomainKnowledge, concept: SongConcept,
) -> None:
    _select(domain, "cyberpunk")
    lyrics = _compose_profile_draft(domain, concept)
    result = assemble_suno_prompt(concept, lyrics, domain)
    for cue in ("Dark Synth Pulse", "Distorted Bass Drop", "Distorted Synth Solo", "Fade Out"):
        assert result.lyrics.count(f"[{cue}]") == 1
    assert "[Heavy Bass Drop]" not in result.lyrics
    assert result.metadata["stage_cue_profile"] == "cyberpunk"


@pytest.mark.parametrize("field", ["solo", "breakdown"])
def test_instrumental_cues_are_allowlisted_and_capped(
    domain: ReiDomainKnowledge, field: str,
) -> None:
    policy = _select(domain, "cyberpunk")
    rule = policy.rule(field)
    assert rule is not None
    cues = (*rule.cues, *policy.optional_cues)
    raw = f"[{rule.label}]\n" + "\n".join(f"[{cue}]" for cue in cues)
    raw += "\n[Blinking Lights]"

    normalized = normalize_profile_cues(raw, field, policy, strict=True)
    cues_out = [
        line.strip("[]")
        for line in normalized.splitlines()
        if line.startswith("[") and line.strip("[]").casefold() != rule.label.casefold()
    ]

    assert len(cues_out) <= 2
    assert set(cues_out).issubset(set(cues))
    assert "Blinking Lights" not in normalized


def test_sung_sections_reject_unconfigured_directions_but_keep_romaji(
    domain: ReiDomainKnowledge,
) -> None:
    policy = _select(domain, "cyberpunk")
    raw = "[Verse 1]\n星が光る [Blinking Lights] [hoshi ga hikaru]"

    normalized = normalize_profile_cues(raw, "verse_1", policy, strict=True)

    assert "[hoshi ga hikaru]" in normalized
    assert "[Blinking Lights]" not in normalized


def test_instrumental_section_rejects_more_than_two_required_cues(
    domain: ReiDomainKnowledge,
) -> None:
    profile = domain.lyrical_structure["stage_cues"]["profiles"]["cyberpunk"]
    profile["sections"]["breakdown"]["cues"] = [
        "Glitch Breakdown", "Static Burst", "Silence",
    ]

    with pytest.raises(ValueError, match="at most two required cues"):
        load_stage_policy(domain.lyrical_structure)


def test_cyberpunk_arrangement_guides_landmarks_and_bilingual_spacing(
    domain: ReiDomainKnowledge, concept: SongConcept,
) -> None:
    policy = _select(domain, "cyberpunk")
    concept.theme = "A courier crosses the Arc de Triomphe during a blackout"
    concept.narrative_arc = "The courier carries a message through the darkened city"

    system, user = build_lyric_prompts(
        concept, _loaders.load_rei_persona(), domain, None,
        lyric_language="bilingual", generation_language="bilingual",
        translate_mode=False, japanese_target_percent=30,
    )
    arrangement = policy.style.arrangement

    for guidance in (
        "keep the Drop's bass cue on its own line, separate from sung lyrics",
        "keep the instrumental Solo free of lyric clutter",
        "select only a few optional accents",
        "each language natural breathing room and its own line",
        "complementary story or emotional beats rather than repeating every thought",
        "Retain theme-provided landmarks, proper names and concrete local details accurately",
        "avoid literal loanword artifacts and stiff or mismatched polite register",
    ):
        assert guidance in arrangement
    assert arrangement in system
    assert "Romaji" not in arrangement
    assert "Use standard Hepburn-style Romaji" not in system + user
    assert "If adding a cue" not in system + user
    assert "Arc de Triomphe" in user


def test_cyberpunk_bilingual_assembly_retains_landmark_and_romaji_format(
    domain: ReiDomainKnowledge, concept: SongConcept,
) -> None:
    _select(domain, "cyberpunk")
    concept.lyric_language = "bilingual"
    concept.bilingual_language = "japanese"
    lyrics = Lyrics(
        evidence_ids=[],
        intro="[Dark Synth Pulse]\n(Ahh ahh ahh)\nThe blackout swallows the avenue",
        verse_1="We guard the Arc de Triomphe\n雨の街に灯りが滲む\n[ame no machi ni akari ga nijimu]",
        chorus="WE CARRY THE DAWN THROUGH THE STATIC\nTHE OLD STONE HOLDS ITS BREATH",
        verse_2="A courier slips past the silent gates\nMorning stains the rooftops blue",
        bridge="No signal tells us where to turn\nThe message warms beneath my coat",
        drop="[Distorted Bass Drop]\nThe sleeping avenue shakes awake",
        solo="[Distorted Synth Solo]",
        outro="The Arc de Triomphe catches the first light",
    )

    result = assemble_suno_prompt(concept, lyrics, domain)

    assert "We guard the Arc de Triomphe" in result.lyrics
    assert "雨の街に灯りが滲む\n[ame no machi ni akari ga nijimu]" in result.lyrics
    assert "THE OLD STONE HOLDS ITS BREATH" in result.lyrics
    assert "The Arc de Triomphe catches the first light" in result.lyrics
    assert "(Ahh ahh ahh)" in result.lyrics


def test_custom_required_section_changes_gate_and_feedback(domain: ReiDomainKnowledge) -> None:
    settings = domain.lyrical_structure["stage_cues"]["profiles"]["acoustic"]
    settings["sections"]["bridge"]["required"] = True
    settings["sections"]["bridge"]["label"] = "Middle Eight"
    policy = _select(domain, "acoustic")
    assert missing_required_sections(_draft(), policy) == ["bridge"]
    assert "[Middle Eight]" in missing_sections_feedback(["bridge"], policy)


def test_instrumental_and_sung_requirements_are_distinct(domain: ReiDomainKnowledge) -> None:
    policy = _select(domain, "ambient")
    draft = {
        "intro": "[Intro]\n[Atmospheric Pads]", "verse_1": "A breath of daylight",
        "breakdown": "[Interlude]\n[Ambient Interlude]", "outro": "[Outro]\n[Fade Out]",
    }
    assert missing_required_sections(draft, policy) == []
    draft["verse_1"] = "[Verse 1]\n[Atmospheric Pads]"
    assert missing_required_sections(draft, policy) == ["verse_1"]


@pytest.mark.parametrize("name", ["acoustic", "hip_hop", "ambient"])
def test_assembly_never_adds_disabled_drop_or_primer(
    domain: ReiDomainKnowledge, concept: SongConcept, name: str,
) -> None:
    policy = _select(domain, name)
    lyrics = _compose_profile_draft(domain, concept)
    result = assemble_suno_prompt(concept, lyrics, domain)
    assert "[Heavy Bass Drop]" not in result.lyrics
    assert "[Instrumental Build]" not in result.lyrics
    assert "(Ahh ahh ahh)" not in result.lyrics
    assert "[Intro Verse]" not in result.lyrics
    assert result.metadata["stage_cue_profile"] == name
    assert result.metadata["has_drop"] is False
    assert missing_required_sections(vars(lyrics), policy) == []


def test_configured_cues_and_primer_are_inserted_exactly_once(
    domain: ReiDomainKnowledge, concept: SongConcept,
) -> None:
    settings = domain.lyrical_structure["stage_cues"]["profiles"]["cyberpop"]
    settings["intro_primer"] = "(Yeah yeah)"
    settings["intro_verse_label"] = "Opening Verse"
    settings["sections"]["drop"]["label"] = "Dance Break"
    settings["sections"]["drop"]["cues"] = ["Drum Break"]
    policy = load_stage_policy(domain.lyrical_structure)
    lyrics = Lyrics(
        verse_1="The room wakes", chorus="WE OPEN EVERY DOOR",
        verse_2="She lets the daylight in", bridge="The clouds unravel", evidence_ids=[],
        intro="(Ahh ahh ahh)\nThe floorboards shimmer",
        drop="[Dance Break]\n[Drum Break] We step outside\n[Drum Break]",
    )
    result = assemble_suno_prompt(concept, lyrics, domain)
    assert result.lyrics.startswith("[Instrumental Build]\n(Yeah yeah)")
    assert "[Opening Verse]\nThe floorboards shimmer" in result.lyrics
    assert "[Dance Break]\n[Drum Break]\nWe step outside" in result.lyrics
    assert result.lyrics.count("[Drum Break]") == 1
    assert "(Ahh ahh ahh)" not in result.lyrics
    assert "[Heavy Bass Drop]" not in result.lyrics
    assert ensure_suno_quality(result.lyrics, policy) == result.lyrics


def test_configured_cue_is_not_rewritten_as_japanese_pronunciation(
    domain: ReiDomainKnowledge, concept: SongConcept,
) -> None:
    settings = domain.lyrical_structure["stage_cues"]["profiles"]["cyberpop"]
    settings["sections"]["drop"]["cues"] = ["Soft Drum Entrance"]
    concept.lyric_language = "bilingual"
    lyrics = Lyrics(
        verse_1="Morning comes", chorus="The light returns",
        verse_2="A window opens", bridge="The night recedes", evidence_ids=[],
        intro="Light the candle", drop="光の海\n[Soft Drum Entrance]",
    )
    result = assemble_suno_prompt(concept, lyrics, domain)
    assert "[Soft Drum Entrance]\n光の海\n[hikari no umi]" in result.lyrics


def test_custom_header_freeform_normalization_is_idempotent(domain: ReiDomainKnowledge) -> None:
    policy = _select(domain, "hip_hop")
    source = "Title: Candle\n[Verse 1]\nThe room wakes\n[Hook]\nFind the daylight\nStyle Tags: hip hop"
    result = _normalize_freeform_suno_reply(source, policy)
    assert "[Hook]\nFind the daylight" in result
    assert "[Chorus]" not in result
    assert result.startswith("Title: Candle\n") and result.endswith("Style Tags: hip hop")
    assert _normalize_freeform_suno_reply(result, policy) == result


def test_freeform_hook_without_verses_keeps_custom_heading(domain: ReiDomainKnowledge) -> None:
    policy = _select(domain, "hip_hop")
    result = _normalize_freeform_suno_reply("[Hook]\nFind the daylight", policy)
    assert result == "[Hook]\nFind the daylight"


def test_primer_inside_intro_verse_is_not_duplicated() -> None:
    result = ensure_suno_quality(
        "[Intro Verse]\n(Ahh ahh ahh)\nThe room wakes\n[Verse 1]\nWindows open"
    )
    assert result.count("(Ahh ahh ahh)") == 1
    assert ensure_suno_quality(result) == result


def test_explicit_null_policy_is_invalid() -> None:
    with pytest.raises(ValueError, match="stage_cues"):
        load_stage_policy({"stage_cues": None})


def test_solo_palette_uses_selected_heading_and_respects_disabled_solos(domain: ReiDomainKnowledge) -> None:
    settings = domain.lyrical_structure["stage_cues"]["profiles"]["rock"]
    settings["sections"]["solo"]["label"] = "Instrumental Feature"
    _select(domain, "rock")
    guidance = build_solo_style_guidance(domain.lyrical_structure)
    assert "beneath [Instrumental Feature]" in guidance and "beneath [Solo]" not in guidance
    _select(domain, "hip_hop")
    assert build_solo_style_guidance(domain.lyrical_structure) == ""


def test_prompt_tracks_active_profile_not_song_genre(
    domain: ReiDomainKnowledge, concept: SongConcept,
) -> None:
    _select(domain, "acoustic")
    system, user = build_lyric_prompts(
        concept, _loaders.load_rei_persona(), domain, None,
        lyric_language="english", generation_language="english",
        translate_mode=False, japanese_target_percent=0,
    )
    assert "Stage-cue profile: acoustic" in user
    assert "bridge (optional)" in user and "outro (required)" in user
    assert "[Heavy Bass Drop]" not in system + user
    assert '"drop":' not in user
    assert "No mandatory intro vocalization primer." in user


def test_composition_accepts_missing_disabled_and_optional_sections(
    domain: ReiDomainKnowledge, concept: SongConcept,
) -> None:
    _select(domain, "acoustic")
    ollama = MagicMock()
    ollama._chat.return_value = json.dumps(_draft())
    lyrics = compose_lyrics(concept, _loaders.load_rei_persona(), domain, ollama=ollama)
    assert ollama._chat.call_count == 1
    assert lyrics.bridge == "" and not lyrics.drop and not lyrics.solo
    assert "Rain taps" in lyrics.verse_1


def test_retry_feedback_uses_selected_cues_without_framing_fallback(
    domain: ReiDomainKnowledge, concept: SongConcept,
) -> None:
    _select(domain, "ambient")
    ollama = MagicMock()
    ollama._chat.return_value = json.dumps({"verse_1": _draft()["verse_1"]})
    with pytest.raises(RuntimeError, match="Missing required fields"):
        compose_lyrics(concept, _loaders.load_rei_persona(), domain, ollama=ollama)
    assert ollama._chat.call_count == 5
    assert "[Ambient Interlude]" in ollama._chat.call_args_list[1].args[1]


@pytest.mark.parametrize("name", ["acoustic", "rock", "hip_hop", "ambient"])
def test_malformed_model_output_fails_in_every_profile(
    domain: ReiDomainKnowledge, concept: SongConcept, name: str,
) -> None:
    _select(domain, name)
    ollama = MagicMock()
    ollama._chat.return_value = "not valid json"
    with pytest.raises(RuntimeError, match="after 5 attempts"):
        compose_lyrics(concept, _loaders.load_rei_persona(), domain, ollama=ollama)
    assert ollama._chat.call_count == 5


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("label", "[Verse 1]"), ("label", ""), ("label", "Chorus"),
        ("required", "yes"), ("content", "maybe"), ("content", []),
        ("cues", "Guitar Solo"), ("cues", ["[Guitar Solo]"]),
        ("cues", ["Echo", "echo"]), ("cues", ["Chorus"]),
    ],
)
def test_invalid_section_settings_fail_fast(
    domain: ReiDomainKnowledge, key: str, value: Any,
) -> None:
    domain.lyrical_structure["stage_cues"]["profiles"]["cyberpop"]["sections"]["verse_1"][key] = value
    with pytest.raises(ValueError):
        load_stage_policy(domain.lyrical_structure)


@pytest.mark.parametrize(
    "change",
    [
        {"active_profile": "missing"}, {"profiles": []}, {"profiles": {}},
        {"profiles": {"broken": {"sections": {"verse_3": {}}}}},
        {"profiles": {"broken": {"sections": {}}}},
    ],
)
def test_invalid_policy_settings_fail_fast(domain: ReiDomainKnowledge, change: dict[str, Any]) -> None:
    domain.lyrical_structure["stage_cues"].update(change)
    with pytest.raises(ValueError):
        load_stage_policy(domain.lyrical_structure)


def test_invalid_intro_primer_is_rejected_by_loader(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    data = json.loads(Path("data/avatar/rei_toei_domain_knowledge.json").read_text())
    data["lyrical_structure"]["stage_cues"]["profiles"]["cyberpop"]["intro_primer"] = "[Ahh]"
    path = tmp_path / "knowledge.json"
    path.write_text(json.dumps(data))
    monkeypatch.setattr(_loaders, "ReiToeiConfig", lambda: SimpleNamespace(domain_knowledge_path=path))
    with pytest.raises(ValueError, match="intro_primer"):
        _loaders.load_rei_domain_knowledge()
