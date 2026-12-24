"""Tests for English-first bilingual lyrics: hook selection, batched translation, Argos fallback."""

import json
import logging
from pathlib import Path
from typing import List, Optional
from unittest.mock import MagicMock

import pytest

from services.rei_toei import _argos_fallback, _hook_translation
from services.rei_toei._config import ReiToeiConfig
from services.rei_toei._hook_translation import (
    HookLine,
    clean_translation,
    insert_hook_translations,
    japanese_line_target,
    parse_batched_translations,
    select_hook_lines,
    to_plain_form,
    translate_hook_texts,
)
from services.rei_toei._japanese_glossary import JAPANESE_PROPER_NAME_GLOSSARY
from services.rei_toei._lyric_romaji import _generate_hepburn_romaji
from services.rei_toei._lyric_prompts import build_lyric_prompts
from services.rei_toei._loaders import load_rei_domain_knowledge
from services.rei_toei._models import Lyrics, ReiDomainKnowledge, ReiPersonaGraph, SongConcept
from services.rei_toei._stage_policy import load_stage_policy
from services.rei_toei._suno_blocks import _build_suno_lyric_blocks
from services.rei_toei._suno_pipeline import assemble_suno_prompt, compose_lyrics

pytestmark = pytest.mark.usefixtures("cyberpop_stage_defaults")

SONG = {
    "intro": "[Instrumental Build]\n(Ahh ahh ahh)\nData seeds float on binary dreams",
    "verse_1": (
        "[Verse 1]\nBinary leaves of code, seeds of light\nWhispering through lines at night\n\n"
        "They hold the promise of new growth\nBorn from bits and bytes' soft touch"
    ),
    "pre_chorus": "[Pre-Chorus]\nLatency is their dance, a step too late\nEchoes in the network's fate",
    "chorus": "[Chorus]\nBlossom from data seeds\nNew cyberforms arise\nRooted deep we thrive",
    "verse_2": (
        "[Verse 2]\nA glitch disrupts the flow\nSome mutate, some let go\n\n"
        "Fighting back they learn to grow\nStronger in the undertow"
    ),
    "bridge": (
        "[Bridge]\nRoots of code through broken ground\nEvery fallen seed is found\n"
        "Where the binary meets the fall\nOne last bloom outlives it all"
    ),
    "drop": "[Drop]\n(bass drop)\nElectron sparks in the air\nBattle rages, codes give voice",
    "solo": "[Solo]\n[Chiptune Arpeggio]",
    "outro": "[Outro]\nData seeds at a brand-new dawn\nNew networks, reborn and strong",
}


class FakeArgos:
    def __init__(self, outputs: List[Optional[str]]) -> None:
        self.outputs = outputs
        self.calls: List[List[str]] = []

    def translate(self, lines: List[str]) -> List[Optional[str]]:
        self.calls.append(list(lines))
        return self.outputs[: len(lines)]


def _concept() -> SongConcept:
    return SongConcept(
        song_id="song", title="Data Seeds", theme="growth", mood="hopeful", bpm=142,
        genre_tags=["cyberpop"], narrative_arc="seeds bloom", evidence_ids=[],
        generated_at="2026-11-01", lyric_language="bilingual",
    )


def _persona() -> ReiPersonaGraph:
    return ReiPersonaGraph(
        schema_version="1", identity={"name": "Rei"}, personality_traits=[],
        musical_expertise={}, production_knowledge={"lyrical_approach": {}},
        communication_style={"tone": "digital"}, knowledge_sources={},
        creative_process={}, constraints={}, comparison_to_sam={},
    )


def _domain() -> ReiDomainKnowledge:
    return ReiDomainKnowledge(
        schema_version="1", music_theory={}, tidal_cycles_syntax={},
        genre_production_techniques={}, bpm_and_mood={}, synth_selection_guidelines={},
        lyrical_structure={}, technical_metaphor_library={}, suno_prompt_templates={},
        production_notes={},
    )


@pytest.fixture
def translate_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    monkeypatch.setenv("REI_BILINGUAL_STRATEGY", "translate")
    monkeypatch.setenv("REI_JAPANESE_LYRIC_PROBABILITY", "0.15")
    monkeypatch.setenv("REI_ARGOS_MODEL_DIR", str(tmp_path / "no-model"))
    monkeypatch.setattr(_argos_fallback, "_CACHE", {})
    return tmp_path


@pytest.mark.parametrize(
    ("sung", "ratio", "max_lines", "expected"),
    [(24, 0.0, 8, 0), (24, 0.15, 8, 4), (60, 0.25, 8, 8), (10, 0.05, 8, 2), (4, 0.05, 8, 1), (0, 0.5, 8, 0)],
)
def test_japanese_line_target_hits_ratio_after_insertion(sung, ratio, max_lines, expected):
    assert japanese_line_target(sung, ratio, max_lines) == expected


def test_select_hook_lines_starts_with_chorus_and_spreads_across_sections():
    hooks = select_hook_lines(dict(SONG), 0.15, 8)

    assert [(h.field, h.text) for h in hooks] == [
        ("chorus", "Blossom from data seeds"),
        ("verse_1", "Binary leaves of code, seeds of light"),
        ("verse_2", "A glitch disrupts the flow"),
        ("bridge", "Roots of code through broken ground"),
    ]


def test_select_hook_lines_skips_cues_japanese_short_and_duplicate_lines():
    payload = {
        "chorus": "[Chorus]\n(Oh oh oh)\n信号が走る\nGo\nHold the light tonight\nHold the light tonight",
        "verse_1": "[Verse 1]\nHold the light tonight\nA quiet room remembers",
    }

    hooks = select_hook_lines(payload, 0.9, 8)

    assert [h.text for h in hooks] == ["Hold the light tonight", "A quiet room remembers"]
    assert hooks[0].index == 4


def test_translation_prompt_locks_rei_toei_to_fixed_japanese_glossary() -> None:
    prompt = _hook_translation.build_translation_prompt(
        ["Rei Toei walks beneath the lights", "The city wakes"],
    )

    assert "Rei Toei -> レイ・トーエイ" in prompt
    assert "Preserve the listed Japanese spelling exactly" in prompt
    assert "レイトオトギ" not in prompt
    assert "Follow the supplied proper-name glossary exactly" in _hook_translation.TRANSLATION_SYSTEM_PROMPT


def test_translation_prompt_includes_all_local_and_persona_names() -> None:
    prompt = _hook_translation.build_translation_prompt(
        list(JAPANESE_PROPER_NAME_GLOSSARY),
    )

    for source, japanese in JAPANESE_PROPER_NAME_GLOSSARY.items():
        assert f"{source} -> {japanese}" in prompt


def test_japanese_generation_prompt_receives_proper_name_glossary() -> None:
    domain = load_rei_domain_knowledge()
    system, prompt = build_lyric_prompts(
        _concept(), _persona(), domain, None,
        lyric_language="bilingual", generation_language="bilingual",
        translate_mode=False, japanese_target_percent=25,
    )

    combined_prompt = f"{system}\n{prompt}"
    for source, japanese in JAPANESE_PROPER_NAME_GLOSSARY.items():
        assert source in combined_prompt
        assert japanese in combined_prompt


@pytest.mark.parametrize(("language", "targets"), [
    ("japanese", None),
    ("bilingual", None),
    ("trilingual", {"English": 0.5, "Japanese": 0.25, "Spanish": 0.25}),
])
def test_japanese_generation_prompts_request_katakana_proper_names(language, targets) -> None:
    system, prompt = build_lyric_prompts(
        _concept(), _persona(), load_rei_domain_knowledge(), None,
        lyric_language=language, generation_language=language, translate_mode=False,
        japanese_target_percent=25, spanish_mix_targets=targets,
    )

    combined = system + prompt
    assert "proper nouns in Katakana" in combined
    assert "Fraser" in combined and "フレーザー" in combined


def test_translation_prompt_requests_katakana_for_other_proper_names() -> None:
    assert "foreign proper nouns in Katakana" in _hook_translation.TRANSLATION_SYSTEM_PROMPT


@pytest.mark.parametrize(("language", "targets"), [
    ("japanese", None),
    ("bilingual", None),
    ("trilingual", {"English": 0.5, "Japanese": 0.25, "Spanish": 0.25}),
])
def test_japanese_generation_prompts_request_modern_orthography(language, targets) -> None:
    system, prompt = build_lyric_prompts(
        _concept(), _persona(), load_rei_domain_knowledge(), None,
        lyric_language=language, generation_language=language, translate_mode=False,
        japanese_target_percent=25, spanish_mix_targets=targets,
    )

    assert "modern Japanese orthography" in system + prompt


def test_translation_repairs_latin_name_in_japanese_line() -> None:
    translated = parse_batched_translations(
        json.dumps({"1": "Fraserの囁きに雨が答える"}, ensure_ascii=False),
        expected=1, sources=["Fraser whispers in the rain"],
    )

    assert translated == ["フレーザーの囁きに雨が答える"]


def test_translation_normalizes_wrong_rei_toei_phonetic_split() -> None:
    translated = parse_batched_translations(
        json.dumps({"1": "レイトオトギが光を運ぶ"}, ensure_ascii=False),
        expected=1,
    )

    assert translated == ["レイ・トーエイが光を運ぶ"]


@pytest.mark.parametrize(
    ("source", "incorrect", "canonical"),
    [
        ("Rei Toei crosses town", "レイトオトギが歩く", "レイ・トーエイが歩く"),
        ("We meet in Chilliwack", "チリワクで会う", "チリワックで会う"),
        ("We walk on Yale Road", "レール通りを歩く", "エール通りを歩く"),
    ],
)
def test_translation_repairs_source_name_mistranslations(source, incorrect, canonical) -> None:
    translated = parse_batched_translations(
        json.dumps({"1": incorrect}, ensure_ascii=False),
        expected=1,
        sources=[source],
    )

    assert translated == [canonical]


def test_final_lyrics_repair_names_before_refreshing_bracketed_romaji() -> None:
    lyrics = Lyrics(
        verse_1="レイトオトギはチリワクへ向かう\n[rei totei wa chiriwaku e mukau]",
        chorus="夜明けまで歩く",
        verse_2="",
        bridge="",
        evidence_ids=[],
    )

    formatted = "\n".join(_build_suno_lyric_blocks(_concept(), lyrics, load_stage_policy()))

    assert "レイ・トーエイはチリワックへ向かう" in formatted
    assert "レイトオトギ" not in formatted
    assert "チリワク" not in formatted
    expected_romaji = _generate_hepburn_romaji("レイ・トーエイはチリワックへ向かう")
    assert f"[{expected_romaji}]" in formatted


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("データの種から咲け", "データの種から咲け"),
        ('1. "光の種"', "光の種"),
        ("夢を描く [yume o egaku]", "夢を描く"),
        ("「夜明けの光」。", "夜明けの光"),
        ("電子火花在空中", "電子火花が空に舞う"),
        ("SQLで探す", "SQLで探す"),
        ("信号のサージ、周波数のswell", None),
        ("ネオンの囁きが消えます", "ネオンの囁きが消える"),
        ("数据流动了", None),
        ("我们的数据", None),
        ("Blossom from data seeds", None),
        ("📐が揺れ動く", None),
        ("霧の中、📐が浮かぶ", None),
        ("", None),
        (None, None),
        ("あ" * 60, None),
    ],
)
def test_clean_translation_keeps_only_usable_japanese(raw, expected):
    assert clean_translation(raw) == expected


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        ('{"translations": ["光の種", "夢を描く"]}', ["光の種", "夢を描く"]),
        ('["光の種", "夢を描く"]', ["光の種", "夢を描く"]),
        ('{"2": "夢を描く", "1": "光の種"}', ["光の種", "夢を描く"]),
        ('{"translations": [{"ja": "光の種"}, "Not Japanese"]}', ["光の種", None]),
        ('Here you go: {"translations": ["光の種", "夢を描く"]}', ["光の種", "夢を描く"]),
        ('{"translations": ["光の種"]}', [None, None]),
        ('{"2": "夢を描く"}', [None, "夢を描く"]),
        ('{"translations": {"1": "光の種"}}', ["光の種", None]),
        ("not json", [None, None]),
    ],
)
def test_parse_batched_translations_rejects_misaligned_replies(reply, expected):
    assert parse_batched_translations(reply, 2) == expected


@pytest.mark.parametrize(
    ("line", "expected"),
    [("流れを破壊します", "流れを破壊する"), ("囁きが死にます", "囁きが死ぬ"), ("光が見えます", "光が見える"),
     ("夢を読みます", "夢を読む"), ("光っています", "光っている"), ("これは夢です", "これは夢"), ("夢を描く", "夢を描く")],
)
def test_to_plain_form_turns_polite_endings_into_lyric_form(line, expected):
    assert to_plain_form(line) == expected


def test_translate_hook_texts_uses_one_call_and_argos_for_rejected_lines(monkeypatch, tmp_path):
    argos = FakeArgos(["グリッチは流れを破壊します"])
    monkeypatch.setattr(_hook_translation, "get_argos_translator", lambda _: argos)
    ollama = MagicMock()
    ollama._chat.return_value = json.dumps({"translations": ["光の種", "数据流动了"]}, ensure_ascii=False)

    translations, counts = translate_hook_texts(
        ["SEEDS OF LIGHT", "A glitch disrupts the flow"], ollama, tmp_path, context="Data Seeds"
    )

    assert translations == ["光の種", "グリッチは流れを破壊する"]
    assert counts == {"ollama": 1, "argos": 1, "failed": 0}
    assert ollama._chat.call_count == 1
    prompt = ollama._chat.call_args.args[1]
    assert "1. Seeds of light" in prompt and "all 2 numbers" in prompt and "Data Seeds" in prompt
    assert argos.calls == [["A glitch disrupts the flow"]]


def test_translate_hook_texts_sends_no_emoji_and_rejects_emoji_replies(monkeypatch, tmp_path):
    argos = FakeArgos(["信号が揺れ動く"])
    monkeypatch.setattr(_hook_translation, "get_argos_translator", lambda _: argos)
    ollama = MagicMock()
    ollama._chat.return_value = json.dumps({"1": "📐が揺れ動く", "2": "データの盾"}, ensure_ascii=False)

    translations, counts = translate_hook_texts(
        ["Glitching signals ⚡", "DATA SHIELD ✨"], ollama, tmp_path
    )

    assert translations == ["信号が揺れ動く", "データの盾"]
    assert counts == {"ollama": 1, "argos": 1, "failed": 0}
    prompt = ollama._chat.call_args.args[1]
    assert "1. Glitching signals\n2. Data shield" in prompt
    assert "emoji" in ollama._chat.call_args.args[0]
    assert argos.calls == [["Glitching signals"]]


def test_translate_hook_texts_falls_back_when_ollama_fails(monkeypatch, tmp_path):
    argos = FakeArgos(["光の種", "Nope"])
    monkeypatch.setattr(_hook_translation, "get_argos_translator", lambda _: argos)
    ollama = MagicMock()
    ollama._chat.side_effect = RuntimeError("Ollama unreachable")

    translations, counts = translate_hook_texts(["Seeds of light", "Hold on"], ollama, tmp_path)

    assert translations == ["光の種", None]
    assert counts == {"ollama": 0, "argos": 1, "failed": 1}


def test_translate_hook_texts_without_argos_leaves_failed_lines_english(monkeypatch, tmp_path):
    monkeypatch.setattr(_hook_translation, "get_argos_translator", lambda _: None)
    ollama = MagicMock()
    ollama._chat.return_value = "{}"

    translations, counts = translate_hook_texts(["Seeds of light"], ollama, tmp_path)

    assert translations == [None]
    assert counts["failed"] == 1


def test_translation_runner_failure_stops_batches_and_preserves_prior_results(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    lines = ["Seeds of light"] * 25
    argos = FakeArgos(["光の種"] * 15)
    monkeypatch.setattr(_hook_translation, "get_argos_translator", lambda _: argos)
    ollama = MagicMock()
    ollama._chat.side_effect = [
        json.dumps({str(i): "光の種" for i in range(1, 11)}, ensure_ascii=False),
        RuntimeError("model runner unexpectedly stopped"),
    ]
    with caplog.at_level(logging.INFO):
        translations, counts = translate_hook_texts(lines, ollama, tmp_path)

    assert translations == ["光の種"] * 25
    assert counts == {"ollama": 10, "argos": 15, "failed": 0}
    assert ollama._chat.call_count == 2
    assert argos.calls == [lines[10:]]
    progress = [
        record.getMessage() for record in caplog.records
        if record.name == _hook_translation.__name__
        and record.getMessage().startswith("🌐 Bilingual lyric translation:")
    ]
    assert progress == [
        "🌐 Bilingual lyric translation: batch 1/3 (line count: 10)",
        "🌐 Bilingual lyric translation: batch 2/3 (line count: 10)",
    ]
    assert "skipping remaining Ollama batches" in caplog.text


def test_insert_hook_translations_puts_japanese_above_its_english_line():
    payload = {"bridge": "[Bridge]\nRoots of code\nEvery seed is found\nOne last bloom"}
    hooks = [HookLine("bridge", 1, "Roots of code"), HookLine("bridge", 3, "One last bloom")]

    inserted = insert_hook_translations(payload, hooks, ["コードの根", None])
    assert inserted == 1
    assert payload["bridge"] == "[Bridge]\nコードの根\nRoots of code\nEvery seed is found\nOne last bloom"

    payload = {"bridge": "[Bridge]\nRoots of code\nEvery seed is found\nOne last bloom"}
    insert_hook_translations(payload, hooks, ["コードの根", "最後の花"])
    assert payload["bridge"].splitlines() == [
        "[Bridge]", "コードの根", "Roots of code", "Every seed is found", "最後の花", "One last bloom",
    ]


def test_get_argos_translator_returns_none_without_model(monkeypatch, tmp_path, caplog):
    monkeypatch.setattr(_argos_fallback, "_CACHE", {})

    with caplog.at_level(logging.INFO):
        assert _argos_fallback.get_argos_translator(tmp_path / "missing") is None

    assert "download-argos-en-ja.sh" in caplog.text


def test_config_rejects_unknown_bilingual_strategy(monkeypatch):
    monkeypatch.setenv("REI_BILINGUAL_STRATEGY", "magic")
    with pytest.raises(ValueError, match="REI_BILINGUAL_STRATEGY"):
        ReiToeiConfig()


def test_config_defaults_to_translate_strategy(monkeypatch):
    monkeypatch.delenv("REI_BILINGUAL_STRATEGY", raising=False)
    config = ReiToeiConfig()
    assert config.bilingual_strategy == "translate"
    assert config.bilingual_max_hook_lines == 40


def test_compose_lyrics_translate_mode_writes_english_then_adds_japanese_hooks(
    translate_env: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    ollama = MagicMock()
    replies = iter([
        json.dumps(SONG),
        json.dumps({"translations": ["データの種から咲け", "コードの葉、光の種", "グリッチが流れを乱す", "壊れた地面を貫く根"]}, ensure_ascii=False),
    ])
    logs_at_call: list[list[str]] = []

    def respond(*_args: object, **_kwargs: object) -> str:
        logs_at_call.append([record.getMessage() for record in caplog.records])
        return next(replies)

    ollama._chat.side_effect = respond

    with caplog.at_level(logging.INFO):
        lyrics = compose_lyrics(_concept(), _persona(), _domain(), ollama=ollama)
        prompt = assemble_suno_prompt(_concept(), lyrics, _domain())

    assert ollama._chat.call_count == 2
    assert not any("🌐 Bilingual lyric translation:" in message for message in logs_at_call[0])
    assert logs_at_call[1].index("Lyric composition succeeded on attempt 1") < logs_at_call[1].index(
        "🌐 Bilingual lyric translation: batch 1/1 (line count: 4)"
    )
    song_system_prompt = ollama._chat.call_args_list[0].args[0]
    assert "natural English only" in song_system_prompt
    assert "Target:" not in song_system_prompt
    chorus_lines = lyrics.chorus.splitlines()
    if chorus_lines and chorus_lines[0].casefold() == "[chorus]":
        chorus_lines = chorus_lines[1:]
    assert chorus_lines[:2] == ["データの種から咲け", "BLOSSOM FROM DATA SEEDS"]
    assert "データの種から咲け\n[deeta no" in prompt.lyrics
    assert "グリッチが流れを乱す\n[guritchi ga nagare o midasu]\nA glitch disrupts the flow" in prompt.lyrics


def test_compose_lyrics_translate_mode_fails_when_all_translations_fail(translate_env):
    ollama = MagicMock()
    ollama._chat.side_effect = [json.dumps(SONG), "not json"]

    with pytest.raises(RuntimeError, match="Japanese"):
        compose_lyrics(_concept(), _persona(), _domain(), ollama=ollama)

    assert ollama._chat.call_count == 2


def test_zero_japanese_target_keeps_english_song(translate_env, monkeypatch):
    monkeypatch.setenv("REI_JAPANESE_LYRIC_PROBABILITY", "0")
    ollama = MagicMock()
    ollama._chat.return_value = json.dumps(SONG)
    lyrics = compose_lyrics(_concept(), _persona(), _domain(), ollama=ollama)
    prompt = assemble_suno_prompt(_concept(), lyrics, _domain())
    assert "BLOSSOM FROM DATA SEEDS" in prompt.lyrics
    assert ollama._chat.call_count == 1


def test_select_hook_lines_meets_a_high_ratio_with_several_lines_per_section():
    payload = {field: value for field, value in SONG.items()}
    payload["verse_1"] += "\nSilver rain on the server farm\nWe hum the boot song soft and low"
    payload["verse_2"] += "\nThe old core sleeps beneath the snow\nNew sparks remember how to glow"

    hooks = select_hook_lines(payload, 0.33, 40)

    sung = sum(1 for v in payload.values() for l in v.splitlines() if l.strip() and l.strip()[0] not in "[(")
    assert len(hooks) == japanese_line_target(sung, 0.33, 40) > 8
    assert len(hooks) / (sung + len(hooks)) == pytest.approx(0.33, abs=0.03)
    assert all(sum(1 for h in hooks if h.field == f) >= 2 for f in ("chorus", "verse_1", "verse_2", "bridge"))


def test_translate_hook_texts_batches_long_lists(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(_hook_translation, "get_argos_translator", lambda _: None)
    lines = [f"Line number {i} glows" for i in range(13)]
    ollama = MagicMock()
    ollama._chat.side_effect = [
        json.dumps({str(i + 1): f"光る行{i}" for i in range(_hook_translation.TRANSLATION_BATCH_SIZE)}, ensure_ascii=False),
        json.dumps({"1": "光る行十", "3": "光る行十二"}, ensure_ascii=False),
    ]

    with caplog.at_level(logging.INFO):
        translations, counts = translate_hook_texts(lines, ollama, tmp_path)
        progress = [
            record.getMessage() for record in caplog.records
            if record.name == _hook_translation.__name__
            and record.getMessage().startswith("🌐 Bilingual lyric translation:")
        ]
        caplog.clear()
        empty_translations, empty_counts = translate_hook_texts([], ollama, tmp_path)

    assert ollama._chat.call_count == 2
    assert translations[0] == "光る行0" and translations[10] == "光る行十"
    assert translations[11] is None and translations[12] == "光る行十二"
    assert counts == {"ollama": 12, "argos": 0, "failed": 1}
    assert progress == [
        "🌐 Bilingual lyric translation: batch 1/2 (line count: 10)",
        "🌐 Bilingual lyric translation: batch 2/2 (line count: 3)",
    ]
    assert empty_translations == []
    assert empty_counts == {"ollama": 0, "argos": 0, "failed": 0}
    assert not caplog.records


def test_translate_mode_fails_when_revision_replies_remain_unparseable(
    translate_env: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    """Unparseable revisions cannot silently restore the rejected draft."""
    borrowed = dict(
        SONG,
        bridge="[Bridge]\nBlossom from data seeds\nNew cyberforms arise\nOne last bloom outlives it all",
    )
    ollama = MagicMock()
    ollama._chat.side_effect = [json.dumps(borrowed)] + ['{"verse_1": "broken'] * 4

    with caplog.at_level(logging.WARNING):
        with pytest.raises(RuntimeError, match="after 5 attempts"):
            compose_lyrics(_concept(), _persona(), _domain(), ollama=ollama)

    assert ollama._chat.call_count == 5
    assert "Draft reused" in caplog.text
    assert "No song was generated" in caplog.text
    assert "Reusing last valid draft" not in caplog.text
    assert "fallback" not in caplog.text.lower()
