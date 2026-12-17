"""Sung chants retain their cue and words through Rei's lyric pipeline."""

import copy
import json
from unittest.mock import MagicMock

import pytest

from services.rei_toei._loaders import load_rei_domain_knowledge, load_rei_persona
from services.rei_toei._lyric_repair import LyricRepair
from services.rei_toei._lyric_mix import spanish_mix_feedback
from services.rei_toei._models import ReiDomainKnowledge, SongConcept
from services.rei_toei._song_tidy import tidy_song_sections
from services.rei_toei._stage_policy import StagePolicy, load_stage_policy
from services.rei_toei._suno_blocks import _append_normalized_section, _normalize_freeform_suno_reply
from services.rei_toei._suno_lyric_cues import has_sung_chant
from services.rei_toei._suno_pipeline import assemble_suno_prompt, compose_lyrics


@pytest.fixture
def domain() -> ReiDomainKnowledge:
    knowledge = copy.deepcopy(load_rei_domain_knowledge())
    knowledge.lyrical_structure["stage_cues"]["active_profile"] = "shamanic_psytrance"
    return knowledge


@pytest.fixture
def policy(domain: ReiDomainKnowledge) -> StagePolicy:
    return load_stage_policy(domain.lyrical_structure)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("[Chant: Sana, sana]", "[Chant] Sana, sana"),
        ("[CHANT: ¡Sana, sana!]", "[Chant] ¡Sana, sana!"),
        ("[Chant] (Sana, sana)", "[Chant] Sana, sana"),
        ("[Chant]\n(Sana, sana)", "[Chant] Sana, sana"),
        ("[CHANT] ¡Sana, sana!", "[Chant] ¡Sana, sana!"),
        ("[Chant] （Sana, sana）!", "[Chant] Sana, sana!"),
        ("[Chant: 祈りよ、祈りよ]", "[Chant] 祈りよ、祈りよ"),
        ("The wind calls [Chant: Sana, sana]", "The wind calls [Chant] Sana, sana"),
        ("[Chant] (Chant)", "[Chant] Chant"),
        (
            "Shamanic chants echo (Chant: Shhhamaan)",
            "Shamanic chants echo [Chant] Shhhamaan",
        ),
        ("（chant: 祈りよ）", "[Chant] 祈りよ"),
        ("Chant", "[Chant]"),
        ("chant", "[Chant]"),
    ],
)
def test_sung_chants_survive_tidy_and_formatting(
    policy: StagePolicy, raw: str, expected: str,
) -> None:
    payload = {"verse_1": f"{raw}\nThe morning finds a way"}

    tidy_song_sections(payload, policy)
    assert expected in payload["verse_1"]
    first_tidy = payload["verse_1"]
    tidy_song_sections(payload, policy)
    assert payload["verse_1"] == first_tidy

    block = _append_normalized_section([], payload["verse_1"], "Verse 1")
    assert expected in block
    assert _append_normalized_section([], block, "Verse 1") == block


def test_non_chant_directions_and_unmarked_echo_cleanup_are_unchanged(policy: StagePolicy) -> None:
    payload = {
        "verse_1": "[Vocal Chants]\n[ゆっくり]\nThe morning finds a way\n(Shine shine)",
    }

    tidy_song_sections(payload, policy)

    assert payload["verse_1"] == "[Vocal Chants]\n[ゆっくり]\nThe morning finds a way"


def test_spanish_bilingual_chant_survives_composition_and_assembly(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REI_SPANISH_LYRIC_PROBABILITY", "0.25")
    concept = SongConcept(
        song_id="chant", title="Morning Window", theme="a room after rain",
        mood="hopeful", bpm=138, genre_tags=[], narrative_arc="The room wakes",
        evidence_ids=[], generated_at="2026-12-03",
        lyric_language="bilingual", bilingual_language="spanish",
    )
    draft = {
        "intro": "[Atmospheric Synths]",
        "verse_1": "Rain taps against the window\n[Chant]\nSana, sana\nA candle waits inside the room",
        "pre_chorus": "The rising light is calling\nWe gather at the window",
        "chorus": "[Chorus]\n[Chorus [Chant]]\nMi corazón vuelve a latir bajo la lluvia\nAbre la ventana para que entre la mañana",
        "verse_2": "The puddles catch the sunlight\nShe opens every curtain",
        "bridge": "The morning calls us home\nWe leave the night behind",
        "drop": "[Deep Bass Drop]",
        "outro": "The house is warm again",
    }
    ollama = MagicMock()
    ollama._chat.return_value = json.dumps(draft, ensure_ascii=False)

    lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=ollama)
    result = assemble_suno_prompt(concept, lyrics, domain)

    assert ollama._chat.call_count == 1
    assert "[Chant]\nSana, sana" in lyrics.verse_1
    assert "[Chant]\nSana, sana" in result.lyrics
    assert "[Chorus]\n[Chant]\nMi corazón vuelve a latir bajo la lluvia" in result.lyrics
    assert "[Chorus [Chant]]" not in result.lyrics
    assert "[Deep Bass Drop]" in result.lyrics
    assert "without parentheses" in ollama._chat.call_args.args[1]


def test_spanish_sung_chants_count_toward_the_language_mix() -> None:
    lines = [
        "Rain taps against the window", "A candle waits inside the room",
        "The puddles catch the sunlight", "She opens every curtain",
        "The morning opens every door", "We carry daylight in our hands",
        "Mi corazón vuelve a latir bajo la lluvia",
        "[Chant] Abre la ventana para que entre la mañana",
        "[Instrumental Build]", "[ame ga mado o tataku]",
    ]
    assert not spanish_mix_feedback(lines, {"English": 0.75, "Spanish": 0.25})


def test_trilingual_mix_counts_japanese_and_spanish_chants() -> None:
    lines = [
        "Rain taps against the window", "A candle waits inside the room",
        "The puddles catch the sunlight", "She opens every curtain",
        "Mi corazón vuelve a latir bajo la lluvia",
        "[Chant] Abre la ventana para que entre la mañana",
        "雨が窓をたたく", "[Chant] 夜明けまで走り続ける",
    ]
    assert not spanish_mix_feedback(lines, {"English": 0.5, "Japanese": 0.25, "Spanish": 0.25})


@pytest.mark.parametrize("chant", [
    "[Chant] 雨が窓をたたく",
    "[Chant] (雨が窓をたたく)",
    "[Chant: 雨が窓をたたく]",
])
def test_spanish_song_retries_japanese_chants_and_rechecks_final_output(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch, chant: str,
) -> None:
    monkeypatch.setenv("REI_LYRIC_LANGUAGE", "bilingual")
    monkeypatch.setenv("REI_BILINGUAL_LANGUAGE", "spanish")
    monkeypatch.setenv("REI_SPANISH_LYRIC_PROBABILITY", "0.25")
    concept = SongConcept(
        song_id="chant-language", title="Morning Window", theme="a room after rain",
        mood="hopeful", bpm=138, genre_tags=[], narrative_arc="The room wakes",
        evidence_ids=[], generated_at="2026-12-03",
        lyric_language="bilingual", bilingual_language="spanish",
    )
    draft = {
        "intro": "[Atmospheric Synths]",
        "verse_1": f"Rain taps against the window\n{chant}\nA candle waits inside the room",
        "pre_chorus": "The rising light is calling\nWe gather at the window",
        "chorus": "Mi corazón vuelve a latir bajo la lluvia\nAbre la ventana para que entre la mañana",
        "verse_2": "The puddles catch the sunlight\nShe opens every curtain",
        "bridge": "The morning calls us home\nWe leave the night behind",
        "drop": "[Deep Bass Drop]",
        "outro": "The house is warm again",
    }
    fixed = dict(draft, verse_1=draft["verse_1"].replace(chant, "[Chant] Bring the people closer"))
    ollama = MagicMock()
    ollama._chat.side_effect = [json.dumps(draft), json.dumps(fixed)]

    lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=ollama)
    result = assemble_suno_prompt(concept, lyrics, domain)

    assert ollama._chat.call_count == 2
    assert "Replace only Japanese or Chinese sung lines" in ollama._chat.call_args.args[1]
    assert "雨が窓をたたく" not in result.lyrics
    assert "Mi corazón vuelve a latir bajo la lluvia" in result.lyrics
    assert "[Chant]\nBring the people closer" in result.lyrics

    lyrics.verse_1 = draft["verse_1"]
    with pytest.raises(RuntimeError, match="remove Japanese or Chinese script"):
        assemble_suno_prompt(concept, lyrics, domain)


def test_freeform_song_preserves_tagged_chant(policy: StagePolicy) -> None:
    reply = "[Verse 1]\n[Chant: Sana, sana]\nMorning fills the house"

    result = _normalize_freeform_suno_reply(reply, policy)

    assert "[Chant]\nSana, sana" in result
    assert _normalize_freeform_suno_reply(result, policy) == result


@pytest.mark.parametrize("header", ["[Chorus [Chant]]", "[Chorus Chant]", "[cHoRuS [cHaNt]]"])
def test_combined_chorus_chant_repairs_without_losing_repeated_lyrics(
    policy: StagePolicy, header: str,
) -> None:
    reply = f"{header}\nRecuerda por qué vinimos aquí\nHayahey yahey\nHayahey yahey"

    result = _normalize_freeform_suno_reply(reply, policy)

    assert "[Chorus]\n[Chant]\nRecuerda por qué vinimos aquí\nHayahey yahey\nHayahey yahey" in result
    assert result.count("[Chorus]") == 1
    assert _normalize_freeform_suno_reply(result, policy) == result


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("[Chant]\nSana, sana", True),
        ("[Chant]\n[Chorus]\nSana, sana", False),
        ("[Chant]\nsung words", False),
        ("[Chant]", False),
    ],
)
def test_standalone_chant_requires_following_sung_words(text: str, expected: bool) -> None:
    assert has_sung_chant(text) is expected


@pytest.mark.parametrize(
    "source",
    [
        "陽の光が窓に差し込む\n[Chant: Sana, sana]",
        "陽の光が窓に差し込む [Chant: Sana, sana]",
    ],
)
def test_chant_near_japanese_lyrics_is_not_a_romaji_cue(source: str) -> None:
    block = _append_normalized_section([], source, "Verse 1")

    assert "陽の光が窓に差し込む" in block
    assert "[Chant] Sana, sana" in block


def test_targeted_repair_requests_chant_cue_format(policy: StagePolicy) -> None:
    concept = SongConcept(
        song_id="repair", title="Morning", theme="daybreak", mood="hopeful",
        bpm=138, genre_tags=[], narrative_arc="Night becomes day", evidence_ids=[],
        generated_at="2026-12-03", lyric_language="english",
    )
    repair = LyricRepair(concept, policy)
    repair.sections({"verse_1": ""}, ["verse_1"])
    ollama = MagicMock()

    repair.request(ollama, "system", "user", "json")

    assert "[Chant]" in ollama._chat.call_args.args[1]
    assert "without parentheses" in ollama._chat.call_args.args[1]


def test_missing_sections_and_malformed_repair_preserve_draft_and_add_chant(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("REI_SPANISH_LYRIC_PROBABILITY", "0.25")
    concept = SongConcept(
        song_id="repair", title="Morning Window", theme="a room after rain",
        mood="hopeful", bpm=138, genre_tags=[], narrative_arc="The room wakes",
        evidence_ids=[], generated_at="2026-12-03",
        lyric_language="bilingual", bilingual_language="spanish",
    )
    draft = {
        "verse_1": "Rain taps against the window\nA candle waits inside the room",
        "chorus": "Mi corazón vuelve a latir bajo la lluvia\nAbre la ventana para que entre la mañana",
        "verse_2": "The puddles catch the sunlight\nShe opens every curtain",
        "bridge": "The morning calls us home\nWe leave the night behind",
        "outro": "The house is warm again",
    }
    ollama = MagicMock()
    ollama._chat.side_effect = [
        json.dumps(draft), r'{"pre_chorus":"broken\q"}',
        json.dumps({"pre_chorus": "The rising light is calling\nWe gather at the window"}),
        json.dumps({"chant": "[Chant] (Sana, sana)"}),
    ]

    lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=ollama)
    result = assemble_suno_prompt(concept, lyrics, domain)

    assert ollama._chat.call_count == 4
    assert ollama._chat.call_args_list[1].kwargs["format"]["required"] == ["pre_chorus"]
    assert ollama._chat.call_args_list[2].kwargs["format"]["required"] == ["pre_chorus"]
    assert ollama._chat.call_args_list[3].kwargs["format"]["required"] == ["chant"]
    assert "Theme: a room after rain" in ollama._chat.call_args_list[1].args[1]
    assert "Keeping the draft and retrying the repair" in caplog.text
    assert draft["verse_1"] in result.lyrics
    assert "[Chant]\nSana, sana" in result.lyrics
    assert "[Gradual Percussion Rise]" in result.lyrics
    assert "[Deep Bass Drop]" in result.lyrics
    assert "[Atmospheric Synth Solo]" in result.lyrics


@pytest.mark.parametrize("placeholder", [
    "[Chant]", "[Chant] (sung words)", "[Chant] (...)", "[Chant] sung words", "[Chant] [Drum Roll]",
])
def test_shamanic_chant_cue_without_words_cannot_pass(
    domain: ReiDomainKnowledge, placeholder: str,
) -> None:
    concept = SongConcept(
        song_id="chant", title="Morning", theme="daybreak", mood="hopeful",
        bpm=138, genre_tags=[], narrative_arc="Night becomes day", evidence_ids=[],
        generated_at="2026-12-03", lyric_language="english",
    )
    draft = {
        "verse_1": "Rain taps against the window\nA candle waits inside the room",
        "pre_chorus": "The rising light is calling\nWe gather at the window",
        "chorus": "The morning opens every door\nWe carry daylight in our hands",
        "verse_2": "The puddles catch the sunlight\nShe opens every curtain",
        "bridge": "The morning calls us home\nWe leave the night behind",
        "outro": "The house is warm again",
    }
    ollama = MagicMock()
    ollama._chat.side_effect = [json.dumps(draft)] + [json.dumps({"chant": placeholder})] * 4

    with pytest.raises(RuntimeError, match="require a sung chant"):
        compose_lyrics(concept, load_rei_persona(), domain, ollama=ollama)

    assert ollama._chat.call_count == 5
