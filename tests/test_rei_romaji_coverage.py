"""Regression tests for full Romaji coverage and joined verb endings."""

import pytest

from services.rei_toei._lyric_romaji import (
    _generate_hepburn_romaji,
    _verify_and_correct_romaji_lines,
)
from services.rei_toei._suno_pipeline import (
    _append_normalized_section,
    _backfill_missing_romaji_cues,
)


@pytest.mark.parametrize(
    ("japanese", "expected"),
    [
        ("セグメント化される", "segumentoka sareru"),
        ("記憶に刻まれる", "kioku ni kizamareru"),
        ("光って消えた", "hikatte kieta"),
        ("止まらない", "tomaranai"),
        ("見られなかった", "mirarenakatta"),
        ("読んだり書いたり", "yondari kaitari"),
        ("SQLで探査", "SQL de tansa"),
        ("駅で待って", "eki de matte"),
    ],
)
def test_generate_hepburn_romaji_joins_verb_endings(japanese: str, expected: str) -> None:
    assert _generate_hepburn_romaji(japanese) == expected


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("セグメント化される\n[segumentoka sa reru]", "セグメント化される\n[segumentoka sareru]"),
        (
            "波形が光り輝く\n[hakei ga hikari kagayaku]\nWaveforms shine bright,",
            "波形が光り輝く\n[hakei ga hikarikagayaku]\nWaveforms shine bright,",
        ),
        (
            "記憶に刻まれる\n[Kioku ni kizama reru] [Etched in memory]",
            "記憶に刻まれる\n[Kioku ni kizamareru] [Etched in memory]",
        ),
        ("コードが舞う\n[Kōdo ga ma u]", "コードが舞う\n[Kōdo ga mau]"),
    ],
)
def test_existing_cues_with_split_verb_endings_are_joined(source: str, expected: str) -> None:
    payload = {"verse_1": source}

    assert _verify_and_correct_romaji_lines(payload) == 1
    assert payload["verse_1"] == expected


@pytest.mark.parametrize(
    "source",
    [
        "セグメント化される\n[segumentoka sareru]",
        "コードが舞う\n[Kōdo ga mau]",
        "メモリに記憶し,\n[memori ni kioku shi,]",
        "接続点から始まる\n[setsuzoku ten kara hajimaru]",
    ],
)
def test_correctly_spaced_cues_are_left_alone(source: str) -> None:
    payload = {"verse_1": source}

    assert _verify_and_correct_romaji_lines(payload) == 0
    assert payload["verse_1"] == source


def test_formatted_suno_section_joins_split_verb_endings() -> None:
    blocks: list[str] = []
    result = _append_normalized_section(
        blocks, "セグメント化される\n[segumentoka sa reru]", "Verse 1"
    )

    assert "[segumentoka sareru]" in result
    assert "sa reru" not in result
    assert blocks == [result]


@pytest.mark.parametrize("source", [
    "Fraserの囁きに雨が答える",
    "Fraserの囁きに雨が答える\n[no sasayaki ni ame ga kotaeru]",
    "Fraserの囁きに雨が答える [no sasayaki ni ame ga kotaeru]",
])
def test_known_latin_name_is_transliterated_before_romaji(source: str) -> None:
    result = _append_normalized_section([], source, "Verse 1")

    assert "フレーザーの囁きに雨が答える" in result
    assert "[fureezaa no sasayaki ni ame ga kotaeru]" in result
    assert "[no sasayaki ni ame ga kotaeru]" not in result


@pytest.mark.parametrize(("source", "expected"), [
    ("雨のFraser Valleyに光る", "雨のフレーザーバレーに光る"),
    ("Rei Toeiは歌う", "レイ・トーエイは歌う"),
    ("Yale Roadの雨", "エール通りの雨"),
])
def test_configured_proper_names_are_transliterated_inside_japanese(source: str, expected: str) -> None:
    result = _append_normalized_section([], source, "Verse 1")

    assert f"\n{expected}\n[" in result
    assert source not in result


@pytest.mark.parametrize("source", ["未知のAlderの風", "Alderの風", "Alder Groveの風"])
def test_unknown_latin_name_is_not_dropped_from_romaji(source: str) -> None:
    result = _append_normalized_section([], source, "Verse 1")

    lyric, cue = result.splitlines()[1:]
    assert lyric == source
    assert "Alder" in cue
    if "Grove" in source:
        assert "Grove" in cue


def test_known_names_in_english_lines_and_bracketed_cues_are_unchanged() -> None:
    result = _append_normalized_section(
        [], "Fraser is calling\n星が光る\n[hoshi ga hikaru] [Fraser glows]", "Verse 1",
    )

    assert "Fraser is calling" in result
    assert "星が光る\n[hoshi ga hikaru]" in result
    assert "Fraser glows" in result


def test_english_lead_with_known_name_is_not_transliterated() -> None:
    result = _append_normalized_section([], "Fraser dances, 星が光る", "Verse 1")

    assert "Fraser dances, 星が光る" in result
    assert "[hoshi ga hikaru]" in result


@pytest.mark.parametrize("source", [
    "Alderの風\n[no kaze]",
    "Alderの風 [no kaze]",
])
def test_unknown_name_repairs_truncated_romaji(source: str) -> None:
    result = _append_normalized_section([], source, "Verse 1")

    assert "Alderの風\n[Alder no kaze]" in result
    assert "[no kaze]" not in result


def test_pure_japanese_and_valid_romaji_are_unchanged() -> None:
    source = "星が光る\n[hoshi ga hikaru]"

    assert _append_normalized_section([], source, "Verse 1") == f"[Verse 1]\n{source}"


def test_unknown_name_remains_in_fallback_romaji(monkeypatch: pytest.MonkeyPatch) -> None:
    from services.rei_toei import _lyric_romaji

    monkeypatch.setattr(_lyric_romaji, "_get_sudachi_dictionary", lambda: None)

    result = _append_normalized_section([], "Alderの風", "Verse 1")

    assert "Alderの風\n[Alder no kaze]" in result


def test_accented_unknown_name_is_retained_in_romaji() -> None:
    result = _append_normalized_section([], "Joséの風", "Verse 1")

    assert "Joséの風\n[José no kaze]" in result


def test_backfill_cues_every_uncued_japanese_line() -> None:
    japanese_lines = [
        "データ流れる",
        "波形が光る",
        "記憶に刻まれる",
        "無限ループ",
        "遅延が生じる",
        "コードが舞う",
        "信号が混乱する",
        "最後は静寂",
    ]
    payload = {"verse_1": "\n".join(japanese_lines)}

    added = _backfill_missing_romaji_cues(payload)

    lines = payload["verse_1"].splitlines()
    assert added == len(japanese_lines)
    assert len(lines) == len(japanese_lines) * 2
    for index in range(0, len(lines), 2):
        assert lines[index] == japanese_lines[index // 2]
        assert lines[index + 1].startswith("[") and lines[index + 1].endswith("]")


def test_backfill_keeps_english_lines_sung_and_skips_cued_lines() -> None:
    payload = {
        "verse_1": "データ流れる\n[deeta nagareru]\nData streams\n波形が光る\nWaveforms shine",
    }

    added = _backfill_missing_romaji_cues(payload)

    assert added == 1
    assert payload["verse_1"] == (
        "データ流れる\n[deeta nagareru]\nData streams\n"
        "波形が光る\n[hakei ga hikaru]\nWaveforms shine"
    )


@pytest.mark.parametrize(
    ("chinese", "japanese"),
    [("和谐", "調和"), ("数据", "データ"), ("连接", "接続"), ("记忆", "記憶")],
)
def test_simplified_chinese_words_become_japanese_with_romaji(chinese: str, japanese: str) -> None:
    result = _append_normalized_section([], f"混乱中、{chinese}に\nIn chaos, harmony", "Bridge")

    assert chinese not in result
    assert f"混乱中、{japanese}に\n[" in result
    assert "In chaos, harmony" in result
