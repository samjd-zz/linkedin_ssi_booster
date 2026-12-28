"""Music-only Patois/English jungle generation, isolation and offline persistence."""

import asyncio
import copy
import json
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from services.rei_toei._config import ReiToeiConfig
from services.rei_toei._loaders import load_rei_domain_knowledge, load_rei_persona
from services.rei_toei._models import Lyrics, LyricCompositionError, ReiDomainKnowledge, SongConcept, Theme
from services.rei_toei._patois import format_patois_song
from services.rei_toei._stage_policy import load_stage_policy
from services.rei_toei._suno_pipeline import (
    assemble_suno_prompt, compose_lyrics, generate_song_concept, strip_jungle_dnb_patois,
)


def _draft() -> dict[str, str]:
    return {
        "intro": "[Jungle Breakbeat Intro]",
        "verse_1": "Rain taps against the window\nWe carry speakers through the yard",
        "pre_chorus": "The street begins to wake",
        "chorus": "LIFT THE ROOF TONIGHT\nLET THE WHOLE BLOCK SHINE\n[Chant] Bring the people closer",
        "verse_2": "The cables reach across the floor\nOur neighbours open every door",
        "bridge": "A broken wire will not divide us\nWe mend the circuit with our hands",
        "drop": "[Jungle Breakbeat Drop]",
        "breakdown": "[Half-Time Breakdown]",
        "outro": "The last bass note fades away\nMorning finds us standing together",
    }


PATOIS_LINES = [
    "Rain a knock pon di window",
    "Wi haul di speaker dem through di yard",
    "Di street a wake up now",
    "Lif up di roof tonight",
    "Mek di whole block shine",
    "Draw di people closer",
    "Di cable dem stretch cross di floor",
    "Wi neighbour dem fling open every door",
    "One bruk wire cyaan split wi apart",
    "Wi fix di circuit wid wi own hand",
    "Di las bass note a fade weh",
    "Mawnin find wi still a stand together",
]


@pytest.fixture(autouse=True)
def patois_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("services.rei_toei._patois_quality.review_patois_quality", lambda *args: None)
    monkeypatch.setenv("REI_LYRIC_LANGUAGE", "bilingual")
    monkeypatch.setenv("REI_BILINGUAL_LANGUAGE", "patois")
    monkeypatch.setenv("REI_ALLOW_PATOIS_JUNGLE_DNB", "true")
    monkeypatch.setenv("REI_JAPANESE_LYRIC_PROBABILITY", "0.25")
    monkeypatch.setenv("REI_SPANISH_LYRIC_PROBABILITY", "0.25")
    monkeypatch.delenv("REI_PATOIS_LYRIC_PROBABILITY", raising=False)


@pytest.fixture
def domain() -> ReiDomainKnowledge:
    knowledge = copy.deepcopy(load_rei_domain_knowledge())
    knowledge.lyrical_structure["stage_cues"]["active_profile"] = "jungle_dnb"
    return knowledge


def _concept() -> SongConcept:
    return SongConcept(
        "patois-test", "Circuit Yard", "a neighbourhood sound system", "hopeful", 170,
        ["jungle", "drum and bass"], "Neighbours repair a sound system together.",
        ["fact-1"], "2026-12-09", lyric_language="bilingual", bilingual_language="patois",
    )


def _model() -> MagicMock:
    model = MagicMock()

    def respond(system: str, user: str, **kwargs: object) -> str:
        if "Generate a song concept" in user:
            return json.dumps({
                "title": "Circuit Yard", "bpm": 170, "mood": "hopeful",
                "genre_tags": ["jungle", "drum and bass"],
                "narrative_arc": "Neighbours repair a sound system together.",
            })
        if "Rewrite these lines:" in user:
            schema = kwargs["format"]
            assert isinstance(schema, dict)
            return json.dumps({
                key: PATOIS_LINES[int(key.removeprefix("line_"))]
                for key in schema["required"]
            })
        return json.dumps(_draft())

    model._chat.side_effect = respond
    return model


@pytest.mark.parametrize("profile", ["jungle_dnb", "jungle_ragga"])
def test_direct_assembly_preserves_repaired_stage_cues(domain: ReiDomainKnowledge, profile: str) -> None:
    domain.lyrical_structure["stage_cues"]["active_profile"] = profile
    draft = _draft()
    draft["verse_1"] = "Chant: We carry sound through the yard\nPulse: The rhythm lifts us\nbis"
    if profile == "jungle_ragga":
        draft.update(intro="", drop="The bass rolls through the yard", breakdown="[Reggae Dub Chords]")

    prompt = assemble_suno_prompt(_concept(), Lyrics(evidence_ids=[], **draft), domain)

    assert "We carry sound through the yard" in prompt.lyrics
    assert "[Verse 1]\n[Repeat x2]" in prompt.lyrics
    assert "[Pulsing]\nThe rhythm lifts us" in prompt.lyrics


@pytest.mark.parametrize(
    ("field", "expected_start"),
    [
        ("intro", "[Intro]\n[Repeat x2]\nThe rhythm brings us together"),
        ("drop", "[Drop]\n[Repeat x2]\n[Chopped Amen Break Fill]\n[808 Sub Bass]"),
    ],
)
def test_whole_section_repeat_precedes_sung_lines_and_required_cues(
    domain: ReiDomainKnowledge, field: str, expected_start: str,
) -> None:
    domain.lyrical_structure["stage_cues"]["active_profile"] = "jungle_ragga"
    draft = _draft()
    draft.update(intro="", drop="The bass rolls through the yard", breakdown="[Reggae Dub Chords]")
    draft[field] = "The rhythm brings us together\nRepeat"

    prompt = assemble_suno_prompt(_concept(), Lyrics(evidence_ids=[], **draft), domain)

    assert expected_start in prompt.lyrics


@pytest.mark.parametrize("probability,count", [("0", 0), (None, 3), ("1", 12)])
def test_allocates_sung_lines_without_japanese_paths(
    probability: str | None, count: int, domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch,
) -> None:
    if probability is not None:
        monkeypatch.setenv("REI_PATOIS_LYRIC_PROBABILITY", probability)
    # Put the canonical sung chant among the selected slots for the default share.
    monkeypatch.setattr("services.rei_toei._patois.random.sample",
                        lambda population, k: [5, 8, 10] if k == 3 else list(population))
    model, concept = _model(), _concept()
    with ExitStack() as stack:
        for name in ("bracket_bare_romaji_lines", "_verify_and_correct_romaji_lines", "_backfill_missing_romaji_cues"):
            stack.enter_context(patch(f"services.rei_toei._suno_blocks.{name}",
                                      side_effect=AssertionError("Japanese processing is forbidden")))
        stack.enter_context(patch("services.rei_toei._suno_pipeline.apply_bilingual_hooks",
                                  side_effect=AssertionError("Japanese translation is forbidden")))
        stack.enter_context(patch("services.rei_toei._suno_sections._looks_like_romaji_cue",
                                  side_effect=AssertionError("Romaji inference is forbidden")))
        lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=model)
        prompt = assemble_suno_prompt(concept, lyrics, domain)

    rewrite_calls = [call for call in model._chat.call_args_list if "Rewrite these lines:" in call.args[1]]
    assert len(rewrite_calls) == (1 if count else 0)
    assert sum(len(call.kwargs["format"]["required"]) for call in rewrite_calls) == count
    assert sum(line in prompt.lyrics for line in PATOIS_LINES) == count
    assert (PATOIS_LINES[5] if count else "Bring the people closer") in prompt.lyrics
    assert "[MC Toasting]" not in prompt.lyrics
    assert prompt.metadata["bilingual_language"] == "patois"
    assert prompt.metadata["patois_lyric_probability"] == (float(probability) if probability else 0.25)
    assert prompt.metadata["stage_cue_profile"] == "jungle_dnb"
    assert 160 <= prompt.metadata["bpm"] <= 176
    assert len(prompt.lyrics) <= 5000
    assert len(prompt.suno_prompt) <= 220
    assert prompt.evidence_ids == ["fact-1"]
    draft_system = model._chat.call_args_list[0].args[0]
    assert "Use English only for this draft" in draft_system
    assert "Write every lyric line in natural English only" in draft_system
    assert "Put sung vocalizations like" not in draft_system
    assert "If a line should be Japanese" not in draft_system
    assert "blending Japanese and English" not in draft_system
    assert "Japanese lines MUST" not in draft_system
    for line in prompt.lyrics.splitlines():
        assert not line.startswith("[") or line.endswith("]")
    if count != 12:
        assert "Rain taps against the window" in prompt.lyrics
    if rewrite_calls:
        assert "chopped breakbeats" in rewrite_calls[0].args[0]
        assert "not language teaching" in rewrite_calls[0].args[0]
        assert "brief English code-switches are fine when natural" in rewrite_calls[0].args[0]
        assert "Full English music draft" not in rewrite_calls[0].args[1]


@pytest.mark.parametrize("probability", ["-0.1", "1.1", "nan", "inf", "nope", ""])
def test_invalid_probability_fails_at_configuration(probability: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REI_PATOIS_LYRIC_PROBABILITY", probability)
    with pytest.raises(ValueError, match="REI_PATOIS_LYRIC_PROBABILITY"):
        ReiToeiConfig().patois_probability_for("bilingual", "patois", "jungle_ragga")


@pytest.mark.parametrize("language", ["english", "japanese", "trilingual"])
def test_patois_requires_bilingual_mode(language: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REI_LYRIC_LANGUAGE", language)
    with pytest.raises(ValueError, match="requires REI_LYRIC_LANGUAGE=bilingual"):
        ReiToeiConfig().patois_probability_for(language, "patois", "jungle_ragga")


def test_jungle_dnb_defaults_to_en_jp_and_requires_explicit_patois_override(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REI_LYRIC_LANGUAGE", "bilingual")
    monkeypatch.setenv("REI_BILINGUAL_LANGUAGE", "patois")
    monkeypatch.delenv("REI_ALLOW_PATOIS_JUNGLE_DNB", raising=False)
    config = ReiToeiConfig()

    assert config.language_for_profile("jungle_dnb") == ("bilingual", "japanese")
    assert config.language_for_profile("jungle_ragga") == ("bilingual", "patois")
    with pytest.raises(ValueError, match="jungle_ragga profile"):
        config.patois_probability_for("bilingual", "patois", "jungle_dnb")
    assert config.language_for_profile(
        "jungle_dnb", allow_patois_jungle_dnb=True,
    ) == ("bilingual", "patois")
    assert config.patois_probability_for(
        "bilingual", "patois", "jungle_dnb", allow_patois_jungle_dnb=True,
    ) == 0.25


def test_jungle_dnb_strips_patois_and_ragga_wording(domain: ReiDomainKnowledge, caplog) -> None:
    domain.lyrical_structure["stage_cues"]["active_profile"] = "jungle_dnb"
    source = Lyrics(
        verse_1="Draw di people closer; soundbwoy bring di riddim.",
        chorus="The night unfolds in light.",
        verse_2="Cyaan stop us now.",
        bridge="We carry the melody home.",
        evidence_ids=[],
    )

    cleaned = strip_jungle_dnb_patois(source, load_stage_policy(domain.lyrical_structure))

    assert "di" not in cleaned.verse_1.casefold()
    assert "soundbwoy" not in cleaned.verse_1.casefold()
    assert "riddim" not in cleaned.verse_1.casefold()
    assert "cyaan" not in cleaned.verse_2.casefold()
    assert "night unfolds in light" in cleaned.chorus
    assert "Stripped Patois/ragga wording" in caplog.text


def test_jungle_dnb_final_output_is_en_jp_and_strips_patois_by_default(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch,
) -> None:
    domain.lyrical_structure["stage_cues"]["active_profile"] = "jungle_dnb"
    monkeypatch.delenv("REI_ALLOW_PATOIS_JUNGLE_DNB", raising=False)
    monkeypatch.setenv("REI_JAPANESE_LYRIC_PROBABILITY", "0.25")
    concept = _concept()
    source = Lyrics(
        verse_1="Draw di people closer; soundbwoy bring di riddim.",
        chorus="The night unfolds in light.",
        verse_2="夜が明ける、we carry the melody home.",
        bridge="Cyaan stop us now.",
        evidence_ids=[],
        intro="[Jungle Breakbeat Intro]",
        drop="[Jungle Breakbeat Drop]",
        breakdown="[Half-Time Breakdown]",
        outro="Morning finds us standing together.",
    )

    result = assemble_suno_prompt(concept, source, domain)

    assert concept.bilingual_language == "japanese"
    assert "soundbwoy" not in result.lyrics.casefold()
    assert "riddim" not in result.lyrics.casefold()
    assert "cyaan" not in result.lyrics.casefold()
    assert "夜が明ける" in result.lyrics
    assert "ragga vocal chops" not in result.suno_prompt.casefold()


@pytest.mark.parametrize("profile", ["shamanic_psytrance", "cyberpop"])
def test_other_profiles_rejected_before_model_call(profile: str, domain: ReiDomainKnowledge) -> None:
    domain.lyrical_structure["stage_cues"]["active_profile"] = profile
    model = _model()
    with pytest.raises(ValueError, match="jungle_ragga"):
        generate_song_concept(Theme("t", "yard", [], [], 1, 1), load_rei_persona(), domain, ollama=model)
    with pytest.raises(ValueError, match="jungle_ragga"):
        compose_lyrics(_concept(), load_rei_persona(), domain, ollama=model)
    with pytest.raises(ValueError, match="jungle_ragga"):
        assemble_suno_prompt(_concept(), Lyrics(evidence_ids=[], **_draft()), domain)
    model._chat.assert_not_called()


@pytest.mark.parametrize("line,repaired", [
    ("Bring the bass (bring the bass)", "Bring the bass bring the bass"),
    ("Words [Reese Bass Stab] more words", "[Reese Bass Stab]\nWords more words"),
    ("[Chorus] STILL CONNECTED", "STILL CONNECTED"),
    ("[watashi no kokoro]", None),
    ("[Reef Bass Buildup]", None),
])
def test_draft_layout_is_repaired_in_place(
    line: str, repaired: str | None, domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REI_PATOIS_LYRIC_PROBABILITY", "0")
    verse = _draft()["verse_1"]
    invalid = dict(_draft(), verse_1=f"{verse}\n{line}")
    model = MagicMock()
    model._chat.return_value = json.dumps(invalid)
    lyrics = compose_lyrics(_concept(), load_rei_persona(), domain, ollama=model)
    assert model._chat.call_count == 1
    assert lyrics.verse_1 == (f"{verse}\n{repaired}" if repaired else verse)
    assert lyrics.chorus == _draft()["chorus"]
    with pytest.raises(ValueError):
        assemble_suno_prompt(_concept(), Lyrics(evidence_ids=[], **invalid), domain)


@pytest.mark.parametrize("line", [
    "夜明けまで走る", "おはよう", "カタカナ", "ｶﾀｶﾅ", "Watashi no kokoro",
    "Mi corazón vuelve a latir bajo la lluvia", "[Chorus] 光の中で",
])
def test_draft_language_lines_are_rewritten_one_by_one(
    line: str, domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REI_PATOIS_LYRIC_PROBABILITY", "0")
    verse = _draft()["verse_1"]
    invalid = dict(_draft(), verse_1=f"{verse}\n{line}")
    model = MagicMock()
    model._chat.side_effect = [json.dumps(invalid), json.dumps({"line_0": "We run until the morning"})]
    lyrics = compose_lyrics(_concept(), load_rei_persona(), domain, ollama=model)
    assert model._chat.call_count == 2
    repair_call = model._chat.call_args
    assert "Repair these English lines:" in repair_call.args[1]
    assert repair_call.kwargs["format"]["required"] == ["line_0"]
    assert lyrics.verse_1 == f"{verse}\nWe run until the morning"
    assert lyrics.chorus == _draft()["chorus"]
    with pytest.raises(ValueError):
        assemble_suno_prompt(_concept(), Lyrics(evidence_ids=[], **invalid), domain)


def test_unrepairable_draft_line_never_ships(domain: ReiDomainKnowledge) -> None:
    invalid = dict(_draft(), verse_1=_draft()["verse_1"] + "\n夜明けまで走る")
    model = MagicMock()

    def respond(system: str, user: str, **kwargs: object) -> str:
        return json.dumps({"line_0": "夢が光る"} if "Repair these English lines:" in user else invalid)

    model._chat.side_effect = respond
    with pytest.raises(LyricCompositionError, match="Could not repair"):
        compose_lyrics(_concept(), load_rei_persona(), domain, ollama=model)
    assert model._chat.call_count == 3


def test_draft_repair_retains_accepted_lines_and_retries_only_rejected(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REI_PATOIS_LYRIC_PROBABILITY", "0")
    invalid = dict(_draft(), verse_1=_draft()["verse_1"] + "\n夜明けまで走る\nMi corazón vuelve a latir bajo la lluvia")
    model = MagicMock()
    model._chat.side_effect = [
        json.dumps(invalid),
        json.dumps({"line_0": "We run until the morning", "line_1": "夢が光る"}),
        json.dumps({"line_1": "The rhythm brings us home"}),
    ]

    lyrics = compose_lyrics(_concept(), load_rei_persona(), domain, ollama=model)

    assert model._chat.call_count == 3
    assert model._chat.call_args_list[1].kwargs["format"]["required"] == ["line_0", "line_1"]
    assert model._chat.call_args_list[2].kwargs["format"]["required"] == ["line_1"]
    assert lyrics.verse_1 == _draft()["verse_1"] + "\nWe run until the morning\nThe rhythm brings us home"


def test_direct_assembly_moves_breakdown_lyrics_before_patois_validation(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REI_PATOIS_LYRIC_PROBABILITY", "0")
    draft = dict(_draft(), breakdown="[Half-Time Breakdown]\n[Raw pulse, digital surge]")
    lyrics = Lyrics(evidence_ids=[], **draft)

    formatted = assemble_suno_prompt(_concept(), lyrics, domain).lyrics

    assert "[Raw pulse, digital surge]" not in formatted
    assert "Raw pulse, digital surge" in formatted.split("[Outro]", 1)[1]
    assert lyrics.breakdown == draft["breakdown"]


@pytest.mark.parametrize("repaired,calls", [(True, 2), (False, 15)])
def test_borrowed_draft_lines_are_rewritten_individually(
    repaired: bool, calls: int, domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REI_PATOIS_LYRIC_PROBABILITY", "0")
    copied = _draft()["verse_1"]
    draft = dict(_draft(), bridge=f"{copied}\n{_draft()['bridge']}")
    new_lines = ["Thunder rolls across the market", "We string new lights from roof to roof"]
    replies = new_lines if repaired else copied.splitlines()
    model = MagicMock()

    def respond(system: str, user: str, **kwargs: object) -> str:
        if "Repair these English lines:" in user:
            return json.dumps({"line_0": replies[0], "line_1": replies[1]})
        return json.dumps(draft)

    model._chat.side_effect = respond
    lyrics = compose_lyrics(_concept(), load_rei_persona(), domain, ollama=model)
    repair_call = model._chat.call_args_list[1]
    assert repair_call.kwargs["format"]["required"] == ["line_0", "line_1"]
    assert "Copies a verse_1 line" in repair_call.args[1]
    # A failed borrowed-line rewrite keeps the old soft gate: redraft, then keep the last draft.
    assert model._chat.call_count == calls
    assert lyrics.bridge == "\n".join([*replies, _draft()["bridge"]])
    assert lyrics.verse_1 == copied


def test_mirrored_request_objects_are_unwrapped(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("services.rei_toei._patois.random.sample", lambda population, k: [5, 8, 10])
    model = MagicMock()
    model._chat.side_effect = [json.dumps(_draft()), json.dumps({
        f"line_{index}": json.dumps({"section": "x", "text": PATOIS_LINES[index]}) for index in (5, 8, 10)
    })]
    lyrics = compose_lyrics(_concept(), load_rei_persona(), domain, ollama=model)
    assert model._chat.call_count == 2
    assert PATOIS_LINES[8] in lyrics.bridge
    assert not any("{" in (getattr(lyrics, field) or "") for field in _draft())


def test_rewrite_retry_keeps_english_draft(domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("services.rei_toei._patois.random.sample", lambda population, k: [5, 8, 10])
    good = {f"line_{index}": PATOIS_LINES[index] for index in (5, 8, 10)}
    model = MagicMock()
    model._chat.side_effect = [
        json.dumps(_draft()), json.dumps(dict(good, line_5="夢が光る")),
        '"unfinished', json.dumps("Draw di people closer"),
        json.dumps({"line_5": "Bring the people closer"}), json.dumps(good),
    ]
    lyrics = compose_lyrics(_concept(), load_rei_persona(), domain, ollama=model)
    assert model._chat.call_count == 6
    for retry in model._chat.call_args_list[2:]:
        assert retry.kwargs["format"]["required"] == ["line_5"]
        assert "line_8" not in retry.args[1]
        assert "JSON object" in retry.args[1]
    assert "non-Latin scripts" in model._chat.call_args_list[2].args[1]
    assert lyrics.verse_1 == _draft()["verse_1"]
    assert PATOIS_LINES[5] in lyrics.chorus
    assert PATOIS_LINES[8] in lyrics.bridge
    assert PATOIS_LINES[10] in lyrics.outro


@pytest.mark.parametrize("replacement", [
    {}, {"line_5": "extra\nlines"}, {"line_5": "Bring the people closer"},
    {"line_5": '{"section": "chorus"}'},
])
def test_failed_rewrites_do_not_silently_publish_english(
    replacement: dict[str, str], domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("services.rei_toei._patois.random.sample", lambda population, k: [5, 8, 10])
    invalid = {f"line_{index}": PATOIS_LINES[index] for index in (5, 8, 10)}
    invalid.update(replacement)
    if not replacement:
        del invalid["line_8"]
    model = MagicMock()
    model._chat.side_effect = [json.dumps(_draft())] + [json.dumps(invalid)] * 5
    with pytest.raises(LyricCompositionError, match="Patois rewrite failed after 5 attempts"):
        compose_lyrics(_concept(), load_rei_persona(), domain, ollama=model)
    assert model._chat.call_count == 6


def test_trilingual_ignores_patois_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REI_LYRIC_LANGUAGE", "trilingual")
    monkeypatch.setenv("REI_BILINGUAL_LANGUAGE", "spanish")
    monkeypatch.setenv("REI_PATOIS_LYRIC_PROBABILITY", "invalid-unused-value")
    assert ReiToeiConfig().spanish_mix_targets("trilingual", "spanish") == {
        "English": 0.5, "Japanese": 0.25, "Spanish": 0.25,
    }


@pytest.mark.parametrize("strategy", ["generate", "translate"])
def test_patois_rewrite_does_not_use_spanish_probability_or_japanese_strategy(
    strategy: str, domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REI_BILINGUAL_STRATEGY", strategy)
    monkeypatch.setenv("REI_SPANISH_LYRIC_PROBABILITY", "1.0")
    model = _model()
    compose_lyrics(_concept(), load_rei_persona(), domain, ollama=model)
    assert len(model._chat.call_args.kwargs["format"]["required"]) == 3


def test_concept_uses_jungle_default_and_music_only_brief(domain: ReiDomainKnowledge) -> None:
    model = MagicMock()
    model._chat.return_value = "{}"
    concept = generate_song_concept(
        Theme("t", "yard", [], [], 1, 1), load_rei_persona(), domain, ollama=model,
    )
    assert concept.bpm == 170
    assert concept.bilingual_language == "patois"
    assert "Suggested BPM: 170" in model._chat.call_args.args[1]
    assert "Jamaican Patois + English" in model._chat.call_args.args[0]


def test_missing_section_repair_keeps_english_draft_before_patois_revoicing(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REI_PATOIS_LYRIC_PROBABILITY", "0")
    draft = _draft()
    verse = draft.pop("verse_2")
    model = MagicMock()
    model._chat.side_effect = [json.dumps(draft), json.dumps({"verse_2": verse})]

    lyrics = compose_lyrics(_concept(), load_rei_persona(), domain, ollama=model)

    assert lyrics.verse_2 == verse
    assert "Write new sung lyrics in English only" in model._chat.call_args.args[1]
    assert "Patois revoicing happens after" in model._chat.call_args.args[1]


def test_formatted_length_limit_includes_tags(domain: ReiDomainKnowledge) -> None:
    policy = load_stage_policy(domain.lyrical_structure)
    text = "[Verse 1]\n" + "x" * 4990
    assert len(format_patois_song(text, policy)) == 5000
    with pytest.raises(LyricCompositionError, match="5000-character"):
        format_patois_song(text + "x", policy)


def test_dense_lyrics_stay_within_jungle_tempo(domain: ReiDomainKnowledge) -> None:
    long_line = "Together we navigate unpredictable electrical interference across our neighbourhood"
    draft = {key: value if value.startswith("[") else long_line for key, value in _draft().items()}
    draft["chorus"] = long_line + "\nNeighbours reconnect the wires before the morning"
    concept = _concept()
    prompt = assemble_suno_prompt(concept, Lyrics(evidence_ids=[], **draft), domain)
    assert prompt.metadata["bpm"] == 176
    assert "176 bpm" in prompt.suno_prompt
    assert prompt.metadata["concept_bpm"] == 170


def test_non_latin_title_cannot_reach_saved_track(domain: ReiDomainKnowledge) -> None:
    concept = _concept()
    concept.title = "音楽"
    with pytest.raises(ValueError, match="non-Latin scripts"):
        assemble_suno_prompt(concept, Lyrics(evidence_ids=[], **_draft()), domain)


def test_cli_saves_patois_track_without_suno_key(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    from cli import _rei_suno
    from services import rei_toei_service

    async def inline_to_thread(func, /, *args, **kwargs):
        return func(*args, **kwargs)

    monkeypatch.setattr(asyncio, "to_thread", inline_to_thread)
    monkeypatch.setenv("SUNO_API_KEY", "")
    monkeypatch.setenv("REI_TOEI_DOT_VALIDATION_ENABLED", "false")
    monkeypatch.setattr(_rei_suno, "get_rei_toei_dir", lambda **kwargs: tmp_path)
    monkeypatch.setattr(rei_toei_service, "load_rei_domain_knowledge", lambda: domain)
    submit = MagicMock(side_effect=AssertionError("Offline generation must not submit"))
    monkeypatch.setattr(rei_toei_service, "submit_to_suno", submit)
    model = _model()
    asyncio.run(_rei_suno.handle_rei_generate(
        SimpleNamespace(rei_theme="sound system", rei_explain=False, rei_preview=False),
        model, ReiToeiConfig(),
    ))
    [saved] = list(tmp_path.glob("rei_*_suno.json"))
    track = json.loads(saved.read_text())
    assert sum(line in track["lyrics"] for line in PATOIS_LINES) == 3
    assert track["metadata"]["bilingual_language"] == "patois"
    assert track["metadata"]["stage_cue_profile"] == "jungle_dnb"
    submit.assert_not_called()


def test_console_uses_same_patois_pipeline(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    from services.console_grounding import _rei_console as rei

    monkeypatch.setattr(rei, "get_rei_service", lambda: SimpleNamespace(
        persona=load_rei_persona(), domain_knowledge=domain,
    ))
    monkeypatch.setattr(rei, "get_rei_toei_dir", lambda **kwargs: tmp_path)
    model = _model()
    reply, history = asyncio.run(rei.handle_rei_console("write a song about a sound system", model, []))
    assert "Song generation failed" not in reply
    assert sum(line in reply for line in PATOIS_LINES) == 3
    assert "[MC Toasting]\n" not in reply
    assert "[Chant]\n" in reply
    assert "jungle, drum and bass" in reply
    assert history[-1]["content"] == reply
