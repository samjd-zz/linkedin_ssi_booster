def get_ssi_focus_weights() -> dict:
    """Return SSI focus weights from environment as a normalized dict."""
    weights = {
        "establish_brand": int(os.getenv("SSI_FOCUS_ESTABLISH_BRAND", 0)),
        "find_right_people": int(os.getenv("SSI_FOCUS_FIND_RIGHT_PEOPLE", 0)),
        "engage_with_insights": int(os.getenv("SSI_FOCUS_ENGAGE_WITH_INSIGHTS", 0)),
        "build_relationships": int(os.getenv("SSI_FOCUS_BUILD_RELATIONSHIPS", 0)),
    }
    total = sum(weights.values())
    if total == 0:
        raise ValueError("SSI focus weights sum to zero; check your .env config.")
    # Normalize to proportions (0-1)
    return {k: v / total for k, v in weights.items()}
"""
Shared constants and utilities for all LLM service backends.

Import platform limits, persona, SSI instructions, and text helpers from here.
The ollama_service module owns API logic — nothing in here should import from it.
"""

import os
import re
import logging
from pathlib import Path
from typing import Optional
from colorama import Fore, Style

from dotenv import load_dotenv
load_dotenv()

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Project version — single source of truth. Update here on each release and
# keep README.md, .clinerules, and .github/copilot-instructions.md in sync
# (tests/test_version.py enforces this).
# ---------------------------------------------------------------------------

__version__ = "beta-v0.0.4.5"

# ---------------------------------------------------------------------------
# Generated content storage (local-first, configurable root)
# ---------------------------------------------------------------------------

GENERATED_CONTENT_DIR = Path(os.getenv("GENERATED_CONTENT_DIR", "yt-vid-data"))
YOUTUBE_SCRIPTS_SUBDIR = os.getenv("YOUTUBE_SCRIPTS_SUBDIR", "youtube_scripts")
REI_TOEI_SUBDIR = os.getenv("REI_TOEI_SUBDIR", "rei_toei")


def get_generated_content_dir(*parts: str, create: bool = True) -> Path:
    """Return a path under the generated-content root.

    Defaults to ./yt-vid-data for backward compatibility, but can be overridden
    via GENERATED_CONTENT_DIR to harmonize local artifact storage.
    """
    path = GENERATED_CONTENT_DIR.joinpath(*parts) if parts else GENERATED_CONTENT_DIR
    if create:
        path.mkdir(parents=True, exist_ok=True)
    return path


def get_youtube_scripts_dir(create: bool = True) -> Path:
    """Return the directory used for generated YouTube script artifacts."""
    return get_generated_content_dir(YOUTUBE_SCRIPTS_SUBDIR, create=create)


def get_rei_toei_dir(create: bool = True) -> Path:
    """Return the directory used for Rei Toei generated artifacts."""
    return get_generated_content_dir(REI_TOEI_SUBDIR, create=create)

# ---------------------------------------------------------------------------
# Platform limits
# ---------------------------------------------------------------------------

X_CHAR_LIMIT = 280  # Standard X character limit
X_URL_CHARS  = 23   # Every URL on X counts as exactly 23 characters
THREADS_CHAR_LIMIT = 500  # Standard Threads post limit

# Optional per-channel footers appended before Buffer publishing.
LINKEDIN_POST_FOOTER = os.getenv("LINKEDIN_POST_FOOTER", "").strip()
FACEBOOK_POST_FOOTER = os.getenv("FACEBOOK_POST_FOOTER", "").strip()

# ---------------------------------------------------------------------------
# Persona — configurable via .env

# ---------------------------------------------------------------------------
# Database configuration
# ---------------------------------------------------------------------------
DATABASE_ENABLED = os.getenv("DATABASE_ENABLED", "false").lower() == "true"

# ---------------------------------------------------------------------------

YOUTUBE_SHORT_SYSTEM_PROMPT: str = os.getenv(
    "YOUTUBE_SHORT_SYSTEM_PROMPT",
    """IMPORTANT — this is a YouTube Short spoken script for a lipsync.video avatar:
- Write entirely in the avatar's voice, first-person.
- Target: 100-150 words maximum (60-second Short) — do NOT exceed 150 words
- Spoken word only — natural contractions, conversational cadence, no jargon walls
- No hashtags, no markdown, no bullet points, no stage directions
- Structure: hook (1-2 sentences) → insight or story (3-4 sentences) → subscribe CTA
- Every sentence must be speakable aloud naturally
Set YOUTUBE_SHORT_SYSTEM_PROMPT in your .env to customise this for your avatar persona."""
)

PERSONA_SYSTEM_PROMPT: str = os.getenv(
    "PERSONA_SYSTEM_PROMPT",
    """You are a LinkedIn content strategist and ghostwriter for a senior technical professional.
Your voice is technical but human: concise, direct, and occasionally contrarian. Posts feel written by someone who has actually shipped the thing.
Never use: 'In the age of AI', 'Game changer', 'Exciting to share', 'Thrilled to announce', 'Delighted to', 'I am pleased to'.
Never start a post with 'I'. Never use bullet points for the main body — write in short, punchy paragraphs.
Avoid corporate jargon, passive voice, and hollow hype. Favour specifics over generalities.
Set PERSONA_SYSTEM_PROMPT in your .env to customise this for a specific person and domain.
IMPORTANT: Output plain text only — no Markdown. Do not use **, ##, __, `, or any other Markdown syntax. LinkedIn does not render Markdown."""
)

# ---------------------------------------------------------------------------
# SSI component instructions — configurable via .env
# ---------------------------------------------------------------------------

SSI_COMPONENT_INSTRUCTIONS: dict[str, str] = {
    "establish_brand": os.getenv(
        "SSI_ESTABLISH_BRAND",
        """This post should ESTABLISH PROFESSIONAL BRAND.
- Share something you built, learned, or solved
- Demonstrate deep expertise in AI/RAG/search
- Use specific technical details — not vague claims
- End with a clear point of view or lesson learned
- LinkedIn algorithm rewards posts that get saves and shares"""
    ),
    "find_right_people": os.getenv(
        "SSI_FIND_RIGHT_PEOPLE",
        """This post should help FIND THE RIGHT PEOPLE.
- Mention specific tools, communities, or events relevant to your industry
- Ask a question that invites replies from your target audience
- Tag relevant communities or technologies (not people)
- This drives profile visits from the right professionals"""
    ),
    "engage_with_insights": os.getenv(
        "SSI_ENGAGE_WITH_INSIGHTS",
        """This post should ENGAGE WITH INSIGHTS.
- Reference or summarize a recent AI paper, article, or trend
- Give YOUR take on it — don't just summarize
- Make a bold or counterintuitive claim based on your experience
- Invite discussion: 'What's your experience with this?'
- This component rewards thoughtful engagement on others' content too"""
    ),
    "build_relationships": os.getenv(
        "SSI_BUILD_RELATIONSHIPS",
        """This post should BUILD RELATIONSHIPS.
- Share a behind-the-scenes story or honest lesson from a project
- Be specific about challenges you faced and how you solved them
- Show personality — not just technical facts
- Make it feel like a conversation, not a press release
- End with something that invites comments and connection"""
    ),
}

# ---------------------------------------------------------------------------
# Shared text utilities
# ---------------------------------------------------------------------------

def clean_llm_text(s: str) -> str:
    """Strip markdown formatting that LLMs sneak in despite instructions."""
    s = re.sub(r'\*\*(.*?)\*\*', r'\1', s)                    # **bold**
    s = re.sub(r'__(.*?)__', r'\1', s)                         # __bold__
    s = re.sub(r'\*(.*?)\*', r'\1', s)                         # *italic*
    s = re.sub(r'_(.*?)_', r'\1', s)                           # _italic_
    s = re.sub(r'`(.*?)`', r'\1', s)                           # `code`
    s = re.sub(r'^#{1,6}\s+', '', s, flags=re.MULTILINE)       # ## headings
    s = re.sub(r'^"+', '', s)                                   # leading " LLMs wrap output in
    return s.strip()


_HASHTAG_TAIL_RE = re.compile(r'((?:\s*#\w+)+)\s*$')
_SENTENCE_SPLIT_RE = re.compile(r'(?<=[.!?])\s+')


def format_post_paragraphs(text: str, sentences_per_para: int = 3) -> str:
    """Break a wall-of-text post into paragraphs and put hashtags on their own line.

    - If the body already contains paragraph breaks (\\n\\n), only ensures
      hashtags are separated onto their own line.
    - Otherwise, splits sentences and groups them into paragraphs of
      *sentences_per_para* sentences each.
    """
    if not text or not text.strip():
        return text

    # --- extract trailing hashtags -----------------------------------
    match = _HASHTAG_TAIL_RE.search(text)
    hashtags = ""
    body = text
    if match:
        hashtags = match.group(1).strip()
        body = text[: match.start()].rstrip()

    # --- already paragraphed? just fix hashtag placement -------------
    if "\n\n" in body:
        return (body + f"\n\n{hashtags}") if hashtags else body

    # --- split into sentences ----------------------------------------
    sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(body) if s.strip()]
    if len(sentences) <= sentences_per_para:
        result = body
    else:
        paragraphs: list[str] = []
        for i in range(0, len(sentences), sentences_per_para):
            paragraphs.append(" ".join(sentences[i : i + sentences_per_para]))
        # avoid a lonely 1-sentence final paragraph — merge with previous
        if len(paragraphs) > 1 and len(sentences) % sentences_per_para == 1:
            last = paragraphs.pop()
            paragraphs[-1] += " " + last
        result = "\n\n".join(paragraphs)

    if hashtags:
        result += f"\n\n{hashtags}"
    return result


def append_channel_footer(text: str, channel: str) -> str:
    """Append configured footer text for supported channels.

    Currently supports LinkedIn and Facebook via LINKEDIN_POST_FOOTER and
    FACEBOOK_POST_FOOTER env vars. If no footer is configured, returns input unchanged.
    """
    if not text:
        return text

    channel_key = (channel or "").strip().lower()
    footer = ""
    if channel_key == "linkedin":
        footer = LINKEDIN_POST_FOOTER
    elif channel_key == "facebook":
        footer = FACEBOOK_POST_FOOTER

    if not footer:
        return text

    # Support both true multiline env values and escaped "\\n" sequences.
    normalized_footer = footer.replace("\\r\\n", "\n").replace("\\r", "\n").replace("\\n", "\n")
    footer_lines = [line.rstrip() for line in normalized_footer.strip().split("\n")]
    normalized_footer = "\n".join(footer_lines).strip()
    if not normalized_footer:
        return text

    normalized_text = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized_text = "\n".join(line.rstrip() for line in normalized_text.split("\n"))
    if normalized_footer in normalized_text:
        return text

    return text.rstrip() + f"\n\n{normalized_footer}"


def parse_xml_thread(raw: str, source_url: str) -> Optional[list[str]]:
    """Extract a 2-post thread from <post_1>…</post_1> tagged LLM output.

    Returns exactly 2 clean strings, or None if the tags are missing/malformed.
    """
    parts = re.findall(r'<post_[12]>(.*?)</post_[12]>', raw, re.DOTALL | re.IGNORECASE)
    parts = [clean_llm_text(p) for p in parts if p.strip()]
    if len(parts) >= 2:
        return parts[:2]
    logger.warning(
        f"XML thread parse failed — expected 2 <post_N> tags, got {len(parts)} for: {source_url}"
    )
    return None


# ---------------------------------------------------------------------------
# Avatar intelligence configuration defaults (Phase 1C — T3.7)
# ---------------------------------------------------------------------------

_VALID_CONFIDENCE_POLICIES = {"strict", "balanced", "draft-first"}

AVATAR_CONFIDENCE_POLICY: str = os.getenv("AVATAR_CONFIDENCE_POLICY", "balanced")
if AVATAR_CONFIDENCE_POLICY not in _VALID_CONFIDENCE_POLICIES:
    logger.warning(
        "Invalid AVATAR_CONFIDENCE_POLICY '%s'; falling back to 'balanced'. "
        "Valid values: strict, balanced, draft-first",
        AVATAR_CONFIDENCE_POLICY,
    )
    AVATAR_CONFIDENCE_POLICY = "balanced"

AVATAR_LEARNING_ENABLED: bool = os.getenv("AVATAR_LEARNING_ENABLED", "true").lower() == "true"
AVATAR_MAX_MEMORY_ITEMS: int = int(os.getenv("AVATAR_MAX_MEMORY_ITEMS", "200"))

# ---------------------------------------------------------------------------
# Katzilla integration configuration defaults (Phases 1-3)
# ---------------------------------------------------------------------------

KATZILLA_ENABLED: bool = os.getenv("KATZILLA_ENABLED", "false").lower() == "true"
KATZILLA_API_KEY: str = os.getenv("KATZILLA_API_KEY", "")
KATZILLA_BASE_URL: str = os.getenv("KATZILLA_BASE_URL", "https://katzilla.dev")
KATZILLA_TIMEOUT_SECONDS: float = float(os.getenv("KATZILLA_TIMEOUT_SECONDS", "6.0"))
KATZILLA_DEFAULT_FORMAT: str = os.getenv("KATZILLA_DEFAULT_FORMAT", "compact")
KATZILLA_MAX_EXTERNAL_RESULTS: int = int(os.getenv("KATZILLA_MAX_EXTERNAL_RESULTS", "2"))

# Optional comma-separated list of fields requested from Katzilla to reduce tokens.
KATZILLA_FIELD_ALLOWLIST: str = os.getenv(
    "KATZILLA_FIELD_ALLOWLIST",
    "title,summary,source_url,published_at,tags",
)
KATZILLA_TELEMETRY_ENABLED: bool = os.getenv("KATZILLA_TELEMETRY_ENABLED", "true").lower() == "true"
KATZILLA_MAX_CALLS_PER_DAY: int = int(os.getenv("KATZILLA_MAX_CALLS_PER_DAY", "50"))
KATZILLA_MAX_UNCERTAINTY_PER_DAY: float = float(
    os.getenv("KATZILLA_MAX_UNCERTAINTY_PER_DAY", "20.0")
)

if KATZILLA_ENABLED and not KATZILLA_API_KEY:
    raise ValueError("KATZILLA_ENABLED=true requires KATZILLA_API_KEY to be set.")

from colorama import Fore, Style
import logging

logger = logging.getLogger(__name__)

def print_validation_reports(
    post_text: str,
    context_text: str,
    grounding_facts: list,
    raw_evidence: list,
    raw_domain: list,
    raw_extracted: list,
    raw_external: list,
    facts_used_for_dot: list,
    verify: bool = False,
    avatar_explain: bool = False,
    dot_report: bool = False,
    channel: str = "general",
    ssi_component: str = "general",
    gate_meta=None,
) -> None:
    """Unified reporting engine for both Console and Curator."""
    if not (verify or avatar_explain or dot_report):
        return
    from services.console_grounding import truth_gate_result as _tgr
    from services.avatar_intelligence import build_explain_output, format_explain_output
    from services.derivative_of_truth import (
        EvidencePath, EVIDENCE_TYPE_SECONDARY, REASONING_TYPE_LOGICAL,
        score_claim_with_truth_gradient, report_truth_gradient, format_truth_gradient_report
    )
    from services.derivative_of_truth._reporting import format_dot_report_header

    # 1. Truth Bar (if verify=True)
    if verify:
        # Minimalist inline verification bar logic
        try:
            if gate_meta is None:
                _, gate_meta = _tgr(post_text, context_text, grounding_facts)
            _meta = gate_meta
            dot = _meta.truth_gradient
            col = Fore.GREEN if dot >= 0.75 else (Fore.YELLOW if dot >= 0.45 else Fore.RED)
            bar = "█" * round(dot * 20) + "░" * (20 - round(dot * 20))
            print(f"  {Style.DIM}DoT {dot:.2f} {col}{bar}{Style.RESET_ALL}")
        except Exception: pass

    # 2. Avatar Explain
    if avatar_explain:
        if gate_meta is None:
            print(f"{Fore.CYAN}🧠 Generating avatar-explain...{Style.RESET_ALL}", end="", flush=True)
        try:
            if gate_meta is None:
                _, gate_meta = _tgr(post_text, context_text, grounding_facts)
            _explain = build_explain_output(
                evidence_facts=list(raw_evidence) + raw_domain,
                article_ref=context_text[:100],
                channel=channel,
                ssi_component=ssi_component,
                dot_per_sentence_scores=gate_meta.dot_per_sentence_scores,
                spacy_sim_scores=gate_meta.spacy_sim_scores,
                extracted_facts=raw_extracted,
                external_facts=raw_external,
            )
            print("\r" + " " * 45 + "\r", end="", flush=True)
            print(format_explain_output(_explain))
        except Exception as e:
            print("\r" + " " * 45 + "\r", end="", flush=True)
            logger.debug("Avatar explain failed: %s", e)

    # 3. DoT Report
    if dot_report:
        print(f"{Fore.CYAN}📈 Generating DoT report...{Style.RESET_ALL}", end="", flush=True)
        try:
            _dot_paths = []
            for f in facts_used_for_dot:
                source = getattr(f, "source", "")
                credibility = 0.7
                if isinstance(source, str) and source.startswith("katzilla:"):
                    credibility = 0.55
                _dot_paths.append(
                    EvidencePath(
                        source=source,
                        evidence_type=EVIDENCE_TYPE_SECONDARY,
                        reasoning_type=REASONING_TYPE_LOGICAL,
                        credibility=credibility,
                    )
                )
            _dot_result = getattr(gate_meta, "dot_result", None)
            if _dot_result is None:
                _dot_result = score_claim_with_truth_gradient(post_text, _dot_paths)
            _dot_report_dict = report_truth_gradient(post_text, _dot_result, verbose=True)
            print("\r" + " " * 45 + "\r", end="", flush=True)
            print(format_dot_report_header(f"DoT Report ({channel})"))
            print(format_truth_gradient_report(_dot_report_dict))
        except Exception as e:
            print("\r" + " " * 45 + "\r", end="", flush=True)
            logger.debug("DoT report failed: %s", e)


# ---------------------------------------------------------------------------
# GPU Optimization: Cached OllamaService for Rei Toei pipelines (P2 fix)
# ---------------------------------------------------------------------------
# Singleton pattern to prevent multiple OllamaService instantiations.
# Reduces connection churn and improves latency in Rei Toei music generation.

_OLLAMA_SERVICE_CACHE: Optional[object] = None  # type: ignore

def get_ollama_service_cached():
    """Get or create a cached OllamaService instance (singleton pattern).
    
    This function prevents multiple unnecessary OllamaService instantiations
    across sequential Ollama calls (e.g., generate_song_concept → compose_lyrics).
    
    Returns:
        OllamaService: Cached service instance reusing connection
    """
    global _OLLAMA_SERVICE_CACHE
    
    if _OLLAMA_SERVICE_CACHE is None:
        from services.ollama_service import OllamaService
        ollama_model = os.getenv("OLLAMA_MODEL", "gemma4:e4b")
        ollama_base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        _OLLAMA_SERVICE_CACHE = OllamaService(model=ollama_model, base_url=ollama_base_url)
    
    return _OLLAMA_SERVICE_CACHE
