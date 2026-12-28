"""Patois chant repair preserves sung words before strict final validation."""

import copy
import json
from unittest.mock import MagicMock

import pytest

from services.rei_toei._loaders import load_rei_domain_knowledge, load_rei_persona
from services.rei_toei._models import Lyrics, ReiDomainKnowledge, SongConcept
from services.rei_toei._suno_pipeline import assemble_suno_prompt, compose_lyrics


@pytest.fixture
def domain(monkeypatch: pytest.MonkeyPatch) -> ReiDomainKnowledge:
    monkeypatch.setattr("services.rei_toei._patois_quality.review_patois_quality", lambda *args: None)
    monkeypatch.setenv("REI_LYRIC_LANGUAGE", "bilingual")
    monkeypatch.setenv("REI_BILINGUAL_LANGUAGE", "patois")
    monkeypatch.setenv("REI_ALLOW_PATOIS_JUNGLE_DNB", "true")
    monkeypatch.setenv("REI_PATOIS_LYRIC_PROBABILITY", "0")
    knowledge = copy.deepcopy(load_rei_domain_knowledge())
    knowledge.lyrical_structure["stage_cues"]["active_profile"] = "jungle_dnb"
    return knowledge


def _concept() -> SongConcept:
    return SongConcept(
        "chants", "Stadium Lights", "a football celebration", "joyful", 170,
        ["jungle"], "The crowd celebrates together", [], "2026-12-12",
        lyric_language="bilingual", bilingual_language="patois",
    )


def _draft() -> dict[str, str]:
    return {
        "intro": "[Jungle Breakbeat Intro]",
        "verse_1": "We gather beneath the stadium lights\nThe crowd begins to roar",
        "chorus": "LIFT THE TROPHY TO THE SKY\nLET THE WHOLE PARISH SHINE",
        "verse_2": "The players lift their hands together\nThe night belongs to us",
        "bridge": "We waited through the years\nNow every voice rings clear",
        "drop": "[Jungle Breakbeat Drop]",
        "outro": "The last bass note fades away",
    }


@pytest.mark.parametrize("field,chant", [
    ("chorus", "[Chant Fourteen years]"),
    ("drop", "[Chant Fourteen years]"),
    ("drop", "[Chant] Fourteen years"),
])
@pytest.mark.parametrize("probability", ["0", "0.25"])
def test_composition_repairs_chants_without_redrafting(
    domain: ReiDomainKnowledge, field: str, chant: str, probability: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REI_PATOIS_LYRIC_PROBABILITY", probability)
    monkeypatch.setattr("services.rei_toei._patois.random.sample", lambda population, k: list(population)[:k])
    draft = _draft()
    draft[field] += f"\n{chant}"
    model = MagicMock()

    def respond(_system: str, user: str, **kwargs: object) -> str:
        if "Rewrite these lines:" not in user:
            return json.dumps(draft)
        schema = kwargs["format"]
        assert isinstance(schema, dict)
        replacements = ["Wi gather beneath di stadium lights", "Di crowd a start fi roar", "Lif di trophy to di sky"]
        return json.dumps(dict(zip(schema["required"], replacements)))

    model._chat.side_effect = respond

    lyrics = compose_lyrics(_concept(), load_rei_persona(), domain, ollama=model)
    formatted = assemble_suno_prompt(_concept(), lyrics, domain).lyrics

    assert model._chat.call_count == (1 if probability == "0" else 2)
    assert "[Chant]\nFourteen years" in formatted
    assert "[MC Toasting]" not in formatted
    assert "[Chant Fourteen years]" not in formatted
    assert formatted.count("Fourteen years") == 1
    assert "[Jungle Breakbeat Drop]" in formatted
    assert "[Chant]" not in (lyrics.drop or "")


@pytest.mark.parametrize("field", ["chorus", "drop", "intro"])
def test_direct_assembly_repairs_chant_but_keeps_unknown_cues_invalid(
    domain: ReiDomainKnowledge, field: str,
) -> None:
    draft = _draft()
    draft[field] = draft.get(field, "") + "\n[Chant Fourteen years]"
    lyrics = Lyrics(evidence_ids=[], **draft)

    formatted = assemble_suno_prompt(_concept(), lyrics, domain).lyrics

    assert "[Chant]\nFourteen years" in formatted
    assert "[MC Toasting]" not in formatted
    assert getattr(lyrics, field) == draft[field]
    lyrics.chorus += "\n[Unapproved mystery direction]"
    with pytest.raises(ValueError, match="unapproved"):
        assemble_suno_prompt(_concept(), lyrics, domain)


def test_composition_removes_prompt_metadata_before_revoicing(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REI_PATOIS_LYRIC_PROBABILITY", "0.25")
    monkeypatch.setattr("services.rei_toei._patois.random.sample", lambda population, k: list(population)[-k:])
    draft = _draft()
    draft["outro"] = (
        "One sneaky wink before he slips away\nInto the heart of a Holly Jolly day\n"
        "Mood: playful_technical\nBPM: 172\nGenre tags: jungle, drum and bass"
    )
    model = MagicMock()

    def respond(_system: str, user: str, **kwargs: object) -> str:
        if "Rewrite these lines:" not in user:
            return json.dumps(draft)
        assert "Mood:" not in user and "BPM:" not in user and "Genre tags:" not in user
        schema = kwargs["format"]
        assert isinstance(schema, dict)
        return json.dumps(dict(zip(schema["required"], [
            "Wi wait through di years", "Now every voice ring clear", "One likkle wink before him slip away",
        ])))

    model._chat.side_effect = respond
    lyrics = compose_lyrics(_concept(), load_rei_persona(), domain, ollama=model)
    prompt = assemble_suno_prompt(_concept(), lyrics, domain)

    assert model._chat.call_count == 2
    assert "One likkle wink before him slip away" in prompt.lyrics
    assert not any(label in prompt.lyrics for label in ("Mood:", "BPM:", "Genre tags:"))
    assert "jungle" in prompt.suno_prompt.lower()


def test_direct_assembly_removes_metadata_without_mutating_lyrics(
    domain: ReiDomainKnowledge,
) -> None:
    draft = _draft()
    draft["outro"] += "\nMood: playful_technical\nBPM: 172\nGenre tags: jungle, drum and bass"
    lyrics = Lyrics(evidence_ids=[], **draft)

    prompt = assemble_suno_prompt(_concept(), lyrics, domain)

    assert "The last bass note fades away" in prompt.lyrics
    assert not any(label in prompt.lyrics for label in ("Mood:", "BPM:", "Genre tags:"))
    assert lyrics.outro == draft["outro"]


def test_revoicing_retries_metadata_instead_of_accepting_it(
    domain: ReiDomainKnowledge, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("REI_PATOIS_LYRIC_PROBABILITY", "0.1")
    monkeypatch.setattr("services.rei_toei._patois.random.sample", lambda population, k: list(population)[:k])
    model = MagicMock()
    responses = iter([
        json.dumps(_draft()),
        '{"line_0": "Mood: playful_technical"}',
        '{"line_0": "Wi gather beneath di stadium lights"}',
    ])
    model._chat.side_effect = lambda *args, **kwargs: next(responses)

    lyrics = compose_lyrics(_concept(), load_rei_persona(), domain, ollama=model)

    assert model._chat.call_count == 3
    assert "Wi gather beneath di stadium lights" in lyrics.verse_1
