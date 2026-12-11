"""Targeted section rewrites for correcting multilingual lyric ratios."""

import copy
import json
from unittest.mock import MagicMock

import pytest
from ollama import ChatResponse, Message

from services.ollama_service import OllamaService
from services.rei_toei._loaders import load_rei_domain_knowledge, load_rei_persona
from services.rei_toei._models import ReiDomainKnowledge, SongConcept
from services.rei_toei._suno_pipeline import assemble_suno_prompt, compose_lyrics


def test_japanese_translate_repairs_missing_intro_verse_without_replacing_draft(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REI_BILINGUAL_STRATEGY", "translate")
    monkeypatch.setenv("REI_JAPANESE_LYRIC_PROBABILITY", "0")
    domain = copy.deepcopy(load_rei_domain_knowledge())
    domain.lyrical_structure["stage_cues"]["active_profile"] = "cyberpunk"
    concept = _concept()
    concept.bilingual_language = "japanese"
    draft = {
        "intro": "[Instrumental Build]\n(Ahh ahh ahh)\n[Dark Synth Pulse]",
        "verse_1": "Rain taps against the window\nA candle waits inside the room",
        "chorus": "The morning opens every door\nWe carry daylight in our hands",
        "verse_2": "The puddles catch the sunlight\nShe opens every curtain",
        "bridge": "The morning calls us home\nWe leave the night behind",
        "drop": "[Distorted Bass Drop]\nThe signal carries on",
        "solo": "[Distorted Synth Solo]",
        "outro": "The house is warm again",
    }
    ollama = MagicMock()
    ollama._chat.side_effect = [
        json.dumps(draft), "not json", json.dumps({"intro_verse": "The signal wakes at dawn"}),
    ]

    lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=ollama)

    assert ollama._chat.call_count == 3
    assert ollama._chat.call_args_list[1].kwargs["format"]["required"] == ["intro_verse"]
    assert ollama._chat.call_args_list[2].kwargs["format"]["required"] == ["intro_verse"]
    assert lyrics.intro == draft["intro"] + "\n[Intro Verse]\nThe signal wakes at dawn"
    assert lyrics.verse_1 == draft["verse_1"] and lyrics.chorus == draft["chorus"].upper()


def test_japanese_direct_repairs_missing_script_without_redrafting(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REI_BILINGUAL_STRATEGY", "generate")
    monkeypatch.setenv("REI_JAPANESE_LYRIC_PROBABILITY", "0.25")
    concept = _concept()
    concept.bilingual_language = "japanese"
    draft = {
        "verse_1": "Rain taps against the window\nA candle waits inside the room",
        "chorus": "The morning opens every door\nWe carry daylight in our hands",
        "verse_2": "The puddles catch the sunlight\nShe opens every curtain",
        "outro": "The house is warm again",
    }
    japanese = "雨が窓をたたく\n夜明けまで走り続ける"
    ollama = MagicMock()
    ollama._chat.side_effect = [json.dumps(draft), json.dumps({"japanese": japanese})]

    lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=ollama)

    assert ollama._chat.call_count == 2
    assert ollama._chat.call_args.kwargs["format"]["required"] == ["japanese"]
    assert lyrics.verse_1 == draft["verse_1"] and lyrics.chorus == draft["chorus"]
    assert lyrics.verse_2 == draft["verse_2"] + "\n" + japanese


def test_spanish_mode_repairs_unexpected_japanese_in_only_affected_section(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REI_SPANISH_LYRIC_PROBABILITY", "0.25")
    draft = {
        "verse_1": "Rain taps against the window\n雨が窓をたたく\nA candle waits inside the room",
        "chorus": "Mi corazón vuelve a latir bajo la lluvia\nAbre la ventana para que entre la mañana",
        "verse_2": "The puddles catch the sunlight\nShe opens every curtain",
        "outro": "The house is warm again",
    }
    repaired = "Rain taps against the window\nThe night dissolves into morning\nA candle waits inside the room"
    ollama = MagicMock()
    ollama._chat.side_effect = [json.dumps(draft), json.dumps({"verse_1": repaired})]

    lyrics = compose_lyrics(_concept(), load_rei_persona(), domain, ollama=ollama)
    assert ollama._chat.call_count == 2
    assert ollama._chat.call_args.kwargs["format"]["required"] == ["verse_1"]
    assert lyrics.verse_1 == repaired and lyrics.chorus == draft["chorus"]


def test_japanese_direct_repairs_chinese_leakage_without_redrafting(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REI_BILINGUAL_STRATEGY", "generate")
    monkeypatch.setenv("REI_JAPANESE_LYRIC_PROBABILITY", "0.25")
    concept = _concept()
    concept.bilingual_language = "japanese"
    draft = {
        "verse_1": "Rain taps against the window\n脉冲加速，激活核心",
        "chorus": "The morning opens every door\nWe carry daylight in our hands",
        "verse_2": "雨が窓をたたく\n夜明けまで走り続ける",
        "outro": "The house is warm again",
    }
    fixed = "Rain taps against the window\n鼓動が速くなる"
    ollama = MagicMock()
    ollama._chat.side_effect = [json.dumps(draft), json.dumps({"verse_1": fixed})]

    lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=ollama)

    assert ollama._chat.call_count == 2
    assert ollama._chat.call_args.kwargs["format"]["required"] == ["verse_1"]
    assert lyrics.verse_1 == fixed
    assert lyrics.chorus == draft["chorus"] and lyrics.verse_2 == draft["verse_2"]


def test_japanese_direct_repairs_ratio_without_redrafting(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REI_BILINGUAL_STRATEGY", "generate")
    monkeypatch.setenv("REI_JAPANESE_LYRIC_PROBABILITY", "0.1")
    concept = _concept()
    concept.bilingual_language = "japanese"
    draft = {
        "verse_1": "Rain taps against the window\nA candle waits inside the room",
        "chorus": "夜明けまで走り続ける\n明日を探しに行こう\n光が道を照らす\n心が空に舞う",
        "verse_2": "雨が窓をたたく\n朝の光が差し込む",
        "outro": "The house is warm again\nWe leave the night behind",
    }
    fixed = "The morning opens every door\nWe carry daylight in our hands\nThe sun illuminates our path\nOur hearts are flying into the sky"
    ollama = MagicMock()
    ollama._chat.side_effect = [
        json.dumps(draft),
        json.dumps(dict(draft, chorus=fixed, verse_1="Unrequested replacement")),
    ]

    lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=ollama)

    assert ollama._chat.call_count == 2
    assert ollama._chat.call_args.kwargs["format"]["required"] == ["chorus"]
    assert lyrics.chorus == fixed and lyrics.verse_1 == draft["verse_1"]
    assert lyrics.verse_2 == draft["verse_2"]


@pytest.fixture
def domain() -> ReiDomainKnowledge:
    knowledge = copy.deepcopy(load_rei_domain_knowledge())
    knowledge.lyrical_structure["stage_cues"]["active_profile"] = "acoustic"
    return knowledge


def _concept(language: str = "bilingual") -> SongConcept:
    return SongConcept(
        song_id="ratio-repair", title="Morning Window", theme="a room after rain",
        mood="hopeful", bpm=100, genre_tags=["acoustic"],
        narrative_arc="The rain stops and the room wakes",
        evidence_ids=["fact-1"], generated_at="2026-11-06",
        lyric_language=language, bilingual_language="spanish",
    )


def test_spanish_bilingual_repairs_moderate_ratio_drift_by_rewriting_one_section(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REI_SPANISH_LYRIC_PROBABILITY", "0.80")
    draft = {
        "verse_1": "Rain taps against the window\nA candle waits inside the room",
        "chorus": "Mi corazón vuelve a latir bajo la lluvia\n"
                  "Abre la ventana para que entre la mañana",
        "verse_2": "The puddles catch the sunlight\nShe opens every curtain",
        "outro": "Rise again",
    }
    repaired_verse = "Cada charco guarda la luz de la tarde\nLa casa se queda en silencio otra vez"
    ollama = MagicMock()
    ollama._chat.side_effect = [json.dumps(draft), json.dumps({"verse_1": repaired_verse})]

    concept = _concept()
    lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=ollama)
    prompt = assemble_suno_prompt(concept, lyrics, domain)

    assert ollama._chat.call_count == 2
    revision = ollama._chat.call_args_list[1].args[1]
    assert ollama._chat.call_args_list[1].kwargs["format"]["required"] == ["verse_1"]
    assert "Rewrite this entire section in Spanish" in revision
    assert "Use only English and Spanish" in revision
    assert lyrics.verse_1 == repaired_verse
    assert draft["chorus"] in prompt.lyrics
    assert prompt.metadata["bilingual_language"] == "spanish"


@pytest.mark.parametrize("malformed", [False, True])
def test_trilingual_repairs_ratio_drift_without_rewriting_the_whole_draft(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch, malformed: bool,
) -> None:
    monkeypatch.setenv("REI_JAPANESE_LYRIC_PROBABILITY", "0.25")
    monkeypatch.setenv("REI_SPANISH_LYRIC_PROBABILITY", "0.25")
    draft = {
        "verse_1": "Rain taps against the window\nA candle waits inside the room",
        "verse_2": "雨が窓をたたく\n夜明けまで走り続ける\n"
                   "The puddles catch the sunlight\nShe opens every curtain",
        "chorus": "Mi corazón vuelve a latir bajo la lluvia\nAbre la ventana para que entre la mañana\n"
                  "Cada charco guarda la luz de la tarde\nLa casa se queda en silencio otra vez",
        "outro": "El viento lleva nuestra canción por la ciudad\nCanta conmigo hasta que salga el sol\n"
                 "Voy a buscarte en la mañana\nLas estrellas brillan sobre la ciudad",
    }
    repaired_chorus = (
        "The heart remembers how to rise\nThe window opens to the morning\n"
        "We carry the light through the rain\nOur footsteps find a path home"
    )
    ollama = MagicMock()
    ollama._chat.side_effect = (
        [json.dumps(draft), "{}", json.dumps(draft), "{}", json.dumps(draft)]
        if malformed else [json.dumps(draft), json.dumps({"chorus": repaired_chorus})]
    )
    if malformed:
        with pytest.raises(RuntimeError, match="after 5 attempts"):
            compose_lyrics(_concept("trilingual"), load_rei_persona(), domain, ollama=ollama)
        assert ollama._chat.call_count == 5
        return

    lyrics = compose_lyrics(_concept("trilingual"), load_rei_persona(), domain, ollama=ollama)
    repair_call = ollama._chat.call_args_list[1]
    assert repair_call.kwargs["format"]["required"] == ["chorus"]
    assert "Rewrite this entire section in English" in repair_call.args[1]
    assert lyrics.verse_1 == draft["verse_1"]
    assert "雨が窓をたたく" in lyrics.verse_2 and "夜明けまで走り続ける" in lyrics.verse_2
    assert lyrics.chorus == repaired_chorus
    assert lyrics.outro == draft["outro"]


def test_severe_spanish_imbalance_rewrites_only_the_overrepresented_section(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REI_SPANISH_LYRIC_PROBABILITY", "0.25")
    draft = {
        "verse_1": "The signal crosses the quiet room\nA new beginning finds its shape",
        "chorus": "La luz despierta sobre el agua\nEl viento lleva voces al hogar\n"
                  "La noche abre paso al día\nLa esperanza vuelve a respirar",
        "verse_2": "We follow footprints through the rain\nThe morning gathers what remains",
        "outro": "\n".join([
            "La corriente lleva sueños hacia el mar",
            "Cada camino guarda una señal",
            "La memoria vuelve con el viento",
            "Las estrellas vigilan nuestro hogar",
            "Una promesa despierta en la noche",
            "El horizonte se llena de claridad",
            "Las voces encuentran un nuevo lugar",
            "La lluvia limpia las viejas ventanas",
            "El corazón aprende a confiar",
            "La mañana ilumina cada paso",
            "El tiempo transforma nuestra canción",
            "La distancia se convierte en puente",
            "La verdad florece bajo el sol",
            "Nuestros sueños empiezan a caminar",
        ]),
    }
    repaired_outro = "\n".join([
        "The current carries dreams toward the sea",
        "Every pathway keeps a signal",
        "Memory returns with the wind",
        "The stars keep watch above our home",
        "A promise wakes within the night",
        "The horizon fills with light",
        "Our voices find a place to land",
        "The rain clears every window",
        "The heart learns how to trust",
        "Morning shines along the road",
        "Time reshapes the song we carry",
        "Distance turns to a bridge",
        "Truth blooms beneath the sun",
        "Our dreams begin to walk",
    ])
    ollama = MagicMock()
    ollama._chat.side_effect = [json.dumps(draft), json.dumps({"outro": repaired_outro})]

    lyrics = compose_lyrics(_concept(), load_rei_persona(), domain, ollama=ollama)

    assert ollama._chat.call_count == 2
    repair_call = ollama._chat.call_args_list[1]
    assert repair_call.kwargs["format"]["required"] == ["outro"]
    assert "Rewrite this entire section in English" in repair_call.args[1]
    assert lyrics.outro == repaired_outro
    assert lyrics.chorus == draft["chorus"]


@pytest.mark.parametrize("reply_sequence", ["together", "chant_first", "spanish_first", "wrong_language"])
def test_grammar_off_repairs_spanish_and_chant_within_budget(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch, reply_sequence: str,
) -> None:
    monkeypatch.setenv("OLLAMA_STRUCTURED_OUTPUT", "false")
    monkeypatch.setenv("OLLAMA_MODEL_FALLBACK", "")
    monkeypatch.setenv("REI_SPANISH_LYRIC_PROBABILITY", "0.25")
    domain.lyrical_structure["stage_cues"]["active_profile"] = "shamanic_psytrance"
    draft = {
        "verse_1": "Rain taps against the window\nA candle waits inside the room",
        "pre_chorus": "The rising light is calling\nWe gather at the window",
        "chorus": "The morning opens every door\nWe carry daylight in our hands",
        "verse_2": "The puddles catch the sunlight\nShe opens every curtain",
        "bridge": "The morning calls us home\nWe leave the night behind",
        "outro": "The house is warm again",
    }
    spanish = {"spanish": ["Mi corazón vuelve a latir bajo la lluvia", "Abre la ventana para que entre la mañana"]}
    chant = {"chant": "[Chant] (Sana, sana)"}
    wrong = {"spanish": "Only the rain remains\nCarry the river home"}
    repairs = {
        "together": [spanish | {"chant": "Sana, sana"}],
        "chant_first": [{"unrequested": "not a lyric"}, {"spanish": {"bad": 1}}, chant | wrong, spanish],
        "spanish_first": [spanish | {"chant": "[Chant] (sung words)"}, chant],
        "wrong_language": [chant | wrong, wrong, wrong, wrong],
    }[reply_sequence]
    client_chat = MagicMock(side_effect=[
        ChatResponse(message=Message(role="assistant", content=json.dumps(reply)))
        for reply in [draft, *repairs]
    ])
    service = OllamaService(base_url="http://localhost:11434")
    monkeypatch.setattr(service.client, "chat", client_chat)
    concept = _concept()
    if reply_sequence == "wrong_language":
        with pytest.raises(RuntimeError, match=r"after 5 attempts:.*[Ss]panish"):
            compose_lyrics(concept, load_rei_persona(), domain, ollama=service)
    else:
        lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=service)
        rendered = assemble_suno_prompt(concept, lyrics, domain).lyrics
        assert draft["verse_2"] in rendered and draft["chorus"] in rendered
        assert all(rendered.count(line) == 1 for line in spanish["spanish"])
        assert rendered.splitlines().count("[Chant] Sana, sana") == 1
        assert "Only the rain remains" not in rendered and "sung words" not in rendered

    calls = client_chat.call_args_list
    assert len(calls) == 1 + len(repairs)
    assert all(call.kwargs["format"] is None for call in calls)
    prompts = [call.kwargs["messages"][1]["content"] for call in calls[1:]]
    assert '{"spanish": "", "chant": ""}' in prompts[0]
    if reply_sequence == "chant_first":
        assert "unexpected" in prompts[1].lower()
        assert "nonempty" in prompts[2].lower()
        assert '{"spanish": ""}' in prompts[-1]
    elif reply_sequence == "spanish_first":
        assert '{"chant": ""}' in prompts[-1]
