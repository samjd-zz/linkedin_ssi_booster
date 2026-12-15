"""Rei prompt logs are opt-in, file-only, and preserve the sent messages."""

import logging
import stat
from pathlib import Path
from unittest.mock import Mock

import pytest

from services.rei_toei import _prompt_log
from services.rei_toei._hook_translation import translate_hook_texts
from services.rei_toei._patois import _rewrite_lines
from services.rei_toei._prompt_log import rei_chat


def test_prompt_logging_is_disabled_by_default(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    monkeypatch.delenv("REI_TOEI_LOG_PROMPTS", raising=False)
    directory = Mock(return_value=tmp_path)
    monkeypatch.setattr(_prompt_log, "get_rei_toei_dir", directory)
    ollama = Mock()
    ollama._chat.return_value = "result"

    assert rei_chat(ollama, "system", "user", stage="Lyric draft", max_tokens=10) == "result"
    directory.assert_not_called()
    ollama._chat.assert_called_once_with("system", "user", max_tokens=10)
    assert not list(tmp_path.iterdir())


def test_prompt_log_appends_exact_messages_without_printing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("REI_TOEI_LOG_PROMPTS", "true")
    monkeypatch.setattr(_prompt_log, "get_rei_toei_dir", lambda: tmp_path)
    ollama = Mock()
    ollama._chat.return_value = "result"
    system = "System instructions\n日本語"
    user = "User request\nSecond line"

    rei_chat(ollama, system, user, stage="Lyric draft", max_tokens=42, format="json")
    rei_chat(ollama, "repair system", "repair user", stage="Lyric repair", max_tokens=20)

    path = tmp_path / "rei_ollama_prompts.log"
    contents = path.read_text(encoding="utf-8")
    assert f"--- SYSTEM ---\n{system}\n\n--- USER ---\n{user}\n" in contents
    assert "--- SYSTEM ---\nrepair system\n\n--- USER ---\nrepair user\n" in contents
    assert '--- REQUESTED OUTPUT FORMAT ---\n"json"' in contents
    assert contents.index("Lyric draft") < contents.index("Lyric repair")
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert capsys.readouterr().out == ""
    ollama._chat.assert_any_call(system, user, max_tokens=42, format="json")
    ollama._chat.assert_any_call("repair system", "repair user", max_tokens=20)


def test_prompt_log_failure_warns_and_preserves_generation(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("REI_TOEI_LOG_PROMPTS", "true")
    monkeypatch.setattr(_prompt_log, "get_rei_toei_dir", lambda: tmp_path / "missing")
    ollama = Mock()
    ollama._chat.return_value = "result"

    with caplog.at_level(logging.WARNING):
        assert rei_chat(ollama, "system", "user", stage="draft", max_tokens=10) == "result"
    assert "Could not write Rei Ollama prompt log" in caplog.text
    ollama._chat.assert_called_once()


def test_translation_logs_the_actual_batched_prompt(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    monkeypatch.setenv("REI_TOEI_LOG_PROMPTS", "true")
    monkeypatch.setattr(_prompt_log, "get_rei_toei_dir", lambda: tmp_path)
    ollama = Mock()
    ollama._chat.return_value = '{"1": "光が輝く"}'

    translate_hook_texts(["The light shines"], ollama, context="A hopeful song")

    system, user = ollama._chat.call_args.args
    contents = (tmp_path / "rei_ollama_prompts.log").read_text(encoding="utf-8")
    assert "Japanese hook translation" in contents
    assert f"--- SYSTEM ---\n{system}\n\n--- USER ---\n{user}\n" in contents
    assert "The light shines" in contents


def test_patois_rewrite_logs_each_requested_line(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    monkeypatch.setenv("REI_TOEI_LOG_PROMPTS", "true")
    monkeypatch.setattr(_prompt_log, "get_rei_toei_dir", lambda: tmp_path)
    ollama = Mock()
    ollama._chat.return_value = '{"line_0": "Mek di light shine"}'
    accepted = Mock()

    errors = _rewrite_lines(
        ollama, "Patois system", "Revoice these lines",
        {"line_0": {"text": "Let the light shine"}}, accepted, 1, "Patois rewrite",
    )

    assert not errors
    accepted.assert_called_once_with("line_0", "Mek di light shine")
    system, user = ollama._chat.call_args.args
    contents = (tmp_path / "rei_ollama_prompts.log").read_text(encoding="utf-8")
    assert "Patois rewrite" in contents
    assert f"--- SYSTEM ---\n{system}\n\n--- USER ---\n{user}\n" in contents
