"""
Rei Toei Configuration and Enums

Author: Shawn Jackson Dyck
"""

import os
from enum import Enum
from pathlib import Path

LYRIC_LANGUAGES = ("english", "japanese", "bilingual", "trilingual")
JAPANESE_LYRIC_MODES = frozenset({"japanese", "bilingual", "trilingual"})


class MusicMode(Enum):
    """Music generation mode"""
    SUNO = "suno"
    STRUDEL = "strudel"


class ReiToeiConfig:
    """Configuration for Rei Toei service from environment variables"""
    
    def __init__(self):
        self.enabled = os.getenv("REI_TOEI_ENABLED", "true").lower() == "true"
        self.default_bpm = int(os.getenv("REI_TOEI_DEFAULT_BPM", "142"))
        # Genre hints for legacy profiles without explicit musical-style settings.
        self.default_genre = os.getenv(
            "REI_TOEI_DEFAULT_GENRE", "industrial techno, cyberpop, ai vocaloid"
        )
        
        # DoT validation configuration
        self.dot_validation_enabled = os.getenv("REI_TOEI_DOT_VALIDATION_ENABLED", "true").lower() == "true"
        self.dot_min_truth_gradient = float(os.getenv("REI_TOEI_DOT_MIN_TRUTH_GRADIENT", "0.6"))
        
        # Strudel configuration
        self.strudel_default_bars = int(os.getenv("REI_TOEI_STRUDEL_DEFAULT_BARS", "16"))
        
        # Sam's persona graph integration
        self.use_sam_persona = os.getenv("REI_TOEI_USE_SAM_PERSONA", "true").lower() == "true"

        # Bilingual mode pairs English with the selected language within one song.
        lyric_language = os.getenv("REI_LYRIC_LANGUAGE", "bilingual").strip().lower()
        if lyric_language not in LYRIC_LANGUAGES:
            raise ValueError(f"REI_LYRIC_LANGUAGE must be one of: {', '.join(LYRIC_LANGUAGES)}")
        self.lyric_language = lyric_language
        self.bilingual_language = os.getenv("REI_BILINGUAL_LANGUAGE", "japanese").strip().lower()
        if self.bilingual_language not in {"japanese", "spanish", "patois"}:
            raise ValueError("REI_BILINGUAL_LANGUAGE must be one of: japanese, spanish, patois")
        self.allow_patois_jungle_dnb = (
            os.getenv("REI_ALLOW_PATOIS_JUNGLE_DNB", "false").strip().lower()
            in {"1", "true", "yes", "on"}
        )
        japanese_probability = float(
            os.getenv("REI_JAPANESE_LYRIC_PROBABILITY", "0.25")
        )
        if not 0.0 <= japanese_probability <= 1.0:
            raise ValueError("REI_JAPANESE_LYRIC_PROBABILITY must be between 0.0 and 1.0")
        self.japanese_lyric_probability = japanese_probability
        self.spanish_lyric_probability = float(os.getenv("REI_SPANISH_LYRIC_PROBABILITY", "0.25"))
        if not 0.0 <= self.spanish_lyric_probability <= 1.0:
            raise ValueError("REI_SPANISH_LYRIC_PROBABILITY must be between 0.0 and 1.0")
        if lyric_language == "trilingual":
            self.spanish_mix_targets(lyric_language, self.bilingual_language)

        # Bilingual strategy: "translate" writes the song in English, then
        # translates selected hook lines in batches (Argos fallback);
        # "generate" asks the model to write bilingual lyrics directly.
        strategy = os.getenv("REI_BILINGUAL_STRATEGY", "translate").strip().lower()
        if strategy not in {"translate", "generate"}:
            raise ValueError("REI_BILINGUAL_STRATEGY must be one of: translate, generate")
        self.bilingual_strategy = strategy
        max_hook_lines = int(os.getenv("REI_BILINGUAL_MAX_HOOK_LINES", "40"))
        if max_hook_lines < 1:
            raise ValueError("REI_BILINGUAL_MAX_HOOK_LINES must be at least 1")
        self.bilingual_max_hook_lines = max_hook_lines
        self.argos_model_dir = Path(
            os.getenv("REI_ARGOS_MODEL_DIR", "models/argos/translate-en_ja")
        )

        # Theme diversity and title uniqueness tuning
        self.theme_pool_size = max(1, int(os.getenv("REI_TOEI_THEME_POOL_SIZE", "50")))
        self.recent_title_window = max(1, int(os.getenv("REI_TOEI_RECENT_TITLE_WINDOW", "100")))

        repeat_penalty = float(os.getenv("REI_TOEI_THEME_REPEAT_PENALTY", "0.05"))
        # Clamp to [0.01, 1.0] where lower values penalize repeats more strongly.
        self.theme_repeat_penalty = max(0.01, min(1.0, repeat_penalty))

        jitter_ratio = float(os.getenv("REI_TOEI_THEME_JITTER_RATIO", "0.30"))
        # Clamp to [0.0, 0.5] to avoid unstable weight swings.
        self.theme_jitter_ratio = max(0.0, min(0.5, jitter_ratio))
        
        # File paths
        self.persona_path = Path("data/avatar/rei_toei_persona_graph.json")
        self.domain_knowledge_path = Path("data/avatar/rei_toei_domain_knowledge.json")
        self.strudel_patterns_path = Path("data/avatar/rei_toei_strudel_patterns.json")

    def spanish_mix_targets(self, language: str, bilingual_language: str) -> dict[str, float]:
        """Return the sung-line targets for direct modes that include Spanish."""
        spanish = self.spanish_lyric_probability
        if language == "bilingual" and bilingual_language == "spanish":
            return {"English": 1.0 - spanish, "Spanish": spanish}
        if language == "trilingual":
            japanese = self.japanese_lyric_probability
            if japanese + spanish >= 1.0:
                raise ValueError(
                    "In trilingual mode, REI_JAPANESE_LYRIC_PROBABILITY + "
                    "REI_SPANISH_LYRIC_PROBABILITY must be less than 1.0 to leave room for English"
                )
            return {"English": 1.0 - (japanese + spanish), "Japanese": japanese, "Spanish": spanish}
        return {}

    @staticmethod
    def _patois_probability() -> float:
        name = "REI_PATOIS_LYRIC_PROBABILITY"
        try:
            probability = float(os.getenv(name, "0.25"))
        except ValueError as exc:
            raise ValueError(f"{name} must be a number between 0.0 and 1.0") from exc
        if not 0.0 <= probability <= 1.0:
            raise ValueError(f"{name} must be between 0.0 and 1.0")
        return probability

    def patois_probability_for(
        self, language: str, bilingual_language: str, profile: str,
        *, allow_patois_jungle_dnb: bool = False,
    ) -> float | None:
        """Validate the opt-in music mode, including manually supplied concepts."""
        if bilingual_language != "patois":
            return None
        dnb_override = profile == "jungle_dnb" and (
            allow_patois_jungle_dnb or self.allow_patois_jungle_dnb
        )
        if language != "bilingual" or (profile != "jungle_ragga" and not dnb_override):
            raise ValueError(
                "REI_BILINGUAL_LANGUAGE=patois requires REI_LYRIC_LANGUAGE=bilingual "
                "and the jungle_ragga profile (or explicit jungle_dnb Patois override)"
            )
        return self._patois_probability()

    def language_for_profile(
        self, profile: str, *, allow_patois_jungle_dnb: bool = False,
    ) -> tuple[str, str]:
        """Resolve profile language defaults while keeping Patois on ragga by default."""
        if profile == "jungle_ragga":
            return "bilingual", "patois"
        if profile == "jungle_dnb":
            enabled = allow_patois_jungle_dnb or self.allow_patois_jungle_dnb
            if enabled and (self.lyric_language != "bilingual" or self.bilingual_language != "patois"):
                raise ValueError(
                    "jungle_dnb Patois override requires REI_LYRIC_LANGUAGE=bilingual "
                    "and REI_BILINGUAL_LANGUAGE=patois"
                )
            return "bilingual", "patois" if enabled else "japanese"
        return self.lyric_language, self.bilingual_language
