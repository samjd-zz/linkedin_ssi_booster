"""Lyric generation retries invalid drafts without substituting canned lyrics."""

import copy
import json
import logging
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from services.rei_toei._config import ReiToeiConfig
from services.rei_toei._loaders import load_rei_domain_knowledge, load_rei_persona
from services.rei_toei._lyric_prompts import build_lyric_prompts
from services.rei_toei._lyric_repair import LyricRepair
from services.rei_toei._models import Lyrics, ReiDomainKnowledge, SongConcept, Theme
from services.rei_toei import _prompt_log
from services.rei_toei._stage_policy import load_stage_policy
from services.rei_toei._suno_pipeline import assemble_suno_prompt, compose_lyrics, generate_song_concept


def _concept(language: str = "english") -> SongConcept:
    return SongConcept(
        song_id="retries", title="Morning Window", theme="a room after rain",
        mood="hopeful", bpm=100, genre_tags=["acoustic"],
        narrative_arc="The rain stops and the room wakes",
        evidence_ids=["fact-1"], generated_at="2026-11-06", lyric_language=language,
    )


def _draft() -> dict[str, str]:
    return {
        "verse_1": "Rain taps against the window\nA candle waits",
        "chorus": "HOLD THE DOOR FOR MORNING\nWE WILL FIND OUR WAY",
        "verse_2": "The puddles catch the sunlight\nShe opens every curtain",
        "outro": "The house is warm again",
    }


def _trilingual_draft() -> dict[str, str]:
    return {
        "verse_1": "雨が窓をたたく\nMi corazón vuelve a latir bajo la lluvia\nRain taps against the window",
        "chorus": "夜明けまで走り続ける\n[yoake made hashiritsuzukeru]\nVolveré a buscarte\n"
        "Abre la ventana para que entre la mañana\nHold the door for morning",
        "verse_2": "The puddles catch the sunlight\nShe opens every curtain",
        "outro": "The house is warm again",
    }


@pytest.fixture
def domain() -> ReiDomainKnowledge:
    knowledge = copy.deepcopy(load_rei_domain_knowledge())
    knowledge.lyrical_structure["stage_cues"]["active_profile"] = "acoustic"
    return knowledge


@pytest.mark.parametrize("failure", ["json", "non_object", "schema", "intro_instruction", "missing", "chorus"])
def test_fifth_attempt_can_recover_from_invalid_drafts(
    domain: ReiDomainKnowledge, failure: str,
) -> None:
    invalid = _draft()
    if failure == "json":
        response = "not valid JSON"
    elif failure == "non_object":
        response = "[]"
    else:
        if failure == "schema":
            invalid["verse_1"] = "Two stanzas of original lines (Character Cap: 500)"
        elif failure == "intro_instruction":
            invalid["intro"] = "(Ahh ahh ahh)\nimmediately after the intro header"
        elif failure == "missing":
            del invalid["outro"]
        else:
            invalid["chorus"] = "WE COME ALIVE"
        response = json.dumps(invalid)
    ollama = MagicMock()
    ollama._chat.side_effect = [response] * 4 + [json.dumps(_draft())]

    lyrics = compose_lyrics(_concept(), load_rei_persona(), domain, ollama=ollama)

    assert ollama._chat.call_count == 5
    assert lyrics.verse_1 == _draft()["verse_1"]
    assert lyrics.chorus == _draft()["chorus"]
    assert lyrics.evidence_ids == ["fact-1"]


def test_prompt_log_captures_actual_draft_and_targeted_repair(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    monkeypatch.setenv("REI_TOEI_LOG_PROMPTS", "true")
    monkeypatch.setattr(_prompt_log, "get_rei_toei_dir", lambda: tmp_path)
    draft = dict(_draft(), chorus="Códigos susurran, futuros se ven\nSeñales cruzan, vidas cambian")
    fixed = "The signals whisper of tomorrow\nWe guard the futures yet to come"
    ollama = MagicMock()
    ollama._chat.side_effect = [json.dumps(draft), json.dumps({"chorus": fixed})]

    with patch("services.rei_toei._suno_pipeline.apply_bilingual_hooks") as translate:
        def add_japanese(payload: dict, *args: object, **kwargs: object) -> dict:
            payload["verse_1"] += "\n雨が窓をたたく"
            return {"inserted": 1}
        translate.side_effect = add_japanese
        compose_lyrics(_concept("bilingual"), load_rei_persona(), domain, ollama=ollama)

    contents = (tmp_path / "rei_ollama_prompts.log").read_text(encoding="utf-8")
    assert "Lyric draft" in contents and "Lyric repair" in contents
    assert ollama._chat.call_count == 2
    for call in ollama._chat.call_args_list:
        system, user = call.args
        assert f"--- SYSTEM ---\n{system}\n\n--- USER ---\n{user}\n" in contents


def test_intro_instruction_exhaustion_stops_before_bilingual_translation(
    domain: ReiDomainKnowledge,
) -> None:
    invalid = dict(_draft(), intro="(Ahh ahh ahh)\nimmediately after the intro header")
    ollama = MagicMock()
    ollama._chat.return_value = json.dumps(invalid)

    with patch("services.rei_toei._suno_pipeline.apply_bilingual_hooks") as translate:
        with pytest.raises(RuntimeError, match="schema instructions"):
            compose_lyrics(_concept("bilingual"), load_rei_persona(), domain, ollama=ollama)

    assert ollama._chat.call_count == 5
    translate.assert_not_called()


@pytest.mark.parametrize("strategy", ["translate", "generate"])
def test_japanese_bilingual_repairs_spanish_chorus_without_replacing_song(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch, strategy: str,
) -> None:
    monkeypatch.setenv("REI_BILINGUAL_STRATEGY", strategy)
    monkeypatch.setenv("REI_JAPANESE_LYRIC_PROBABILITY", "0.25")
    draft = dict(
        _draft(),
        chorus="Códigos susurran, futuros se ven\nSeñales cruzan, vidas cambian en,\n"
               "Reglas de seguridad, nuevas alianzas formadas\nCon Anthropic, fuerza unida a",
    )
    if strategy == "generate":
        draft["verse_1"] += "\n雨が窓をたたく\n夜明けまで走り続ける"
    fixed = "The signals whisper of tomorrow\nWe guard the futures yet to come"
    ollama = MagicMock()
    ollama._chat.side_effect = [json.dumps(draft), json.dumps({"chorus": fixed})]

    with patch("services.rei_toei._suno_pipeline.apply_bilingual_hooks") as translate:
        def add_japanese(payload: dict, *args: object, **kwargs: object) -> dict:
            payload["verse_1"] += "\n雨が窓をたたく"
            return {"inserted": 1}
        translate.side_effect = add_japanese
        lyrics = compose_lyrics(_concept("bilingual"), load_rei_persona(), domain, ollama=ollama)
        prompt = assemble_suno_prompt(_concept("bilingual"), lyrics, domain)

    assert ollama._chat.call_count == 2
    assert "Spanish" in ollama._chat.call_args_list[1].args[1]
    language_policy = ollama._chat.call_args_list[1].args[1]
    if strategy == "translate":
        assert "Write new sung lyrics in English only" in language_policy
    else:
        assert "Use only English and Japanese" in language_policy
    assert "Códigos" not in prompt.lyrics
    assert "signals whisper" in prompt.lyrics.lower()
    assert "雨が窓をたたく" in prompt.lyrics
    assert "The puddles catch the sunlight" in prompt.lyrics


@pytest.mark.parametrize(
    ("mode", "selected", "generation", "expected", "draft_language"),
    [
        ("english", "japanese", "english", "Write new sung lyrics in English only", "natural English only"),
        ("japanese", "japanese", "japanese", "primarily in Japanese", "primarily in natural contemporary Japanese"),
        ("bilingual", "japanese", "english", "Write new sung lyrics in English only", "natural English only"),
        ("bilingual", "japanese", "bilingual", "Use only English and Japanese", "blending Japanese and English"),
        ("bilingual", "spanish", "bilingual", "Use only English and Spanish", "English and Spanish only"),
        ("bilingual", "patois", "english", "Patois revoicing", "natural English only"),
        ("trilingual", "spanish", "trilingual", "English, Japanese, and Spanish", "English, Japanese, and Spanish"),
    ],
)
@pytest.mark.parametrize("valid_concept", [True, False])
def test_selected_language_reaches_targeted_section_repairs(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch,
    mode: str, selected: str, generation: str, expected: str, draft_language: str, valid_concept: bool,
) -> None:
    monkeypatch.setenv("REI_LYRIC_LANGUAGE", mode)
    monkeypatch.setenv("REI_BILINGUAL_LANGUAGE", selected)
    if selected == "patois":
        domain.lyrical_structure["stage_cues"]["active_profile"] = "jungle_dnb"
        monkeypatch.setenv("REI_ALLOW_PATOIS_JUNGLE_DNB", "true")
    model = MagicMock()
    model._chat.return_value = json.dumps({
        "title": "Rain", "mood": "hopeful", "bpm": 120,
        "genre_tags": ["electronic"], "narrative_arc": "Rain to morning",
    } if valid_concept else {})
    persona = load_rei_persona()
    concept = generate_song_concept(Theme("t", "rain", [], [], 1, 1), persona, domain, ollama=model)
    assert concept.lyric_language == mode
    assert concept.bilingual_language == selected
    config = ReiToeiConfig()
    system, _ = build_lyric_prompts(
        concept, persona, domain, None, lyric_language=mode, generation_language=generation,
        translate_mode=mode == "bilingual" and selected == "japanese" and generation == "english",
        japanese_target_percent=25, spanish_mix_targets=config.spanish_mix_targets(mode, selected),
    )
    assert draft_language in system

    repair = LyricRepair(concept, load_stage_policy(domain.lyrical_structure), generation_language=generation)
    repair.sections({"verse_1": "Rain taps on the window"}, ["chorus"])
    repair.request(model, "system", "user", "json")
    assert expected in model._chat.call_args.args[1]


def test_japanese_bilingual_rejects_repeated_spanish_repairs(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REI_BILINGUAL_STRATEGY", "translate")
    draft = dict(_draft(), chorus="Códigos susurran, futuros se ven\nSeñales cruzan, vidas cambian en")
    ollama = MagicMock()
    ollama._chat.side_effect = [json.dumps(draft)] + [json.dumps({"chorus": draft["chorus"]})] * 4
    with pytest.raises(RuntimeError, match="Spanish"):
        compose_lyrics(_concept("bilingual"), load_rei_persona(), domain, ollama=ollama)
    assert ollama._chat.call_count == 5


@pytest.mark.parametrize(
    ("chorus", "error"),
    [
        ("Códigos susurran, futuros se ven\n雨が窓をたたく", "Spanish"),
        ("The morning finds us\n[雨が窓をたたく]", "no sung Japanese"),
    ],
)
def test_final_japanese_bilingual_song_rejects_wrong_language(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch, chorus: str, error: str,
) -> None:
    monkeypatch.setenv("REI_BILINGUAL_STRATEGY", "translate")
    monkeypatch.setenv("REI_JAPANESE_LYRIC_PROBABILITY", "0.25")
    lyrics = Lyrics(verse_1="Rain falls", chorus=chorus, verse_2="Morning comes", bridge="", evidence_ids=[])
    with pytest.raises(RuntimeError, match=error):
        assemble_suno_prompt(_concept("bilingual"), lyrics, domain)


def test_spanish_chant_is_checked_but_stage_and_romaji_cues_are_ignored() -> None:
    from services.rei_toei._lyric_mix import spanish_lyric_fields

    assert spanish_lyric_fields({
        "verse_1": "[Reglas de seguridad, nuevas alianzas formadas]\n雨が窓をたたく\n[ame ga mado o tataku]",
        "chorus": "[Chant] (Códigos susurran, futuros se ven)",
    }) == ["chorus"]


def test_trilingual_retries_then_keeps_spanish_lyrics_and_japanese_cues(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REI_BILINGUAL_STRATEGY", "translate")
    monkeypatch.setenv("REI_BILINGUAL_LANGUAGE", "spanish")
    monkeypatch.setenv("REI_JAPANESE_LYRIC_PROBABILITY", "0.30")
    monkeypatch.setenv("REI_SPANISH_LYRIC_PROBABILITY", "0.30")
    invalid = dict(_trilingual_draft(), verse_1="雨が窓をたたく\nRain taps against the window\n[Mi corazón vuelve a latir bajo la lluvia]",
                   chorus="夜明けまで走り続ける\nHold the door for morning\nWe will build a home from rain")
    ollama = MagicMock()
    ollama._chat.side_effect = [json.dumps(invalid), json.dumps({
        "spanish": "Mi corazón vuelve a latir bajo la lluvia\nAbre la ventana para que entre la mañana",
    })]
    concept = _concept("trilingual")
    lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=ollama)
    prompt = assemble_suno_prompt(concept, lyrics, domain)

    assert ollama._chat.call_count == 2  # draft + retry, no hook translation
    system_prompt = ollama._chat.call_args_list[0].args[0]
    assert "English, Japanese, and Spanish" in system_prompt
    assert "English 40%, Japanese 30%, Spanish 30%" in system_prompt
    user_prompt = ollama._chat.call_args_list[0].args[1]
    assert "chorus: Write Chorus primarily in Spanish" in user_prompt
    assert "verse_2: Write Verse 2 primarily in Japanese" in user_prompt
    spanish_core_unit = domain.spanish_lyric_production["prosody"]["core_unit"]
    assert spanish_core_unit in system_prompt
    schema = ollama._chat.call_args_list[0].kwargs["format"]
    assert schema["required"] == ["verse_1", "chorus", "verse_2", "outro"]
    assert "2 distinct original Spanish sung lines" in ollama._chat.call_args_list[1].args[1]
    assert spanish_core_unit in ollama._chat.call_args_list[1].args[1]
    assert "雨が窓をたたく\n[ame ga mado o tataku]\nRain taps against the window" in prompt.lyrics
    assert "Mi corazón vuelve a latir bajo la lluvia\nAbre la ventana para que entre la mañana" in prompt.lyrics
    assert "Hold the door for morning" in prompt.lyrics
    assert prompt.metadata["lyric_language"] == "trilingual"


@pytest.mark.parametrize(
    ("missing", "draft"),
    [
        ("English", {
            "verse_1": "雨が窓をたたく\nMi corazón vuelve a latir bajo la lluvia",
            "chorus": "夜明けまで走り続ける\nAbre la ventana para que entre la mañana",
            "verse_2": "Cada charco guarda la luz de la tarde",
            "outro": "La casa se queda en silencio otra vez",
        }),
        ("Japanese", dict(
            _draft(), verse_1="Rain taps against the window (雨が窓をたたく)\nMi corazón vuelve a latir bajo la lluvia",
            verse_2="The puddles catch the sunlight\nAbre la ventana para que entre la mañana\n[夜明けまで走り続ける]",
        )),
        ("Spanish", dict(
            _draft(), verse_1="雨が窓をたたく\nMi corazón vuelve a latir bajo la lluvia",
            verse_2="夜明けまで走り続ける\nMi corazón vuelve a latir bajo la lluvia!",
            outro="La notte ci avvolge lentamente",
        )),
    ],
)
def test_trilingual_rejects_missing_sung_language_after_five_attempts(
    domain: ReiDomainKnowledge, missing: str, draft: dict[str, str],
) -> None:
    ollama = MagicMock()
    ollama._chat.return_value = json.dumps(draft)

    with pytest.raises(RuntimeError, match=rf"after 5 attempts:.*{missing}"):
        compose_lyrics(_concept("trilingual"), load_rei_persona(), domain, ollama=ollama)

    assert ollama._chat.call_count == 5


@pytest.mark.parametrize("repair", [False, True])
def test_ollama_error_is_not_retried(
    domain: ReiDomainKnowledge, repair: bool,
) -> None:
    ollama = MagicMock()
    if repair:
        draft = dict(
            _draft(), chorus="Mi corazón vuelve a latir bajo la lluvia\n"
            "Abre la ventana para que entre la mañana",
        )
        ollama._chat.side_effect = [json.dumps(draft), ValueError("runner failed")]
    else:
        ollama._chat.side_effect = ValueError("runner failed")

    with pytest.raises(RuntimeError, match="runner failed"):
        compose_lyrics(_concept("trilingual" if repair else "english"), load_rei_persona(), domain, ollama=ollama)
    assert ollama._chat.call_count == (2 if repair else 1)


def test_trilingual_repairs_missing_japanese_without_rewriting_draft(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REI_JAPANESE_LYRIC_PROBABILITY", "0.25")
    monkeypatch.setenv("REI_SPANISH_LYRIC_PROBABILITY", "0.25")
    draft = {
        "verse_1": "Rain taps against the window\nA candle waits inside the room",
        "chorus": "Mi corazón vuelve a latir bajo la lluvia\nAbre la ventana para que entre la mañana",
        "verse_2": "The puddles catch the sunlight\nShe opens every curtain",
        "outro": "The house is warm again",
    }
    japanese = "雨が窓をたたく\n夜明けまで走り続ける"
    ollama = MagicMock()
    ollama._chat.side_effect = [json.dumps(draft), json.dumps({"japanese": japanese})]
    concept = _concept("trilingual")

    lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=ollama)
    prompt = assemble_suno_prompt(concept, lyrics, domain)

    assert ollama._chat.call_count == 2
    repair_call = ollama._chat.call_args_list[1]
    assert repair_call.kwargs["format"]["required"] == ["japanese"]
    assert "2 distinct original Japanese sung lines" in repair_call.args[1]
    assert lyrics.verse_1 == draft["verse_1"]
    assert lyrics.chorus == draft["chorus"]
    assert lyrics.verse_2 == draft["verse_2"] + "\n" + japanese
    assert "雨が窓をたたく\n[ame ga mado o tataku]" in prompt.lyrics


def test_trilingual_repairs_required_intro_then_language(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REI_JAPANESE_LYRIC_PROBABILITY", "0.25")
    monkeypatch.setenv("REI_SPANISH_LYRIC_PROBABILITY", "0.25")
    domain = copy.deepcopy(load_rei_domain_knowledge())
    domain.lyrical_structure["stage_cues"]["active_profile"] = "cyberpop"
    draft = {
        "intro": "[Instrumental Build]\n(Ahh ahh ahh)",
        "verse_1": "Rain taps against the window\nA candle waits inside the room",
        "chorus": "Mi corazón vuelve a latir bajo la lluvia\nAbre la ventana para que entre la mañana",
        "verse_2": "The puddles catch the sunlight\nShe opens every curtain",
        "bridge": "Cada charco guarda la luz de la tarde\nLa casa se queda en silencio otra vez",
        "drop": "El viento lleva nuestra canción por la ciudad",
        "solo": "[Glitch Synth Solo]",
        "outro": "The house is warm again",
    }
    intro = "[Instrumental Build]\n(Ahh ahh ahh)\n[Intro Verse]\nThe room is waiting for the dawn"
    japanese = "雨が窓をたたく\n夜明けまで走り続ける"
    ollama = MagicMock()
    ollama._chat.side_effect = [
        json.dumps(draft), json.dumps({"intro": intro}), json.dumps({"japanese": japanese}),
    ]
    concept = _concept("trilingual")

    lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=ollama)
    prompt = assemble_suno_prompt(concept, lyrics, domain)

    assert ollama._chat.call_count == 3
    assert ollama._chat.call_args_list[1].kwargs["format"]["required"] == ["intro_verse"]
    assert "[Intro Verse]" in ollama._chat.call_args_list[1].args[1]
    assert ollama._chat.call_args_list[2].kwargs["format"]["required"] == ["japanese"]
    assert "The room is waiting for the dawn" in prompt.lyrics
    assert "雨が窓をたたく" in prompt.lyrics
    assert "Mi corazón vuelve a latir bajo la lluvia" in prompt.lyrics


def test_trilingual_repairs_both_missing_languages_in_one_attempt(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REI_JAPANESE_LYRIC_PROBABILITY", "0.25")
    monkeypatch.setenv("REI_SPANISH_LYRIC_PROBABILITY", "0.25")
    draft = _draft()
    ollama = MagicMock()
    ollama._chat.side_effect = [
        json.dumps(draft),
        json.dumps({
            "japanese": "雨が窓をたたく\n夜明けまで走り続ける",
            "spanish": "Mi corazón vuelve a latir bajo la lluvia\nAbre la ventana para que entre la mañana",
        }),
    ]
    concept = _concept("trilingual")

    lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=ollama)
    prompt = assemble_suno_prompt(concept, lyrics, domain)

    assert ollama._chat.call_count == 2
    assert set(ollama._chat.call_args_list[1].kwargs["format"]["required"]) == {"japanese", "spanish"}
    assert "雨が窓をたたく" in prompt.lyrics
    assert "Mi corazón vuelve a latir bajo la lluvia" in prompt.lyrics
    assert "Rain taps against the window" in prompt.lyrics


def test_malformed_language_repair_does_not_replace_or_accept_incomplete_song(
    domain: ReiDomainKnowledge,
) -> None:
    draft = dict(_draft(), chorus="Mi corazón vuelve a latir bajo la lluvia\nAbre la ventana para que entre la mañana")
    ollama = MagicMock()
    ollama._chat.side_effect = [
        json.dumps(draft), json.dumps({"japanese": ""}), json.dumps(draft),
        json.dumps({"japanese": ""}), json.dumps(draft),
    ]

    with pytest.raises(RuntimeError, match="Japanese"):
        compose_lyrics(_concept("trilingual"), load_rei_persona(), domain, ollama=ollama)

    assert ollama._chat.call_count == 5


@pytest.mark.parametrize(
    ("mode", "option", "value", "error"),
    [
        ("bilingual", "REI_BILINGUAL_LANGUAGE", "french", "must be one of: japanese, spanish"),
        ("bilingual", "REI_SPANISH_LYRIC_PROBABILITY", "1.1", "must be between 0.0 and 1.0"),
        ("trilingual", "REI_SPANISH_LYRIC_PROBABILITY", "0.75", "must be less than 1.0"),
    ],
)
def test_invalid_spanish_mix_configuration_fails_fast(
    mode: str, option: str, value: str, error: str, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REI_LYRIC_LANGUAGE", mode)
    monkeypatch.setenv("REI_JAPANESE_LYRIC_PROBABILITY", "0.25")
    monkeypatch.setenv(option, value)

    with pytest.raises(ValueError, match=error):
        ReiToeiConfig()


@pytest.mark.parametrize("language", ["english", "japanese", "bilingual"])
def test_invalid_drafts_fail_after_five_attempts_without_hook_translation(
    domain: ReiDomainKnowledge, language: str, caplog: pytest.LogCaptureFixture,
) -> None:
    ollama = MagicMock()
    ollama._chat.return_value = "not valid JSON"

    with patch("services.rei_toei._suno_pipeline.apply_bilingual_hooks") as translate:
        with pytest.raises(RuntimeError, match="after 5 attempts"):
            compose_lyrics(_concept(language), load_rei_persona(), domain, ollama=ollama)

    assert ollama._chat.call_count == 5
    translate.assert_not_called()
    assert "No song was generated" in caplog.text
    assert "fallback" not in caplog.text.lower()


def test_malformed_retry_does_not_restore_an_undersized_chorus(
    domain: ReiDomainKnowledge,
) -> None:
    invalid = dict(_draft(), chorus="WE COME ALIVE")
    ollama = MagicMock()
    ollama._chat.side_effect = [json.dumps(invalid)] + ["not valid JSON"] * 4

    with pytest.raises(RuntimeError, match="after 5 attempts"):
        compose_lyrics(_concept(), load_rei_persona(), domain, ollama=ollama)

    assert ollama._chat.call_count == 5


def _invalid_escape_response() -> str:
    return (
        '{\n  "verse_1": "LYRIC_TEXT_MUST_NOT_BE_LOGGED",\n'
        '  "chorus": "' + "x" * 104 + '\\q"\n}'
    )


def test_invalid_escape_warning_explains_retry_and_position(
    domain: ReiDomainKnowledge, caplog: pytest.LogCaptureFixture,
) -> None:
    ollama = MagicMock()
    ollama._chat.side_effect = [_invalid_escape_response()] * 3 + [json.dumps(_draft())]

    with caplog.at_level(logging.WARNING):
        lyrics = compose_lyrics(_concept(), load_rei_persona(), domain, ollama=ollama)

    warnings = [record.getMessage() for record in caplog.records if record.levelno == logging.WARNING]
    assert warnings[2] == (
        "Ollama lyric draft 3/5 was rejected: invalid backslash escape in JSON "
        "(line 3, column 118). Discarding it and requesting a fresh draft (attempt 4/5)."
    )
    assert "LYRIC_TEXT_MUST_NOT_BE_LOGGED" not in caplog.text
    assert lyrics.verse_1 == _draft()["verse_1"]
    assert ollama._chat.call_count == 4


@pytest.mark.parametrize(
    ("response", "reason"),
    [
        ("not valid JSON", "Expecting value in JSON (line 1, column 1)"),
        ("[]", "Expected JSON object payload from LLM response"),
    ],
)
def test_other_malformed_response_warnings_explain_the_retry(
    domain: ReiDomainKnowledge, caplog: pytest.LogCaptureFixture,
    response: str, reason: str,
) -> None:
    ollama = MagicMock()
    ollama._chat.side_effect = [response, json.dumps(_draft())]

    with caplog.at_level(logging.WARNING):
        compose_lyrics(_concept(), load_rei_persona(), domain, ollama=ollama)

    assert (
        f"Ollama lyric draft 1/5 was rejected: {reason}. "
        "Discarding it and requesting a fresh draft (attempt 2/5)."
    ) in caplog.text


def test_final_invalid_escape_reports_failure_without_promising_another_attempt(
    domain: ReiDomainKnowledge, caplog: pytest.LogCaptureFixture,
) -> None:
    ollama = MagicMock()
    ollama._chat.return_value = _invalid_escape_response()

    with caplog.at_level(logging.WARNING):
        with pytest.raises(RuntimeError, match=r"invalid backslash escape in JSON \(line 3, column 118\)"):
            compose_lyrics(_concept(), load_rei_persona(), domain, ollama=ollama)

    assert "No song was generated" in caplog.text
    assert "attempt 5/5" in caplog.text
    assert "attempt 6" not in caplog.text
    assert "LYRIC_TEXT_MUST_NOT_BE_LOGGED" not in caplog.text
    assert ollama._chat.call_count == 5
