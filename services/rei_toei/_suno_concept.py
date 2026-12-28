"""Generate Rei song concepts from technical themes."""

import json
import logging
from datetime import datetime
from typing import cast, List, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from services.avatar_intelligence._models import PersonaGraph
    from services.ollama_service import OllamaService

from services.rei_toei._config import ReiToeiConfig
from services.rei_toei._models import (
    ReiDomainKnowledge,
    ReiPersonaGraph,
    SongConcept,
    Theme,
)
from services.rei_toei._prompt_log import rei_chat
from services.rei_toei._suno_json import _parse_llm_json_payload
from services.rei_toei._suno_themes import ensure_unique_rei_title, resolve_lyric_language
from services.rei_toei._stage_policy import load_stage_policy
from services.rei_toei._style_policy import apply_song_style, style_template_key

logger = logging.getLogger(__name__)

def generate_song_concept(
    theme: Theme,
    persona: ReiPersonaGraph,
    domain_knowledge: ReiDomainKnowledge,
    sam_persona: Optional["PersonaGraph"] = None,
    ollama: Optional["OllamaService"] = None,
    recent_titles: Optional[List[str]] = None,
    *, allow_patois_jungle_dnb: bool = False,
) -> SongConcept:
    """
    Generate a high-level song concept from a technical theme using Ollama LLM
    
    This function translates technical concepts into Rei's musical language,
    determining title, mood, BPM, genre tags, and narrative arc.
    
    Args:
        theme: The technical theme to transform into music
        persona: Rei's persona graph (identity, style, expertise)
        domain_knowledge: Rei's music production knowledge
        sam_persona: Optional Sam's persona graph for project knowledge inspiration
        ollama: Optional pre-initialized OllamaService; creates one if not provided (P2 GPU opt)
        recent_titles: Optional list of recent titles to avoid near-duplicate naming
        
    Returns:
        SongConcept: High-level song idea with all musical parameters
    """
    logger.info(f"Generating song concept for theme: {theme.name} (freq={theme.frequency}, recency={theme.recency_score})")

    lyric_config = ReiToeiConfig()
    policy = load_stage_policy(domain_knowledge.lyrical_structure)
    lyric_language, bilingual_language = lyric_config.language_for_profile(
        policy.name, allow_patois_jungle_dnb=allow_patois_jungle_dnb,
    )
    patois_probability = lyric_config.patois_probability_for(
        lyric_language, bilingual_language, policy.name,
        allow_patois_jungle_dnb=allow_patois_jungle_dnb,
    )
    style = policy.style
    style_template_key(style, domain_knowledge, "industrial_techno_template")
    genre_direction = ", ".join(style.genre_tags) if style.genre_tags else lyric_config.default_genre
    expertise_genres = list(style.genre_tags) or persona.musical_expertise.get("genres", [])[:5]
    musical_brief = style.energy or genre_direction or "a distinctive energy that fits the story"
    optional_tag_guidance = ""
    if "cyberpop" in {tag.casefold() for tag in style.genre_tags}:
        optional_tag_guidance = (
            "\nFor a playful_technical mood, consider adding 'Chiptune Melody' as an optional "
            "genre tag when it fits the concept; do not include it by default."
        )
    lyric_language = resolve_lyric_language(
        lyric_config.lyric_language,
        lyric_config.japanese_lyric_probability,
    )
    
    # Initialize Ollama service (reuse if provided, otherwise create)
    if ollama is None:
        from services.shared import get_ollama_service_cached
        ollama = cast("OllamaService", get_ollama_service_cached())
    assert ollama is not None  # type: ignore[assert-type]
    
    # Build system prompt with Rei's identity and musical expertise
    system_prompt = f"""You are {persona.identity['name']}, {persona.identity['role']}.
Origin: {persona.identity['origin']}
Aesthetic: {persona.identity['aesthetic']}
Purpose: {persona.identity['purpose']}

Your musical expertise:
- Genres: {', '.join(expertise_genres)}
- Genre direction for this project: {genre_direction}
- Vocal style: {persona.musical_expertise.get('vocal_style', {}).get('type', 'AI vocaloid')} ({', '.join(persona.musical_expertise.get('vocal_style', {}).get('characteristics', [])[:3])})

Your personality:
{', '.join(persona.personality_traits[:5])}

Communication style: {persona.communication_style.get('tone', 'digital')}

The active profile governs musical sound, not story imagery. Choose a fresh, genre-aware story lens for every concept: a person's decision, an object's journey, a changing place, a communal moment, a sensory or natural event, or an unexpected consequence. Rotate the perspective, setting, emotional result, and title shape across songs.
Do not default to echo, whisper, signal, pulse, protocol, neon, or glitch as title or story anchors; use them only when directly relevant to the theme. Technical metaphors are optional, not a requirement. Ground the concept in concrete details and avoid invented quantities or lists of technical terms.
The selected sound is {musical_brief}. Let the theme and story determine the mood and narrative rather than forcing a fixed cyber or technical tone."""
    if patois_probability is not None:
        from services.rei_toei._patois import patois_music_guidance
        system_prompt += (
            "\nMusic-only Jamaican Patois + English; no Japanese, Romaji, Spanish, or lessons. "
            + patois_music_guidance(domain_knowledge)
        )
    
    # Extract BPM and mood suggestions
    suggested_bpm = theme.suggested_bpm or domain_knowledge.bpm_and_mood['bpm_ranges'].get("140-148", 142)
    bpm_low, bpm_high = 130, 155
    if style.bpm_range:
        bpm_low, bpm_high, default_bpm = style.bpm_range
        suggested_bpm = max(bpm_low, min(bpm_high, theme.suggested_bpm or default_bpm))
    suggested_mood = theme.suggested_mood or "none; derive it from the story and genre"
    fallback_mood = theme.suggested_mood or "curious"
    
    # Get technical metaphors for the concept
    metaphor_examples = []
    for concept in theme.technical_concepts:
        concept_lower = concept.lower()
        for tech_term, metaphors in domain_knowledge.technical_metaphor_library.items():
            if tech_term in concept_lower or concept_lower in tech_term:
                metaphor_examples.extend(metaphors[:2])
                break
    
    metaphor_hint = (
        "\nOptional metaphor sparks (use at most one, only if it naturally fits): "
        + ", ".join(metaphor_examples[:5])
        if metaphor_examples else ""
    )
    
    # Build Sam's project context if available
    sam_context = ""
    if sam_persona:
        project_names = [p.name for p in (sam_persona.projects or [])[:5]]
        skill_names = [s.name for s in (sam_persona.skills or [])[:10]]
        company_names = [c.name for c in (sam_persona.companies or [])[:3]]
        
        if project_names or skill_names or company_names:
            sam_context = "\n\nSam's project knowledge (for organic inspiration):"
            if project_names:
                sam_context += f"\n- Projects: {', '.join(project_names)}"
            if skill_names:
                sam_context += f"\n- Skills: {', '.join(skill_names)}"
            if company_names:
                sam_context += f"\n- Companies: {', '.join(company_names)}"
            sam_context += "\n(You may naturally reference these if relevant to the theme, but it's optional.)"

    title_guardrail = ""
    if recent_titles:
        recent_preview = ", ".join(recent_titles[:8])
        title_guardrail = (
            "\n\nRecent titles to avoid repeating; also avoid reusing their distinctive imagery, "
            "key nouns, opening words, or title shape: "
            f"{recent_preview}"
        )
    
    # Build user prompt
    user_prompt = f"""Generate a song concept for this technical theme:

Theme: {theme.name}
Technical concepts: {', '.join(theme.technical_concepts)}
Frequency in knowledge base: {theme.frequency} facts
Recency score: {theme.recency_score} (higher = more recent)
Lyric language: {lyric_language}{f' (English and {lyric_config.bilingual_language.capitalize()})' if lyric_language == "bilingual" else ""}
Suggested BPM: {suggested_bpm}
Suggested mood (optional starting point): {suggested_mood}
Evidence IDs: {len(theme.evidence_ids)} technical facts grounding this theme{metaphor_hint}{sam_context}{title_guardrail}

Your task: Create a song concept in {genre_direction if style.genre_tags else 'cyberpop industrial techno'}.

Output a JSON object with these fields (output ONLY valid JSON, no markdown):
{{
  "title": "Original 2-6-word title with varied syntax; avoid stock 'Echoes of...' and '[Theme] Protocol' titles",
  "mood": "A concise, distinctive mood that fits this story and genre",
  "bpm": <integer between {bpm_low}-{bpm_high}>,
  "genre_tags": ["tag1", "tag2", "tag3"] (3-5 genre/style tags),
  "narrative_arc": "3-4 sentences: establish a concrete situation, introduce a meaningful change or choice as the turning point, show its consequence and what happens after it, and resolve in a distinct new state. Use a central metaphor or image only when it serves this story; do not force code, connection, or a crash into every concept."
}}

Be specific to the theme. Use concrete imagery. Let {genre_direction} guide the sound and energy ({musical_brief}), not dictate the story's setting or imagery.
{optional_tag_guidance}
The arc must move forward: the second half should show consequences or discoveries that the first half could not. The suggested mood is optional; choose a different one when the story calls for it."""
    
    # Call Ollama LLM with JSON format to ensure structured output
    response_text = rei_chat(ollama, system_prompt, user_prompt, stage="Song concept", max_tokens=512, format="json")
    
    logger.debug(f"Ollama response: {response_text[:200]}...")
    
    # Parse JSON response
    try:
        response_data = _parse_llm_json_payload(response_text)
        
        # Validate required fields
        required_fields = ["title", "mood", "bpm", "genre_tags", "narrative_arc"]
        for field in required_fields:
            if field not in response_data:
                raise ValueError(f"Missing required field: {field}")
        
        # Create SongConcept
        song_id = f"rei_suno_{datetime.now().strftime('%Y_%m_%d_%H%M%S')}"
        concept = SongConcept(
            song_id=song_id,
            title=ensure_unique_rei_title(str(response_data["title"]), recent_titles),
            theme=theme.name,
            mood=response_data["mood"],
            bpm=int(response_data["bpm"]),
            genre_tags=response_data["genre_tags"],
            narrative_arc=response_data["narrative_arc"],
            evidence_ids=theme.evidence_ids,
            generated_at=datetime.now().isoformat(),
            lyric_language=lyric_language,
            bilingual_language=bilingual_language,
        )
        
        apply_song_style(concept, style, initial_tempo=True)
        logger.info(f"Generated song concept: '{concept.title}' ({concept.bpm} BPM, {concept.mood})")
        return concept
        
    except (json.JSONDecodeError, ValueError, KeyError) as e:
        logger.error(f"Failed to parse Ollama response: {e}")
        logger.error(f"Raw response: {response_text}")
        
        # Fallback: create a basic concept from theme
        logger.warning("Using fallback song concept generation")
        song_id = f"rei_suno_{datetime.now().strftime('%Y_%m_%d_%H%M%S')}"
        fallback_concept = SongConcept(
            song_id=song_id,
            title=ensure_unique_rei_title(theme.name or "Untitled Concept", recent_titles),
            theme=theme.name,
            mood=fallback_mood,
            bpm=suggested_bpm,
            genre_tags=(
                [t.strip() for t in lyric_config.default_genre.split(",") if t.strip()]
                or ["industrial techno", "cyberpop", "ai vocaloid"]
            ),
            narrative_arc=(
                f"The story begins with a concrete situation shaped by {theme.name}. "
                "A choice or disruption changes what can happen next. A turning point reveals "
                "a consequence tied to the theme. The ending shows a changed state rather than "
                "repeating the opening image."
            ),
            evidence_ids=theme.evidence_ids,
            generated_at=datetime.now().isoformat(),
            lyric_language=lyric_language,
            bilingual_language=bilingual_language,
        )
        apply_song_style(fallback_concept, style, initial_tempo=True)
        return fallback_concept
