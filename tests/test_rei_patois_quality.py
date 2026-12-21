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
            "NetEmerge\nBright fahities, hanz entwined\nSpring AI strnog an' clair\n"
            "[Chant] Shua wa yo\n(Pull up!)\nWe rise together"
        ),
    }
    monkeypatch.setattr("services.rei_toei._patois.random.sample", lambda population, k: [4])
    model = MagicMock()
    model._chat.side_effect = [
        '{"line_4": "Wi rise up together"}',
        '{"typos":["c1","c2"]}',
        json.dumps({
            "line_0": "NetEmerge carries the signal",
            "line_1": "Bright lights, our hands entwined",
            "line_2": "Spring AI shines strong and clear",
        }),
    ]

    apply_patois_lines(payload, 0.2, model, concept, domain, policy)

    assert payload["verse_1"] == (
        "NetEmerge carries the signal\nBright lights, our hands entwined\n"
        "Spring AI shines strong and clear\n[Chant] Shua wa yo\n(Pull up!)\nWi rise up together"
    )
    review_prompt = model._chat.call_args_list[1].args[1]
    assert "Wi rise up together" not in review_prompt
    assert "Shua wa yo" not in review_prompt
    assert "(Pull up!)" not in review_prompt


def test_quality_repair_retries_when_a_proper_name_is_removed(context) -> None:
    domain, policy, concept = context
    payload = {"verse_1": "Spring AI strnog an' clair\nNetEmerge\nWi deh yah"}
    model = MagicMock()
    model._chat.side_effect = [
        '{"typos":["c1"]}',
        '{"line_0": "The system shines clear", "line_1": "The network rises"}',
        '{"line_0": "Spring AI shines strong and clear", "line_1": "NetEmerge lights the way"}',
    ]

    apply_patois_lines(payload, 0.0, model, concept, domain, policy)

    assert payload["verse_1"] == "Spring AI shines strong and clear\nNetEmerge lights the way\nWi deh yah"
    assert "preserve" in model._chat.call_args_list[2].args[1].lower()


def test_unverifiable_quality_review_fails_explicitly(context) -> None:
    domain, policy, concept = context
    payload = {"verse_1": "Wi hear di garbl"}
    model = MagicMock()
    model._chat.return_value = '{"typos":["c999"]}'

    with pytest.raises(LyricCompositionError, match="quality review"):
        apply_patois_lines(payload, 0.0, model, concept, domain, policy)

    assert payload == {"verse_1": "Wi hear di garbl"}
    assert model._chat.call_count == 2


def test_clean_patois_song_is_not_rewritten(context) -> None:
    domain, policy, concept = context
    payload = {"verse_1": "Wi deh yah pon di concrete\n[Chant] Shua wa yo\n(Pull up!)\nSpring AI brings the light"}
    original = copy.deepcopy(payload)
    model = MagicMock()

    apply_patois_lines(payload, 0.0, model, concept, domain, policy)

    assert payload == original
    model._chat.assert_not_called()


def test_review_cannot_nominate_concrete_or_a_protected_name(context) -> None:
    domain, policy, concept = context
    concept.theme = "Chilliwack sound system"
    payload = {"verse_1": "Di soundbwoy rocks Chilliwack's concrete"}
    model = MagicMock()
    model._chat.side_effect = ['{"typos":["concrete"]}', '{"typos":[]}']

    apply_patois_lines(payload, 0.0, model, concept, domain, policy)

    candidates = json.loads(model._chat.call_args_list[0].args[1])
    assert [candidate["word"] for candidate in candidates.values()] == ["soundbwoy"]
    assert model._chat.call_count == 2
    assert payload["verse_1"] == "Di soundbwoy rocks Chilliwack's concrete"


def test_missing_review_vocabulary_does_not_pass_quality_gate(context, monkeypatch) -> None:
    domain, policy, concept = context
    monkeypatch.setattr("services.spacy_nlp._load_model", lambda _: None)
    model = MagicMock()
    payload = {"verse_1": "Wi hear di garbl"}

    with pytest.raises(LyricCompositionError, match="requires the local en_core_web_md vocabulary"):
        apply_patois_lines(payload, 0.0, model, concept, domain, policy)

    model._chat.assert_not_called()
    assert payload["verse_1"] == "Wi hear di garbl"


def test_repair_retries_if_reported_bad_word_remains(context) -> None:
    domain, policy, concept = context
    payload = {"verse_1": "Bright fahities, hanz entwined"}
    model = MagicMock()
    model._chat.side_effect = [
        '{"typos":["c1"]}',
        '{"line_0": "Bright fahities, hands entwined"}',
        '{"line_0": "Bright lights, our hands entwined"}',
    ]

    apply_patois_lines(payload, 0.0, model, concept, domain, policy)

    assert payload["verse_1"] == "Bright lights, our hands entwined"
    assert "correct the garbled word" in model._chat.call_args_list[2].args[1].lower()


def test_review_repairs_repeated_end_word_without_rewriting_previous_line(context) -> None:
    domain, policy, concept = context
    payload = {"verse_1": "Bass rises through the Air!\nWe lift our hands into the air."}
    model = MagicMock()
    model._chat.return_value = '{"line_1":"We lift our hands toward the sky"}'

    apply_patois_lines(payload, 0.0, model, concept, domain, policy)

    assert payload["verse_1"] == "Bass rises through the Air!\nWe lift our hands toward the sky"
    assert model._chat.call_args.kwargs["format"]["required"] == ["line_1"]
    assert "repeated end-word: air" in model._chat.call_args.args[1]


def test_contextual_spelling_candidate_does_not_replace_valid_word_everywhere(context) -> None:
    domain, policy, concept = context
    payload = {"verse_1": "The river flues past the mountan\nSmoke leaves through the chimney flues"}
    model = MagicMock()
    model._chat.side_effect = [
        '{"line_0":"The river flues past the mountain"}',
        '{"typos":["c1"]}',
        '{"line_0":"The river flows past the mountain"}',
        '{"typos":[]}',
    ]

    apply_patois_lines(payload, 0.0, model, concept, domain, policy)

    assert payload["verse_1"] == "The river flows past the mountain\nSmoke leaves through the chimney flues"
    candidates = json.loads(model._chat.call_args_list[1].args[1])
    assert [candidate["word"] for candidate in candidates.values()] == ["flues", "flues"]


def test_review_does_not_treat_patois_as_an_isolated_name(context) -> None:
    domain, policy, concept = context
    payload = {"verse_1": "Wi deh yah"}
    model = MagicMock()

    apply_patois_lines(payload, 0.0, model, concept, domain, policy)

    assert payload["verse_1"] == "Wi deh yah"
    model._chat.assert_not_called()


def test_patois_repair_preserves_other_dialect_words(context, monkeypatch) -> None:
    domain, policy, concept = context
    payload = {"verse_1": "We dance together"}
    monkeypatch.setattr("services.rei_toei._patois.random.sample", lambda population, k: [0])
    model = MagicMock()
    model._chat.side_effect = [
        '{"line_0": "Wi deh yah garbl"}',
        '{"typos":["c1"]}',
        '{"line_0": "We are here dancing"}',
        '{"line_0": "Wi deh yah dancing"}',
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
        '{"typos":["c1"]}',
        '{"line_0": "City nights are bright"}',
        '{"line_0": "London nights are bright"}',
    ]

    apply_patois_lines(payload, 0.0, model, concept, domain, policy)

    assert payload["verse_1"] == "London nights are bright"
    assert "Preserve the proper name London" in model._chat.call_args_list[2].args[1]


def test_quality_repair_can_correct_a_misspelled_proper_name(context, monkeypatch) -> None:
    domain, policy, concept = context
    payload = {"verse_1": "Victirian rain falls"}
    monkeypatch.setattr("services.rei_toei._patois_quality._spelling_issue", lambda text, concept: None)
    monkeypatch.setattr(
        "services.rei_toei._patois_quality._proper_names",
        lambda text: {"Victirian"} if "Victirian" in text else set(),
    )
    monkeypatch.setattr(
        "services.rei_toei._patois_quality._review",
        MagicMock(side_effect=[{"line_0": "garbled: Victirian"}, {}]),
    )
    model = MagicMock()
    model._chat.return_value = '{"line_0": "Victorian rain falls"}'

    apply_patois_lines(payload, 0.0, model, concept, domain, policy)

    assert payload["verse_1"] == "Victorian rain falls"


def test_quality_repair_rejects_overlong_song_atomically(context) -> None:
    domain, policy, concept = context
    payload = {"verse_1": "Bright fahities", "other": "x" * 4980}
    original = copy.deepcopy(payload)
    model = MagicMock()
    model._chat.side_effect = [
        '{"typos":["c1"]}',
        '{"line_0": "Bright lights are shining around the world"}',
    ]

    with pytest.raises(LyricCompositionError, match="5000-character"):
        apply_patois_lines(payload, 0.0, model, concept, domain, policy)

    assert payload == original


def test_quality_repair_rejects_duplicate_chorus_atomically(context) -> None:
    domain, policy, concept = context
    payload = {"chorus": "Shine together tonight\nShine togehtre tonight"}
    original = copy.deepcopy(payload)
    model = MagicMock()
    model._chat.side_effect = [
        '{"typos":["c1"]}',
        '{"line_1": "Shine together tonight"}',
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
        '{"typos":["c1"]}', '{"line_0": "Bright briken"}',
        '{"typos":["c1"]}', '{"line_0": "Bright garbl"}',
        '{"typos":["c1"]}',
    ]

    with pytest.raises(LyricCompositionError, match="unresolved"):
        apply_patois_lines(payload, 0.0, model, concept, domain, policy)

    assert payload == original


def test_preview_keeps_unrepairable_original_and_warns(context, caplog) -> None:
    domain, policy, concept = context
    payload = {"verse_1": "Signals carry garbl tonight\nBright fahities in the night\n[Chant] Pull up"}
    original = copy.deepcopy(payload)
    model = MagicMock()
    model._chat.side_effect = [
        '{"typos":["c1","c2"]}',
        '{"line_0": "Signals carry garbl tonight", "line_1": "Bright lights in the night"}',
        '{"line_0": "Signals carry garbl tonight"}',
        '{"line_0": "Signals carry garbl tonight"}',
        '{"typos":["c1"]}',
    ]
    warnings: list[str] = []

    with caplog.at_level(logging.WARNING):
        apply_patois_lines(payload, 0.0, model, concept, domain, policy, quality_warnings=warnings)

    assert payload["verse_1"] == "Signals carry garbl tonight\nBright lights in the night\n[Chant] Pull up"
    assert len(warnings) == 1
    assert "Signals carry garbl tonight" in warnings[0]
    assert "preview" in caplog.text.lower()

    model._chat.side_effect = [
        '{"typos":["c1","c2"]}',
        '{"line_0": "Signals carry garbl tonight", "line_1": "Bright lights in the night"}',
        '{"line_0": "Signals carry garbl tonight"}',
        '{"line_0": "Signals carry garbl tonight"}',
    ]
    with pytest.raises(LyricCompositionError, match="quality repair failed"):
        apply_patois_lines(original, 0.0, model, concept, domain, policy)
    assert original["verse_1"] == "Signals carry garbl tonight\nBright fahities in the night\n[Chant] Pull up"

    revoiced = {"verse_1": "We bring data tonight"}
    model._chat.side_effect = [
        '{"line_0": "Wi bring garbl tonight"}',
        '{"typos":["c1"]}',
        '{"line_0": "Wi bring garbl tonight"}',
        '{"line_0": "Wi bring garbl tonight"}',
        '{"line_0": "Wi bring garbl tonight"}',
        '{"typos":["c1"]}',
    ]
    warnings = []
    apply_patois_lines(revoiced, 1.0, model, concept, domain, policy, quality_warnings=warnings)
    assert revoiced["verse_1"] == "Wi bring garbl tonight"
    assert "Wi bring garbl tonight" in warnings[0]


def test_preview_warns_when_review_cannot_be_parsed(context) -> None:
    domain, policy, concept = context
    payload = {"verse_1": "Wi hear di garbl"}
    model = MagicMock()
    model._chat.return_value = '{"issues": {"line_999": "unrecognized line"}}'
    warnings: list[str] = []

    apply_patois_lines(payload, 0.0, model, concept, domain, policy, quality_warnings=warnings)

    assert payload == {"verse_1": "Wi hear di garbl"}
    assert len(warnings) == 1
    assert "review" in warnings[0].lower()
    model._chat.side_effect = ConnectionError("model unavailable")
    with pytest.raises(ConnectionError, match="model unavailable"):
        apply_patois_lines(payload, 0.0, model, concept, domain, policy, quality_warnings=[])


@pytest.mark.parametrize("word", ["Konkreet", "Rahmble", "Sillence", "shifft", "patarn-patterns", "Eh-cho"])
def test_spelling_gate_detects_reported_respellings(word: str) -> None:
    from services.rei_toei._patois_spelling import suspicious_spelling

    assert suspicious_spelling(word)


@pytest.mark.parametrize("line", [
    "Wi deh yah pon di riddim", "Soundbwoy bring di bass", "NetEmerge and Spring AI",
    "Rumble, rumble", "sound-system", "Massive pull up", "Wi nah stop",
])
def test_spelling_gate_keeps_dialect_names_and_repetition(line: str) -> None:
    from services.rei_toei._patois_spelling import suspicious_spelling

    assert suspicious_spelling(line) is None


def test_spelling_gate_does_not_change_words_in_theme(context) -> None:
    from services.rei_toei._patois_spelling import suspicious_spelling

    assert suspicious_spelling("Sillence sings tonight", "A singer named Sillence") is None


def test_spelling_gate_detects_generalized_stutters_and_doubled_letters(monkeypatch) -> None:
    from services.rei_toei._patois_spelling import suspicious_spelling

    vocab = MagicMock()
    vocab.vectors = [1]
    vocab.has_vector.side_effect = lambda word: word in {"moonlight", "riddim"}
    monkeypatch.setattr("services.spacy_nlp._load_model", lambda _: MagicMock(vocab=vocab))

    assert suspicious_spelling("Digtal-digital skies") == "Digtal-digital"
    assert suspicious_spelling("moonllight rising") == "moonllight"
    assert suspicious_spelling("riddim sound-system rumble-rumble tick-tock") is None
    assert suspicious_spelling("Moonllight sings", protected_names=lambda _: {"Moonllight"}) is None


def test_spelling_gate_restores_revoiced_line_before_review(context, monkeypatch, caplog) -> None:
    domain, policy, concept = context
    payload = {"verse_1": "[Chant] Spring AI shakes the sound"}
    monkeypatch.setattr("services.rei_toei._patois.random.sample", lambda population, k: [0])
    model = MagicMock()
    model._chat.side_effect = ['{"line_0": "Spring AI fi fii pon di sound"}']

    with caplog.at_level(logging.INFO):
        apply_patois_lines(payload, 1.0, model, concept, domain, policy)

    assert payload["verse_1"] == "[Chant] Spring AI shakes the sound"
    assert model._chat.call_count == 1
    assert "Revoiced 0/1" in caplog.text


def test_restored_line_still_requires_a_usable_review(context, monkeypatch) -> None:
    domain, policy, concept = context
    monkeypatch.setattr("services.rei_toei._patois.random.sample", lambda population, k: [0])
    model = MagicMock()
    model._chat.side_effect = [
        '{"line_0": "Wi hear di sillence"}',
        '{"typos":["c999"]}', '{"typos":["c999"]}',
    ]
    payload = {"verse_1": "We hear the garbl"}
    warnings: list[str] = []

    apply_patois_lines(payload, 1.0, model, concept, domain, policy, quality_warnings=warnings)

    assert payload["verse_1"] == "We hear the garbl"
    assert any("review could not be completed" in warning for warning in warnings)


def test_spelling_fallback_preserves_other_revoiced_lines_and_count(context, monkeypatch, caplog) -> None:
    domain, policy, concept = context
    monkeypatch.setattr("services.rei_toei._patois.random.sample", lambda population, k: [0, 1])
    model = MagicMock()
    model._chat.side_effect = [
        '{"line_0": "NetEmerge pon di Konkreet", "line_1": "Wi dance pon di riddim"}',
        '{}',
    ]
    payload = {"verse_1": "NetEmerge shakes the concrete\nWe dance to the rhythm"}

    with caplog.at_level(logging.INFO):
        apply_patois_lines(payload, 1.0, model, concept, domain, policy)

    assert payload["verse_1"] == "NetEmerge shakes the concrete\nWi dance pon di riddim"
    assert "Revoiced 1/2" in caplog.text


def test_normal_fallback_fails_if_restored_line_cannot_be_reviewed(context, monkeypatch) -> None:
    domain, policy, concept = context
    monkeypatch.setattr("services.rei_toei._patois.random.sample", lambda population, k: [0])
    model = MagicMock()
    model._chat.side_effect = [
        '{"line_0": "Wi hear di sillence"}',
        '{"typos":["c999"]}', '{"typos":["c999"]}',
    ]
    payload = {"verse_1": "We hear the garbl"}

    with pytest.raises(LyricCompositionError, match="quality review"):
        apply_patois_lines(payload, 1.0, model, concept, domain, policy)
    assert payload["verse_1"] == "We hear the garbl"


def test_spelling_gate_repairs_draft_lines_before_model_review(context) -> None:
    domain, policy, concept = context
    payload = {"verse_1": "Sillence breaks\nPatarn-patterns shifft\nNetEmerge holds the riddim"}
    model = MagicMock()
    model._chat.side_effect = [
        '{"line_0": "Silence breaks", "line_1": "Patterns shift"}',
        '{}',
    ]

    apply_patois_lines(payload, 0.0, model, concept, domain, policy)

    assert payload["verse_1"] == "Silence breaks\nPatterns shift\nNetEmerge holds the riddim"
    assert "Sillence breaks" in model._chat.call_args_list[0].args[1]
    assert model._chat.call_count == 1


def test_spelling_repair_still_enforces_chorus_uniqueness(context) -> None:
    domain, policy, concept = context
    payload = {"chorus": "Silence breaks\nSillence breaks"}
    model = MagicMock()
    model._chat.side_effect = ['{"line_0": "Silence breaks"}', '{}']

    with pytest.raises(LyricCompositionError, match="distinct chorus"):
        apply_patois_lines(payload, 0.0, model, concept, domain, policy)

    assert payload["chorus"] == "Silence breaks\nSillence breaks"


def test_spelling_gate_warns_preview_and_fails_normal_when_repair_exhausted(context) -> None:
    domain, policy, concept = context
    original = {"verse_1": "Sillence breaks"}
    model = MagicMock()
    model._chat.return_value = '{"line_0": "Sillence breaks"}'
    preview = copy.deepcopy(original)
    warnings: list[str] = []

    apply_patois_lines(preview, 0.0, model, concept, domain, policy, quality_warnings=warnings)

    assert preview == original
    assert any("Sillence breaks" in warning for warning in warnings)
    with pytest.raises(LyricCompositionError, match="spelling"):
        apply_patois_lines(original, 0.0, model, concept, domain, policy)
    assert original == {"verse_1": "Sillence breaks"}


def test_patois_prompts_guide_spelling_and_theme_hook(context, monkeypatch) -> None:
    from services.rei_toei._loaders import load_rei_persona
    from services.rei_toei._lyric_prompts import build_lyric_prompts

    domain, policy, concept = context
    concept.theme = "Night drive. Hook: Midnight run pon di Highway One"
    system, user = build_lyric_prompts(
        concept, load_rei_persona(), domain, None, lyric_language="bilingual",
        generation_language="english", translate_mode=False, japanese_target_percent=25,
    )
    assert "phonetic misspellings" in system
    assert "build the chorus around its central imagery and meaning" in user
    assert "adapt the wording naturally" in user
    assert "Midnight run pon di Highway One" in user

    monkeypatch.setattr("services.rei_toei._patois.random.sample", lambda population, k: [0])
    model = MagicMock()
    model._chat.side_effect = ['{"line_0": "Wi ride pon di riddim"}', '{}']
    apply_patois_lines({"verse_1": "We ride with the rhythm"}, 1.0, model, concept, domain, policy)
    assert "natural Patois" in model._chat.call_args_list[0].args[0]
    assert "brief English code-switches are fine when natural" in model._chat.call_args_list[0].args[0]
    assert "Use di, wid and an'" in model._chat.call_args_list[0].args[0]
