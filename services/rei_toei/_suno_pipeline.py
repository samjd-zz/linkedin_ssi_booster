"""
Suno Generation Pipeline Functions

This module provides pipeline functions for transforming technical themes into
Suno-ready song prompts with lyrics, validation, and submission orchestration.

Author: Shawn Jackson Dyck
"""

import json
import logging
import re
from dataclasses import replace
from datetime import datetime
from typing import Any, cast, Dict, Literal, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from services.avatar_intelligence._models import PersonaGraph
    from services.ollama_service import OllamaService

from services.rei_toei._config import JAPANESE_LYRIC_MODES, ReiToeiConfig
from services.rei_toei._hook_translation import apply_bilingual_hooks
from services.rei_toei._japanese_glossary import canonicalize_japanese_proper_names
from services.rei_toei._lyric_checks import (
    _backfill_missing_romaji_cues as _backfill_missing_romaji_cues,
    _bilingual_mix_ok,
    _has_chinese_leakage,
    _has_japanese_script,
    _learning_annotation_stats as _learning_annotation_stats,
    _learning_annotations_ok,
    _sections_are_distinct,
    chorus_line_deficit,
    chorus_revision_feedback,
)
from services.rei_toei._lyric_mix import has_sung_japanese, require_japanese_hooks, spanish_lyric_fields, spanish_mix_feedback
from services.rei_toei._lyric_prompts import build_lyric_prompts
from services.rei_toei._lyric_repair import LyricRepair, retry_missing_chant, retry_pending_repair
from services.rei_toei._lyric_repetition import expand_payload_word_count_markers
from services.rei_toei._lyric_romaji import (
    _generate_hepburn_romaji as _generate_hepburn_romaji,
    _join_split_japanese_acronyms,
    _ROMAJI_FIRST_RE as _ROMAJI_FIRST_RE,
    _strip_cue_noise as _strip_cue_noise,
    _verify_and_correct_romaji_lines as _verify_and_correct_romaji_lines,
)
from services.rei_toei._models import (
    LyricCompositionError,
    Lyrics,
    ReiDomainKnowledge,
    ReiPersonaGraph,
    SongConcept,
    SunoPrompt,
)
from services.rei_toei._patois import (
    apply_patois_lines, format_patois_song, patois_music_guidance, repair_patois_draft, repair_patois_lyrics, validate_patois_text,
)
from services.rei_toei._song_structure import (
    borrowed_lines,
    borrowed_lines_feedback,
    bridge_is_underdeveloped,
    missing_sections_feedback,
    prepare_required_sections,
    verse_two_repeats_verse_one,
)
from services.rei_toei._style_policy import apply_song_style, fit_style_tempo, style_template_key
from services.rei_toei._song_tidy import clean_lyrics_metadata, relocate_breakdown_lyrics, relocated_breakdown_lyrics, tidy_song_sections
from services.rei_toei._stage_policy import load_stage_policy
from services.rei_toei._suno_blocklist import scrub_suno_text, scrub_suno_value
from services.rei_toei._suno_blocks import (
    _append_normalized_section as _append_normalized_section,
    _build_suno_lyric_blocks,
    _normalize_freeform_suno_reply as _normalize_freeform_suno_reply,
)
from services.rei_toei._suno_concept import generate_song_concept as generate_song_concept
from services.rei_toei._suno_json import (
    _has_prompt_schema_leakage,
    _normalize_lyric_payload,
    _parse_llm_json_payload,
)
from services.rei_toei._suno_lyric_cues import format_suno_chants
from services.rei_toei._suno_quality import ensure_suno_quality
from services.rei_toei._suno_sections import (
    _format_learning_cue_block as _format_learning_cue_block,
    _normalize_suno_section as _normalize_suno_section,
)
from services.rei_toei._suno_tags import (
    _build_rich_suno_tags,
    _build_suno_description_prompt,
    _select_suno_template_key,
    _split_csv_descriptors,
)
from services.rei_toei._suno_themes import (
    choose_diverse_theme as choose_diverse_theme,
    ensure_unique_rei_title as ensure_unique_rei_title,
    extract_themes as extract_themes,
    load_recent_rei_titles as load_recent_rei_titles,
    load_recent_rei_themes as load_recent_rei_themes,
    record_rei_title as record_rei_title,
    resolve_lyric_language as resolve_lyric_language,
)
logger = logging.getLogger(__name__)
MAX_LYRIC_ATTEMPTS = 5
_JUNGLE_DNB_BLEED_RE = re.compile(
    r"\b(?:patois|ragga|soundbwoy|riddim|toasting|gyal|gyaldem|bwoy|"
    r"cyaan|cyaa|gwaan|inna|mek|unu|pon|seh|deh|dem|di)\b",
    re.IGNORECASE,
)
_JUNGLE_DNB_BLEED_TAG_RE = re.compile(
    r"\[(?:[^\]]*\b(?:patois|ragga|toasting|soundbwoy|riddim)\b[^\]]*)\]",
    re.IGNORECASE,
)


def strip_jungle_dnb_patois(lyrics: Lyrics, policy: Any) -> Lyrics:
    """Remove conspicuous Patois/ragga bleed from the English/Japanese DnB lane."""
    updates: dict[str, Any] = {}
    found = False
    for rule in policy.sections:
        value = getattr(lyrics, rule.field, None)
        if not isinstance(value, str):
            continue
        changed = False
        if _JUNGLE_DNB_BLEED_TAG_RE.search(value):
            found = True
            changed = True
            value = _JUNGLE_DNB_BLEED_TAG_RE.sub("", value)
        if _JUNGLE_DNB_BLEED_RE.search(value):
            found = True
            changed = True
            value = _JUNGLE_DNB_BLEED_RE.sub("", value)
            value = re.sub(r"[ \t]{2,}", " ", value)
            value = re.sub(r" +([,.;!?])", r"\1", value)
            value = re.sub(r"(?m)^\s+$", "", value)
        if changed:
            updates[rule.field] = value
    if found:
        logger.warning("Stripped Patois/ragga wording from jungle_dnb lyrics; this profile is en/jp.")
    return replace(lyrics, **updates) if updates else lyrics


def _describe_lyric_error(exc: ValueError | KeyError) -> str:
    if isinstance(exc, json.JSONDecodeError):
        reason = "invalid backslash escape" if exc.msg == r"Invalid \escape" else exc.msg
        return f"{reason} in JSON (line {exc.lineno}, column {exc.colno})"
    return str(exc).rstrip(".")


def compose_lyrics(
    concept: SongConcept,
    persona: ReiPersonaGraph,
    domain_knowledge: ReiDomainKnowledge,
    sam_persona: Optional["PersonaGraph"] = None,
    ollama: Optional["OllamaService"] = None,
    *, preview: bool = False, allow_patois_jungle_dnb: bool = False,
) -> Lyrics:
    """Compose profile-grounded lyrics; raise LyricCompositionError on exhausted retries."""
    logger.info(f"Composing formatted long-form lyrics for: '{concept.title}'")
    lyric_language = concept.lyric_language.strip().lower()
    lyric_config = ReiToeiConfig()
    stage_policy = load_stage_policy(domain_knowledge.lyrical_structure)
    profile_language, profile_bilingual_language = lyric_config.language_for_profile(
        stage_policy.name, allow_patois_jungle_dnb=allow_patois_jungle_dnb,
    )
    if stage_policy.name in {"jungle_dnb", "jungle_ragga"}:
        concept.lyric_language = profile_language
        concept.bilingual_language = profile_bilingual_language
        lyric_language = profile_language
    patois_probability = lyric_config.patois_probability_for(
        lyric_language, concept.bilingual_language, stage_policy.name,
        allow_patois_jungle_dnb=allow_patois_jungle_dnb,
    )
    if ollama is None:
        from services.shared import get_ollama_service_cached
        ollama = cast("OllamaService", get_ollama_service_cached())
    assert ollama is not None  # type: ignore[assert-type]
    mix_targets = lyric_config.spanish_mix_targets(lyric_language, concept.bilingual_language)
    uses_japanese = patois_probability is None and lyric_language in JAPANESE_LYRIC_MODES and (not mix_targets or "Japanese" in mix_targets)
    japanese_mix_ratio = max(0.0, min(1.0, lyric_config.japanese_lyric_probability))
    japanese_target_percent = int(round(japanese_mix_ratio * 100))
    translate_mode = (
        uses_japanese and lyric_language == "bilingual" and not mix_targets and lyric_config.bilingual_strategy == "translate"
    )
    generation_language = "english" if translate_mode or patois_probability is not None else lyric_language
    japanese_bilingual_draft = generation_language == "bilingual" and not mix_targets
    repair = LyricRepair(
        concept,
        stage_policy,
        generation_language=generation_language,
        spanish_lyric_production=domain_knowledge.spanish_lyric_production,
    )
    lyric_format: Literal["json"] | dict[str, Any] = "json"
    if mix_targets:
        lyric_format = {
            "type": "object",
            "properties": {rule.field: {"type": "string"} for rule in stage_policy.sections},
            "required": list(stage_policy.required_fields),
            "additionalProperties": False,
        }
    apply_song_style(concept, stage_policy.style)
    system_prompt, user_prompt = build_lyric_prompts(
        concept,
        persona,
        domain_knowledge,
        sam_persona,
        lyric_language=lyric_language,
        generation_language=generation_language,
        translate_mode=translate_mode,
        japanese_target_percent=japanese_target_percent,
        spanish_mix_targets=mix_targets,
        allow_patois_jungle_dnb=allow_patois_jungle_dnb,
    )
    if patois_probability is not None:
        system_prompt += "\n" + patois_music_guidance(domain_knowledge)
        user_prompt += ("\nWrite the English music draft only; Patois revoicing happens separately. "
                        + ("Use only short, standalone sound-system ad-libs in parentheses." if stage_policy.name == "jungle_ragga" else "No parenthetical echoes."))
    try:
        max_attempts = MAX_LYRIC_ATTEMPTS
        response_data: Dict[str, Any] = {}
        structure_feedback = ""
        format_feedback = ""

        for attempt in range(1, max_attempts + 1):
            if japanese_bilingual_draft and attempt == 2:
                # Soft nudge with target percentage on first retry
                attempt_user_prompt = user_prompt + (
                    "\n\nBILINGUAL HARD CONSTRAINTS (mandatory):\n"
                    f"- Aim for approximately {japanese_target_percent}% Japanese lyrical content.\n"
                    "- Japanese lines must be complete, natural, singable phrases in Kanji/Kana.\n"
                    "- Use English for momentum and technical imagery.\n"
                    "- Selected Japanese hooks may be followed by concise English sung echoes."
                )
            elif japanese_bilingual_draft and attempt >= 3:
                # Explicit structural assignment on subsequent retries
                attempt_user_prompt = user_prompt + (
                    f"\n\nEXPLICIT BILINGUAL STRUCTURAL ASSIGNMENT (Mandatory for attempt {attempt}):\n"
                    "Use only the enabled sung fields from the active profile: "
                    + ", ".join(rule.field for rule in stage_policy.sections if rule.content == "sung")
                    + ". Do not add disabled sections or lyrics to instrumental sections.\n"
                    "- In enabled verses, use English narrative and one Japanese line (Kanji/Kana) per stanza.\n"
                    "- If included, make the chorus a Japanese hook followed by a concise English sung echo.\n"
                    "- If included, alternate Japanese and English in the bridge; mix both in other sung sections."
                )
            else:
                attempt_user_prompt = user_prompt
            if structure_feedback:
                attempt_user_prompt += structure_feedback
            attempt_user_prompt += format_feedback

            response_text = repair.request(ollama, system_prompt, attempt_user_prompt, lyric_format)
            logger.debug(f"Ollama lyrics response (attempt {attempt}): {response_text[:200]}...")
            try:
                response_data = _normalize_lyric_payload(
                    _parse_llm_json_payload(repair.merge(response_text))
                )
                if "chorus" not in response_data:
                    for k in list(response_data.keys()):
                        if "chorus" in k or "refrain" in k:
                            response_data["chorus"] = response_data.pop(k)
                            break
                response_data = {
                    field: value for field, value in response_data.items()
                    if stage_policy.rule(field) is not None
                }
                relocate_breakdown_lyrics(response_data, stage_policy)
                expand_payload_word_count_markers(response_data, stage_policy)
                if patois_probability is not None:
                    repair_patois_draft(response_data, stage_policy, ollama, concept)
            except (ValueError, KeyError) as exc:
                if attempt < max_attempts:
                    if retry_pending_repair(repair, attempt, max_attempts, _describe_lyric_error(exc)):
                        continue
                    logger.warning(
                        "Ollama lyric draft %s/%s was rejected: %s. "
                        "Discarding it and requesting a fresh draft (attempt %s/%s).",
                        attempt, max_attempts, _describe_lyric_error(exc), attempt + 1, max_attempts,
                    )
                    format_feedback = (
                        "\n\nREVISION REQUIRED: Return one complete JSON object containing "
                        "finished song lyrics, not schema instructions or a JSON array. "
                        "Write the hook words again as sung lyrics, not a word-count placeholder."
                    )
                    if patois_probability is not None:
                        format_feedback += f"\nFix the rejected Patois/English format: {exc}."
                    continue
                if repair.reason:
                    raise ValueError(f"{repair.reason}; {_describe_lyric_error(exc)}") from exc
                raise

            gate_view, missing_fields = prepare_required_sections(response_data, stage_policy)
            if missing_fields:
                if attempt < max_attempts:
                    logger.warning("Missing required fields %s on attempt %s. Retrying.", missing_fields, attempt)
                    structure_feedback = missing_sections_feedback(missing_fields, stage_policy)
                    repair.sections(response_data, missing_fields)
                    continue
                raise ValueError(f"Missing required fields after final retry: {missing_fields}")

            if _has_prompt_schema_leakage(response_data):
                if attempt < max_attempts:
                    logger.warning("Schema instructions leaked as content on attempt %s. Retrying.", attempt)
                    structure_feedback = (
                        "\n\nREVISION REQUIRED: Write actual lyrics in every enabled field. "
                        "Do not copy the JSON schema's descriptions or formatting instructions."
                    )
                    continue
                raise ValueError("Ollama returned lyric schema instructions as content")

            if uses_japanese and lyric_language == "bilingual" and not mix_targets:
                sung = {rule.field: gate_view.get(rule.field) for rule in stage_policy.sections if rule.content == "sung"}
                if spanish_fields := spanish_lyric_fields(sung):
                    if attempt >= max_attempts:
                        raise ValueError(f"Spanish lyrics remain in English/Japanese sections: {', '.join(spanish_fields)}")
                    logger.warning("Spanish lyrics detected in %s; repairing.", ", ".join(spanish_fields))
                    repair.spanish_leakage(response_data, spanish_fields)
                    continue

            if uses_japanese and not translate_mode and not mix_targets and not _has_japanese_script(response_data):
                if attempt < max_attempts:
                    logger.warning("Japanese script missing on attempt %s. Repairing.", attempt)
                    if japanese_bilingual_draft:
                        if not repair.japanese_mix(response_data, gate_view, japanese_mix_ratio, "Japanese lyrics must contain kana or kanji; Romaji alone is invalid"):
                            raise ValueError("Japanese lyrics must contain kana or kanji; no targeted repair available.")
                    else:
                        repair.sections(response_data, ["verse_1"])
                    continue
                raise ValueError("Japanese lyrics must contain kana or kanji; Romaji alone is invalid.")

            if uses_japanese and not translate_mode and _has_chinese_leakage(response_data):
                if attempt < max_attempts:
                    logger.warning("Chinese-script leakage detected on attempt %s. Repairing.", attempt)
                    fields = [field for field, value in response_data.items() if _has_chinese_leakage({field: value})]
                    repair.foreign_lines(response_data, fields, "Chinese", "Japanese")
                    continue
                raise ValueError("Lyrics contained Chinese-script leakage after final retry.")

            if not _sections_are_distinct(response_data):
                if attempt < max_attempts:
                    logger.warning("Lyric sections were too repetitive on attempt %s. Retrying.", attempt)
                    continue
                raise ValueError("Lyric sections were too repetitive after retry")

            if verse_two_repeats_verse_one(response_data, stage_policy.style.verse_repeat_threshold):
                if attempt < max_attempts:
                    logger.warning("Verse 2 repeated Verse 1 on attempt %s. Retrying.", attempt)
                    structure_feedback = (
                        "\n\nREVISION REQUIRED: The previous draft's Verse 2 repeated Verse 1. "
                        "Write a completely new Verse 2 set after the turning point, showing "
                        "consequences and what the new state reveals. Do not reuse any Verse 1 line."
                    )
                    continue
                logger.warning("Verse 2 still repeats Verse 1 after %s attempt(s); keeping draft.", attempt)
            copied = borrowed_lines(response_data)
            if len(copied) > stage_policy.style.max_borrowed_lines:
                if attempt < max_attempts:
                    logger.warning(
                        "Draft reused %d line(s) across sections on attempt %s. Retrying.",
                        len(copied), attempt,
                    )
                    structure_feedback = borrowed_lines_feedback(copied)
                    continue
                logger.warning("Draft still reuses %d line(s) across sections; keeping it.", len(copied))
            bridge_rule = stage_policy.rule("bridge")
            if bridge_rule and bridge_rule.content == "sung" and gate_view.get("bridge") and bridge_is_underdeveloped(gate_view, stage_policy.style.min_bridge_lines):
                logger.info(
                    "Bridge has fewer than %d sung lines; climax may be thin.",
                    stage_policy.style.min_bridge_lines,
                )

            short_chorus = chorus_line_deficit(gate_view.get("chorus"), stage_policy)
            if short_chorus is not None:
                if attempt < max_attempts:
                    logger.warning(
                        "Chorus has only %d distinct sung line(s) on attempt %s; retrying with at least %d.",
                        short_chorus, attempt, stage_policy.style.min_chorus_lines,
                    )
                    structure_feedback = chorus_revision_feedback(short_chorus, stage_policy.style.min_chorus_lines)
                    continue
                raise ValueError(
                    f"Chorus remained under {stage_policy.style.min_chorus_lines} sung lines after final retry."
                )

            if japanese_bilingual_draft:
                mix_ok, mix_summary = _bilingual_mix_ok(response_data, japanese_mix_ratio)
                if not mix_ok:
                    if attempt < max_attempts:
                        logger.warning("Bilingual mix rejected on attempt %s (%s). Repairing.", attempt, mix_summary)
                        if not repair.japanese_mix(response_data, gate_view, japanese_mix_ratio, f"Bilingual lyric ratio constraint violated: {mix_summary}"):
                            raise ValueError(f"Cannot plan bilingual lyric repair: {mix_summary}")
                        continue
                    logger.error("Bilingual lyric mix failed after %s attempts (%s).", max_attempts, mix_summary)
                    raise ValueError(f"Bilingual lyric ratio constraint violated: {mix_summary}")
            elif mix_targets:
                sung_lines = (
                    line for rule in stage_policy.sections if rule.content == "sung"
                    and isinstance(text := gate_view.get(rule.field), str) for line in text.splitlines()
                )
                if feedback := spanish_mix_feedback(sung_lines, mix_targets):
                    if attempt < max_attempts:
                        logger.warning("Lyric draft %d/%d: %s.", attempt, max_attempts, feedback)
                        structure_feedback = f"\n\nREVISION REQUIRED: {feedback}."
                        if not repair.languages(response_data, feedback, gate_view, mix_targets):
                            raise ValueError(f"Cannot plan lyric language repair: {feedback}")
                        continue
                    raise ValueError(f"Lyric language mix constraint violated: {feedback}")

            if retry_missing_chant(repair, response_data, gate_view, stage_policy, attempt, max_attempts):
                continue

            logger.info(f"Lyric composition succeeded on attempt {attempt}")
            break

        tidy_song_sections(response_data, stage_policy, patois_mode=patois_probability is not None)
        if patois_probability is not None:
            repair_patois_draft(response_data, stage_policy, ollama, concept, check_borrowed=False)
            apply_patois_lines(response_data, patois_probability, ollama, concept, domain_knowledge, stage_policy)
        if translate_mode:
            hook_summary = apply_bilingual_hooks(
                response_data,
                japanese_mix_ratio,
                ollama,
                lyric_config.bilingual_max_hook_lines,
                lyric_config.argos_model_dir,
                context=f"{concept.title}: {concept.theme}",
            )
            require_japanese_hooks(hook_summary["inserted"], japanese_mix_ratio)
        if uses_japanese:
            for field, value in response_data.items():
                if isinstance(value, str):
                    value = canonicalize_japanese_proper_names(value)
                    response_data[field] = _join_split_japanese_acronyms(value)
            # Backfill Romaji only after final section normalization.
            cues_ok, cue_summary = _learning_annotations_ok(response_data, lyric_language)
            if not cues_ok:
                logger.info(
                    "Model left Romaji cues below target (%s); assembly will backfill.",
                    cue_summary,
                )
        processed_chorus = (
            response_data.get("chorus") or ""
            if patois_probability is not None or generation_language in JAPANESE_LYRIC_MODES or not stage_policy.style.uppercase_chorus
            else (response_data.get("chorus") or "").upper()
        )
        lyrics = Lyrics(
            verse_1=response_data.get("verse_1") or "",
            chorus=processed_chorus,
            verse_2=response_data.get("verse_2") or "",
            bridge=response_data.get("bridge") or "",
            evidence_ids=concept.evidence_ids,
            intro=response_data.get("intro"),
            pre_chorus=response_data.get("pre_chorus", ""),
            drop=response_data.get("drop"),
            solo=response_data.get("solo"),
            outro=response_data.get("outro"),
            breakdown=response_data.get("breakdown"),
        )
        if stage_policy.name == "jungle_dnb" and concept.bilingual_language != "patois":
            lyrics = strip_jungle_dnb_patois(lyrics, stage_policy)
        logger.info(f"Composed and formatted lyrics for '{concept.title}' successfully.")
        return lyrics
    except (ValueError, KeyError) as exc:
        message = (
            f"Lyric composition failed after {attempt} attempts: {_describe_lyric_error(exc)}. "
            "No song was generated; please try again."
        )
        logger.error("%s", message)
        raise LyricCompositionError(message) from exc


def assemble_suno_prompt(
    concept: SongConcept,
    lyrics: Lyrics,
    domain_knowledge: ReiDomainKnowledge,
    *, allow_patois_jungle_dnb: bool = False,
) -> SunoPrompt:
    """Assemble style tags and validated lyrics for Suno and the offline vault."""
    logger.info(f"Assembling Suno prompt for: '{concept.title}'")

    stage_policy = load_stage_policy(domain_knowledge.lyrical_structure)
    config = ReiToeiConfig()
    if stage_policy.name in {"jungle_dnb", "jungle_ragga"}:
        concept.lyric_language, concept.bilingual_language = config.language_for_profile(
            stage_policy.name, allow_patois_jungle_dnb=allow_patois_jungle_dnb,
        )
    lyrics = relocated_breakdown_lyrics(clean_lyrics_metadata(lyrics, stage_policy), stage_policy)
    if stage_policy.name == "jungle_dnb" and concept.bilingual_language != "patois":
        lyrics = strip_jungle_dnb_patois(lyrics, stage_policy)
    patois_probability = None if concept.bilingual_language != "patois" else ReiToeiConfig().patois_probability_for(
        concept.lyric_language, concept.bilingual_language, stage_policy.name,
        allow_patois_jungle_dnb=allow_patois_jungle_dnb,
    )
    if patois_probability is not None:
        lyrics = repair_patois_lyrics(lyrics, stage_policy)
        validate_patois_text(concept.title, stage_policy)
        for rule in stage_policy.sections:
            validate_patois_text(getattr(lyrics, rule.field) or "", stage_policy)
    apply_song_style(concept, stage_policy.style, initial_tempo=patois_probability is not None)
    template_key = style_template_key(stage_policy.style, domain_knowledge, _select_suno_template_key(concept))
    lyric_blocks = _build_suno_lyric_blocks(concept, lyrics, stage_policy)

    formatted_lyrics = ensure_suno_quality("\n\n".join(lyric_blocks), stage_policy)
    if patois_probability is not None:
        formatted_lyrics = format_patois_song(formatted_lyrics, stage_policy)
    formatted_lyrics = scrub_suno_text(format_suno_chants(formatted_lyrics))
    language = concept.lyric_language.strip().lower()
    if language == "bilingual" and concept.bilingual_language == "japanese":
        if spanish_lyric_fields({"song": formatted_lyrics}):
            raise LyricCompositionError("Formatted English/Japanese song contains Spanish lyrics. No song was generated.")
        if (config := ReiToeiConfig()).bilingual_strategy == "generate" or config.japanese_lyric_probability > 0:
            if not has_sung_japanese(formatted_lyrics):
                raise LyricCompositionError("Formatted bilingual song has no sung Japanese. No song was generated.")
    if language == "trilingual" or (language == "bilingual" and concept.bilingual_language == "spanish"):
        targets = ReiToeiConfig().spanish_mix_targets(language, concept.bilingual_language)
        if feedback := spanish_mix_feedback(formatted_lyrics.splitlines(), targets):
            raise LyricCompositionError(f"Formatted song failed language validation: {feedback}. No song was generated.")

    tempo = fit_style_tempo(concept, formatted_lyrics, domain_knowledge, stage_policy.style)

    suno_tags = scrub_suno_text(_build_rich_suno_tags(
        concept, domain_knowledge, template_key, delivery=tempo.delivery, style=stage_policy.style
    ))
    if stage_policy.name == "jungle_dnb":
        safe_tags = [tag for tag in _split_csv_descriptors(suno_tags)
                     if not re.search(r"\b(?:patois|ragga|toasting|soundbwoy|riddim)\b", tag, re.IGNORECASE)]
        if len(safe_tags) != len(_split_csv_descriptors(suno_tags)):
            logger.warning("Removed Patois/ragga style descriptors from jungle_dnb Suno tags.")
        suno_tags = ", ".join(safe_tags)
    if stage_policy.uses_jungle_vocal_cues:
        suno_tags = ", ".join(
            tag for tag in _split_csv_descriptors(suno_tags)
            if not re.search(r"\bchant(?:s|ing)?\b", tag, re.IGNORECASE)
        )
    # Check style tag character boundaries (Suno style tags can truncate if overlong)
    if len(suno_tags) > 220:
        logger.warning(f"Suno style tags string length ({len(suno_tags)}) is high. Potential truncation risk.")
    
    metadata = {
        "theme": concept.theme,
        "mood": concept.mood,
        "bpm": concept.bpm,
        "concept_bpm": tempo.concept_bpm,
        "median_line_syllables": tempo.median_syllables,
        "vocal_delivery": tempo.delivery,
        "genre_tags": concept.genre_tags,
        **({"negative_tags": stage_policy.style.exclude_styles} if stage_policy.style.exclude_styles else {}),
        "narrative_arc": concept.narrative_arc,
        "suno_description_prompt": _build_suno_description_prompt(concept, stage_policy.style),
        "template_used": template_key,
        "stage_cue_profile": stage_policy.name,
        **{
            f"has_{field}": bool(
                (rule := stage_policy.rule(field)) and f"[{rule.label}]" in formatted_lyrics
            )
            for field in ("intro", "pre_chorus", "drop", "solo", "outro")
        },
        "style_tag_count": len(_split_csv_descriptors(suno_tags)),
        "style_tags_length": len(suno_tags),
        "lyrics_char_count": len(formatted_lyrics),
        "lyric_language": concept.lyric_language,
    }
    if language == "bilingual":
        metadata["bilingual_language"] = concept.bilingual_language
    if patois_probability is not None:
        metadata["patois_lyric_probability"] = patois_probability
    if lyrics.quality_warnings:
        metadata["patois_quality_warnings"] = list(lyrics.quality_warnings)
    suno_prompt = SunoPrompt(
        song_id=concept.song_id,
        title=scrub_suno_text(concept.title),
        suno_prompt=suno_tags,
        lyrics=formatted_lyrics,
        metadata=scrub_suno_value(metadata),
        evidence_ids=concept.evidence_ids,
        generated_at=datetime.now().isoformat()
    )
    
    logger.info(f"Assembled Suno prompt: '{suno_prompt.title}' ({len(suno_prompt.lyrics)} chars lyrics)")
    return suno_prompt
