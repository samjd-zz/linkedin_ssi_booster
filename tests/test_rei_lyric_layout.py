"""Reproduce packed bilingual Suno lines and a lyric-contaminated instrumental Drop."""

import json
from unittest.mock import MagicMock

import pytest

from services.rei_toei._loaders import load_rei_domain_knowledge, load_rei_persona
from services.rei_toei._lyric_layout import normalize_sung_layout
from services.rei_toei._models import ReiDomainKnowledge, SongConcept
from services.rei_toei._stage_policy import load_stage_policy
from services.rei_toei._song_tidy import tidy_song_sections
from services.rei_toei._suno_blocks import _append_normalized_section, _normalize_freeform_suno_reply
from services.rei_toei._suno_pipeline import assemble_suno_prompt, compose_lyrics


@pytest.fixture
def domain() -> ReiDomainKnowledge:
    knowledge = load_rei_domain_knowledge()
    stage_cues = knowledge.lyrical_structure["stage_cues"]
    stage_cues["active_profile"] = "shamanic_psytrance"
    # These short layout examples omit the extended-mix passages and fade.
    sections = stage_cues["profiles"]["shamanic_psytrance"]["sections"]
    for field in ("intro", "pre_chorus", "breakdown", "solo"):
        sections[field]["required"] = False
    sections["outro"]["cues"] = []
    return knowledge


@pytest.mark.parametrize("breakdown", [
    "[Glitch Breakdown] Raw pulse, digital surge",
    "[Glitch Breakdown] [Raw pulse, digital surge] [Neural code, new curse]",
    "Raw pulse, digital surge",
])
def test_relocated_lyrics_preserve_instrumental_breakdown_in_final_song(
    breakdown: str, caplog: pytest.LogCaptureFixture,
) -> None:
    knowledge = load_rei_domain_knowledge()
    knowledge.lyrical_structure["stage_cues"]["active_profile"] = "cyberpunk"
    concept = SongConcept(
        song_id="breakdown", title="Fracture", theme="a network repaired", mood="hopeful",
        bpm=140, genre_tags=[], narrative_arc="Broken paths reconnect",
        evidence_ids=[], generated_at="2026-12-11", lyric_language="english",
    )
    draft = {
        "intro": "[Dark Synth Pulse]\n[Intro Verse]\nThe room is waiting for the dawn",
        "verse_1": "Rain taps against the window\nA candle waits inside the room",
        "chorus": "We find our way through broken streets\nWe carry daylight in our hands",
        "verse_2": "The puddles catch the sunlight\nShe opens every curtain",
        "bridge": "The cables reach across the floor\nOur neighbours open every door",
        "drop": "[Distorted Bass Drop]\nThe rhythm carries us home",
        "solo": "[Distorted Synth Solo]", "breakdown": breakdown,
        "outro": "The house is warm again",
    }
    ollama = MagicMock()
    ollama._chat.return_value = json.dumps(draft)

    lyrics = compose_lyrics(concept, load_rei_persona(), knowledge, ollama=ollama)
    formatted = assemble_suno_prompt(concept, lyrics, knowledge).lyrics

    assert ollama._chat.call_count == 1
    assert "[Breakdown]\n[Glitch Breakdown]" in formatted
    assert formatted.index("[Breakdown]") < formatted.index("[Outro]")
    outro = formatted.split("[Outro]", 1)[1]
    assert "[Glitch Breakdown]" not in outro
    assert "Raw pulse, digital surge" in outro
    assert "[Raw pulse, digital surge]" not in formatted
    count = 2 if "Neural code" in breakdown else 1
    assert f"Moved {count} lyric line(s)" in caplog.text


def test_packed_draft_passes_the_chorus_and_language_gates_as_it_will_be_sung(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REI_SPANISH_LYRIC_PROBABILITY", "0.35")
    draft = {
        "verse_1": "(Whispered) Llamando la luz... calling the signal... En el viento... in the stream...",
        "chorus": "Fly, fly, divine medicine, Illuminate the road ahead. "
                  "(Vuela, vuela, medicina divina, Ilumina el camino que viene.)",
        "verse_2": "Like the condor in the high sky, Circling through the open air.",
        "bridge": "(Heal, heal, cleanse the body, Elevando la conciencia.)\n[Chant: Sana, sana]",
        "drop": "[Deep Bass Drop]\n(Frequency) Frecuencias bajan,\npulso profundo. (Rhythmic)",
        "outro": "Por el camino de la luz... Curaciones esta noche...(Whispered) Clear signal. Open road.",
    }
    concept = SongConcept(
        song_id="layout", title="Wind", theme="wings", mood="hopeful", bpm=138,
        genre_tags=[], narrative_arc="a night flight", evidence_ids=[], generated_at="2026-12-04",
        lyric_language="bilingual", bilingual_language="spanish",
    )
    ollama = MagicMock()
    ollama._chat.return_value = json.dumps(draft)

    lyrics = compose_lyrics(concept, load_rei_persona(), domain, ollama=ollama)
    result = assemble_suno_prompt(concept, lyrics, domain)

    assert ollama._chat.call_count == 1
    assert lyrics.chorus == (
        "Fly, fly, divine medicine,\nIlluminate the road ahead.\n"
        "Vuela, vuela, medicina divina,\nIlumina el camino que viene."
    )
    assert result.lyrics == (
        "[Verse 1]\n[Whispered]\nLlamando la luz...\ncalling the signal...\nEn el viento...\nin the stream...\n\n"
        f"[Chorus]\n{lyrics.chorus}\n\n"
        "[Verse 2]\nLike the condor in the high sky,\nCircling through the open air.\n\n"
        "[Bridge]\nHeal, heal, cleanse the body,\nElevando la conciencia.\n[Chant]\nSana, sana\n\n"
        "[Drop]\n[Deep Bass Drop]\n\n"
        "[Outro]\nPor el camino de la luz...\nCuraciones esta noche...\n[Whispered]\nClear signal.\nOpen road."
    )
    assert result.metadata["bpm"] == 138


def test_freeform_repairs_asides_and_an_already_malformed_drop(domain: ReiDomainKnowledge) -> None:
    policy = load_stage_policy(domain.lyrical_structure)
    sheet = (
        "[Verse 1]\n(Fly, fly) Vuela, vuela, medicina divina,\n"
        "ilumina el camino que viene. (Healing for all)\n"
        "[Bridge]\nelevando la conciencia. (Elevating)\n"
        "[Drop]\n[Deep Bass Drop]\n[Frequency) Frecuencias bajan,]\n"
        "[pulso profundo. (Rhythmic)]\n[Organic Percussion]\n[Filter Sweep]"
    )
    expected = (
        "[Verse 1]\nFly, fly\nVuela, vuela, medicina divina,\nilumina el camino que viene.\nHealing for all\n\n"
        "[Bridge]\nelevando la conciencia.\nElevating\n\n[Drop]\n[Deep Bass Drop]\n[Organic Percussion]\n[Filter Sweep]"
    )
    assert _normalize_freeform_suno_reply(sheet, policy) == expected
    assert _normalize_freeform_suno_reply(expected, policy) == expected


def test_layout_preserves_short_comma_phrases_vocalizations_and_pronunciation() -> None:
    text = "Signals intertwine, Patterns emerge.\n(Oh oh oh)\n[Chant] Sana, sana\n光の道\n[hikari no michi]"
    assert normalize_sung_layout(text) == text
    assert normalize_sung_layout("(English) I hear the signal. (Calling the signal home.)") == (
        "I hear the signal.\nCalling the signal home."
    )
    assert normalize_sung_layout("光の道\n[hikari no michi]\n(Whispered) Sigue la luz") == (
        "光の道\n[hikari no michi]\n[Whispered]\nSigue la luz"
    )


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("Pulse de vida, (Pulse de vida),", "Pulse de vida,\nPulse de vida,"),
        ("Signal of hope, (Signal of hope).", "Signal of hope,\nSignal of hope."),
        ("Carry the light, (Carry the light),", "Carry the light,\nCarry the light,"),
    ],
)
def test_parenthesized_lyric_repeats_keep_words_and_punctuation(
    source: str, expected: str,
) -> None:
    payload = {"bridge": source}
    tidy_song_sections(payload)
    assert payload["bridge"] == expected
    tidy_song_sections(payload)
    assert payload["bridge"] == expected
    assert _append_normalized_section([], source, "Bridge") == f"[Bridge]\n{expected}"
    sheet = f"[Bridge]\n{source}"
    assert _normalize_freeform_suno_reply(sheet) == f"[Bridge]\n{expected}"
