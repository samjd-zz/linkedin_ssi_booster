"""
Rei Toei Data Models

All dataclasses for Rei Toei service.

Author: Shawn Jackson Dyck
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


class LyricCompositionError(RuntimeError):
    """No usable lyric draft was produced within the retry budget."""


@dataclass
class ReiPersonaGraph:
    """Rei Toei's identity and musical expertise"""
    schema_version: str
    identity: Dict[str, str]
    personality_traits: List[str]
    musical_expertise: Dict[str, Any]
    production_knowledge: Dict[str, Any]
    communication_style: Dict[str, Any]
    knowledge_sources: Dict[str, Any]
    creative_process: Dict[str, Any]
    constraints: Dict[str, Any]
    comparison_to_sam: Dict[str, Any]


@dataclass
class ReiDomainKnowledge:
    """Music theory, Tidal Cycles, production techniques"""
    schema_version: str
    music_theory: Dict[str, Any]
    tidal_cycles_syntax: Dict[str, Any]
    genre_production_techniques: Dict[str, Any]
    bpm_and_mood: Dict[str, Any]
    synth_selection_guidelines: Dict[str, Any]
    lyrical_structure: Dict[str, Any]
    technical_metaphor_library: Dict[str, Any]
    suno_prompt_templates: Dict[str, Any]
    production_notes: Dict[str, Any]
    japanese_lyric_production: Dict[str, Any] = field(default_factory=dict)
    suno_best_practices: Dict[str, Any] = field(default_factory=dict)
    patois_lyric_production: Dict[str, Any] = field(default_factory=dict)
    spanish_lyric_production: Dict[str, Any] = field(default_factory=dict)


@dataclass
class StrudelPatternTemplate:
    """Reusable Strudel pattern structure"""
    template_id: str
    name: str
    description: str
    suitable_for_concepts: List[str]
    code_template: str
    parameters: Dict[str, Any]
    example: str
    bpm_range: List[int]
    intensity: str
    synth_types: List[str]


@dataclass
class SunoGenerateRequest:
    """Request payload for sunoapi.org /api/v1/generate endpoint (custom mode)."""
    custom_mode: bool = True
    instrumental: bool = False
    model: str = "V6_MINI"
    style: str = ""        # Genre/BPM/vocal style tags → maps to sunoapi.org `style`
    title: str = ""
    prompt: str = ""       # Exact lyrics in custom mode → maps to sunoapi.org `prompt`


@dataclass
class SunoTask:
    """Suno generation task from API response"""
    id: str
    title: str
    status: str  # submitted, complete, error
    image_url: Optional[str] = None
    lyric: Optional[str] = None
    audio_url: Optional[str] = None
    video_url: Optional[str] = None
    created_at: str = ""
    model_name: str = ""
    gpt_description_prompt: Optional[str] = None
    prompt: Optional[str] = None
    type: str = "gen"
    tags: str = ""


@dataclass
class StrudelPatternLibrary:
    """Collection of Strudel pattern templates"""
    schema_version: str
    templates: List[StrudelPatternTemplate]
    usage_guidelines: Dict[str, Any]


@dataclass
class Theme:
    """Extracted theme from knowledge base"""
    id: str
    name: str
    technical_concepts: List[str]
    evidence_ids: List[str]
    frequency: int
    recency_score: float
    suggested_bpm: Optional[int] = None
    suggested_mood: Optional[str] = None


@dataclass
class SongConcept:
    """High-level song idea"""
    song_id: str
    title: str
    theme: str
    mood: str
    bpm: int
    genre_tags: List[str]
    narrative_arc: str
    evidence_ids: List[str]
    generated_at: str
    lyric_language: str = "english"
    bilingual_language: str = "japanese"


@dataclass
class Lyrics:
    """Structured song lyrics"""
    verse_1: str
    chorus: str
    verse_2: str
    bridge: str
    evidence_ids: List[str]
    intro: Optional[str] = None
    pre_chorus: str = ""
    drop: Optional[str] = None
    solo: Optional[str] = None
    outro: Optional[str] = None
    breakdown: Optional[str] = None
    quality_warnings: List[str] = field(default_factory=list)


@dataclass
class LyricsValidationResult:
    """Result of DoT validation on lyrics"""
    valid: bool
    flagged_claims: List[str]
    truth_gradients: Dict[str, float]
    overall_truth_score: float
    warnings: List[str]


@dataclass
class SunoPrompt:
    """Complete Suno generation prompt"""
    song_id: str
    title: str
    suno_prompt: str  # Genre tags, BPM, vocal style, etc.
    lyrics: str  # Full formatted lyrics
    metadata: Dict[str, Any]
    evidence_ids: List[str]
    generated_at: str


@dataclass
class StrudelPattern:
    """Strudel/Tidal Cycles code"""
    pattern_id: str
    title: str
    theme: str
    strudel_code: str
    bpm: int
    duration_bars: int
    synths: List[str]
    evidence_ids: List[str]
    generated_at: str
    executed: bool = False
    execution_status: Optional[str] = None
    template_used: Optional[str] = None


@dataclass
class ValidationResult:
    """Result of Strudel syntax validation"""
    valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    line_numbers: List[int] = field(default_factory=list)


@dataclass
class ExecutionResult:
    """Result of Strudel pattern execution"""
    success: bool
    pattern_id: str
    message: str
    error: Optional[str] = None
    execution_time_ms: Optional[int] = None