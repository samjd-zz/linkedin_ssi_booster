"""
Unit tests for Rei Toei service

Tests cover:
- Loader functions for persona, domain knowledge, and pattern library
- Service initialization and lazy loading
- Helper methods (BPM, synth selection, pattern matching)
- ID generation

Author: Shawn Jackson Dyck
"""

import json
import logging
import os
import re
import pytest

from pathlib import Path
from unittest.mock import patch, mock_open, MagicMock

from services.rei_toei_service import (
    ReiToeiConfig,
    MusicMode,
    ReiPersonaGraph,
    ReiDomainKnowledge,
    StrudelPatternTemplate,
    StrudelPatternLibrary,
    Theme,
    SongConcept,
    Lyrics,
    LyricsValidationResult,
    SunoPrompt,
    SunoTask,
    StrudelPattern,
    ValidationResult,
    ExecutionResult,
    load_rei_persona,
    load_rei_domain_knowledge,
    load_strudel_patterns,
    ReiToeiService,
    get_rei_service,
    extract_themes,
    choose_diverse_theme,
    ensure_unique_rei_title,
    generate_song_concept,
    compose_lyrics,
    validate_lyrics_with_dot,
    assemble_suno_prompt,
    map_concept_to_pattern,
    generate_strudel_code,
    validate_strudel_syntax,
    execute_strudel_pattern,
    save_pattern_to_library,
    load_pattern_from_library,
)
from services.avatar_intelligence._models import ExtractedEvidenceFact

pytestmark = pytest.mark.usefixtures("cyberpop_stage_defaults")


@pytest.fixture(autouse=True)
def inline_mocked_async_io(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep mocked HTTP and stdio tests out of executor shutdown waits."""
    async def inline_to_thread(func, /, *args, **kwargs):
        return func(*args, **kwargs)

    monkeypatch.setattr("asyncio.to_thread", inline_to_thread)


# ============================================================================
# Test Fixtures
# ============================================================================

@pytest.fixture(autouse=True)
def _single_pass_bilingual(monkeypatch: pytest.MonkeyPatch) -> None:
    """These tests cover the one-pass "generate" bilingual strategy; the
    English-first "translate" strategy is covered in test_rei_hook_translation.py."""
    monkeypatch.setenv("REI_BILINGUAL_STRATEGY", "generate")


@pytest.fixture
def mock_persona_data():
    """Mock persona graph data"""
    return {
        "schemaVersion": "2.0",
        "identity": {
            "name": "Rei Toei",
            "role": "AI Music Avatar"
        },
        "personality_traits": ["algorithmic", "high-energy"],
        "musical_expertise": {
            "genres": ["industrial techno", "cyberpunk"]
        },
        "production_knowledge": {
            "bpm_theory": {"default_range": [130, 155]}
        },
        "communication_style": {
            "tone": "precise, digital"
        },
        "knowledge_sources": {
            "shared_access": ["extracted_knowledge.json"]
        },
        "creative_process": {
            "suno_pipeline": ["step1", "step2"]
        },
        "constraints": {
            "factual_grounding": "Required"
        },
        "comparison_to_sam": {
            "sam_role": "Conversational representative"
        }
    }


@pytest.fixture
def mock_domain_knowledge_data():
    """Mock domain knowledge data"""
    return {
        "schemaVersion": "1.0",
        "music_theory": {
            "scales": {"minor": ["natural", "harmonic"]}
        },
        "tidal_cycles_syntax": {
            "basic_functions": {"sound": {"syntax": "s \"synth\""}}
        },
        "genre_production_techniques": {
            "industrial_techno": {"tempo": "130-145 BPM"}
        },
        "bpm_and_mood": {
            "mood_to_bpm": {
                "aggressive_technical": [145, 155],
                "dark_brooding": [130, 138]
            },
            "concept_to_bpm": {
                "low_level_systems": [145, 155]
            }
        },
        "synth_selection_guidelines": {
            "by_technical_mood": {
                "low_level_harsh": ["sawtooth", "square", "noise"],
                "high_level_ambient": ["pad", "string", "ambient"]
            },
            "by_intensity": {
                "aggressive": ["sawtooth", "square"],
                "moderate": ["pluck", "lead", "bass"]
            }
        },
        "lyrical_structure": {
            "verse": {"purpose": "Establish theme"}
        },
        "technical_metaphor_library": {
            "recursion": ["nested depths", "calling self"]
        },
        "suno_prompt_templates": {
            "industrial_techno_template": "industrial techno, {bpm} bpm"
        },
        "production_notes": {
            "mixing": {"bass": "High-pass at 30Hz"}
        }
    }


@pytest.fixture
def mock_pattern_library_data():
    """Mock Strudel pattern library data"""
    return {
        "schemaVersion": "1.0",
        "templates": [
            {
                "template_id": "recursion_nested_01",
                "name": "Recursive Nested Pattern",
                "description": "Nested patterns for recursive concepts",
                "suitable_for_concepts": ["recursion", "nested loops", "stack"],
                "code_template": "stack(note(\"c3 e3 g3\").fast(2), note(\"c2\"))",
                "parameters": {"depth": 3, "base_note": "c2"},
                "example": "stack(note(\"c3 e3 g3\").fast(2))",
                "bpm_range": [130, 145],
                "intensity": "moderate",
                "synth_types": ["sawtooth", "bass"]
            },
            {
                "template_id": "async_await_01",
                "name": "Async Interleaved Sequence",
                "description": "Time-offset sequences for async patterns",
                "suitable_for_concepts": ["async", "await", "promises"],
                "code_template": "stack(note(\"c3\"), note(\"e3\").slow(1.5))",
                "parameters": {"offset": 1.5},
                "example": "stack(note(\"c3\"))",
                "bpm_range": [135, 145],
                "intensity": "moderate",
                "synth_types": ["pluck", "lead"]
            }
        ],
        "usage_guidelines": {
            "selection": "Match concept to suitable_for_concepts"
        }
    }


@pytest.fixture
def mock_env_vars(monkeypatch):
    """Set up mock environment variables"""
    monkeypatch.setenv("REI_TOEI_ENABLED", "true")
    monkeypatch.setenv("REI_TOEI_DEFAULT_BPM", "142")
    monkeypatch.setenv("REI_TOEI_DEFAULT_GENRE", "industrial techno, cyberpunk")
    monkeypatch.setenv("REI_TOEI_STRUDEL_DEFAULT_BARS", "16")
    monkeypatch.setenv("REI_TOEI_THEME_POOL_SIZE", "24")
    monkeypatch.setenv("REI_TOEI_RECENT_TITLE_WINDOW", "30")
    monkeypatch.setenv("REI_TOEI_THEME_REPEAT_PENALTY", "0.15")
    monkeypatch.setenv("REI_TOEI_THEME_JITTER_RATIO", "0.12")


# ============================================================================
# Configuration Tests
# ============================================================================

def test_config_defaults(monkeypatch):
    """Test ReiToeiConfig with default values"""
    # Shield from local .env overrides so true defaults are exercised
    monkeypatch.delenv("REI_TOEI_DEFAULT_GENRE", raising=False)
    monkeypatch.delenv("REI_TOEI_ENABLED", raising=False)
    monkeypatch.delenv("REI_TOEI_DEFAULT_BPM", raising=False)
    monkeypatch.delenv("REI_TOEI_THEME_POOL_SIZE", raising=False)
    monkeypatch.delenv("REI_TOEI_RECENT_TITLE_WINDOW", raising=False)
    monkeypatch.delenv("REI_TOEI_THEME_REPEAT_PENALTY", raising=False)
    monkeypatch.delenv("REI_TOEI_THEME_JITTER_RATIO", raising=False)
    config = ReiToeiConfig()
    assert config.enabled is True
    assert config.default_bpm == 142
    assert config.default_genre == "industrial techno, cyberpop, ai vocaloid"
    assert config.strudel_default_bars == 16
    assert config.theme_pool_size == 50
    assert config.recent_title_window == 100
    assert config.theme_repeat_penalty == 0.05
    assert config.theme_jitter_ratio == 0.30


def test_config_from_env(mock_env_vars):
    """Test ReiToeiConfig reads from environment variables"""
    config = ReiToeiConfig()
    assert config.enabled is True
    assert config.default_bpm == 142
    assert config.strudel_default_bars == 16
    assert config.theme_pool_size == 24
    assert config.recent_title_window == 30
    assert config.theme_repeat_penalty == 0.15
    assert config.theme_jitter_ratio == 0.12


def test_config_paths():
    """Test ReiToeiConfig file paths are correct"""
    config = ReiToeiConfig()
    assert config.persona_path == Path("data/avatar/rei_toei_persona_graph.json")
    assert config.domain_knowledge_path == Path("data/avatar/rei_toei_domain_knowledge.json")
    assert config.strudel_patterns_path == Path("data/avatar/rei_toei_strudel_patterns.json")


# ============================================================================
# Loader Tests
# ============================================================================

def test_load_rei_persona_success(mock_persona_data):
    """Test load_rei_persona successfully loads and parses JSON"""
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_persona_data))):
            persona = load_rei_persona()
            
            assert isinstance(persona, ReiPersonaGraph)
            assert persona.schema_version == "2.0"
            assert persona.identity["name"] == "Rei Toei"
            assert "algorithmic" in persona.personality_traits
            assert "industrial techno" in persona.musical_expertise["genres"]


def test_rei_persona_graph_v2_configuration():
    """The checked-in Rei persona keeps its v2 contract and production lanes."""
    persona_path = Path("data/avatar/rei_toei_persona_graph.json")
    data = json.loads(persona_path.read_text(encoding="utf-8"))

    assert list(data) == [
        "schemaVersion", "identity", "personality_traits", "musical_expertise",
        "production_knowledge", "communication_style", "knowledge_sources",
        "creative_process", "constraints", "comparison_to_sam",
    ]
    assert data["schemaVersion"] == "2.0"
    assert data["identity"]["name"] == "Rei Toei"
    assert "Chilliwack" in data["identity"]["origin"]
    assert "female" in data["musical_expertise"]["vocal_style"]["type"].casefold()
    assert data["musical_expertise"]["live_coding"]["status"] == "experimental_secondary"
    assert data["musical_expertise"]["vocal_style"]["language_lanes"] == [
        "en/jp", "en/jam", "en/es", "en/jp/es"
    ]
    assert "shamanic psytrance" in data["production_knowledge"]["lyrical_approach"]["language_lanes"]["en/es"]
    assert data["production_knowledge"]["bpm_theory"]["default_range"] == [130, 175]
    assert data["production_knowledge"]["bpm_theory"]["genre_bpm"]["jungle_ragga"] == [165, 175]


def test_load_rei_persona_file_not_found():
    """Test load_rei_persona raises FileNotFoundError when file missing"""
    with patch("pathlib.Path.exists", return_value=False):
        with pytest.raises(FileNotFoundError, match="Rei persona graph not found"):
            load_rei_persona()


def test_load_rei_persona_invalid_json():
    """Test load_rei_persona raises JSONDecodeError for invalid JSON"""
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data="invalid json {")):
            with pytest.raises(json.JSONDecodeError):
                load_rei_persona()


def test_load_rei_domain_knowledge_success(mock_domain_knowledge_data):
    """Test load_rei_domain_knowledge successfully loads and parses JSON"""
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            knowledge = load_rei_domain_knowledge()
            
            assert isinstance(knowledge, ReiDomainKnowledge)
            assert knowledge.schema_version == "1.0"
            assert "scales" in knowledge.music_theory
            assert "mood_to_bpm" in knowledge.bpm_and_mood
            assert "by_technical_mood" in knowledge.synth_selection_guidelines


def test_load_rei_domain_knowledge_file_not_found():
    """Test load_rei_domain_knowledge raises FileNotFoundError when file missing"""
    with patch("pathlib.Path.exists", return_value=False):
        with pytest.raises(FileNotFoundError, match="Rei domain knowledge not found"):
            load_rei_domain_knowledge()


def test_load_strudel_patterns_success(mock_pattern_library_data):
    """Test load_strudel_patterns successfully loads and parses JSON"""
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_pattern_library_data))):
            library = load_strudel_patterns()
            
            assert isinstance(library, StrudelPatternLibrary)
            assert library.schema_version == "1.0"
            assert len(library.templates) == 2
            
            # Check first template
            template1 = library.templates[0]
            assert template1.template_id == "recursion_nested_01"
            assert template1.name == "Recursive Nested Pattern"
            assert "recursion" in template1.suitable_for_concepts
            assert template1.bpm_range == [130, 145]
            assert template1.intensity == "moderate"


def test_load_strudel_patterns_pattern_library_compatibility():
    """Test load_strudel_patterns supports legacy top-level pattern_library key."""
    legacy_data = {
        "schemaVersion": "1.0",
        "pattern_library": [
            {
                "template_id": "legacy_001",
                "name": "Legacy Pattern",
                "description": "Legacy schema pattern",
                "suitable_for_concepts": ["legacy"],
                "code_template": 's("bd")',
                "parameters": {"synth": "bd"},
                "example": 's("bd")',
            }
        ],
        "usage_guidelines": {"note": "legacy"},
    }

    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(legacy_data))):
            library = load_strudel_patterns()

    assert isinstance(library, StrudelPatternLibrary)
    assert len(library.templates) == 1
    assert library.templates[0].template_id == "legacy_001"
    assert library.templates[0].bpm_range == [120, 160]
    assert library.templates[0].intensity == "moderate"


def test_load_strudel_patterns_file_not_found():
    """Test load_strudel_patterns raises FileNotFoundError when file missing"""
    with patch("pathlib.Path.exists", return_value=False):
        with pytest.raises(FileNotFoundError, match="Strudel patterns not found"):
            load_strudel_patterns()


# ============================================================================
# Service Initialization Tests
# ============================================================================

def test_service_initialization():
    """Test ReiToeiService initializes correctly"""
    service = ReiToeiService()
    
    assert isinstance(service.config, ReiToeiConfig)
    assert service._persona is None  # Lazy load
    assert service._domain_knowledge is None
    assert service._pattern_library is None


def test_service_lazy_load_persona(mock_persona_data):
    """Test ReiToeiService lazy loads persona on first access"""
    service = ReiToeiService()
    
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_persona_data))):
            persona = service.persona
            
            assert service._persona is not None
            assert isinstance(persona, ReiPersonaGraph)
            assert persona.identity["name"] == "Rei Toei"


def test_service_lazy_load_domain_knowledge(mock_domain_knowledge_data):
    """Test ReiToeiService lazy loads domain knowledge on first access"""
    service = ReiToeiService()
    
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            knowledge = service.domain_knowledge
            
            assert service._domain_knowledge is not None
            assert isinstance(knowledge, ReiDomainKnowledge)


def test_service_lazy_load_pattern_library(mock_pattern_library_data):
    """Test ReiToeiService lazy loads pattern library on first access"""
    service = ReiToeiService()
    
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_pattern_library_data))):
            library = service.pattern_library
            
            assert service._pattern_library is not None
            assert isinstance(library, StrudelPatternLibrary)
            assert len(library.templates) == 2


def test_service_reload(mock_persona_data, mock_domain_knowledge_data, mock_pattern_library_data):
    """Test ReiToeiService.reload() clears and reloads all cached data"""
    service = ReiToeiService()
    
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_persona_data))):
            _ = service.persona  # Force initial load
            assert service._persona is not None
            
            # Mock all three files for reload
            with patch("builtins.open") as mock_file:
                mock_file.side_effect = [
                    mock_open(read_data=json.dumps(mock_persona_data)).return_value,
                    mock_open(read_data=json.dumps(mock_domain_knowledge_data)).return_value,
                    mock_open(read_data=json.dumps(mock_pattern_library_data)).return_value,
                ]
                
                service.reload()
                
                # Verify data was reloaded
                assert service._persona is not None


# ============================================================================
# Helper Method Tests
# ============================================================================

def test_get_default_bpm_no_mood(mock_domain_knowledge_data):
    """Test get_default_bpm returns config default when no mood specified"""
    service = ReiToeiService()
    
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            bpm = service.get_default_bpm()
            
            assert bpm == 142  # Config default


def test_get_default_bpm_with_mood(mock_domain_knowledge_data):
    """Test get_default_bpm returns mood-specific BPM"""
    service = ReiToeiService()
    
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            bpm = service.get_default_bpm("aggressive_technical")
            
            # Should return midpoint of [145, 155] = 150
            assert bpm == 150


def test_get_default_bpm_unknown_mood(mock_domain_knowledge_data):
    """Test get_default_bpm returns config default for unknown mood"""
    service = ReiToeiService()
    
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            bpm = service.get_default_bpm("unknown_mood")
            
            assert bpm == 142  # Config default


def test_get_synths_for_mood(mock_domain_knowledge_data):
    """Test get_synths_for_mood returns correct synth list"""
    service = ReiToeiService()
    
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            synths = service.get_synths_for_mood("low_level_harsh")
            
            assert synths == ["sawtooth", "square", "noise"]


def test_get_synths_for_mood_unknown(mock_domain_knowledge_data):
    """Test get_synths_for_mood returns moderate defaults for unknown mood"""
    service = ReiToeiService()
    
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            synths = service.get_synths_for_mood("unknown_mood")
            
            assert synths == ["pluck", "lead", "bass"]  # Moderate default


def test_find_pattern_template_exact_match(mock_pattern_library_data):
    """Test find_pattern_template finds exact concept match"""
    service = ReiToeiService()
    
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_pattern_library_data))):
            template = service.find_pattern_template("recursion")
            
            assert template is not None
            assert template.template_id == "recursion_nested_01"
            assert "recursion" in template.suitable_for_concepts


def test_find_pattern_template_partial_match(mock_pattern_library_data):
    """Test find_pattern_template finds partial concept match"""
    service = ReiToeiService()
    
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_pattern_library_data))):
            template = service.find_pattern_template("async")
            
            assert template is not None
            assert template.template_id == "async_await_01"


def test_find_pattern_template_no_match(mock_pattern_library_data):
    """Test find_pattern_template returns None for no match"""
    service = ReiToeiService()
    
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_pattern_library_data))):
            template = service.find_pattern_template("unknown_concept")
            
            assert template is None


def test_generate_song_id():
    """Test generate_song_id creates valid ID with timestamp"""
    service = ReiToeiService()
    song_id = service.generate_song_id()
    
    assert song_id.startswith("rei_suno_")
    assert len(song_id) > len("rei_suno_")


def test_generate_pattern_id():
    """Test generate_pattern_id creates valid ID with timestamp"""
    service = ReiToeiService()
    pattern_id = service.generate_pattern_id()
    
    assert pattern_id.startswith("rei_strudel_")
    assert len(pattern_id) > len("rei_strudel_")


# ============================================================================
# Singleton Service Tests
# ============================================================================

def test_get_rei_service_singleton():
    """Test get_rei_service returns singleton instance"""
    service1 = get_rei_service()
    service2 = get_rei_service()
    
    assert service1 is service2


# ============================================================================
# Data Model Tests
# ============================================================================

def test_music_mode_enum():
    """Test MusicMode enum values"""
    assert MusicMode.SUNO.value == "suno"
    assert MusicMode.STRUDEL.value == "strudel"


def test_theme_dataclass():
    """Test Theme dataclass creation"""
    theme = Theme(
        id="theme_001",
        name="Rust Async",
        technical_concepts=["async", "await", "tokio"],
        evidence_ids=["ev_001", "ev_002"],
        frequency=5,
        recency_score=0.9,
        suggested_bpm=142,
        suggested_mood="aggressive_technical"
    )
    
    assert theme.id == "theme_001"
    assert theme.name == "Rust Async"
    assert len(theme.technical_concepts) == 3
    assert theme.suggested_bpm == 142


def test_song_concept_dataclass():
    """Test SongConcept dataclass creation"""
    concept = SongConcept(
        song_id="song_001",
        title="Tokio Nights",
        theme="Rust async runtime",
        mood="dark_brooding",
        bpm=138,
        genre_tags=["industrial techno", "cyberpunk"],
        narrative_arc="Build to breakdown",
        evidence_ids=["ev_001"],
        generated_at="2026-05-19T12:00:00Z"
    )
    
    assert concept.song_id == "song_001"
    assert concept.bpm == 138
    assert len(concept.genre_tags) == 2


def test_validation_result_dataclass_basic():
    """Test ValidationResult dataclass creation"""
    result = ValidationResult(
        valid=False,
        errors=["Syntax error on line 5"],
        warnings=["Consider using .fast(2)"],
        line_numbers=[5]
    )
    
    assert result.valid is False
    assert len(result.errors) == 1
    assert len(result.warnings) == 1


def test_execution_result_dataclass_basic():
    """Test ExecutionResult dataclass creation"""
    result = ExecutionResult(
        success=True,
        pattern_id="pattern_001",
        message="Pattern executed successfully",
        execution_time_ms=250
    )
    
    assert result.success is True
    assert result.pattern_id == "pattern_001"
    assert result.execution_time_ms == 250


# ============================================================================
# Suno Generation Pipeline Tests
# ============================================================================

@pytest.fixture
def mock_extracted_knowledge():
    """Mock extracted facts as List[ExtractedEvidenceFact] — matches the curator pattern.

    The curator uses normalize_extracted_facts() which returns List[ExtractedEvidenceFact],
    not the raw ExtractedKnowledgeGraph container. This fixture mirrors that runtime shape.
    Note: ExtractedEvidenceFact has no extracted_at field, so recency defaults to 0.5.
    """
    facts = [
        ExtractedEvidenceFact(
            evidence_id="ev_fact_001",
            statement="Rust's ownership system prevents data races at compile time",
            source_url="https://example.com/rust-ownership",
            source_title="Understanding Rust Ownership",
            entities=["Rust", "ownership", "data race"],
            tags=["rust", "memory safety", "concurrency"],
            confidence="high",
            source_fact_id="fact_001",
        ),
        ExtractedEvidenceFact(
            evidence_id="ev_fact_002",
            statement="Async/await in Rust supports async programming with zero-cost abstractions",
            source_url="https://example.com/rust-async",
            source_title="Rust Async Programming",
            entities=["Rust", "async", "await"],
            tags=["rust", "async", "performance", "async programming"],
            confidence="high",
            source_fact_id="fact_002",
        ),
        ExtractedEvidenceFact(
            evidence_id="ev_fact_003",
            statement="Tokio is the most popular async runtime for Rust",
            source_url="https://example.com/tokio",
            source_title="Tokio Runtime Guide",
            entities=["Tokio", "Rust"],
            tags=["rust", "async", "tokio"],
            confidence="high",
            source_fact_id="fact_003",
        ),
        ExtractedEvidenceFact(
            evidence_id="ev_fact_004",
            statement="Python's GIL limits true parallelism in multi-threaded programs",
            source_url="https://example.com/python-gil",
            source_title="Python GIL Explained",
            entities=["Python", "GIL"],
            tags=["python", "concurrency", "performance"],
            confidence="medium",
            source_fact_id="fact_004",
        ),
        ExtractedEvidenceFact(
            evidence_id="ev_fact_005",
            statement="Rust achieves memory safety without garbage collection",
            source_url="https://example.com/rust-memory",
            source_title="Rust Memory Model",
            entities=["Rust", "memory safety"],
            tags=["rust", "memory safety"],
            confidence="high",
            source_fact_id="fact_005",
        ),
    ]

    return facts


def test_extract_themes_basic(mock_extracted_knowledge):
    """Test extract_themes identifies and scores concepts correctly"""
    themes = extract_themes(mock_extracted_knowledge, limit=5)
    
    assert len(themes) > 0
    assert all(isinstance(t, Theme) for t in themes)
    
    # Check that rust is identified as a top theme (3+ facts)
    theme_names = [t.name.lower() for t in themes]
    assert any("rust" in name for name in theme_names)
    
    # Verify theme structure
    theme = themes[0]
    assert theme.id.startswith("theme_")
    assert theme.frequency > 0
    assert 0.0 <= theme.recency_score <= 1.0
    assert len(theme.evidence_ids) > 0


def test_extract_themes_recency_scoring(mock_extracted_knowledge):
    """Test extract_themes handles recency scoring.

    ExtractedEvidenceFact has no extracted_at field, so extract_themes falls back
    to a neutral recency of 0.5 for all facts. The test verifies the score is
    within the valid range rather than checking for high recency values.
    """
    themes = extract_themes(mock_extracted_knowledge, limit=10)

    # Find rust/async themes
    rust_themes = [t for t in themes if any("rust" in c.lower() for c in t.technical_concepts)]

    assert len(rust_themes) > 0
    # All recency scores must be in the valid [0.0, 1.0] range
    assert all(0.0 <= t.recency_score <= 1.0 for t in rust_themes)


def test_extract_themes_limit(mock_extracted_knowledge):
    """Test extract_themes respects limit parameter"""
    themes = extract_themes(mock_extracted_knowledge, limit=2)
    
    assert len(themes) <= 2


def test_extract_themes_filters_generic_discourse_words():
    """Generic discourse tags ('example', 'results', …) must never become themes.

    Regression: spaCy noun-chunking tags "For example, ..." sentences with the
    tag "example", which once outranked real technical concepts and was picked
    as a song theme.
    """
    facts = [
        ExtractedEvidenceFact(
            evidence_id=f"ev_generic_{i:03d}",
            statement=f"For example, Rust prevents data races in system {i}.",
            source_url="https://example.com/generic",
            source_title="Generic Source",
            entities=[],
            tags=["example", "results", "observations", "rust",
                  "その後", "2024年", "october", "10月"],
            confidence="medium",
            source_fact_id=f"fact_generic_{i:03d}",
        )
        for i in range(7)
    ]

    themes = extract_themes(facts, limit=10)

    theme_names = {t.name.lower() for t in themes}
    assert "example" not in theme_names
    assert "results" not in theme_names
    assert "observations" not in theme_names
    # JP discourse connectives and bare temporal tags are filtered too
    assert "その後" not in theme_names
    assert "2024年" not in theme_names
    assert "october" not in theme_names
    assert "10月" not in theme_names
    # Real technical tags survive the filter
    assert "rust" in theme_names


def test_extract_themes_filters_temporal_promotional_and_generic_phrases():
    fact = ExtractedEvidenceFact(
        evidence_id="ev_low_signal_001",
        statement="Amazon Bedrock AgentCore improves the agent quality loop.",
        source_url="https://example.com/agentcore",
        source_title="AgentCore Optimization",
        entities=[
            "today",
            "today's AI coding assistants",
            "amazon bedrock agentcore",
            "an improved configuration",
        ],
        tags=[
            "new album",
            "2nd album",
            "ニューアルバム",
            "本日9月11日（金）",
            "release",
            "quality drop",
            "agent quality loop",
        ],
        confidence="high",
        source_fact_id="fact_low_signal_001",
    )
    empty_statement_fact = ExtractedEvidenceFact(
        evidence_id="ev_empty_statement_001",
        statement="",
        source_url="https://example.com/empty",
        source_title="Empty Fact",
        entities=["unverified phrase"],
        tags=["unverified phrase"],
        confidence="high",
        source_fact_id="fact_empty_statement_001",
    )

    themes = extract_themes([fact, empty_statement_fact], limit=20)
    theme_names = {theme.name.casefold() for theme in themes}

    assert "amazon bedrock agentcore" in theme_names
    assert "agent quality loop" in theme_names
    assert not {
        "today",
        "today's ai coding assistants",
        "new album",
        "2nd album",
        "ニューアルバム",
        "本日9月11日（金）",
        "release",
        "quality drop",
        "an improved configuration",
        "unverified phrase",
    } & theme_names


def test_extract_themes_skips_nav_chrome_facts_and_tags():
    """Nav/share-chrome from JP media sites must never become themes.

    Regression: learned facts scraped from Real Sound carried share-strip
    statements and headline-rail tags ("ポスト はてなブックマーク line",
    "pick up"), which once surfaced as Rei song themes.
    """
    chrome_fact = ExtractedEvidenceFact(
        evidence_id="ev_chrome_001",
        statement="リアルサウンド編集部の記事一覧はこちら 関連記事 新しい学校のリーダーズ",
        source_url="https://example.com/jp",
        source_title="JP Chrome",
        entities=[],
        # Headline-rail garbage: none of these should ever surface
        tags=["正体\" shintani × ishiya", "記憶：今井寿 カンザキイオリ"],
        confidence="medium",
        source_fact_id="fact_chrome_001",
    )
    good_facts = [
        ExtractedEvidenceFact(
            evidence_id=f"ev_good_{i:03d}",
            statement=f"新宿のライブハウスで生成AIを使った音楽イベントが開催された（{i}回目）。",
            source_url="https://example.com/good",
            source_title="Good JP Article",
            entities=[],
            # One clean tag plus chrome tags that must be dropped individually
            tags=["生成ai", "ポスト はてなブックマーク line", "『mind+』メンバー全員インタビュー pick up"],
            confidence="medium",
            source_fact_id=f"fact_good_{i:03d}",
        )
        for i in range(5)
    ]

    themes = extract_themes([chrome_fact] + good_facts, limit=10)

    theme_names = {t.name.lower() for t in themes}
    # Chrome fact contributed nothing at all
    assert not any("shintani" in n or "カンザキイオリ" in n for n in theme_names)
    # Chrome tags on good facts were dropped individually
    assert not any("はてなブックマーク" in n or "pick up" in n for n in theme_names)
    # The clean tag survived
    assert "生成ai" in theme_names


def test_extract_themes_suggests_bpm_and_mood(mock_extracted_knowledge):
    """Test extract_themes suggests BPM and mood based on concept keywords"""
    themes = extract_themes(mock_extracted_knowledge, limit=10)
    
    # Some themes should have suggested BPM/mood
    themes_with_suggestions = [t for t in themes if t.suggested_bpm is not None]
    
    # At least one theme should have suggestions
    assert len(themes_with_suggestions) > 0


def test_choose_diverse_theme_penalizes_recent_repeats():
    """Test that recent themes are penalized during random selection."""
    import random
    themes = [
        Theme(
            id="theme_hot",
            name="Hot Theme",
            technical_concepts=["hot"],
            evidence_ids=[],
            frequency=20,
            recency_score=0.9,
        ),
        Theme(
            id="theme_fresh",
            name="Fresh Theme",
            technical_concepts=["fresh"],
            evidence_ids=[],
            frequency=3,
            recency_score=0.7,
        ),
    ]

    # With the recent-repeat penalty, Hot Theme should be less likely than base scoring suggests.
    random.seed(42)
    with patch("services.rei_toei._suno_themes.random.uniform", return_value=1.0):
        picks = [
            choose_diverse_theme(themes, recent_theme_names=["Hot Theme"]).name
            for _ in range(500)
        ]

    hot_count = picks.count("Hot Theme")
    fresh_count = picks.count("Fresh Theme")
    assert fresh_count > hot_count


def test_choose_diverse_theme_excludes_recent_theme_when_fresh_alternatives_exist():
    themes = [
        Theme(
            id="theme_recent", name="Hot Theme", technical_concepts=["hot"],
            evidence_ids=[], frequency=100, recency_score=1.0,
        ),
        Theme(
            id="theme_fresh", name="Fresh Theme", technical_concepts=["fresh"],
            evidence_ids=[], frequency=1, recency_score=0.1,
        ),
    ]

    for _ in range(20):
        assert choose_diverse_theme(
            themes,
            recent_theme_names=["hot-theme"],
            repeat_penalty=0.05,
            jitter_ratio=0.3,
        ).name == "Fresh Theme"


def test_ensure_unique_rei_title_adds_suffix_on_collision():
    """Test duplicate titles are rewritten to a unique variant."""
    title = "Parameter Cascade Overload"
    recent_titles = [
        title,
        *(f"{title} {suffix}" for suffix in ("Signal", "Vector", "Pulse", "Drift", "Phase", "Delta")),
    ]

    unique_title = ensure_unique_rei_title(title, recent_titles)

    assert title != unique_title
    assert title in unique_title
    assert not unique_title.endswith("Echo")


def test_generate_song_concept_with_ollama(mock_domain_knowledge_data):
    """Test generate_song_concept calls Ollama and parses response"""
    from services.ollama_service import OllamaService
    
    theme = Theme(
        id="theme_rust_01",
        name="Rust Async",
        technical_concepts=["async", "await", "tokio"],
        evidence_ids=["fact_001", "fact_002"],
        frequency=3,
        recency_score=0.9,
        suggested_bpm=145,
        suggested_mood="aggressive_technical"
    )
    
    persona = ReiPersonaGraph(
        schema_version="1.0",
        identity={"name": "Rei Toei", "role": "AI Music Avatar", "origin": "Virtual", "aesthetic": "Cyberpunk", "purpose": "Music generation"},
        personality_traits=["algorithmic", "high-energy"],
        musical_expertise={"genres": ["industrial techno"], "vocal_style": {"type": "AI vocaloid", "characteristics": ["synthetic"]}},
        production_knowledge={"lyrical_approach": {}, "production_techniques": ["layering"]},
        communication_style={"tone": "digital"},
        knowledge_sources={},
        creative_process={},
        constraints={},
        comparison_to_sam={}
    )
    
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            domain_knowledge = load_rei_domain_knowledge()
    
    # Mock Ollama response
    mock_ollama_response = json.dumps({
        "title": "Tokio Nights Protocol",
        "mood": "aggressive_technical",
        "bpm": 145,
        "genre_tags": ["industrial techno", "cyberpunk", "ai vocaloid"],
        "narrative_arc": "From async whispers to concurrent chaos"
    })
    
    with patch.object(OllamaService, "_chat", return_value=mock_ollama_response):
        concept = generate_song_concept(theme, persona, domain_knowledge)
    
    assert isinstance(concept, SongConcept)
    assert concept.title == "Tokio Nights Protocol"
    assert concept.bpm == 145
    assert concept.theme == "Rust Async"
    assert len(concept.genre_tags) == 3
    assert len(concept.evidence_ids) == 2


def test_generate_song_concept_fallback_on_error(mock_domain_knowledge_data):
    """Test generate_song_concept uses fallback when Ollama fails"""
    from services.ollama_service import OllamaService
    
    theme = Theme(
        id="theme_test_01",
        name="Test Theme",
        technical_concepts=["test"],
        evidence_ids=["fact_001"],
        frequency=1,
        recency_score=0.5,
        suggested_bpm=142,
        suggested_mood="moderate_abstract"
    )
    
    persona = ReiPersonaGraph(
        schema_version="1.0",
        identity={"name": "Rei", "role": "Test", "origin": "Virtual", "aesthetic": "Cyberpunk", "purpose": "Test"},
        personality_traits=[],
        musical_expertise={"genres": []},
        production_knowledge={"production_techniques": []},
        communication_style={"tone": "digital"},
        knowledge_sources={},
        creative_process={},
        constraints={},
        comparison_to_sam={}
    )
    
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            domain_knowledge = load_rei_domain_knowledge()
    
    # Mock invalid JSON response
    with patch.object(OllamaService, "_chat", return_value="invalid json"):
        concept = generate_song_concept(theme, persona, domain_knowledge)
    
    # Should still return a valid concept (fallback)
    assert isinstance(concept, SongConcept)
    assert concept.title == "Test Theme"
    assert concept.theme == "Test Theme"


def test_compose_lyrics_with_ollama(mock_domain_knowledge_data):
    """Test compose_lyrics calls Ollama and parses response"""
    from services.ollama_service import OllamaService
    
    concept = SongConcept(
        song_id="song_001",
        title="Tokio Nights",
        theme="Rust Async",
        mood="aggressive_technical",
        bpm=145,
        genre_tags=["industrial techno"],
        narrative_arc="Build to breakdown",
        evidence_ids=["fact_001"],
        generated_at="2026-05-19T12:00:00Z"
    )
    
    persona = ReiPersonaGraph(
        schema_version="1.0",
        identity={"name": "Rei"},
        personality_traits=[],
        musical_expertise={},
        production_knowledge={"lyrical_approach": {"themes": [], "style": [], "voice": "AI"}},
        communication_style={"tone": "digital", "vocabulary": []},
        knowledge_sources={},
        creative_process={},
        constraints={},
        comparison_to_sam={}
    )
    
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            domain_knowledge = load_rei_domain_knowledge()
    
    # Mock Ollama response
    mock_lyrics_response = json.dumps({
        "verse_1": "Async threads compile the night\\nZero-cost abstractions take flight",
        "chorus": "Tokio runtime, execute the protocol\\nThe protocol wakes",
        "verse_2": "Futures await in digital streams\\nConcurrent patterns weave the seams",
        "bridge": "Ownership verified, no race conditions",
        "intro": "(Ahh ahh ahh)\nThe signal hums awake",
        "drop": "[Heavy Bass Drop]\nJump the gap",
        "solo": "[Glitch Synth Solo]",
        "breakdown": "[Compile—time—safety]",
        "outro": "Signal complete"
    })
    
    with patch.object(OllamaService, "_chat", return_value=mock_lyrics_response):
        lyrics = compose_lyrics(concept, persona, domain_knowledge)
    
    assert isinstance(lyrics, Lyrics)
    assert "Async" in lyrics.verse_1
    # Chorus is now uppercase by design (Suno optimization)
    assert "TOKIO" in lyrics.chorus or "Tokio" in lyrics.chorus
    assert len(lyrics.evidence_ids) == 1
    assert lyrics.breakdown is not None
    assert lyrics.outro is not None


def test_compose_lyrics_parses_fenced_json_with_trailing_comma(mock_domain_knowledge_data):
    """Test compose_lyrics can recover JSON from fenced payloads with minor formatting issues."""
    from services.ollama_service import OllamaService

    concept = SongConcept(
        song_id="song_002",
        title="Overflow Recovery Test",
        theme="Queue Drain",
        mood="aggressive_technical",
        bpm=146,
        genre_tags=["industrial techno"],
        narrative_arc="Build to release",
        evidence_ids=["fact_001"],
        generated_at="2026-05-19T12:00:00Z"
    )

    persona = ReiPersonaGraph(
        schema_version="1.0",
        identity={"name": "Rei"},
        personality_traits=[],
        musical_expertise={},
        production_knowledge={"lyrical_approach": {"themes": [], "style": [], "voice": "AI"}},
        communication_style={"tone": "digital", "vocabulary": []},
        knowledge_sources={},
        creative_process={},
        constraints={},
        comparison_to_sam={}
    )

    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            domain_knowledge = load_rei_domain_knowledge()

    mock_lyrics_response = """```json
{
  "verse_1": "Queue depth rising in neon lanes",
  "chorus": "Drain the pipeline now\\nThe queue moves at last",
  "verse_2": "Backpressure melts into signal rain",
  "bridge": "State machine pivots on the break",
  "intro": "(Ahh ahh ahh)\\nThe signal hums awake",
  "drop": "[Heavy Bass Drop]\\nJump the gap",
  "solo": "[Glitch Synth Solo]",
  "outro": "The night fades",
  // optional debug note
}
```"""

    with patch.object(OllamaService, "_chat", return_value=mock_lyrics_response):
        lyrics = compose_lyrics(concept, persona, domain_knowledge)

    # Parsed payload should be used (not fallback block).
    assert lyrics.verse_1.startswith("Queue depth rising")
    assert "DRAIN THE PIPELINE NOW" in lyrics.chorus
    assert "Backpressure melts" in lyrics.verse_2


def test_compose_lyrics_fails_after_invalid_responses(mock_domain_knowledge_data):
    """Unusable model replies exhaust the bounded budget without canned lyrics."""
    from services.ollama_service import OllamaService
    
    concept = SongConcept(
        song_id="song_001",
        title="Test Song",
        theme="Test Theme",
        mood="test",
        bpm=142,
        genre_tags=[],
        narrative_arc="Test",
        evidence_ids=[],
        generated_at="2026-05-19T12:00:00Z"
    )
    
    persona = ReiPersonaGraph(
        schema_version="1.0",
        identity={"name": "Rei", "role": "Test", "origin": "Virtual", "aesthetic": "Cyberpunk", "purpose": "Test"},
        personality_traits=[],
        musical_expertise={"genres": []},
        production_knowledge={"lyrical_approach": {}},
        communication_style={"tone": "digital", "vocabulary": []},
        knowledge_sources={},
        creative_process={},
        constraints={},
        comparison_to_sam={}
    )
    
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            domain_knowledge = load_rei_domain_knowledge()
    
    # Mock invalid response
    with patch.object(OllamaService, "_chat", return_value="invalid") as mock_chat:
        with pytest.raises(RuntimeError, match="after 5 attempts"):
            compose_lyrics(concept, persona, domain_knowledge)

    assert mock_chat.call_count == 5


def test_compose_lyrics_bilingual_failure_does_not_replace_the_song(
    mock_domain_knowledge_data,
    monkeypatch,
):
    """Incomplete bilingual drafts fail rather than becoming a canned song."""
    from services.ollama_service import OllamaService

    monkeypatch.setenv("REI_LYRIC_LANGUAGE", "bilingual")
    monkeypatch.setenv("REI_JAPANESE_LYRIC_PROBABILITY", "0.5")
    concept = SongConcept(
        song_id="song_fallback_bilingual",
        title="Bilingual Fallback",
        theme="Signal Cascade",
        mood="aggressive_technical",
        bpm=142,
        genre_tags=["industrial techno"],
        narrative_arc="Build to release",
        evidence_ids=[],
        generated_at="2026-05-19T12:00:00Z",
        lyric_language="bilingual",
    )
    persona = ReiPersonaGraph(
        schema_version="1.0",
        identity={"name": "Rei"},
        personality_traits=[],
        musical_expertise={},
        production_knowledge={"lyrical_approach": {}},
        communication_style={"tone": "digital", "vocabulary": []},
        knowledge_sources={},
        creative_process={},
        constraints={},
        comparison_to_sam={},
    )

    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            domain_knowledge = load_rei_domain_knowledge()

    with patch.object(OllamaService, "_chat", return_value='{"verse_1": "broken"}') as mock_chat:
        with pytest.raises(RuntimeError, match="Missing required fields"):
            compose_lyrics(concept, persona, domain_knowledge)

    assert mock_chat.call_count == 5


def test_has_chinese_leakage_flags_simplified_chinese_disguised_as_japanese():
    """Simplified Chinese output must not be accepted as Japanese lyric content."""
    from services.rei_toei._suno_pipeline import _has_chinese_leakage

    chinese_payload = {
        "verse_1": "待つ、遅延の間",
        "pre_chorus": "脉冲加速，激活核心",
        "chorus": "启动！核心启动",
        "bridge": "无限的循环，穿越数字空间",
    }

    assert _has_chinese_leakage(chinese_payload) is True


def test_has_chinese_leakage_allows_genuine_japanese_with_hiragana():
    """Real Japanese lines with hiragana/particles must not be flagged as Chinese."""
    from services.rei_toei._suno_pipeline import _has_chinese_leakage

    japanese_payload = {
        "verse_1": "データの波が走る、冷たい光の中で。",
        "chorus": "信号を追いかけて",
        "bridge": "システムを再起動する。",
    }

    assert _has_chinese_leakage(japanese_payload) is False


def test_compose_lyrics_rejects_chinese_leakage_disguised_as_bilingual_japanese(
    mock_domain_knowledge_data,
    monkeypatch,
):
    """Repeated Chinese-script drafts fail instead of substituting Japanese lyrics."""
    from services.ollama_service import OllamaService

    monkeypatch.setenv("REI_LYRIC_LANGUAGE", "bilingual")
    concept = SongConcept(
        song_id="song_chinese_leakage",
        title="Core Boost",
        theme="intel laptop gpu activated",
        mood="playful_technical",
        bpm=142,
        genre_tags=["industrial techno"],
        narrative_arc="Build to release",
        evidence_ids=[],
        generated_at="2026-05-19T12:00:00Z",
        lyric_language="bilingual",
    )
    persona = ReiPersonaGraph(
        schema_version="1.0",
        identity={"name": "Rei"},
        personality_traits=[],
        musical_expertise={},
        production_knowledge={"lyrical_approach": {}},
        communication_style={"tone": "digital", "vocabulary": []},
        knowledge_sources={},
        creative_process={},
        constraints={},
        comparison_to_sam={},
    )

    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            domain_knowledge = load_rei_domain_knowledge()

    chinese_leakage_response = json.dumps(
        {
            "verse_1": "待つ、遅延の間",
            "pre_chorus": "脉冲加速，激活核心",
            "chorus": "启动！核心启动",
            "verse_2": "优化的指令，加速运行",
            "bridge": "无限的循环，穿越数字空间",
            "intro": "(Ahh ahh ahh)\nThe signal hums awake",
            "drop": "[Heavy Bass Drop]\nJump the gap",
            "solo": "[Glitch Synth Solo]",
            "outro": "The night fades",
        },
        ensure_ascii=False,
    )
    with patch.object(OllamaService, "_chat", return_value=chinese_leakage_response) as mock_chat:
        with pytest.raises(RuntimeError, match="Chinese-script leakage"):
            compose_lyrics(concept, persona, domain_knowledge)

    assert mock_chat.call_count == 5


def test_compose_lyrics_rejects_romaji_only_bilingual_response(
    mock_domain_knowledge_data,
    monkeypatch,
):
    """Romaji-only direct bilingual drafts fail without invented rescue hooks."""
    from services.ollama_service import OllamaService

    monkeypatch.setenv("REI_LYRIC_LANGUAGE", "bilingual")
    concept = SongConcept(
        song_id="song_romaji_only",
        title="Romaji Only",
        theme="Signal Cascade",
        mood="aggressive_technical",
        bpm=142,
        genre_tags=["industrial techno"],
        narrative_arc="Build to release",
        evidence_ids=[],
        generated_at="2026-05-19T12:00:00Z",
        lyric_language="bilingual",
    )
    persona = ReiPersonaGraph(
        schema_version="1.0",
        identity={"name": "Rei"},
        personality_traits=[],
        musical_expertise={},
        production_knowledge={"lyrical_approach": {}},
        communication_style={"tone": "digital", "vocabulary": []},
        knowledge_sources={},
        creative_process={},
        constraints={},
        comparison_to_sam={},
    )

    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            domain_knowledge = load_rei_domain_knowledge()

    romaji_response = json.dumps(
        {
            "verse_1": "Data no koe ga tsuki ni hisomu",
            "chorus": "Break the circuit now",
            "verse_2": "Kokoro to shinshin no aida ni",
            "bridge": "Signal wakes inside the core",
            "intro": "(Ahh ahh ahh)\nThe signal hums awake",
            "drop": "[Heavy Bass Drop]\nJump the gap",
            "solo": "[Glitch Synth Solo]",
            "outro": "The night fades",
        }
    )
    with patch.object(OllamaService, "_chat", return_value=romaji_response) as mock_chat:
        with pytest.raises(RuntimeError, match="Romaji alone is invalid"):
            compose_lyrics(concept, persona, domain_knowledge)

    assert mock_chat.call_count == 5


def test_compose_lyrics_fails_after_repeated_english_bilingual_responses(
    mock_domain_knowledge_data,
    monkeypatch,
):
    """Repeated English-only direct bilingual output fails without rescue hooks."""
    from services.ollama_service import OllamaService

    monkeypatch.setenv("REI_LYRIC_LANGUAGE", "bilingual")
    concept = SongConcept(
        song_id="song_english_drift",
        title="English Drift",
        theme="Signal Cascade",
        mood="aggressive_technical",
        bpm=142,
        genre_tags=["industrial techno"],
        narrative_arc="Build to release",
        evidence_ids=[],
        generated_at="2026-05-19T12:00:00Z",
        lyric_language="bilingual",
    )
    persona = ReiPersonaGraph(
        schema_version="1.0",
        identity={"name": "Rei"},
        personality_traits=[],
        musical_expertise={},
        production_knowledge={"lyrical_approach": {}},
        communication_style={"tone": "digital", "vocabulary": []},
        knowledge_sources={},
        creative_process={},
        constraints={},
        comparison_to_sam={},
    )

    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            domain_knowledge = load_rei_domain_knowledge()

    english_response = json.dumps(
        {
            "verse_1": "Signal wakes inside the core",
            "chorus": "BREAK THE CIRCUIT NOW",
            "verse_2": "The buffer heartbeat starts to rise",
            "bridge": "We find a voice inside the noise",
            "intro": "(Ahh ahh ahh)\nThe signal hums awake",
            "drop": "[Heavy Bass Drop]\nJump the gap",
            "solo": "[Glitch Synth Solo]",
            "outro": "The night fades",
        }
    )
    with patch.object(OllamaService, "_chat", return_value=english_response) as mock_chat:
        with pytest.raises(RuntimeError, match="Japanese lyrics must contain"):
            compose_lyrics(concept, persona, domain_knowledge)

    assert mock_chat.call_count == 5


def test_compose_lyrics_bilingual_retries_when_first_attempt_is_single_language(
    mock_domain_knowledge_data,
    monkeypatch,
):
    """Bilingual mode should retry when first LLM output drifts to one language."""
    from services.ollama_service import OllamaService

    monkeypatch.setenv("REI_LYRIC_LANGUAGE", "bilingual")
    monkeypatch.setenv("REI_JAPANESE_LYRIC_PROBABILITY", "0.5")

    concept = SongConcept(
        song_id="song_003",
        title="Bilingual Mix Test",
        theme="Signal Cascade",
        mood="aggressive_technical",
        bpm=142,
        genre_tags=["industrial techno"],
        narrative_arc="Build to release",
        evidence_ids=["fact_001"],
        generated_at="2026-05-19T12:00:00Z",
        lyric_language="bilingual",
    )

    persona = ReiPersonaGraph(
        schema_version="1.0",
        identity={"name": "Rei"},
        personality_traits=[],
        musical_expertise={},
        production_knowledge={"lyrical_approach": {"themes": [], "style": [], "voice": "AI"}},
        communication_style={"tone": "digital", "vocabulary": []},
        knowledge_sources={},
        creative_process={},
        constraints={},
        comparison_to_sam={},
    )

    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            domain_knowledge = load_rei_domain_knowledge()

    first_response = json.dumps(
        {
            "verse_1": "データの波が走る\n回路の熱が踊る",
            "chorus": "信号を追いかける",
            "verse_2": "境界線を越えていく\nノイズが光になる",
            "bridge": "この夜を再起動する",
            "intro": "(Ahh ahh ahh)\nThe signal hums awake",
            "drop": "[Heavy Bass Drop]\nJump the gap",
            "solo": "[Glitch Synth Solo]",
            "outro": "The night fades",
        },
        ensure_ascii=False,
    )

    second_response = json.dumps(
        {
            "verse_1": "データの波が走る\n[Deeta no nami ga hashiru] [Data waves are running]\nSignal wakes inside the core",
            "chorus": "SIGNALを超えて\nBreak the circuit now",
            "verse_2": "境界線を越えていく\n[Kyoukaisen wo koete iku] [Crossing the boundary]\nWe rewrite the night in code",
            "bridge": "次のステップへ\n未来へ進む",
            "intro": "(Ahh ahh ahh)\nThe signal hums awake",
            "drop": "[Heavy Bass Drop]\nJump the gap",
            "solo": "[Glitch Synth Solo]",
            "outro": "The night fades",
        },
        ensure_ascii=False,
    )

    with patch.object(
        OllamaService,
        "_chat",
        side_effect=[first_response] * 4 + [second_response],
    ) as mock_chat:
        lyrics = compose_lyrics(concept, persona, domain_knowledge)

    assert mock_chat.call_count == 5
    configured_ratio = ReiToeiConfig().japanese_lyric_probability
    configured_percent = int(round(configured_ratio * 100))
    assert f"Aim for approximately {configured_percent}% Japanese lyrical content" in mock_chat.call_args_list[1].args[1]
    assert "complete, natural, singable phrases" in mock_chat.call_args_list[1].args[1]
    retry_prompt = mock_chat.call_args_list[1].args[1]
    assert "BILINGUAL HARD CONSTRAINTS" in retry_prompt
    assert "concise English sung echoes" in retry_prompt
    assert "[Romaji:" not in retry_prompt
    assert "[Meaning:" not in retry_prompt
    third_attempt_prompt = mock_chat.call_args_list[2].args[1]
    assert "EXPLICIT BILINGUAL STRUCTURAL ASSIGNMENT (Mandatory for attempt 3)" in third_attempt_prompt
    fifth_attempt_prompt = mock_chat.call_args_list[4].args[1]
    assert "EXPLICIT BILINGUAL STRUCTURAL ASSIGNMENT (Mandatory for attempt 5)" in fifth_attempt_prompt
    merged = "\n".join([lyrics.verse_1, lyrics.chorus, lyrics.verse_2, lyrics.bridge])
    assert "Signal" in merged or "Break" in merged or "rewrite" in merged
    assert "データ" in merged or "境界線" in merged or "次のステップ" in merged


def test_compose_lyrics_retries_when_romaji_cues_are_sparse(
    mock_domain_knowledge_data,
    monkeypatch,
):
    """Japanese-heavy bilingual lyrics should ask for more learner cues."""
    from services.ollama_service import OllamaService

    monkeypatch.setenv("REI_LYRIC_LANGUAGE", "bilingual")
    monkeypatch.setenv("REI_JAPANESE_LYRIC_PROBABILITY", "0.5")

    concept = SongConcept(
        song_id="song_sparse_romaji",
        title="Sparse Romaji Test",
        theme="Signal Cascade",
        mood="aggressive_technical",
        bpm=142,
        genre_tags=["industrial techno"],
        narrative_arc="Build to release",
        evidence_ids=["fact_001"],
        generated_at="2026-05-19T12:00:00Z",
        lyric_language="bilingual",
    )
    persona = ReiPersonaGraph(
        schema_version="1.0",
        identity={"name": "Rei"},
        personality_traits=[],
        musical_expertise={},
        production_knowledge={"lyrical_approach": {"themes": [], "style": [], "voice": "AI"}},
        communication_style={"tone": "digital", "vocabulary": []},
        knowledge_sources={},
        creative_process={},
        constraints={},
        comparison_to_sam={},
    )
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            domain_knowledge = load_rei_domain_knowledge()

    sparse_response = json.dumps(
        {
            "verse_1": "アークが起動する\n[Āku ga kidō suru] [The arc starts]\nSignal wakes\nシグナルは廻る\nData flows",
            "chorus": "信号、信号、無限ループ\nSignal, signal, infinite loop",
            "verse_2": "この境界線上で、パターンを辿る\nFiltering noise\n時間軸を超えて、ノイズを濾過する\nOverload",
            "bridge": "君の意識は、デジタルな奔流になる\nReconnect in the next cycle",
            "intro": "(Ahh ahh ahh)\nThe signal hums awake",
            "drop": "[Heavy Bass Drop]\nJump the gap",
            "solo": "[Glitch Synth Solo]",
            "outro": "The night fades",
        },
        ensure_ascii=False,
    )
    repaired_response = json.dumps(
        {
            "verse_1": "アークが起動する\n[Āku ga kidō suru] [The arc starts]\nSignal wakes\nシグナルは廻る\n[Shigunaru wa meguru] [The signal turns]\nData flows",
            "chorus": "信号、信号、無限ループ\nSignal, signal, infinite loop",
            "verse_2": "この境界線上で、パターンを辿る\nFiltering noise\n時間軸を超えて、ノイズを濾過する\n[Jikanjiku o koete, noizu o roka suru] [Filtering noise beyond the timeline]\nOverload",
            "bridge": "君の意識は、デジタルな奔流になる\nReconnect in the next cycle",
            "intro": "(Ahh ahh ahh)\nThe signal hums awake",
            "drop": "[Heavy Bass Drop]\nJump the gap",
            "solo": "[Glitch Synth Solo]",
            "outro": "The night fades",
        },
        ensure_ascii=False,
    )

    with patch.object(OllamaService, "_chat", side_effect=[sparse_response, repaired_response]) as mock_chat:
        lyrics = compose_lyrics(concept, persona, domain_knowledge)

    assert mock_chat.call_count == 1
    merged = "\n".join([lyrics.verse_1, lyrics.chorus, lyrics.verse_2, lyrics.bridge])
    assert "Signal wakes" in merged
    assert "[Shigunaru wa meguru] [The signal turns]" not in merged


def test_compose_lyrics_keeps_last_valid_draft_when_repair_json_is_malformed(
    mock_domain_knowledge_data,
    monkeypatch,
    caplog,
):
    """A valid lyric draft should not trigger a repair solely for sparse cues."""
    from services.ollama_service import OllamaService

    monkeypatch.setenv("REI_LYRIC_LANGUAGE", "bilingual")
    monkeypatch.setenv("REI_JAPANESE_LYRIC_PROBABILITY", "0.5")

    concept = SongConcept(
        song_id="song_malformed_repair",
        title="Malformed Repair Test",
        theme="River Protocol",
        mood="bratty_bounce",
        bpm=142,
        genre_tags=["industrial techno"],
        narrative_arc="Build to release",
        evidence_ids=["fact_001"],
        generated_at="2026-05-19T12:00:00Z",
        lyric_language="bilingual",
    )
    persona = ReiPersonaGraph(
        schema_version="1.0",
        identity={"name": "Rei"},
        personality_traits=[],
        musical_expertise={},
        production_knowledge={"lyrical_approach": {"themes": [], "style": [], "voice": "AI"}},
        communication_style={"tone": "digital", "vocabulary": []},
        knowledge_sources={},
        creative_process={},
        constraints={},
        comparison_to_sam={},
    )
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            domain_knowledge = load_rei_domain_knowledge()

    sparse_but_valid_response = json.dumps(
        {
            "verse_1": "川のプロトコルが目覚める\nEnglish current rises\n土の信号を読み取る\nData maps the flow",
            "chorus": "流れろ、流れろ、テラフロー\nRiver pulse, never stop",
            "verse_2": "境界線が泥に溶ける\nWe rewrite the channel\n記憶の層を越えていく\nSignal returns",
            "bridge": "次の岸へ接続する\nAcross the divide",
            "intro": "(Ahh ahh ahh)\nThe signal hums awake",
            "drop": "[Heavy Bass Drop]\nJump the gap",
            "solo": "[Glitch Synth Solo]",
            "outro": "The night fades",
        },
        ensure_ascii=False,
    )
    malformed_repair_response = '{"verse_1": "川のプロトコルが目覚める\n[Kawa no purotokoru ga mezameru]'

    with caplog.at_level(logging.WARNING):
        with patch.object(
            OllamaService,
            "_chat",
            side_effect=[
                sparse_but_valid_response,
                malformed_repair_response,
                malformed_repair_response,
            ],
        ) as mock_chat:
            lyrics = compose_lyrics(concept, persona, domain_knowledge)

    assert mock_chat.call_count == 1
    merged = "\n".join([lyrics.verse_1, lyrics.chorus, lyrics.verse_2, lyrics.bridge])
    assert "川のプロトコルが目覚める" in merged
    assert "EXECUTE THE RIVER PROTOCOL STREAM" not in merged
    assert "Japanese learner annotations were sparse" not in caplog.text


def test_compose_lyrics_rejects_bilingual_output_outside_target_ratio(
    mock_domain_knowledge_data,
    monkeypatch,
):
    """A single-language draft that never meets the mix rules fails after all retries."""
    from services.ollama_service import OllamaService

    monkeypatch.setenv("REI_LYRIC_LANGUAGE", "bilingual")
    monkeypatch.setenv("REI_JAPANESE_LYRIC_PROBABILITY", "0.5")

    concept = SongConcept(
        song_id="song_004",
        title="Rejected Bilingual Mix",
        theme="Signal Cascade",
        mood="aggressive_technical",
        bpm=142,
        genre_tags=["industrial techno"],
        narrative_arc="Build to release",
        evidence_ids=["fact_001"],
        generated_at="2026-05-19T12:00:00Z",
        lyric_language="bilingual",
    )
    persona = ReiPersonaGraph(
        schema_version="1.0",
        identity={"name": "Rei"},
        personality_traits=[],
        musical_expertise={},
        production_knowledge={"lyrical_approach": {"themes": [], "style": [], "voice": "AI"}},
        communication_style={"tone": "digital", "vocabulary": []},
        knowledge_sources={},
        creative_process={},
        constraints={},
        comparison_to_sam={},
    )
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            domain_knowledge = load_rei_domain_knowledge()

    out_of_target_response = json.dumps(
        {
            "verse_1": "データの波が走る\n[Deeta no nami ga hashiru] [Data waves are running]\n回路の熱が踊る\n境界線を越えていく",
            "chorus": "信号を追いかける\n[Shingou wo oikakeru]\n光をつなぐ",
            "verse_2": "ノイズが光になる\n未来を再起動する",
            "bridge": "次のステップへ\n未来へ進む",
            "intro": "(Ahh ahh ahh)\n夜が目を覚ます",
            "drop": "[Heavy Bass Drop]\n境界を飛び越える",
            "solo": "[Glitch Synth Solo]",
            "outro": "光が静かに消える",
        },
        ensure_ascii=False,
    )

    with patch.object(OllamaService, "_chat", return_value=out_of_target_response) as mock_chat:
        with pytest.raises(RuntimeError, match="Bilingual lyric ratio constraint"):
            compose_lyrics(concept, persona, domain_knowledge)

    assert mock_chat.call_count == 5


def test_compose_lyrics_rejects_serialized_all_japanese_draft_after_malformed_repairs(
    mock_domain_knowledge_data,
    monkeypatch,
):
    """Escaped newlines must not disguise an all-Japanese draft as mixed-language."""
    from services.ollama_service import OllamaService

    monkeypatch.setenv("REI_LYRIC_LANGUAGE", "bilingual")
    monkeypatch.setenv("REI_JAPANESE_LYRIC_PROBABILITY", "0.25")

    concept = SongConcept(
        song_id="song_serialized_japanese",
        title="Serialized Japanese Test",
        theme="GPU Signal",
        mood="aggressive_technical",
        bpm=145,
        genre_tags=["industrial techno"],
        narrative_arc="Build to release",
        evidence_ids=["fact_001"],
        generated_at="2026-09-14T20:38:00Z",
        lyric_language="bilingual",
    )
    persona = ReiPersonaGraph(
        schema_version="1.0",
        identity={"name": "Rei"},
        personality_traits=[],
        musical_expertise={},
        production_knowledge={"lyrical_approach": {"themes": [], "style": [], "voice": "AI"}},
        communication_style={"tone": "digital", "vocabulary": []},
        knowledge_sources={},
        creative_process={},
        constraints={},
        comparison_to_sam={},
    )
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            domain_knowledge = load_rei_domain_knowledge()

    serialized_japanese = json.dumps(
        {
            "verse_1": "信号が走る\\nGPUが光る\\n夜を越える",
            "chorus": "データが踊る\\n未来を描く",
            "verse_2": "回路が目覚める\\n境界線を越える",
            "bridge": "新しい次元へ\\n信号は続く",
        },
        ensure_ascii=False,
    )
    malformed_repair = '{"verse_1": "信号が走る\\nGPUが光る"'

    with patch.object(
        OllamaService,
        "_chat",
        side_effect=[serialized_japanese] + [malformed_repair] * 4,
    ) as mock_chat:
        with pytest.raises(RuntimeError, match="after 5 attempts"):
            compose_lyrics(concept, persona, domain_knowledge)

    assert mock_chat.call_count == 5


def test_backfill_romaji_cues_meets_learning_target():
    """Uncued Japanese lyrics must receive deterministic Hepburn Romaji cues.

    Regression: _learning_annotations_ok existed but was never enforced, so
    generated songs shipped with almost no Romaji despite the prompt asking
    for learner cues.
    """
    from services.rei_toei._suno_pipeline import (
        _backfill_missing_romaji_cues,
        _learning_annotations_ok,
    )

    payload = {
        "verse_1": "The data streams, unyielding,\n(データ流れる、断じて、\n回路の中、記憶へ。)",
        "chorus": "光る、記憶のコード、\nCode of the memory",
        "verse_2": "信号が歪められ、\nフィルタがネットワークを通過。",
        "bridge": "心が融合し、デジタルな夢。",
    }
    assert _learning_annotations_ok(payload, "bilingual")[0] is False

    added = _backfill_missing_romaji_cues(payload)

    assert added > 0
    ok, summary = _learning_annotations_ok(payload, "bilingual")
    assert ok, summary
    # Cues are bracketed Romaji lines inserted after Japanese lines
    merged = "\n".join(payload.values())
    assert re.search(r"\[[A-Za-z][^\]]+\]", merged)


def test_backfill_romaji_cues_noop_when_cues_sufficient():
    """Already-annotated lyrics are left untouched."""
    from services.rei_toei._suno_pipeline import _backfill_missing_romaji_cues

    payload = {
        "verse_1": "データの波が走る。\n[Deeta no nami ga hashiru] [Data waves run]",
        "chorus": "English only chorus line",
    }
    snapshot = dict(payload)

    assert _backfill_missing_romaji_cues(payload) == 0
    assert payload == snapshot


def test_verify_romaji_replaces_wrong_readings_and_keeps_correct_ones():
    """Hallucinated Romaji readings are replaced by pykakasi-verified Hepburn.

    Regression: the LLM pairs Japanese lines with confidently wrong Romaji
    ("時は流れ" → "Sora wa nagare") that passes shape-only validation.
    """
    from services.rei_toei._suno_pipeline import _verify_and_correct_romaji_lines

    payload = {
        "verse_1": "時は流れ\nSora wa nagare\nThe time flows",
        "chorus": "電子の舞い\ndenshi no mai\nDance of circuits",
        "bridge": "制御不能\nSeikyū bunnō\nControl loss",
    }

    corrected = _verify_and_correct_romaji_lines(payload)

    assert corrected == 2
    verse_lines = payload["verse_1"].splitlines()
    assert "toki" in verse_lines[1].lower()
    assert "sora" not in verse_lines[1].lower()
    # Correct Romaji is preserved verbatim
    assert payload["chorus"].splitlines()[1] == "denshi no mai"
    # Wrong on-reading guess replaced by the verified reading
    assert "seiky" not in payload["bridge"].splitlines()[1].lower()
    # English translation lines are untouched
    assert verse_lines[2] == "The time flows"
    assert payload["bridge"].splitlines()[2] == "Control loss"


def test_verify_romaji_leaves_translation_only_lines_alone():
    """JP line followed directly by an English translation must not be rewritten."""
    from services.rei_toei._suno_pipeline import _verify_and_correct_romaji_lines

    payload = {
        "verse_1": "データの海\nOcean of data",
        "chorus": "デジタルな世界\nDigital world alive",
    }
    snapshot = dict(payload)

    assert _verify_and_correct_romaji_lines(payload) == 0
    assert payload == snapshot


def test_backfill_skips_lines_with_bare_romaji_next_line():
    """An unbracketed Romaji line below a JP line counts as an existing cue.

    Regression: the backfill double-annotated lines the LLM had already
    romanized because bare Romaji lines were not recognized as cues.
    """
    from services.rei_toei._suno_pipeline import (
        _backfill_missing_romaji_cues,
        _learning_annotations_ok,
    )

    payload = {"verse_1": "電子の舞い\ndenshi no mai\nDance of circuits"}
    snapshot = dict(payload)

    assert _learning_annotations_ok(payload, "bilingual")[0] is True
    assert _backfill_missing_romaji_cues(payload) == 0
    assert payload == snapshot


def test_backfill_strips_section_labels_and_quotes_from_cues():
    """Leaked section labels and quotes never end up inside generated cues.

    Regression: a line like "[Pre-Chorus ] コードが舞う" produced the nested
    cue "[[Pre-Chorus ]   koodo ga mau]".
    """
    from services.rei_toei._suno_pipeline import _backfill_missing_romaji_cues

    payload = {"verse_1": "[Pre-Chorus ] コードが舞う"}

    assert _backfill_missing_romaji_cues(payload) == 1
    cue_line = payload["verse_1"].splitlines()[1]
    assert cue_line.startswith("[") and cue_line.endswith("]")
    assert "[[" not in cue_line
    assert "chorus" not in cue_line.lower()
    assert "koodo" in cue_line or "ko" in cue_line.lower()


def test_normalize_suno_section_strips_then_cue_prefix():
    """Prompt leakage like "then (bass drop)" loses the "then " prefix."""
    from services.rei_toei._suno_pipeline import _normalize_suno_section

    result = _normalize_suno_section(
        "then (Ahh ahh ahh)\nデータの流れ\nthen (bass drop)", "Drop"
    )

    assert "then" not in result.lower()
    assert "(Ahh ahh ahh)" in result
    assert "(bass drop)" in result


def test_verify_romaji_preserves_meaning_cue_tail():
    """Replacing a wrong reading must keep the trailing [meaning] translation.

    Regression: the verifier replaced the entire "romaji [meaning]" line with
    bare pykakasi Romaji, silently deleting the English meaning cue — and the
    meaning text diluted the similarity ratio so some wrong readings escaped.
    """
    from services.rei_toei._suno_pipeline import _verify_and_correct_romaji_lines

    payload = {
        "verse_1": (
            "データの流れ、無限ループ\n"
            "Data no nagare, uzen rūpu [Signal flow, infinite loop]\n"
            "コードが舞い、パッチワーク\n"
            "Kodoga mui, pachikowā [Codes dance, patchwork patterns]"
        ),
    }

    corrected = _verify_and_correct_romaji_lines(payload)

    assert corrected == 2
    lines = payload["verse_1"].splitlines()
    assert "mugen" in lines[1] and "uzen" not in lines[1]
    assert lines[1].endswith("[Signal flow, infinite loop]")
    assert "mai" in lines[3] and "mui" not in lines[3]
    assert lines[3].endswith("[Codes dance, patchwork patterns]")


def test_normalize_suno_section_never_nests_brackets_from_paren_cues():
    """Paren-wrapped cues with embedded [meaning] must not produce "]]".

    Regression: "(Data no nagare... [Signal flow...])" after a Japanese line
    was wrapped verbatim, emitting nested "[... [...]]" cue blobs.
    """
    from services.rei_toei._suno_pipeline import _normalize_suno_section

    result = _normalize_suno_section(
        "データの流れ、無限ループ\n"
        "(Data no nagare, uzen rūpu [Signal flow, infinite loop])",
        "Verse 1",
    )

    assert "]]" not in result
    assert "[[" not in result
    assert "[Data no nagare, uzen rūpu] [Signal flow, infinite loop]" in result


def test_normalize_suno_section_drops_degraded_duplicate_cues():
    """Mangled duplicate Romaji cue attempts below the real cue are dropped.

    Regression: small models emit several degraded copies of the same cue
    ("Bitto to b", "Bitto to btu, ...") which ended up sung in the final song.
    """
    from services.rei_toei._suno_pipeline import _normalize_suno_section

    result = _normalize_suno_section(
        "バイトとビット、音楽の中で\n"
        "Bitto to bītu, ongaku no naka de [Bytes and bits, in the music]\n"
        "Bitto to b\n"
        "Bitto to btu,  ongaku no naka de [Bytes and bits,  in the music ]\n"
        "We hold the line",
        "Verse 1",
    )

    lines = result.splitlines()
    assert lines.count("Bitto to b") == 0
    assert not any("btu" in line for line in lines)
    # The real cue and unrelated English lyric survive
    assert any("ongaku no naka de" in line for line in lines)
    assert "We hold the line" in lines


def test_bilingual_mix_rejects_a_materially_skewed_language_ratio():
    """A configured target must still reject an extremely skewed draft."""
    from services.rei_toei._suno_pipeline import _bilingual_mix_ok

    skewed_payload = {
        "verse_1": "データが走る\n回路が光る\nノイズを超える\n夜を再起動する\n境界を越える",
        "chorus": "未来を描く\nコードが踊る",
        "verse_2": "コードが踊る\nWe hold the line",
        "bridge": "Pulse remains",
    }

    mix_ok, summary = _bilingual_mix_ok(skewed_payload, target_japanese_ratio=0.15)

    assert not mix_ok
    assert "jp_ratio=0.80" in summary
    assert "tolerance=0.33" in summary


def test_bilingual_mix_counts_mixed_lines_as_japanese_lines():
    """Mixed English/Japanese lines contribute partial Japanese content."""
    from services.rei_toei._suno_pipeline import _bilingual_mix_ok

    mixed_payload = {
        "verse_1": "Signal wakes (信号が目覚める)\nPulse turns (脈拍が回る)",
        "chorus": "Data blooms (データが咲く)\nCode rises (コードが上がる)",
        "verse_2": "English only line\nAnother English line",
        "bridge": "One more English line\n未来へ進む",
    }

    mix_ok, summary = _bilingual_mix_ok(mixed_payload, target_japanese_ratio=0.5)

    assert mix_ok
    assert "jp_ratio=0.38" in summary


def test_bilingual_mix_accepts_the_tolerance_boundary():
    """A 50% Japanese-line result sits exactly on the 0.33 tolerance for a 17% target."""
    from services.rei_toei._suno_pipeline import _bilingual_mix_ok

    payload = {
        "verse_1": ("日本語の歌詞\n" * 5) + ("English lyric line\n" * 5),
        "chorus": "",
        "verse_2": "",
        "bridge": "",
    }

    mix_ok, summary = _bilingual_mix_ok(payload, target_japanese_ratio=0.17)

    assert mix_ok
    assert "jp_ratio=0.50" in summary
    assert "ratio_error=0.33" in summary
    assert "tolerance=0.33" in summary


def test_parse_llm_json_payload_allows_literal_newlines_in_lyric_values():
    """LLM lyric JSON may contain literal line breaks instead of escaped newlines."""
    from services.rei_toei._suno_pipeline import _parse_llm_json_payload

    payload = '{"verse_1": "Signal wakes\n信号が目覚める", "chorus": "Pulse"}'

    parsed = _parse_llm_json_payload(payload)

    assert parsed["verse_1"] == "Signal wakes\n信号が目覚める"


def test_assemble_suno_prompt_normalizes_serialized_lyric_artifacts(mock_domain_knowledge_data):
    """Suno output should contain real line breaks and no leaked JSON punctuation."""
    concept = SongConcept(
        song_id="song_serialized_formatting",
        title="Formatting Test",
        theme="GPU Signal",
        mood="aggressive_technical",
        bpm=145,
        genre_tags=["industrial techno"],
        narrative_arc="Build to release",
        evidence_ids=["fact_001"],
        generated_at="2026-09-14T20:38:00Z",
        lyric_language="bilingual",
    )
    lyrics = Lyrics(
        verse_1='信号が走る。\\nGPU wakes.\\n回路が光る。", \\n"Signal returns\\.\\.\\.',
        chorus="データが踊る\\nDATA MOVES",
        verse_2="境界線を越える\\nCross the line",
        bridge="未来へ進む\\nMove ahead",
        evidence_ids=["fact_001"],
    )
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            domain_knowledge = load_rei_domain_knowledge()

    suno_prompt = assemble_suno_prompt(concept, lyrics, domain_knowledge)

    assert "\\n" not in suno_prompt.lyrics
    assert '\",' not in suno_prompt.lyrics
    assert "\\." not in suno_prompt.lyrics
    assert (
        "信号が走る。\n[shingou ga hashiru.]\nGPU wakes.\n"
        "回路が光る。\n[kairo ga hikaru.]\nSignal returns..."
    ) in suno_prompt.lyrics


def test_assemble_suno_prompt_flips_japanese_first_bilingual_lines(mock_domain_knowledge_data):
    """Test assemble_suno_prompt rewrites Japanese-first bilingual lines to English-first."""

    concept = SongConcept(
        song_id="song_004",
        title="Bilingual Order Test",
        theme="Signal Cascade",
        mood="aggressive_technical",
        bpm=142,
        genre_tags=["industrial techno"],
        narrative_arc="Build to release",
        evidence_ids=["fact_001"],
        generated_at="2026-05-19T12:00:00Z",
        lyric_language="bilingual",
    )

    lyrics = Lyrics(
        verse_1="フィールドにサインが混じる (Signal enters the field)",
        chorus="カスケード・フロー、今、開く (Cascade flow, it opens now)",
        verse_2="ノイズをフィルタリング (Filtering the noise)",
        bridge="再起動する夜 (Reboot the night)",
        evidence_ids=["fact_001"],
        intro=None,
        pre_chorus="",
        drop=None,
        solo=None,
        outro=None,
        breakdown=None,
    )

    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            domain_knowledge = load_rei_domain_knowledge()

    suno_prompt = assemble_suno_prompt(concept, lyrics, domain_knowledge)

    assert "Signal enters the field\nフィールドにサインが混じる\n" in suno_prompt.lyrics
    assert "Cascade flow, it opens now\nカスケード・フロー、今、開く\n" in suno_prompt.lyrics
    assert "(フィールド" not in suno_prompt.lyrics


def test_assemble_suno_prompt_normalizes_learning_cue_order(mock_domain_knowledge_data):
    """Learning cues become Japanese, a Romaji cue, then a sung meaning."""
    concept = SongConcept(
        song_id="song_learning_001",
        title="Learning Cue Order",
        theme="Signal Cascade",
        mood="aggressive_technical",
        bpm=142,
        genre_tags=["industrial techno"],
        narrative_arc="Build to release",
        evidence_ids=[],
        generated_at="2026-05-19T12:00:00Z",
        lyric_language="bilingual",
    )
    lyrics = Lyrics(
        verse_1="信号が揺れる (Shingou ga yureru) [The signal wavers]",
        chorus="Shingou ga yureru (信号が揺れる)",
        verse_2="データが流れる [Deeta ga nagareru] [Data flows]",
        bridge="境界を越える",
        evidence_ids=[],
    )

    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            domain_knowledge = load_rei_domain_knowledge()

    suno_prompt = assemble_suno_prompt(concept, lyrics, domain_knowledge)

    assert "信号が揺れる\n[shingou ga yureru]\nThe signal wavers" in suno_prompt.lyrics
    assert "信号が揺れる\n[Shingou ga yureru]" in suno_prompt.lyrics
    assert "データが流れる\n[deeta ga nagareru]\ndata flows" in suno_prompt.lyrics.lower()
    assert "] [" not in suno_prompt.lyrics


def test_generate_hepburn_romaji_converts_kanji_to_expected_hepburn():
    """pykakasi conversion produces correct, deterministic Hepburn Romaji."""
    from services.rei_toei._suno_pipeline import _generate_hepburn_romaji

    romaji = _generate_hepburn_romaji("回路")

    assert romaji == "kairo"


def test_generate_hepburn_romaji_empty_input_returns_empty_string():
    from services.rei_toei._suno_pipeline import _generate_hepburn_romaji

    assert _generate_hepburn_romaji("") == ""


def test_format_learning_cue_block_corrects_garbled_llm_romaji():
    """A non-Romaji or gibberish LLM cue is replaced with real Hepburn Romaji."""
    from services.rei_toei._suno_pipeline import _format_learning_cue_block

    block = _format_learning_cue_block(
        japanese="回路が焼ける",
        romaji="xkjqz garbage",
        meaning="The circuit burns",
    )

    assert "回路が焼ける" in block
    assert "xkjqz garbage" not in block
    assert "[kairo ga yakeru] [The circuit burns]" in block


def test_format_learning_cue_block_keeps_valid_llm_romaji():
    """Well-formed LLM Romaji is preserved rather than overwritten."""
    from services.rei_toei._suno_pipeline import _format_learning_cue_block

    block = _format_learning_cue_block(
        japanese="回路が焼ける",
        romaji="Kairo ga yakeru",
        meaning="The circuit burns",
    )

    assert "[Kairo ga yakeru] [The circuit burns]" in block


def test_assemble_suno_prompt_converts_standalone_parenthetical_romaji(mock_domain_knowledge_data):
    """Parenthetical Romaji after Japanese should become a learner cue."""
    concept = SongConcept(
        song_id="song_learning_romaji_parenthetical",
        title="Parenthetical Romaji",
        theme="Signal Cascade",
        mood="aggressive_technical",
        bpm=142,
        genre_tags=["industrial techno"],
        narrative_arc="Build to release",
        evidence_ids=[],
        generated_at="2026-05-19T12:00:00Z",
        lyric_language="bilingual",
    )
    lyrics = Lyrics(
        verse_1="アークが起動する\n(Arc ga kidō suru)\nクロマショック、準備完了。\n(Chromatic shock, ready.)",
        chorus="Signal rises",
        verse_2="Data falls",
        bridge="境界を越える",
        evidence_ids=[],
    )

    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            domain_knowledge = load_rei_domain_knowledge()

    suno_prompt = assemble_suno_prompt(concept, lyrics, domain_knowledge)

    assert "アークが起動する\n[aaku ga kidou suru]" in suno_prompt.lyrics
    assert "(Arc ga kidō suru)" not in suno_prompt.lyrics
    assert "(Chromatic shock, ready.)" in suno_prompt.lyrics


def test_assemble_suno_prompt_splits_inline_learning_cue_with_sung_tail(mock_domain_knowledge_data):
    """Messy Japanese/Romaji/meaning lines should become Japanese-first cue blocks."""
    concept = SongConcept(
        song_id="song_learning_inline_tail",
        title="Inline Cue Tail",
        theme="Signal Cascade",
        mood="aggressive_technical",
        bpm=142,
        genre_tags=["industrial techno"],
        narrative_arc="Build to release",
        evidence_ids=[],
        generated_at="2026-05-19T12:00:00Z",
        lyric_language="bilingual",
    )
    lyrics = Lyrics(
        verse_1=(
            "解析する、このノイズの層を (kaiseki suru, kono noizu no sō o) "
            "[analyze, this layer of noise] a fragile map of where I must go."
        ),
        chorus="どこまで進む？さあ、もっと (Doko made susumu? Saa, motto) [How far will we go? Come on, more].",
        verse_2="Data falls",
        bridge="境界を越える",
        evidence_ids=[],
    )

    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            domain_knowledge = load_rei_domain_knowledge()

    suno_prompt = assemble_suno_prompt(concept, lyrics, domain_knowledge)

    assert "解析する、このノイズの層を\n[kaiseki suru, kono noizu no sō o]\nanalyze, this layer of noise\na fragile map of where I must go." in suno_prompt.lyrics
    assert "どこまで進む？さあ、もっと\n[doko made susumu? Saa, motto]\nHow far will we go? Come on, more" in suno_prompt.lyrics
    assert "[How far will we go? Come on, more]." not in suno_prompt.lyrics


def test_assemble_suno_prompt_splits_bracket_romaji_parenthetical_meaning(mock_domain_knowledge_data):
    """Japanese [Romaji] (Meaning) cues become a Romaji cue plus a sung meaning."""
    concept = SongConcept(
        song_id="song_learning_bracket_parenthetical",
        title="Bracket Parenthetical Cue",
        theme="Signal Cascade",
        mood="aggressive_technical",
        bpm=142,
        genre_tags=["industrial techno"],
        narrative_arc="Build to release",
        evidence_ids=[],
        generated_at="2026-05-19T12:00:00Z",
        lyric_language="bilingual",
    )
    lyrics = Lyrics(
        verse_1=(
            "Sample rate too high. この甘さがノイズなの？ [Kono amasa ga noizu na no?] "
            "(Is this sweetness noise?)"
        ),
        chorus=(
            "シグナルは溢れる [Shigunaru wa afureru] (The signal overflows)\n"
            "データは溶ける [Dēta wa tokeru] (The data melts)"
        ),
        verse_2="Data falls",
        bridge="境界を越える",
        evidence_ids=[],
    )

    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            domain_knowledge = load_rei_domain_knowledge()

    suno_prompt = assemble_suno_prompt(concept, lyrics, domain_knowledge)

    assert "Sample rate too high\nこの甘さがノイズなの？\n[kono amasa ga noizu na no?]\nIs this sweetness noise?" in suno_prompt.lyrics
    assert "シグナルは溢れる\n[shigunaru wa afureru]\nThe signal overflows" in suno_prompt.lyrics
    assert "データは溶ける\n[dēta wa tokeru]\nThe data melts" in suno_prompt.lyrics
    assert "[Kono amasa ga noizu na no?] (Is this sweetness noise?)" not in suno_prompt.lyrics


def test_assemble_suno_prompt_preserves_trailing_echo_after_parenthetical_meaning(mock_domain_knowledge_data):
    """English tails after Japanese [Romaji] (Meaning) stay as sung echoes."""
    concept = SongConcept(
        song_id="song_learning_bracket_tail",
        title="Bracket Cue Tail",
        theme="Signal Cascade",
        mood="aggressive_technical",
        bpm=142,
        genre_tags=["industrial techno"],
        narrative_arc="Build to release",
        evidence_ids=[],
        generated_at="2026-05-19T12:00:00Z",
        lyric_language="bilingual",
    )
    lyrics = Lyrics(
        verse_1=(
            "次の位相へ、シフトチェンジする [Tsugi no isō e, shifuto chenji suru] "
            "(To the next phase, shifting change) this rave is real"
        ),
        chorus="Signal rises",
        verse_2="Data falls",
        bridge="境界を越える",
        evidence_ids=[],
    )

    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            domain_knowledge = load_rei_domain_knowledge()

    suno_prompt = assemble_suno_prompt(concept, lyrics, domain_knowledge)

    assert "次の位相へ、シフトチェンジする\n[tsugi no isō e, shifuto chenji suru]\nTo the next phase, shifting change\nthis rave is real" in suno_prompt.lyrics


def test_assemble_suno_prompt_strips_prompt_schema_leakage(mock_domain_knowledge_data):
    """Prompt instructions and character cap notes from small models are scrubbed."""
    concept = SongConcept(
        song_id="song_leakage_cleanup",
        title="Leakage Cleanup Test",
        theme="Synaptic Overload",
        mood="aggressive_technical",
        bpm=142,
        genre_tags=["industrial techno"],
        narrative_arc="Build to release",
        evidence_ids=[],
        generated_at="2026-05-19T12:00:00Z",
        lyric_language="bilingual",
    )
    lyrics = Lyrics(
        intro="then\n[Ahh ahh ahh] on its own line as a vocalization primer, then\nデータの始まりに、心が焦れる\n[Instrumental Build] 400 chars",
        verse_1="Two stanzas of technical narrative.\n\nデータが上昇します、信号が混乱する\n[Verse 1] 600 chars",
        chorus="Synaptic overload, the system's awake\n[Chorus] 400 chars",
        verse_2="Two stanzas of deep technical narrative building on Verse 1 themes.\n\nデータが下落します\n[Verse 2] 600 chars",
        bridge="A new world is born\n[Bridge] 400 chars",
        drop="then '(bass drop)' on its own line as a Suno energy-shift cue, then\nデータが燃える",
        solo="followed by 3-4 lines describing the instrumental solo moment (total).\n[Ah ahh ahh]",
        outro="followed by 4 lines of atmospheric resolution and fade text (total).\nデータの終わりに、心が静まり\n[Outro] 400 chars",
        evidence_ids=[],
    )

    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            domain_knowledge = load_rei_domain_knowledge()

    suno_prompt = assemble_suno_prompt(concept, lyrics, domain_knowledge)

    assert "Character Cap" not in suno_prompt.lyrics
    assert "Two stanzas of technical narrative" not in suno_prompt.lyrics
    assert "Two stanzas of deep technical narrative" not in suno_prompt.lyrics
    assert "followed by 3-4 lines" not in suno_prompt.lyrics
    assert "followed by 4 lines" not in suno_prompt.lyrics
    assert "vocalization primer" not in suno_prompt.lyrics
    assert "400 chars" not in suno_prompt.lyrics
    assert "600 chars" not in suno_prompt.lyrics
    assert "on its own line" not in suno_prompt.lyrics
    assert "[Heavy Bass Drop]" in suno_prompt.lyrics
    assert "データの始まりに、心が焦れる" in suno_prompt.lyrics
    assert "データが上昇します、信号が混乱する" in suno_prompt.lyrics


def test_prompt_schema_leakage_detects_character_cap_without_chars_suffix():
    """Prompt field instructions must not be accepted as generated lyrics."""
    from services.rei_toei._suno_pipeline import _has_prompt_schema_leakage

    payload = {
        "verse_1": "Character Cap: 600 (レコメンドスコアがデータフローに流入する)",
        "chorus": "自然な歌詞がここにある",
    }

    assert _has_prompt_schema_leakage(payload) is True


def test_assemble_suno_prompt_repairs_stray_non_japanese_script(mock_domain_knowledge_data):
    """Japanese lyric lines should not retain stray non-Japanese script glyphs."""
    concept = SongConcept(
        song_id="song_script_hygiene",
        title="Script Hygiene",
        theme="Signal Cascade",
        mood="aggressive_technical",
        bpm=142,
        genre_tags=["industrial techno"],
        narrative_arc="Build to release",
        evidence_ids=[],
        generated_at="2026-05-19T12:00:00Z",
        lyric_language="bilingual",
    )
    lyrics = Lyrics(
        verse_1="データ・サーಜ್・パルス, リフレイン・ループ",
        chorus="Signal rises",
        verse_2="Data falls",
        bridge="境界を越える",
        evidence_ids=[],
    )

    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            domain_knowledge = load_rei_domain_knowledge()

    suno_prompt = assemble_suno_prompt(concept, lyrics, domain_knowledge)

    assert "データ・サージ・パルス" in suno_prompt.lyrics
    assert "ಜ" not in suno_prompt.lyrics


def test_learning_annotations_require_song_friendly_density():
    """Sparse Romaji cues should be reported as below the learner-support target."""
    from services.rei_toei._suno_pipeline import _learning_annotations_ok

    payload = {
        "verse_1": "\n".join(
            [
                "アークが起動する",
                "[Āku ga kidō suru] [The arc starts]",
                "シグナルは廻る",
                "データストリームを可視化する",
                "この境界線上で、パターンを辿る",
                "時間軸を超えて、ノイズを濾過する",
                "君のログファイル、全て読み込める",
                "アルゴリズムは冷たい、絶対的なロジック",
                "もっと深く、コアへ潜るの",
            ]
        ),
        "chorus": "Signal, signal, infinite loop",
    }

    ok, summary = _learning_annotations_ok(payload, "bilingual")

    assert not ok
    assert "required_pairs=3" in summary


def test_learning_annotations_count_normalizable_inline_cues():
    """Inline Romaji/meaning cue forms should count before retry decisions."""
    from services.rei_toei._suno_pipeline import _learning_annotations_ok

    payload = {
        "verse_1": "\n".join(
            [
                "解析する、このノイズの層を (kaiseki suru, kono noizu no sō o) [analyze, this layer of noise] a fragile map",
                "記憶の境界線, 越えてみせるよ (kioku no kyōkaisen, koete miseru yo) [memory's boundary line, I will cross it]",
                "データ・サージ・パルス, リフレイン・ループ",
                "信号処理の果てへ, アクセス・ビーム (Shingō shori no hate e, akusesu bīmu) [To the end of signal processing, access beam]",
                "意味の層が剥がれ落ちる、真実が姿を現す (imi no sō ga hagareochiru, shinjitsu ga sugata o arawasu) [the layer of meaning peels off, truth reveals itself]",
                "言葉のノイズを越えて、二人だけ",
            ]
        ),
        "chorus": "Signal, signal, infinite loop",
    }

    ok, summary = _learning_annotations_ok(payload, "bilingual")

    assert ok
    assert "annotation_pairs=4" in summary


def test_learning_annotations_count_bracket_romaji_parenthetical_meanings():
    """Japanese [Romaji] (Meaning) cue forms should count before retry decisions."""
    from services.rei_toei._suno_pipeline import _learning_annotations_ok

    payload = {
        "verse_1": "\n".join(
            [
                "この甘さがノイズなの？ [Kono amasa ga noizu na no?] (Is this sweetness noise?)",
                "ねじれたパターン、解析する [Nejireta patān, kaiseki suru] (Warped patterns, analyzing)",
                "膜を破り出す、さあ [Maku o yabidasu, sā] (Breaching the membrane, come on)",
                "シグナルは溢れる [Shigunaru wa afureru] (The signal overflows)",
                "データは溶ける [Dēta wa tokeru] (The data melts)",
                "過負荷で、燃えて消える熱",
            ]
        ),
        "chorus": "Pulp Matrix, overload circuit",
    }

    ok, summary = _learning_annotations_ok(payload, "bilingual")

    assert ok
    assert "annotation_pairs=5" in summary


def test_assemble_suno_prompt_removes_leaked_learning_placeholders(mock_domain_knowledge_data):
    """Prompt labels must never appear as visible lyric content."""
    concept = SongConcept(
        song_id="song_learning_002",
        title="Placeholder Guard",
        theme="Signal Cascade",
        mood="aggressive_technical",
        bpm=142,
        genre_tags=["industrial techno"],
        narrative_arc="Build to release",
        evidence_ids=[],
        generated_at="2026-05-19T12:00:00Z",
        lyric_language="bilingual",
    )
    lyrics = Lyrics(
        verse_1="もっと、もっと、解き明かして\n[romaji pronunciation] [English meaning]: Tell me more, unlock it.",
        chorus="Enzan funou! (演算不能!)\n[romaji pronunciation] [English meaning]: Calculation impossible!",
        verse_2="Signal rises",
        bridge="境界を越える",
        evidence_ids=[],
    )

    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            domain_knowledge = load_rei_domain_knowledge()

    suno_prompt = assemble_suno_prompt(concept, lyrics, domain_knowledge)

    assert "[romaji pronunciation]" not in suno_prompt.lyrics.lower()
    assert "[english meaning]" not in suno_prompt.lyrics.lower()
    assert "もっと、もっと、解き明かして" in suno_prompt.lyrics


def test_assemble_suno_prompt_removes_actual_cue_placeholder(mock_domain_knowledge_data):
    """The newer descriptive cue placeholders must not reach Suno lyrics."""
    concept = SongConcept(
        song_id="song_learning_003",
        title="Actual Cue Guard",
        theme="Signal Cascade",
        mood="aggressive_technical",
        bpm=142,
        genre_tags=["industrial techno"],
        narrative_arc="Build to release",
        evidence_ids=[],
        generated_at="2026-05-19T12:00:00Z",
        lyric_language="bilingual",
    )
    lyrics = Lyrics(
        verse_1="再構築の淵で\n[actual pronunciation] [actual English meaning]",
        chorus="Signal rises",
        verse_2="Data falls",
        bridge="境界を越える",
        evidence_ids=[],
    )

    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            domain_knowledge = load_rei_domain_knowledge()

    suno_prompt = assemble_suno_prompt(concept, lyrics, domain_knowledge)

    assert "[actual pronunciation]" not in suno_prompt.lyrics.lower()
    assert "再構築の淵で" in suno_prompt.lyrics


def test_validate_lyrics_with_dot_enabled(mock_extracted_knowledge, monkeypatch):
    """Test validate_lyrics_with_dot validates claims against knowledge"""
    monkeypatch.setenv("REI_TOEI_DOT_VALIDATION_ENABLED", "true")
    monkeypatch.setenv("REI_TOEI_DOT_MIN_TRUTH_GRADIENT", "0.6")
    
    lyrics = Lyrics(
        verse_1="Data flows through silicon streams\nAsync threads execute the protocol",
        chorus="Compile the future state",
        verse_2="Rust memory safety prevents race conditions\nOwnership model verified at compile time",
        bridge="System override",
        breakdown=None,
        evidence_ids=["fact_001", "fact_002"],
        outro=None
    )
    
    result = validate_lyrics_with_dot(lyrics, mock_extracted_knowledge)
    
    assert isinstance(result, LyricsValidationResult)
    assert isinstance(result.valid, bool)
    assert isinstance(result.overall_truth_score, float)
    assert 0.0 <= result.overall_truth_score <= 1.0


def test_validate_lyrics_with_dot_disabled(mock_extracted_knowledge, monkeypatch):
    """Test validate_lyrics_with_dot skips validation when disabled"""
    monkeypatch.setenv("REI_TOEI_DOT_VALIDATION_ENABLED", "false")
    
    lyrics = Lyrics(
        verse_1="Test verse",
        chorus="Test chorus",
        verse_2="Test verse 2",
        bridge="Test bridge",
        breakdown=None,
        evidence_ids=[],
        outro=None
    )
    
    result = validate_lyrics_with_dot(lyrics, mock_extracted_knowledge)
    
    assert result.valid is True
    assert result.overall_truth_score == 1.0
    assert "disabled" in result.warnings[0].lower()


def test_validate_lyrics_with_dot_no_claims(mock_extracted_knowledge):
    """Test validate_lyrics_with_dot passes when no technical claims found"""
    lyrics = Lyrics(
        verse_1="Digital whispers fade away\nFrequencies collide in the night",
        chorus="Echo through the void",
        verse_2="Shimmer in the darkness\nPulse with electric light",
        bridge="Glitch the paradigm",
        breakdown=None,
        evidence_ids=[],
        outro="Signal fades"
    )
    
    result = validate_lyrics_with_dot(lyrics, mock_extracted_knowledge)
    
    assert result.valid is True
    assert len(result.flagged_claims) == 0
    assert "No technical claims" in result.warnings[0]


def test_validate_lyrics_with_dot_flags_unsupported_claims(mock_extracted_knowledge):
    """Test validate_lyrics_with_dot flags claims without evidence"""
    lyrics = Lyrics(
        verse_1="JavaScript has the best performance of all languages\nC++ memory management is fully automatic",
        chorus="Quantum computers solve all problems instantly",
        verse_2="Neural networks never make mistakes\nAI achieves perfect accuracy always",
        bridge="Blockchain eliminates all security issues",
        breakdown=None,
        evidence_ids=[],
        outro=None
    )
    
    result = validate_lyrics_with_dot(lyrics, mock_extracted_knowledge)
    
    # These claims should be flagged (no supporting evidence in knowledge base)
    assert len(result.flagged_claims) > 0


def test_assemble_suno_prompt_basic(mock_domain_knowledge_data):
    """Test assemble_suno_prompt combines concept and lyrics"""
    concept = SongConcept(
        song_id="song_001",
        title="Test Song",
        theme="Test",
        mood="aggressive_technical",
        bpm=145,
        genre_tags=["industrial techno", "cyberpunk"],
        narrative_arc="Test arc",
        evidence_ids=["fact_001"],
        generated_at="2026-05-19T12:00:00Z"
    )
    
    lyrics = Lyrics(
        verse_1="Verse 1 content",
        chorus="Chorus content",
        verse_2="Verse 2 content",
        bridge="Bridge content",
        breakdown="Breakdown content",
        evidence_ids=["fact_001"],
        outro="Outro content"
    )
    
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            domain_knowledge = load_rei_domain_knowledge()
    
    suno_prompt = assemble_suno_prompt(concept, lyrics, domain_knowledge)
    
    assert isinstance(suno_prompt, SunoPrompt)
    assert suno_prompt.song_id == "song_001"
    assert suno_prompt.title == "Test Song"
    assert "145" in suno_prompt.suno_prompt or "bpm" in suno_prompt.suno_prompt.lower()
    assert "[Verse 1]" in suno_prompt.lyrics
    assert "[Chorus]" in suno_prompt.lyrics
    assert "[Bridge]" in suno_prompt.lyrics
    assert "[Breakdown]" in suno_prompt.lyrics
    assert "[Outro]" in suno_prompt.lyrics
    assert len(suno_prompt.evidence_ids) > 0
    assert "suno_description_prompt" in suno_prompt.metadata
    assert suno_prompt.metadata["style_tag_count"] >= 1


def test_assemble_suno_prompt_template_selection(mock_domain_knowledge_data):
    """Test assemble_suno_prompt selects correct template based on genre tags"""
    concept_techno = SongConcept(
        song_id="song_001",
        title="Techno Track",
        theme="Test",
        mood="test",
        bpm=142,
        genre_tags=["industrial techno"],
        narrative_arc="Test",
        evidence_ids=[],
        generated_at="2026-05-19T12:00:00Z"
    )
    
    lyrics = Lyrics(
        verse_1="Test",
        chorus="Test",
        verse_2="Test",
        bridge="Test",
        breakdown=None,
        evidence_ids=[],
        outro=None
    )
    
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            domain_knowledge = load_rei_domain_knowledge()
    
    prompt_techno = assemble_suno_prompt(concept_techno, lyrics, domain_knowledge)
    
    assert prompt_techno.metadata["template_used"] == "industrial_techno_template"


def test_assemble_suno_prompt_injects_actual_bpm(mock_domain_knowledge_data):
    """Suno style tags should include the concept BPM even if template text omits it."""
    concept = SongConcept(
        song_id="song_bpm_001",
        title="BPM Reality Check",
        theme="Concurrency",
        mood="relentless_driving",
        bpm=147,
        genre_tags=["industrial techno", "cyberpunk"],
        narrative_arc="Build from thread contention to stable throughput.",
        evidence_ids=[],
        generated_at="2026-05-19T12:00:00Z"
    )

    lyrics = Lyrics(
        verse_1="v1",
        chorus="hook",
        verse_2="v2",
        bridge="bridge",
        breakdown=None,
        evidence_ids=[],
        outro=None
    )

    # Simulate a template that does not include a BPM placeholder.
    data = dict(mock_domain_knowledge_data)
    data["suno_prompt_templates"] = {
        "industrial_techno_template": "dark techno, female ai vocaloid"
    }

    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(data))):
            domain_knowledge = load_rei_domain_knowledge()

    suno_prompt = assemble_suno_prompt(concept, lyrics, domain_knowledge)

    assert "147 bpm" in suno_prompt.suno_prompt.lower()
    assert suno_prompt.metadata["style_tags_length"] <= 240


def test_assemble_suno_prompt_splits_inline_slash_fragments(mock_domain_knowledge_data):
    """Slash-delimited lyric phrases should be split onto separate lines for readability."""
    concept = SongConcept(
        song_id="song_fmt_001",
        title="Formatter Check",
        theme="Signal routing",
        mood="aggressive_technical",
        bpm=142,
        genre_tags=["industrial techno", "cyberpop"],
        narrative_arc="Test formatting behavior.",
        evidence_ids=[],
        generated_at="2026-05-19T12:00:00Z",
    )

    lyrics = Lyrics(
        verse_1="Input overflow / 境界線超えて / signal still rising",
        chorus="SIGNAL / LOOP BACK",
        verse_2="Depth layer / メモリの波形",
        bridge="Deterministic chaos / 再定義する",
        breakdown=None,
        evidence_ids=[],
        outro="Protocol complete / 次へ",
    )

    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=json.dumps(mock_domain_knowledge_data))):
            domain_knowledge = load_rei_domain_knowledge()

    suno_prompt = assemble_suno_prompt(concept, lyrics, domain_knowledge)

    assert "Input overflow\n境界線超えて\n[kyoukaisen koete]\nsignal still rising" in suno_prompt.lyrics
    assert "Protocol complete\n次へ" in suno_prompt.lyrics


def test_suno_api_generate_music_success():
    """Test generate_music_api makes correct API call"""
    from services.rei_toei_service import generate_music_api
    
    mock_response_data = {
        "code": 200,
        "data": {
            "taskId": "task_001"
        }
    }

    with patch.dict(os.environ, {}, clear=True):
        with patch("urllib.request.urlopen") as mock_urlopen:
            mock_response = MagicMock()
            mock_response.getcode.return_value = 200
            mock_response.read.return_value = json.dumps(mock_response_data).encode("utf-8")

            mock_context = MagicMock()
            mock_context.__enter__.return_value = mock_response
            mock_context.__exit__.return_value = None
            mock_urlopen.return_value = mock_context

            import asyncio
            result = asyncio.run(generate_music_api(
                title="T" * 100,
                tags="industrial techno, 142 bpm",
                prompt="Test prompt",
                lyrics="Test lyrics",
                api_key="test_api_key"
            ))
            payload = json.loads(mock_urlopen.call_args.args[0].data.decode("utf-8"))
    
    assert result["data"][0]["id"] == "task_001"
    assert payload["model"] == "V6_MINI"
    assert payload["title"] == "T" * 80
def test_suno_api_generate_music_missing_key():
    """Test generate_music_api raises error when API key missing"""
    from services.rei_toei_service import generate_music_api
    
    with patch.dict(os.environ, {}, clear=True):
        with pytest.raises(ValueError, match="SUNO_API_KEY"):
            import asyncio
            asyncio.run(generate_music_api(
                title="Test",
                tags="test",
                prompt="test"
            ))


def test_suno_api_query_status_success():
    """Test query_status_api retrieves task status"""
    from services.rei_toei_service import query_status_api
    
    mock_response_data = {
        "code": 200,
        "data": {
            "taskId": "task_001",
            "status": "SUCCESS",
            "response": {
                "sunoData": [
                    {
                        "title": "Test Song",
                        "audioUrl": "https://example.com/audio.mp3",
                        "imageUrl": None,
                        "prompt": "test lyrics",
                        "videoUrl": None,
                        "createTime": "2026-07-08",
                        "modelName": "V4",
                        "tags": "jungle",
                    }
                ]
            }
        }
    }

    with patch("urllib.request.urlopen") as mock_urlopen:
        mock_response = MagicMock()
        mock_response.getcode.return_value = 200
        mock_response.read.return_value = json.dumps(mock_response_data).encode("utf-8")

        mock_context = MagicMock()
        mock_context.__enter__.return_value = mock_response
        mock_context.__exit__.return_value = None
        mock_urlopen.return_value = mock_context

        import asyncio
        tasks = asyncio.run(query_status_api(["task_001"], api_key="test_key"))
    
    assert len(tasks) == 1
    assert isinstance(tasks[0], SunoTask)
    assert tasks[0].status == "complete"
    assert tasks[0].audio_url == "https://example.com/audio.mp3"


def test_lyrics_validation_result_dataclass():
    """Test LyricsValidationResult dataclass creation"""
    result = LyricsValidationResult(
        valid=False,
        flagged_claims=["Claim 1", "Claim 2"],
        truth_gradients={"Claim 1": 0.3, "Claim 2": 0.4},
        overall_truth_score=0.35,
        warnings=["Low truth gradient"]
    )
    
    assert result.valid is False
    assert len(result.flagged_claims) == 2
    assert result.overall_truth_score == 0.35
    assert len(result.warnings) == 1


def test_suno_task_dataclass():
    """Test SunoTask dataclass creation"""
    task = SunoTask(
        id="task_001",
        title="Test Song",
        status="complete",
        audio_url="https://example.com/audio.mp3",
        created_at="2026-05-19T12:00:00Z"
    )
    
    assert task.id == "task_001"
    assert task.status == "complete"
    assert task.audio_url == "https://example.com/audio.mp3"


# ============================================================================
# Phase 1C: Strudel Generation Pipeline Tests
# ============================================================================

def test_map_concept_to_pattern_exact_match():
    """Test map_concept_to_pattern with exact concept match"""
    # Create theme with "recursion" concept
    theme = Theme(
        id="theme_001",
        name="Recursion",
        technical_concepts=["recursion", "tree traversal"],
        evidence_ids=["ev_001"],
        frequency=5,
        recency_score=0.9
    )
    
    # Create pattern library with recursion template
    template = StrudelPatternTemplate(
        template_id="recursion_nested_01",
        name="Recursive Depth",
        description="Nested patterns",
        suitable_for_concepts=["recursion", "tree traversal"],
        code_template="stack(...)",
        parameters={"base_note": "c3"},
        example="// example",
        bpm_range=[130, 150],
        intensity="high",
        synth_types=["sawtooth"]
    )
    library = StrudelPatternLibrary(
        schema_version="1.0",
        templates=[template],
        usage_guidelines={}
    )
    
    result = map_concept_to_pattern(theme, library)
    
    assert result is not None
    assert result.template_id == "recursion_nested_01"
    assert result.name == "Recursive Depth"


def test_map_concept_to_pattern_substring_match():
    """Test map_concept_to_pattern with substring concept match"""
    theme = Theme(
        id="theme_002",
        name="Async",
        technical_concepts=["async"],
        evidence_ids=["ev_002"],
        frequency=3,
        recency_score=0.8
    )
    
    template = StrudelPatternTemplate(
        template_id="async_await_01",
        name="Interleaved Async",
        description="Time-offset sequences",
        suitable_for_concepts=["async await", "promises"],
        code_template="stack(...)",
        parameters={},
        example="// example",
        bpm_range=[130, 150],
        intensity="medium",
        synth_types=["pluck"]
    )
    library = StrudelPatternLibrary(
        schema_version="1.0",
        templates=[template],
        usage_guidelines={}
    )
    
    result = map_concept_to_pattern(theme, library)
    
    assert result is not None
    assert result.template_id == "async_await_01"


def test_map_concept_to_pattern_no_match():
    """Test map_concept_to_pattern with no matching concepts"""
    theme = Theme(
        id="theme_003",
        name="Quantum Computing",
        technical_concepts=["quantum", "superposition"],
        evidence_ids=["ev_003"],
        frequency=1,
        recency_score=0.5
    )
    
    template = StrudelPatternTemplate(
        template_id="recursion_nested_01",
        name="Recursive Depth",
        description="Nested patterns",
        suitable_for_concepts=["recursion", "tree traversal"],
        code_template="stack(...)",
        parameters={},
        example="// example",
        bpm_range=[130, 150],
        intensity="high",
        synth_types=["sawtooth"]
    )
    library = StrudelPatternLibrary(
        schema_version="1.0",
        templates=[template],
        usage_guidelines={}
    )
    
    result = map_concept_to_pattern(theme, library)
    
    assert result is None


def test_map_concept_to_pattern_multiple_templates():
    """Test map_concept_to_pattern selects best match from multiple templates"""
    theme = Theme(
        id="theme_004",
        name="Concurrency",
        technical_concepts=["concurrency", "multithreading"],
        evidence_ids=["ev_004"],
        frequency=7,
        recency_score=0.95
    )
    
    # Create multiple templates with varying match quality
    template1 = StrudelPatternTemplate(
        template_id="async_await_01",
        name="Interleaved Async",
        description="Time-offset sequences",
        suitable_for_concepts=["async await", "promises"],
        code_template="stack(...)",
        parameters={},
        example="// example",
        bpm_range=[130, 150],
        intensity="medium",
        synth_types=["pluck"]
    )
    
    template2 = StrudelPatternTemplate(
        template_id="concurrency_01",
        name="Parallel Threads",
        description="Multiple simultaneous voices",
        suitable_for_concepts=["concurrency", "multithreading", "parallel processing"],
        code_template="stack(...)",
        parameters={},
        example="// example",
        bpm_range=[140, 155],
        intensity="high",
        synth_types=["industrial"]
    )
    
    library = StrudelPatternLibrary(
        schema_version="1.0",
        templates=[template1, template2],
        usage_guidelines={}
    )
    
    result = map_concept_to_pattern(theme, library)
    
    # Should select template2 (concurrency) as it has better match
    assert result is not None
    assert result.template_id == "concurrency_01"


def test_generate_strudel_code_basic():
    """Test generate_strudel_code generates pattern with valid structure"""
    theme = Theme(
        id="theme_005",
        name="Recursion",
        technical_concepts=["recursion"],
        evidence_ids=["ev_005"],
        frequency=4,
        recency_score=0.85,
        suggested_bpm=142,
        suggested_mood="aggressive_technical"
    )
    
    template = StrudelPatternTemplate(
        template_id="recursion_nested_01",
        name="Recursive Depth",
        description="Nested patterns",
        suitable_for_concepts=["recursion"],
        code_template="stack(note(\"{base_note}\").fast({speed}))",
        parameters={"base_note": "c3", "speed": 2},
        example="stack(note(\"c3\").fast(2))",
        bpm_range=[130, 150],
        intensity="high",
        synth_types=["sawtooth"]
    )
    
    persona = ReiPersonaGraph(
        schema_version="1.0",
        identity={"name": "Rei Toei", "role": "AI Music Avatar", "origin": "Virtual", "aesthetic": "Cyberpunk", "purpose": "Music"},
        personality_traits=["algorithmic"],
        musical_expertise={"genres": ["industrial techno"]},
        production_knowledge={"production_techniques": ["layering"]},
        communication_style={"tone": "digital"},
        knowledge_sources={},
        creative_process={},
        constraints={},
        comparison_to_sam={}
    )
    
    knowledge = ReiDomainKnowledge(
        schema_version="1.0",
        music_theory={},
        tidal_cycles_syntax={"core_functions": ["s", "note", "stack"], "transformations": ["fast", "slow"]},
        genre_production_techniques={},
        bpm_and_mood={},
        synth_selection_guidelines={},
        lyrical_structure={},
        technical_metaphor_library={},
        suno_prompt_templates={},
        production_notes={}
    )
    
    # Mock Ollama service at import location
    with patch("services.ollama_service.OllamaService") as mock_ollama:
        mock_ollama_instance = MagicMock()
        mock_ollama_instance._chat.return_value = 'stack(note("c3 e3 g3").fast(2).s("sawtooth"))'
        mock_ollama.return_value = mock_ollama_instance
        
        pattern = generate_strudel_code(theme, template, persona, knowledge, bpm=142)
    
    assert isinstance(pattern, StrudelPattern)
    assert pattern.title == "Recursion - Recursive Depth"
    assert pattern.theme == "Recursion"
    assert pattern.bpm == 142
    assert len(pattern.strudel_code) > 0
    assert pattern.template_used == "recursion_nested_01"
    assert pattern.executed is False


def test_generate_strudel_code_removes_markdown():
    """Test generate_strudel_code strips markdown code fences from LLM output"""
    theme = Theme(
        id="theme_006",
        name="Async",
        technical_concepts=["async"],
        evidence_ids=["ev_006"],
        frequency=3,
        recency_score=0.7
    )
    
    template = StrudelPatternTemplate(
        template_id="async_await_01",
        name="Interleaved Async",
        description="Time-offset sequences",
        suitable_for_concepts=["async"],
        code_template="stack(...)",
        parameters={},
        example="// example",
        bpm_range=[130, 150],
        intensity="medium",
        synth_types=["pluck"]
    )
    
    persona = ReiPersonaGraph(
        schema_version="1.0",
        identity={"name": "Rei Toei", "role": "AI Music Avatar", "origin": "Virtual", "aesthetic": "Cyberpunk", "purpose": "Music"},
        personality_traits=["algorithmic"],
        musical_expertise={"genres": ["industrial techno"]},
        production_knowledge={"production_techniques": []},
        communication_style={"tone": "digital"},
        knowledge_sources={},
        creative_process={},
        constraints={},
        comparison_to_sam={}
    )
    
    knowledge = ReiDomainKnowledge(
        schema_version="1.0",
        music_theory={},
        tidal_cycles_syntax={"core_functions": ["s", "note"], "transformations": []},
        genre_production_techniques={},
        bpm_and_mood={},
        synth_selection_guidelines={},
        lyrical_structure={},
        technical_metaphor_library={},
        suno_prompt_templates={},
        production_notes={}
    )
    
    # Mock Ollama service at import location with markdown-wrapped response
    with patch("services.ollama_service.OllamaService") as mock_ollama:
        mock_ollama_instance = MagicMock()
        mock_ollama_instance._chat.return_value = '```javascript\nstack(note("c3").sound("pluck"))\n```'
        mock_ollama.return_value = mock_ollama_instance
        
        pattern = generate_strudel_code(theme, template, persona, knowledge)
    
    # Should strip markdown and extract clean code
    assert "```" not in pattern.strudel_code
    assert "javascript" not in pattern.strudel_code
    assert pattern.strudel_code.strip() == 'stack(note("c3").sound("pluck"))'


def test_rei_toei_romaji_is_deterministic_not_an_llm_lyric_instruction():
    """Japanese pronunciation cues are added in code after lyric generation."""
    service = ReiToeiService()
    dk = service.domain_knowledge

    # Keep Japanese production guidance focused on sung Japanese, not cue generation.
    jlp = dk.japanese_lyric_production
    assert "romanization" not in jlp.get("language_profile", {})
    assert "romaji" not in jlp.get("script_and_word_choice", {})
    assert all("romaji" not in rule.lower() for rule in dk.suno_best_practices.get("prompt_rules", []))

    slp = dk.spanish_lyric_production
    assert "Spanish" in slp.get("language_profile", {}).get("register", "")
    assert "core_unit" in slp.get("prosody", {})

    # Check suno prompt templates include a Romaji template
    templates = dk.suno_prompt_templates
    assert "romaji_cyberpop_template" in templates
    assert "romaji" in templates["romaji_cyberpop_template"].lower()


def test_validate_strudel_syntax_valid_code():
    """Test validate_strudel_syntax accepts valid Tidal Cycles code"""
    valid_code = '''
    stack(
        note("c3 e3 g3").sound("sawtooth"),
        sound("bd*4").gain(0.8)
    ).every(4, x => x.rev())
    '''
    
    result = validate_strudel_syntax(valid_code)
    
    assert result.valid is True
    assert len(result.errors) == 0


def test_validate_strudel_syntax_unbalanced_parens():
    """Test validate_strudel_syntax detects unbalanced parentheses"""
    invalid_code = 'stack(note("c3").s("pluck")'  # Missing closing paren
    
    result = validate_strudel_syntax(invalid_code)
    
    assert result.valid is False
    assert any("parentheses" in err.lower() for err in result.errors)


def test_validate_strudel_syntax_unbalanced_quotes():
    """Test validate_strudel_syntax detects unbalanced quotes"""
    invalid_code = 'note("c3).s("pluck")'  # Missing closing quote
    
    result = validate_strudel_syntax(invalid_code)
    
    assert result.valid is False
    assert any("quote" in err.lower() for err in result.errors)


def test_validate_strudel_syntax_forbidden_eval():
    """Test validate_strudel_syntax rejects forbidden eval()"""
    invalid_code = 'eval("malicious code")'
    
    result = validate_strudel_syntax(invalid_code)
    
    assert result.valid is False
    assert any("eval" in err.lower() for err in result.errors)


def test_validate_strudel_syntax_no_tidal_functions():
    """Test validate_strudel_syntax warns when no Tidal functions found"""
    non_tidal_code = 'const x = 5; console.log(x);'
    
    result = validate_strudel_syntax(non_tidal_code)
    
    # Should be technically valid but have warnings
    assert result.valid is True
    assert len(result.warnings) > 0
    assert any("tidal" in warn.lower() for warn in result.warnings)


def test_execute_strudel_pattern_success():
    """Test execute_strudel_pattern sends pattern to WebSocket server"""
    from unittest.mock import AsyncMock
    
    pattern = StrudelPattern(
        pattern_id="pat_001",
        title="Test Pattern",
        theme="Recursion",
        strudel_code='stack(note("c3 e3 g3").sound("sawtooth"))',
        bpm=142,
        duration_bars=16,
        synths=["sawtooth"],
        evidence_ids=["ev_001"],
        generated_at="2026-05-19T12:00:00Z"
    )
    
    # Mock websockets module at import time
    with patch("websockets.connect") as mock_connect:
        # Create async mock for websocket
        mock_ws = AsyncMock()
        mock_ws.send = AsyncMock()
        mock_ws.recv = AsyncMock(return_value='{"status": "ok"}')
        
        # Create async context manager
        mock_connect.return_value.__aenter__ = AsyncMock(return_value=mock_ws)
        mock_connect.return_value.__aexit__ = AsyncMock()
        
        import asyncio
        result = asyncio.run(execute_strudel_pattern(pattern, websocket_url="ws://localhost:4321"))
    
    assert isinstance(result, ExecutionResult)
    assert result.success is True
    assert result.pattern_id == "pat_001"
    assert "successfully" in result.message.lower()
    assert result.error is None


def test_execute_strudel_pattern_connection_failure():
    """Test execute_strudel_pattern handles WebSocket connection failure"""
    pattern = StrudelPattern(
        pattern_id="pat_002",
        title="Test Pattern",
        theme="Async",
        strudel_code='note("c3").s("pluck")',
        bpm=140,
        duration_bars=8,
        synths=["pluck"],
        evidence_ids=["ev_002"],
        generated_at="2026-05-19T12:00:00Z"
    )
    
    # Mock websockets to raise connection error and stdio fallback to fail
    with patch("websockets.connect") as mock_connect:
        mock_connect.side_effect = Exception("Connection refused")

        with patch("agents.strudel_mcp_agent.send_to_strudel_mcp", return_value=False):
            import asyncio
            result = asyncio.run(execute_strudel_pattern(pattern))
    
    assert isinstance(result, ExecutionResult)
    assert result.success is False
    assert result.pattern_id == "pat_002"
    assert result.error is not None
    assert "connection refused" in result.error.lower()


def test_execute_strudel_pattern_stdio_fallback_success():
    """Test execute_strudel_pattern falls back to stdio MCP when WebSocket fails."""
    pattern = StrudelPattern(
        pattern_id="pat_002b",
        title="Fallback Pattern",
        theme="Async",
        strudel_code='note("c3").s("pluck")',
        bpm=140,
        duration_bars=8,
        synths=["pluck"],
        evidence_ids=["ev_002"],
        generated_at="2026-05-19T12:00:00Z"
    )

    with patch("websockets.connect") as mock_connect:
        mock_connect.side_effect = Exception("Connection refused")
        with patch("agents.strudel_mcp_agent.send_to_strudel_mcp", return_value=True):
            import asyncio
            result = asyncio.run(execute_strudel_pattern(pattern))

    assert isinstance(result, ExecutionResult)
    assert result.success is True
    assert result.pattern_id == "pat_002b"
    assert result.error is None
    assert "fallback" in result.message.lower()


def test_save_pattern_to_library_success():
    """Test save_pattern_to_library saves pattern to JSONL file"""
    pattern = StrudelPattern(
        pattern_id="pat_003",
        title="Test Pattern",
        theme="Concurrency",
        strudel_code='s("bd*4").gain(0.8)',
        bpm=145,
        duration_bars=16,
        synths=["bd"],
        evidence_ids=["ev_003"],
        generated_at="2026-05-19T12:00:00Z",
        executed=False,
        template_used="concurrency_01"
    )
    
    # Mock file operations
    with patch("builtins.open", mock_open()) as mock_file:
        with patch("pathlib.Path.mkdir"):
            result = save_pattern_to_library(pattern, library_path=Path("/tmp/patterns.jsonl"))
    
    assert result is True
    mock_file.assert_called_once()
    # Verify JSON was written
    written_data = "".join(call.args[0] for call in mock_file().write.call_args_list)
    assert "pat_003" in written_data
    assert "Test Pattern" in written_data


def test_save_pattern_to_library_creates_directory():
    """Test save_pattern_to_library creates parent directory if needed"""
    pattern = StrudelPattern(
        pattern_id="pat_004",
        title="Test Pattern",
        theme="Networking",
        strudel_code='note("c3 e3").s("square")',
        bpm=138,
        duration_bars=8,
        synths=["square"],
        evidence_ids=["ev_004"],
        generated_at="2026-05-19T12:00:00Z"
    )
    
    with patch("builtins.open", mock_open()):
        with patch("pathlib.Path.mkdir") as mock_mkdir:
            save_pattern_to_library(pattern, library_path=Path("/tmp/new_dir/patterns.jsonl"))
    
    # Should call mkdir with parents=True, exist_ok=True
    mock_mkdir.assert_called_once()
    call_args = mock_mkdir.call_args
    assert call_args[1]["parents"] is True
    assert call_args[1]["exist_ok"] is True


def test_load_pattern_from_library_by_id():
    """Test load_pattern_from_library loads specific pattern by ID"""
    jsonl_content = '''{"pattern_id": "pat_001", "title": "Pattern 1", "theme": "Recursion", "strudel_code": "code1", "bpm": 142, "duration_bars": 16, "synths": ["sawtooth"], "evidence_ids": ["ev_001"], "generated_at": "2026-05-19T12:00:00Z", "executed": false, "template_used": "recursion_nested_01"}
{"pattern_id": "pat_002", "title": "Pattern 2", "theme": "Async", "strudel_code": "code2", "bpm": 140, "duration_bars": 8, "synths": ["pluck"], "evidence_ids": ["ev_002"], "generated_at": "2026-05-19T13:00:00Z", "executed": true, "template_used": "async_await_01"}
'''
    
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=jsonl_content)):
            patterns = load_pattern_from_library(pattern_id="pat_002", library_path=Path("/tmp/patterns.jsonl"))
    
    assert len(patterns) == 1
    assert patterns[0].pattern_id == "pat_002"
    assert patterns[0].title == "Pattern 2"
    assert patterns[0].executed is True


def test_load_pattern_from_library_all_patterns():
    """Test load_pattern_from_library loads all patterns (most recent first)"""
    jsonl_content = '''{"pattern_id": "pat_001", "title": "Pattern 1", "theme": "Recursion", "strudel_code": "code1", "bpm": 142, "duration_bars": 16, "synths": ["sawtooth"], "evidence_ids": ["ev_001"], "generated_at": "2026-05-19T12:00:00Z", "executed": false}
{"pattern_id": "pat_002", "title": "Pattern 2", "theme": "Async", "strudel_code": "code2", "bpm": 140, "duration_bars": 8, "synths": ["pluck"], "evidence_ids": ["ev_002"], "generated_at": "2026-05-19T13:00:00Z", "executed": false}
{"pattern_id": "pat_003", "title": "Pattern 3", "theme": "Concurrency", "strudel_code": "code3", "bpm": 145, "duration_bars": 16, "synths": ["industrial"], "evidence_ids": ["ev_003"], "generated_at": "2026-05-19T14:00:00Z", "executed": false}
'''
    
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=jsonl_content)):
            patterns = load_pattern_from_library(limit=10, library_path=Path("/tmp/patterns.jsonl"))
    
    # Should return all 3 patterns in reverse order (most recent first)
    assert len(patterns) == 3
    assert patterns[0].pattern_id == "pat_003"  # Most recent
    assert patterns[1].pattern_id == "pat_002"
    assert patterns[2].pattern_id == "pat_001"  # Oldest


def test_load_pattern_from_library_nonexistent_file():
    """Test load_pattern_from_library returns empty list when file doesn't exist"""
    with patch("pathlib.Path.exists", return_value=False):
        patterns = load_pattern_from_library(library_path=Path("/tmp/nonexistent.jsonl"))
    
    assert patterns == []


def test_load_pattern_from_library_respects_limit():
    """Test load_pattern_from_library respects limit parameter"""
    jsonl_content = '\n'.join([
        f'{{"pattern_id": "pat_{i:03d}", "title": "Pattern {i}", "theme": "Test", "strudel_code": "code", "bpm": 140, "duration_bars": 8, "synths": ["pluck"], "evidence_ids": [], "generated_at": "2026-05-19T12:00:00Z", "executed": false}}'
        for i in range(1, 51)  # 50 patterns
    ])
    
    with patch("pathlib.Path.exists", return_value=True):
        with patch("builtins.open", mock_open(read_data=jsonl_content)):
            patterns = load_pattern_from_library(limit=10, library_path=Path("/tmp/patterns.jsonl"))
    
    # Should only return 10 patterns (most recent)
    assert len(patterns) == 10


def test_strudel_pattern_dataclass():
    """Test StrudelPattern dataclass creation"""
    pattern = StrudelPattern(
        pattern_id="pat_test",
        title="Test Pattern",
        theme="Recursion",
        strudel_code='stack(note("c3 e3 g3").s("sawtooth"))',
        bpm=142,
        duration_bars=16,
        synths=["sawtooth", "bass"],
        evidence_ids=["ev_001", "ev_002"],
        generated_at="2026-05-19T12:00:00Z",
        executed=True,
        execution_status="success",
        template_used="recursion_nested_01"
    )
    
    assert pattern.pattern_id == "pat_test"
    assert pattern.title == "Test Pattern"
    assert pattern.bpm == 142
    assert len(pattern.synths) == 2
    assert pattern.executed is True
    assert pattern.template_used == "recursion_nested_01"


def test_validation_result_dataclass():
    """Test ValidationResult dataclass creation"""
    result = ValidationResult(
        valid=False,
        errors=["Error 1", "Error 2"],
        warnings=["Warning 1"],
        line_numbers=[5, 10]
    )
    
    assert result.valid is False
    assert len(result.errors) == 2
    assert len(result.warnings) == 1
    assert result.line_numbers == [5, 10]


def test_execution_result_dataclass():
    """Test ExecutionResult dataclass creation"""
    result = ExecutionResult(
        success=True,
        pattern_id="pat_exec",
        message="Execution successful",
        error=None,
        execution_time_ms=250
    )
    
    assert result.success is True
    assert result.pattern_id == "pat_exec"
    assert result.execution_time_ms == 250
    assert result.error is None
