"""Rei's Ollama request boundary: optional file-only prompt logging and Suno-safe replies."""

import json
import logging
import os
from datetime import datetime
from typing import TYPE_CHECKING, Any, Literal

from services.rei_toei._suno_blocklist import scrub_suno_value
from services.shared import get_rei_toei_dir

if TYPE_CHECKING:
    from services.ollama_service import OllamaService

logger = logging.getLogger(__name__)


def rei_chat(
    ollama: "OllamaService",
    system: str,
    user: str,
    *,
    stage: str,
    max_tokens: int,
    format: Literal["", "json"] | dict[str, Any] | None = None,
) -> str:
    """Log the complete Rei prompt when enabled, make the request, and rewrite Suno-blocked words."""
    if os.getenv("REI_TOEI_LOG_PROMPTS", "false").strip().lower() in {"true", "1", "yes", "on"}:
        try:
            path = get_rei_toei_dir() / "rei_ollama_prompts.log"
            timestamp = datetime.now().astimezone().isoformat(timespec="seconds")
            entry = (
                f"\n{'=' * 72}\n{timestamp} | {stage}\n"
                f"{'=' * 72}\n\n--- SYSTEM ---\n{system}\n\n--- USER ---\n{user}\n"
                f"\n--- REQUESTED OUTPUT FORMAT ---\n{json.dumps(format, ensure_ascii=False, indent=2)}\n"
            )
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as log:
                log.write(entry)
        except OSError as exc:
            logger.warning("Could not write Rei Ollama prompt log: %s", exc)
    if format is None:
        reply = ollama._chat(system, user, max_tokens=max_tokens)
    else:
        reply = ollama._chat(system, user, max_tokens=max_tokens, format=format)
    return scrub_suno_value(reply)
