"""English/Patois quality review and bounded, name-preserving line repair."""

import copy
import json
import logging
from unittest.mock import MagicMock

import pytest

from services.rei_toei._loaders import load_rei_domain_knowledge
from services.rei_toei._models import LyricCompositionError, SongConcept
from services.rei_toei._patois import apply_patois_lines
from services.rei_toei._stage_policy import load_stage_policy


@pytest.fixture
def context():
    domain = copy.deepcopy(load_rei_domain_knowledge())
    domain.lyrical_structure["stage_cues"]["active_profile"] = "jungle_ragga"
    policy = load_stage_policy(domain.lyrical_structure)
    concept = SongConcept(
        "quality", "In Sync", "Spring AI and NetEmerge", "hopeful", 165, ["ragga jungle"],
        "A community finds its rhythm", [], "2026-12-15",
        lyric_language="bilingual", bilingual_language="patois",
    )
    return domain, policy, concept


def test_review_repairs_only_flagged_lines_after_patois_revoicing(context, monkeypatch) -> None:
    domain, policy, concept = context
    payload = {
        "verse_1": (
            "NetEmerge\nBright fahities, hanz entwined\nSpring AI stong an' clair\n"
            "[Chant] Shua wa yo\n(Pull up!)\nWe rise together"
        ),
    }
    monkeypatch.setattr("services.rei_toei._patois.random.sample", lambda population, k: [4])
    model = MagicMock()
    model._chat.side_effect = [
        '{"line_4": "Wi rise up together"}',
        json.dumps({"issues": {
            "line_0": "isolated_name",
            "line_1": "garbled",
            "line_2": "garbled",
        }}),
        json.dumps({
            "line_0": "NetEmerge carries the signal",
            "line_1": "Bright lights, our hands entwined",
            "line_2": "Spring AI shines strong and clear",
        }),
        '{"issues": {}}',
    ]

    apply_patois_lines(payload, 0.2, model, concept, domain, policy)

    assert payload["verse_1"] == (
        "NetEmerge carries the signal\nBright lights, our hands entwined\n"
        "Spring AI shines strong and clear\n[Chant] Shua wa yo\n(Pull up!)\nWi rise up together"
    )
    review_prompt = model._chat.call_args_list[1].args[1]
    assert "Wi rise up together" in review_prompt
    assert "Shua wa yo" not in review_prompt
    assert "(Pull up!)" not in review_prompt


def test_quality_repair_retries_when_a_proper_name_is_removed(context) -> None:
    domain, policy, concept = context
    payload = {"verse_1": "Spring AI stong an' clair\nNetEmerge\nWi deh yah"}
    model = MagicMock()
    model._chat.side_effect = [
        '{"issues": {"line_0": "garbled", "line_1": "isolated_name"}}',
        '{"line_0": "The system shines clear", "line_1": "The network rises"}',
        '{"line_0": "Spring AI shines strong and clear", "line_1": "NetEmerge lights the way"}',
        '{"issues": {}}',
    ]

    apply_patois_lines(payload, 0.0, model, concept, domain, policy)

    assert payload["verse_1"] == "Spring AI shines strong and clear\nNetEmerge lights the way\nWi deh yah"
    assert "preserve" in model._chat.call_args_list[2].args[1].lower()


def test_unverifiable_quality_review_fails_explicitly(context) -> None:
    domain, policy, concept = context
    payload = {"verse_1": "Wi deh yah"}
    model = MagicMock()
    model._chat.return_value = '{"issues": {"line_999": "unrecognized line"}}'

    with pytest.raises(LyricCompositionError, match="quality review"):
        apply_patois_lines(payload, 0.0, model, concept, domain, policy)

    assert payload == {"verse_1": "Wi deh yah"}


def test_clean_patois_song_is_not_rewritten(context) -> None:
    domain, policy, concept = context
    payload = {"verse_1": "Wi deh yah\n[Chant] Shua wa yo\n(Pull up!)\nSpring AI brings the light"}
    original = copy.deepcopy(payload)
    model = MagicMock()
    model._chat.return_value = '{"issues": {}}'

    apply_patois_lines(payload, 0.0, model, concept, domain, policy)

    assert payload == original
    assert model._chat.call_count == 1


def test_repair_retries_if_reported_bad_word_remains(context) -> None:
    domain, policy, concept = context
    payload = {"verse_1": "Bright fahities, hanz entwined"}
    model = MagicMock()
    model._chat.side_effect = [
        '{"0": "Bright fahities"}',
        '{"line_0": "Bright fahities, hands entwined"}',
        '{"line_0": "Bright lights, our hands entwined"}',
        '{}',
    ]

    apply_patois_lines(payload, 0.0, model, concept, domain, policy)

    assert payload["verse_1"] == "Bright lights, our hands entwined"
    assert "correct the garbled word" in model._chat.call_args_list[2].args[1].lower()


def test_review_does_not_treat_patois_as_an_isolated_name(context) -> None:
    domain, policy, concept = context
    payload = {"verse_1": "Wi deh yah"}
    model = MagicMock()
    model._chat.side_effect = ['{"line_0": "isolated_name"}', '{}']

    apply_patois_lines(payload, 0.0, model, concept, domain, policy)

    assert payload["verse_1"] == "Wi deh yah"
    assert model._chat.call_count == 2


def test_patois_repair_preserves_other_dialect_words(context, monkeypatch) -> None:
    domain, policy, concept = context
    payload = {"verse_1": "We dance together"}
    monkeypatch.setattr("services.rei_toei._patois.random.sample", lambda population, k: [0])
    model = MagicMock()
    model._chat.side_effect = [
        '{"line_0": "Wi deh yah garbl"}',
        '{"line_0": "garbl"}',
        '{"line_0": "We are here dancing"}',
        '{"line_0": "Wi deh yah dancing"}',
        '{}',
    ]

    apply_patois_lines(payload, 1.0, model, concept, domain, policy)

    assert payload["verse_1"] == "Wi deh yah dancing"
    assert "preserve the other patois words" in model._chat.call_args_list[3].args[1].lower()


def test_quality_repair_preserves_single_word_proper_names(context, monkeypatch) -> None:
    domain, policy, concept = context
    payload = {"verse_1": "London nights are briken"}
    monkeypatch.setattr("services.rei_toei._patois_quality._proper_names", lambda text: {"London"})
    model = MagicMock()
    model._chat.side_effect = [
        '{"line_0": "briken"}',
        '{"line_0": "City nights are bright"}',
        '{"line_0": "London nights are bright"}',
        '{}',
    ]

    apply_patois_lines(payload, 0.0, model, concept, domain, policy)

    assert payload["verse_1"] == "London nights are bright"
    assert "Preserve the proper name London" in model._chat.call_args_list[2].args[1]


def test_quality_repair_rejects_overlong_song_atomically(context) -> None:
    domain, policy, concept = context
    payload = {"verse_1": "Bright fahities", "other": "x" * 4980}
    original = copy.deepcopy(payload)
    model = MagicMock()
    model._chat.side_effect = [
        '{"line_0": "fahities"}',
        '{"line_0": "Bright lights are shining around the world"}',
        '{}',
    ]

    with pytest.raises(LyricCompositionError, match="5000-character"):
        apply_patois_lines(payload, 0.0, model, concept, domain, policy)

    assert payload == original


def test_quality_repair_rejects_duplicate_chorus_atomically(context) -> None:
    domain, policy, concept = context
    payload = {"chorus": "Shine together tonight\nShine togther tonight"}
    original = copy.deepcopy(payload)
    model = MagicMock()
    model._chat.side_effect = [
        '{"line_1": "togther"}',
        '{"line_1": "Shine together tonight"}',
        '{}',
    ]

    with pytest.raises(LyricCompositionError, match="distinct chorus"):
        apply_patois_lines(payload, 0.0, model, concept, domain, policy)

    assert payload == original


def test_unresolved_quality_repairs_fail_without_mutating_payload(context) -> None:
    domain, policy, concept = context
    payload = {"verse_1": "Bright fahities"}
    original = copy.deepcopy(payload)
    model = MagicMock()
    model._chat.side_effect = [
        '{"line_0": "fahities"}', '{"line_0": "Bright lights"}',
        '{"line_0": "lights"}', '{"line_0": "Bright skies"}',
        '{"line_0": "skies"}',
    ]

    with pytest.raises(LyricCompositionError, match="unresolved"):
        apply_patois_lines(payload, 0.0, model, concept, domain, policy)

    assert payload == original


def test_preview_keeps_unrepairable_original_and_warns(context, caplog) -> None:
    domain, policy, concept = context
    payload = {"verse_1": "Signals carry data tonight\nBright fahities in the night\n[Chant] Pull up"}
    original = copy.deepcopy(payload)
    model = MagicMock()
    model._chat.side_effect = [
        '{"line_0": "data", "line_1": "fahities"}',
        '{"line_0": "Signals carry data tonight", "line_1": "Bright lights in the night"}',
        '{"line_0": "Signals carry data tonight"}',
        '{"line_0": "Signals carry data tonight"}',
        '{"line_0": "data"}',
    ]
    warnings: list[str] = []

    with caplog.at_level(logging.WARNING):
        apply_patois_lines(payload, 0.0, model, concept, domain, policy, quality_warnings=warnings)

    assert payload["verse_1"] == "Signals carry data tonight\nBright lights in the night\n[Chant] Pull up"
    assert len(warnings) == 1
    assert "Signals carry data tonight" in warnings[0]
    assert "data" in warnings[0]
    assert "preview" in caplog.text.lower()

    model._chat.side_effect = [
        '{"line_0": "data", "line_1": "fahities"}',
        '{"line_0": "Signals carry data tonight", "line_1": "Bright lights in the night"}',
        '{"line_0": "Signals carry data tonight"}',
        '{"line_0": "Signals carry data tonight"}',
    ]
    with pytest.raises(LyricCompositionError, match="quality repair failed"):
        apply_patois_lines(original, 0.0, model, concept, domain, policy)
    assert original["verse_1"] == "Signals carry data tonight\nBright fahities in the night\n[Chant] Pull up"

    revoiced = {"verse_1": "We bring data tonight"}
    model._chat.side_effect = [
        '{"line_0": "Wi bring data tonight"}',
        '{"line_0": "data"}',
        '{"line_0": "Wi bring data tonight"}',
        '{"line_0": "Wi bring data tonight"}',
        '{"line_0": "Wi bring data tonight"}',
        '{"line_0": "data"}',
    ]
    warnings = []
    apply_patois_lines(revoiced, 1.0, model, concept, domain, policy, quality_warnings=warnings)
    assert revoiced["verse_1"] == "Wi bring data tonight"
    assert "Wi bring data tonight" in warnings[0]


def test_preview_warns_when_review_cannot_be_parsed(context) -> None:
    domain, policy, concept = context
    payload = {"verse_1": "Wi deh yah"}
    model = MagicMock()
    model._chat.return_value = '{"issues": {"line_999": "unrecognized line"}}'
    warnings: list[str] = []

    apply_patois_lines(payload, 0.0, model, concept, domain, policy, quality_warnings=warnings)

    assert payload == {"verse_1": "Wi deh yah"}
    assert len(warnings) == 1
    assert "review" in warnings[0].lower()
    model._chat.side_effect = ConnectionError("model unavailable")
    with pytest.raises(ConnectionError, match="model unavailable"):
        apply_patois_lines(payload, 0.0, model, concept, domain, policy, quality_warnings=[])
