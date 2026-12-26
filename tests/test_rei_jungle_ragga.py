"""Oldskool ragga profile, Patois ad-libs, and Suno exclusions."""

import asyncio
import copy
import json
from unittest.mock import MagicMock

import pytest

from services.rei_toei._config import ReiToeiConfig
from services.rei_toei._loaders import load_rei_domain_knowledge, load_rei_persona
from services.rei_toei._models import Lyrics, LyricCompositionError, SongConcept, Theme
from services.rei_toei._patois import repair_patois_draft, validate_patois_text
from services.rei_toei._patois_quality import review_patois_quality
from services.rei_toei._stage_policy import load_stage_policy
from services.rei_toei._suno_pipeline import assemble_suno_prompt, compose_lyrics
from services.rei_toei._suno_submission import submit_to_suno


@pytest.fixture
def ragga(monkeypatch: pytest.MonkeyPatch):
    async def inline_to_thread(func, /, *args, **kwargs):
        """Avoid executor lifecycle waits in these mocked request tests."""
        return func(*args, **kwargs)

    monkeypatch.setattr(asyncio, "to_thread", inline_to_thread)
    monkeypatch.setattr("services.rei_toei._patois_quality.review_patois_quality", lambda *args: None)
    monkeypatch.setenv("REI_LYRIC_LANGUAGE", "bilingual")
    monkeypatch.setenv("REI_BILINGUAL_LANGUAGE", "patois")
    monkeypatch.setenv("REI_PATOIS_LYRIC_PROBABILITY", "0.25")
    domain = copy.deepcopy(load_rei_domain_knowledge())
    domain.lyrical_structure["stage_cues"]["active_profile"] = "jungle_ragga"
    concept = SongConcept(
        song_id="ragga", title="Yard Signal", theme="a community sound system",
        mood="hopeful", bpm=174, genre_tags=[], narrative_arc="Neighbours repair a sound system",
        evidence_ids=[], generated_at="2026-12-14",
        lyric_language="bilingual", bilingual_language="patois",
    )
    return domain, concept


def _draft() -> dict[str, str]:
    return {
        "intro": "[Dub Siren]\n[Vinyl Crackle]\n(Booyaka! Booyaka! Selector!)\nThe yard wakes to a distant sound",
        "verse_1": "We carry speakers through the yard\nThe rain is falling on the roof",
        "chorus": "Let the whole block shine tonight\nWe bring the broken sound to life",
        "verse_2": "The neighbours open every door\nThe cables stretch across the floor",
        "bridge": "One broken wire cannot divide us\nWe mend the circuit with our hands",
        "drop": "[Chopped Amen Break]\n[808 Sub Bass]\nThe speakers shake the crowded yard\n(Brrrrap!)\n(Pull up! Pull up!)",
        "outro": "The last bass note fades away\nMorning finds us standing together",
    }


def test_ragga_patois_draft_revoice_and_format_preserve_adlibs(
    ragga, monkeypatch: pytest.MonkeyPatch,
) -> None:
    domain, concept = ragga
    def select_lines(population: range, count: int) -> list[int]:
        assert count == 3
        return [0, 1, 9]

    monkeypatch.setattr("services.rei_toei._patois.random.sample", select_lines)
    model = MagicMock()
    draft = _draft()
    draft["intro"] = "[Tape Echo]\n[Reverb-heavy Jamaican MC Toasting]\n" + draft["intro"].split("\n", 2)[2]
    draft["intro"] = draft["intro"].replace("The yard wakes", "[Chant] The yard wakes")
    draft["drop"] += "\n[Gunshot Rimshot]"

    def respond(system: str, user: str, **kwargs: object) -> str:
        if "Rewrite these lines:" not in user:
            assert "sound-system ad-libs may appear in parentheses" in system
            assert "required vocal Intro theme-led" in system
            assert "avoid malformed phrases such as 'fii thrilling'" in system.lower()
            assert "[reverb-heavy jamaican mc toasting]" in system.lower()
            assert "[gunshot rimshot]" in system.lower()
            assert "do not use [chant]" in system.lower()
            return json.dumps(draft)
        schema = kwargs["format"]
        assert isinstance(schema, dict)
        assert schema["required"] == ["line_0", "line_1", "line_9"]
        assert "Booyaka!" not in user.split("Rewrite these lines:", 1)[1]
        return json.dumps({key: f"Wi carry de sound wit bass an move through da yard {index}"
                           for index, key in enumerate(schema["required"])})

    model._chat.side_effect = respond
    lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=model)
    prompt = assemble_suno_prompt(concept, lyrics, domain)

    assert "(Booyaka! Booyaka! Selector!)" in prompt.lyrics
    assert "(Brrrrap!)" in prompt.lyrics
    assert "(Pull up! Pull up!)" in prompt.lyrics
    assert "[Intro]" in prompt.lyrics and "[Drop]" in prompt.lyrics
    intro = prompt.lyrics.split("[Verse 1]", 1)[0]
    assert "[Tape Echo]" in intro
    assert "[MC Toasting]" in intro
    assert "[Chant]" not in prompt.lyrics
    assert "[Reverb-heavy Jamaican MC Toasting]" in intro
    assert "[Gunshot Rimshot]" in prompt.lyrics
    assert "[Dub Siren]" not in intro and "[Vinyl Crackle]" not in intro
    assert "Wi carry di sound wid bass an' move through di yard 0" in intro
    assert "Wi carry di sound wid bass an' move through di yard 2" in prompt.lyrics.split("[Drop]")[1]
    assert "chant" not in prompt.suno_prompt.casefold()
    assert "ragga jungle" in prompt.suno_prompt.lower()
    assert "chopped amen break" in prompt.suno_prompt.lower()
    assert "174 bpm" in prompt.suno_prompt.lower()
    assert "ragga toasting" in prompt.suno_prompt.lower()
    assert "offbeat guitar" in prompt.suno_prompt.lower()
    assert "gritty reese bass" in prompt.suno_prompt.lower()
    assert "male" not in prompt.suno_prompt.lower()
    assert prompt.metadata["negative_tags"] == "modern EDM, clean pop vocals, neurofunk, liquid dnb, future bass"
    assert prompt.metadata["stage_cue_profile"] == "jungle_ragga"
    assert ReiToeiConfig().patois_probability_for("bilingual", "patois", "jungle_ragga") == 0.25


def test_ragga_concept_uses_174_and_stays_within_176(ragga, monkeypatch: pytest.MonkeyPatch) -> None:
    from services.rei_toei._suno_concept import generate_song_concept

    domain, _ = ragga
    model = MagicMock()
    model._chat.return_value = "{}"
    concept = generate_song_concept(Theme("yard", "sound system", [], [], 1, 1), load_rei_persona(), domain, ollama=model)
    assert concept.bpm == 174
    assert concept.genre_tags == ["ragga jungle"]
    monkeypatch.setenv("REI_PATOIS_LYRIC_PROBABILITY", "0")
    model._chat.return_value = json.dumps(_draft())
    lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=model)
    concept.bpm = 200
    prompt = assemble_suno_prompt(concept, lyrics, domain)
    assert prompt.metadata["bpm"] == 176


def test_ragga_style_keeps_requested_sounds_with_each_delivery(ragga) -> None:
    from services.rei_toei._suno_tags import _build_rich_suno_tags

    domain, concept = ragga
    style = load_stage_policy(domain.lyrical_structure).style
    for delivery in ("", style.dense_delivery or "", style.sparse_delivery or ""):
        tags = _build_rich_suno_tags(concept, domain, "jungle_ragga_template", delivery, style).lower()
        assert len(tags) <= 220
        for sound in (
            "174 bpm", "ragga jungle", "toasting", "fast chatter", "vocal stabs",
            "chopped amen break", "offbeat guitar", "dub siren",
            "gritty reese bass", "sub drone", "rising filter",
        ):
            assert sound in tags
        assert "male" not in tags


def test_amen_breaks_cue_alias_passes_validation_and_is_canonicalized(ragga) -> None:
    domain, concept = ragga
    draft = _draft()
    draft["drop"] = "[Amen Breaks]\nThe speakers shake the crowded yard"

    prompt = assemble_suno_prompt(concept, Lyrics(evidence_ids=[], **draft), domain)

    assert "[Amen Break Fill]" in prompt.lyrics
    assert "[Amen Breaks]" not in prompt.lyrics


@pytest.mark.parametrize("cue", ["[Chopped Amen Break]", "Chopped Amen Break"])
def test_legacy_chopped_amen_break_is_valid_and_not_duplicated(ragga, cue: str) -> None:
    domain, concept = ragga
    policy = load_stage_policy(domain.lyrical_structure)
    for field in ("drop", "outro"):
        draft = _draft()
        draft[field] = f"{cue}\nThe speakers shake the crowded yard"
        validate_patois_text(draft[field], policy)

        prompt = assemble_suno_prompt(concept, Lyrics(evidence_ids=[], **draft), domain)
        section = prompt.lyrics.split(f"[{field.title()}]", 1)[1]
        if field == "drop":
            section = section.split("[Outro]", 1)[0]

        assert section.count("[Chopped Amen Break Fill]") == 1
        assert "[Chopped Amen Break]" not in prompt.lyrics
        assert "The speakers shake the crowded yard" in section


def test_new_ragga_cues_survive_composition_and_assembly(
    ragga, monkeypatch: pytest.MonkeyPatch,
) -> None:
    domain, concept = ragga
    monkeypatch.setenv("REI_PATOIS_LYRIC_PROBABILITY", "0")
    draft = _draft()
    draft["intro"] = "Deep Sub Bass Drone\n[Reggae Offbeat Guitar]\nThe yard wakes to a distant sound"
    draft["pre_chorus"] = "[Rapid Snare Roll]\nRising Synth Filter\nWe raise the signal"
    draft["drop"] += "\n[Rolling Jungle Breaks]\n[Rhythmic MC Chatter]"
    draft["outro"] += "\nSub Bass Echo"
    model = MagicMock()
    model._chat.return_value = json.dumps(draft)

    lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=model)
    prompt = assemble_suno_prompt(concept, lyrics, domain)

    for cue in (
        "Deep Sub Bass Drone", "Reggae Offbeat Guitar", "Rapid Snare Roll",
        "Rising Synth Filter", "Rolling Jungle Breaks", "Rhythmic MC Chatter",
        "Sub Bass Echo",
    ):
        assert f"[{cue}]" in prompt.lyrics
    assert "The yard wakes to a distant sound" in prompt.lyrics
    assert model._chat.call_count == 1


@pytest.mark.parametrize(("bare_cue", "canonical"), [
    ("Chopped Amen Break Fill", "Chopped Amen Break Fill"),
    ("Amen break crash", "Amen Break Crash"),
])
def test_bare_amen_break_is_an_outro_cue_not_a_sung_line(
    ragga, monkeypatch: pytest.MonkeyPatch, bare_cue: str, canonical: str,
) -> None:
    domain, concept = ragga
    monkeypatch.setenv("REI_PATOIS_LYRIC_PROBABILITY", "0")
    draft = _draft()
    sung_line = f"We dance as the {bare_cue.lower()} rolls on"
    draft["outro"] = f"{bare_cue}\n{sung_line}"
    model = MagicMock()
    model._chat.return_value = json.dumps(draft)

    lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=model)
    assert lyrics.outro == f"[{canonical}]\n{sung_line}"

    for source in (lyrics, Lyrics(evidence_ids=[], **draft)):
        prompt = assemble_suno_prompt(concept, source, domain)
        assert f"[Outro]\n[{canonical}]\n{sung_line}" in prompt.lyrics


def test_ragga_intro_can_contain_only_short_adlibs(ragga, monkeypatch: pytest.MonkeyPatch) -> None:
    domain, concept = ragga
    monkeypatch.setenv("REI_PATOIS_LYRIC_PROBABILITY", "0")
    draft = _draft()
    draft["intro"] = "(Booyaka!)\n(Pull up! Pull up!)"
    model = MagicMock()
    model._chat.return_value = json.dumps(draft)

    lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=model)
    prompt = assemble_suno_prompt(concept, lyrics, domain)

    intro = prompt.lyrics.split("[Verse 1]", 1)[0]
    assert intro.strip() == "[Intro]\n(Booyaka!)\n(Pull up! Pull up!)"


def test_patois_bare_vocalization_survives_composition_and_assembly(
    ragga, monkeypatch: pytest.MonkeyPatch,
) -> None:
    domain, concept = ragga
    monkeypatch.setenv("REI_PATOIS_LYRIC_PROBABILITY", "0")
    draft = _draft()
    draft["intro"] = "Oh\n(Booyaka!)\nThe yard wakes to a distant sound"
    model = MagicMock()
    model._chat.return_value = json.dumps(draft)

    lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=model)
    prompt = assemble_suno_prompt(concept, lyrics, domain)

    assert lyrics.intro == draft["intro"]
    assert "[Intro]\nOh\n(Booyaka!)\nThe yard wakes to a distant sound" in prompt.lyrics
    assert model._chat.call_count == 1


@pytest.mark.parametrize("repair_succeeds", [True, False])
def test_post_cleanup_invalid_parenthetical_is_repaired_in_place(
    ragga, monkeypatch: pytest.MonkeyPatch, repair_succeeds: bool,
) -> None:
    from services.rei_toei import _suno_pipeline

    domain, concept = ragga
    monkeypatch.setenv("REI_PATOIS_LYRIC_PROBABILITY", "0")
    tidy = _suno_pipeline.tidy_song_sections

    def introduce_invalid_line(payload, policy, *, patois_mode=False):
        tidy(payload, policy, patois_mode=patois_mode)
        payload["verse_1"] += "\n(slowly increase the reverb)"

    monkeypatch.setattr(_suno_pipeline, "tidy_song_sections", introduce_invalid_line)
    model = MagicMock()
    model._chat.side_effect = [
        json.dumps(_draft()),
        *[json.dumps({"line_0": "A distant echo fills the yard" if repair_succeeds else "(slowly increase the reverb)"})] * 2,
    ]

    if not repair_succeeds:
        with pytest.raises(LyricCompositionError, match="Could not repair"):
            compose_lyrics(concept, load_rei_persona(), domain, ollama=model)
        assert model._chat.call_count == 3
        return

    lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=model)
    prompt = assemble_suno_prompt(concept, lyrics, domain)
    assert lyrics.verse_1 == _draft()["verse_1"] + "\nA distant echo fills the yard"
    assert "A distant echo fills the yard" in prompt.lyrics
    assert "(slowly increase the reverb)" not in prompt.lyrics
    assert model._chat.call_count == 2


@pytest.mark.parametrize("line", [
    "(Booyaka!)", "(Pull up, pull up, rewind!)", "(Brrrrap!)",
    "(Pull it up, selector... rewind!)",
])
def test_short_sound_system_adlibs_are_allowed_only_in_ragga(ragga, line: str) -> None:
    domain, _ = ragga
    policy = load_stage_policy(domain.lyrical_structure)
    validate_patois_text(line, policy)
    domain.lyrical_structure["stage_cues"]["active_profile"] = "jungle_dnb"
    with pytest.raises(ValueError, match="parenthetical"):
        validate_patois_text(line, load_stage_policy(domain.lyrical_structure))


@pytest.mark.parametrize("line", [
    "(Booyaka! Booyaka! Booyaka! Booyaka! Booyaka! Booyaka!)",
    "(slowly increase the reverb)", "Lyrics (Booyaka!)", "(Booyaka!) (Rewind!)",
])
def test_long_or_invalid_parentheticals_are_rejected(ragga, line: str) -> None:
    domain, _ = ragga
    with pytest.raises(ValueError, match="parenthetical"):
        validate_patois_text(line, load_stage_policy(domain.lyrical_structure))


def test_invalid_parenthetical_is_repaired_without_unwrapping_it(ragga) -> None:
    domain, concept = ragga
    policy = load_stage_policy(domain.lyrical_structure)
    draft = _draft()
    draft["intro"] += "\n(slowly increase the reverb)"
    model = MagicMock()
    model._chat.return_value = json.dumps({"line_0": "The echo travels through the yard"})

    repair_patois_draft(draft, policy, model, concept)

    assert "(Booyaka! Booyaka! Selector!)" in draft["intro"]
    assert "(slowly increase the reverb)" not in draft["intro"]
    assert "The echo travels through the yard" in draft["intro"]
    assert "slowly increase the reverb" in model._chat.call_args.args[1]


def test_ragga_exclusions_reach_suno_http_payload(ragga, monkeypatch: pytest.MonkeyPatch) -> None:
    from services.rei_toei import _suno_client

    domain, concept = ragga
    monkeypatch.setenv("REI_PATOIS_LYRIC_PROBABILITY", "0")

    model = MagicMock()
    model._chat.return_value = json.dumps(_draft())
    lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=model)
    prompt = assemble_suno_prompt(concept, lyrics, domain)
    request = MagicMock(return_value=(200, {"code": 200, "data": {"taskId": "task"}}))
    monkeypatch.setattr(_suno_client, "_request_json", request)

    task = asyncio.run(submit_to_suno(prompt, api_key="test-key"))

    assert task.id == "task"
    payload = request.call_args.args[3]
    assert payload["negativeTags"] == prompt.metadata["negative_tags"]
    assert payload["prompt"] == prompt.lyrics


def test_suno_blocked_word_from_theme_or_model_never_reaches_suno(
    ragga, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from dataclasses import asdict

    from services.rei_toei import _suno_client
    from services.rei_toei._suno_concept import generate_song_concept

    domain, _ = ragga
    monkeypatch.setenv("REI_PATOIS_LYRIC_PROBABILITY", "0")
    model = MagicMock()
    model._chat.return_value = "{}"
    concept = generate_song_concept(Theme("yard", "Skank Night", [], [], 1, 1), load_rei_persona(), domain, ollama=model)
    draft = _draft()
    draft["intro"] = "Reggae Guitar Skank\nThe yard wakes to a distant sound"
    draft["verse_1"] = "We skank inna di yard tonight\nThe rain is falling on the roof"
    model._chat.return_value = json.dumps(draft)
    lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=model)
    prompt = assemble_suno_prompt(concept, lyrics, domain)
    request = MagicMock(return_value=(200, {"code": 200, "data": {"taskId": "task"}}))
    monkeypatch.setattr(_suno_client, "_request_json", request)

    asyncio.run(submit_to_suno(prompt, api_key="test-key"))

    assert "[Reggae Offbeat Guitar]" in prompt.lyrics
    assert "We dance inna di yard tonight" in prompt.lyrics
    assert prompt.title == "Dance Night"
    assert "skank" not in json.dumps(asdict(prompt)).lower()
    assert "skank" not in json.dumps(request.call_args.args[3]).lower()


@pytest.mark.parametrize("preview_mode", [False, True])
@pytest.mark.parametrize("failure", ["invalid_review", "quality_repair", "spelling_repair"])
def test_patois_quality_gate_is_identical_in_preview_and_normal_generation(
    ragga, monkeypatch: pytest.MonkeyPatch, preview_mode: bool, failure: str,
) -> None:
    domain, concept = ragga
    monkeypatch.setattr("services.rei_toei._patois_quality.review_patois_quality", review_patois_quality)
    draft = _draft()
    model = MagicMock()
    if failure == "invalid_review":
        monkeypatch.setenv("REI_PATOIS_LYRIC_PROBABILITY", "0.25")
        monkeypatch.setattr("services.rei_toei._patois.random.sample", lambda population, k: [0, 1, 9])
        responses = [
            '{"line_0": "Di yard wake to di garbl", "line_1": "Wi carry di speakers", '
            '"line_9": "Di speakers shake di yard"}',
            '{"typos":["garbled"]}', '{"typos":["garbled"]}',
        ]
        message = "quality review"
    elif failure == "quality_repair":
        monkeypatch.setenv("REI_PATOIS_LYRIC_PROBABILITY", "0")
        draft["verse_1"] = "We carry speakers through the garbl\nThe rain is falling on the roof"
        responses = ['{"typos":["c1"]}'] + ['{"line_1": "We carry speakers through the garbl"}'] * 3
        message = "quality repair"
    else:
        monkeypatch.setenv("REI_PATOIS_LYRIC_PROBABILITY", "0")
        draft["verse_1"] = "Sillence breaks in the yard\nThe rain is falling on the roof"
        responses = ['{"line_0": "Sillence breaks in the yard"}'] * 3
        message = "spelling repair"
    model._chat.side_effect = [json.dumps(draft), *responses]

    with pytest.raises(LyricCompositionError, match=message):
        compose_lyrics(concept, load_rei_persona(), domain, ollama=model, preview=preview_mode)


@pytest.mark.parametrize("preview_mode", [False, True])
def test_patois_quality_gate_accepts_a_successful_review(
    ragga, monkeypatch: pytest.MonkeyPatch, preview_mode: bool,
) -> None:
    domain, concept = ragga
    monkeypatch.setattr("services.rei_toei._patois_quality.review_patois_quality", review_patois_quality)
    monkeypatch.setenv("REI_PATOIS_LYRIC_PROBABILITY", "0")
    model = MagicMock()
    draft = _draft()
    draft["verse_1"] = "We carry speakers through the yard\nDi soundbwoy watches the rain"
    model._chat.side_effect = [json.dumps(draft), '{"typos":[]}']

    lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=model, preview=preview_mode)

    assert "We carry speakers through the yard" in lyrics.verse_1
    assert "Di soundbwoy watches the rain" in lyrics.verse_1
    assert not lyrics.quality_warnings


def test_existing_quality_warning_survives_assembly_and_blocks_submission(
    ragga, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from services.rei_toei import _suno_submission

    domain, concept = ragga
    monkeypatch.setenv("REI_PATOIS_LYRIC_PROBABILITY", "0")

    model = MagicMock()
    model._chat.return_value = json.dumps(_draft())
    lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=model, preview=True)
    lyrics.quality_warnings.append("verse_1: Check the original line")
    prompt = assemble_suno_prompt(concept, lyrics, domain)
    submit = MagicMock()
    monkeypatch.setattr(_suno_submission, "generate_music_api", submit)

    assert prompt.metadata["patois_quality_warnings"] == lyrics.quality_warnings
    with pytest.raises(LyricCompositionError, match="unresolved"):
        asyncio.run(submit_to_suno(prompt, api_key="test-key"))
    submit.assert_not_called()


def test_suno_omits_exclusions_when_not_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    from services.rei_toei import _suno_client

    async def inline_to_thread(func, /, *args, **kwargs):
        return func(*args, **kwargs)

    monkeypatch.setattr(asyncio, "to_thread", inline_to_thread)
    request = MagicMock(return_value=(200, {"code": 200, "data": {"taskId": "task"}}))
    monkeypatch.setattr(_suno_client, "_request_json", request)
    asyncio.run(_suno_client.generate_music_api("Title", "style", "description", api_key="test-key"))
    assert "negativeTags" not in request.call_args.args[3]


def test_style_exclusions_reject_excessive_length(ragga) -> None:
    domain, _ = ragga
    domain.lyrical_structure["stage_cues"]["profiles"]["jungle_ragga"]["style"]["exclude_styles"] = "x" * 1001
    with pytest.raises(ValueError, match="exclude_styles.*1000"):
        load_stage_policy(domain.lyrical_structure)
