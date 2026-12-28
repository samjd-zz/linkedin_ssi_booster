# Environment Variables Reference

This document provides a comprehensive reference for all environment variables used by the LinkedIn SSI Booster system.

## Quick Setup

Copy `.env.example` to `.env` and fill in the required values:

```bash
cp .env.example .env
```

---

## Buffer API

### `BUFFER_API_KEY` (required)

Your Buffer API access token. Get this from your [Buffer Developer Dashboard](https://buffer.com/developers/api).

```bash
BUFFER_API_KEY=your_buffer_api_key_here
```

---

## Ollama LLM Configuration

### `OLLAMA_MODEL` (required)

Primary LLM model for all generation calls.

**Default:** `gemma4:e4b`

**Recommended models:**

- `gemma4:e4b` — Fast, accurate, excellent instruction following
- `qwen3.5:9b` — Good fallback with strong reasoning

```bash
OLLAMA_MODEL=gemma4:e4b
```

### `OLLAMA_MODEL_FALLBACK`

Auto-retried once on empty output or error response from primary model.

**Default:** `qwen3.5:9b`

```bash
OLLAMA_MODEL_FALLBACK=qwen3.5:9b
```

### `OLLAMA_BASE_URL`

Ollama server URL. **Automatically overridden to `http://ollama:11434` in Docker** — do not change for Docker deployments.

**Default:** `http://localhost:11434` (local development)

**Docker:** `http://ollama:11434` (automatic override in `docker-compose.yml`)

```bash
# Local development
OLLAMA_BASE_URL=http://localhost:11434

# Docker (override handled automatically)
OLLAMA_BASE_URL=http://ollama:11434
```

### `OLLAMA_NUM_CTX`

Context window size in tokens. Larger values allow more grounding facts and longer articles but increase memory usage.

**Default:** `16384`

**Recommended:** `32768` for grounded prompts with extensive persona facts

```bash
OLLAMA_NUM_CTX=32768
```

---

## Rei Toei Diversity Controls

### `REI_TOEI_THEME_POOL_SIZE`

Number of extracted theme candidates considered before weighted selection.

Higher values increase variety; recently used themes are temporarily excluded whenever fresh candidates are available.

**Default:** `50`

```bash
REI_TOEI_THEME_POOL_SIZE=50
```

### `REI_TOEI_RECENT_TITLE_WINDOW`

How many recent Rei Suno generations are scanned for title uniqueness and theme cooldown. Previously selected themes are skipped while fresh candidates remain.

**Default:** `100`

```bash
REI_TOEI_RECENT_TITLE_WINDOW=100
```

### `REI_TOEI_THEME_REPEAT_PENALTY`

Fallback penalty multiplier when all available themes are in the recent-theme window.

**Default:** `0.05`

**Range:** `0.01` (strong anti-repeat) to `1.0` (no penalty)

```bash
REI_TOEI_THEME_REPEAT_PENALTY=0.05
```

### `REI_TOEI_THEME_JITTER_RATIO`

Random jitter ratio applied to weighted theme scores before final selection.

Increases randomness among similarly scored fresh themes.

**Default:** `0.30`

**Range:** `0.0` (deterministic weights) to `0.5` (high variance)

```bash
REI_TOEI_THEME_JITTER_RATIO=0.30
```

---

## Truth Gate Thresholds

### `TRUTH_GATE_BM25_THRESHOLD`

Minimum BM25 score for a sentence to be considered supported by evidence. Lower values are more permissive, higher values are stricter.

**Default:** `1.0`

**Range:** `0.5` (very permissive) to `2.0` (very strict)

```bash
TRUTH_GATE_BM25_THRESHOLD=1.0
```

### `TRUTH_GATE_SPACY_SIM_FLOOR`

Minimum spaCy cosine similarity between a sentence and the source article for numeric/org/year claims. Only applies in curation mode where source articles are available.

**Default:** `0.10`

**Range:** `0.05` (permissive) to `0.20` (strict)

```bash
TRUTH_GATE_SPACY_SIM_FLOOR=0.10
```

### `TRUTH_GATE_FACT_SIM_FLOOR`

Minimum spaCy cosine similarity between a sentence and the best-matching persona/domain fact. Runs in all modes including console.

**Default:** `0.05`

**Range:** `0.03` (permissive) to `0.15` (strict)

```bash
TRUTH_GATE_FACT_SIM_FLOOR=0.05
```

### `TRUTH_GRADIENT_FLAG_THRESHOLD`

Minimum Derivative of Truth composite score for a sentence to pass validation. Sentences below this threshold are flagged as `weak_dot_gradient` and removed.

**Default:** `0.35`

**Range:** `0.25` (permissive) to `0.50` (strict)

```bash
TRUTH_GRADIENT_FLAG_THRESHOLD=0.35
```

---

## Continual Learning

### `EXTRACTED_CONTEXT_LIMIT`

Maximum number of extracted facts injected into curation prompts as additional context.

**Default:** `10`

```bash
EXTRACTED_CONTEXT_LIMIT=10
```

### `EXTRACTED_EVIDENCE_COUNT`

Maximum number of extracted facts used as evidence per article during grounding and DoT scoring.

**Default:** `2`

```bash
EXTRACTED_EVIDENCE_COUNT=2
```

### `TOPIC_SIGNAL_WINDOW`

Number of most-recent extracted facts used to build adaptive topic signal for curation ranking.

**Default:** `50`

```bash
TOPIC_SIGNAL_WINDOW=50
```

---

## Avatar Intelligence

### `AVATAR_CONFIDENCE_POLICY`

Publication safety routing policy. Controls how generated content is routed based on confidence scores.

**Options:**

- `balanced` (default) — Normal threshold for Ideas vs direct posting
- `strict` — Higher bar, more content goes to Ideas for review
- `draft-first` — Everything goes to Ideas, nothing auto-scheduled

```bash
AVATAR_CONFIDENCE_POLICY=balanced
```

### `AVATAR_LEARNING_ENABLED`

Enable narrative memory and moderation event logging for continual learning.

**Default:** `true`

```bash
AVATAR_LEARNING_ENABLED=true
```

### `AVATAR_MAX_MEMORY_ITEMS`

Maximum items retained in narrative memory before FIFO (First In, First Out) trim.

**Default:** `200`

```bash
AVATAR_MAX_MEMORY_ITEMS=200
```

---

## Katzilla Integration (Phases 1-6)

### `KATZILLA_ENABLED`

Enable Katzilla-backed external evidence retrieval.

Default: `false`

When enabled, `KATZILLA_API_KEY` must also be set.

```bash
KATZILLA_ENABLED=false
```

### `KATZILLA_API_KEY`

API key used for Katzilla requests (sent as `X-API-Key`).

Required only when `KATZILLA_ENABLED=true`.

```bash
KATZILLA_API_KEY=your_katzilla_key_here
```

### `KATZILLA_BASE_URL`

Base URL for Katzilla API calls.

Default: `https://katzilla.dev`

```bash
KATZILLA_BASE_URL=https://katzilla.dev
```

### `KATZILLA_TIMEOUT_SECONDS`

Per-request timeout for Katzilla calls.

Default: `6.0`

```bash
KATZILLA_TIMEOUT_SECONDS=6.0
```

### `KATZILLA_DEFAULT_FORMAT`

Default Katzilla response format requested by the client.

Default: `compact`

```bash
KATZILLA_DEFAULT_FORMAT=compact
```

### `KATZILLA_MAX_EXTERNAL_RESULTS`

Maximum number of external evidence items appended per retrieval query.

Default: `2`

```bash
KATZILLA_MAX_EXTERNAL_RESULTS=2
```

### `KATZILLA_FIELD_ALLOWLIST`

Comma-separated field list requested from Katzilla for token/cost optimization.

Default: `title,summary,source_url,published_at,tags`

```bash
KATZILLA_FIELD_ALLOWLIST=title,summary,source_url,published_at,tags
```

### `KATZILLA_TELEMETRY_ENABLED`

Enable JSONL telemetry capture for Katzilla calls.

Default: `true`

```bash
KATZILLA_TELEMETRY_ENABLED=true
```

### `KATZILLA_MAX_CALLS_PER_DAY`

Daily call budget for Katzilla external evidence retrieval.

Default: `50`

```bash
KATZILLA_MAX_CALLS_PER_DAY=50
```

### `KATZILLA_MAX_UNCERTAINTY_PER_DAY`

Daily uncertainty budget for Katzilla retrieval (sum of per-call average uncertainty).

Default: `20.0`

```bash
KATZILLA_MAX_UNCERTAINTY_PER_DAY=20.0
```

---

## spaCy NLP Configuration

### `SPACY_MODEL`

Primary spaCy model name to load for NER, semantic similarity, sentiment analysis, and article summarization.

**Default:** `en_core_web_md`

```bash
SPACY_MODEL=en_core_web_md
```

### `SPACY_MODELS` / `SPACY_LANGUAGE_PACKS`

Comma-separated list of spaCy language models for English, Japanese, and Spanish. Routing uses Japanese script detection, offline Spanish language detection, or an explicit language tag.

**Default:** unset (the primary `SPACY_MODEL`); `.env.example` lists all three models.

For Japanese, `ja_core_news_md` is the recommended balanced model. Set `ja_core_news_sm` instead when disk or memory is constrained, or explicitly select `ja_core_news_lg` when its larger resource requirement is acceptable. The loader only uses models explicitly listed in this variable; it does not probe optional Japanese variants and therefore does not emit missing-model warnings for them.

```bash
SPACY_MODELS=en_core_web_md,ja_core_news_md,es_core_news_md
```

Listing a model here does not install it. Install `es_core_news_md` for Spanish; Japanese additionally requires the `spacy[ja]` extra for SudachiPy — see [setup.md](setup.md#prerequisites) and [docker-deployment.md](docker-deployment.md#spacy-language-models-in-the-image). A missing or unconfigured Spanish model causes a warning and fallback to the primary pipeline, degrading Spanish extraction.

For what each model actually contributes to extraction, and the known Japanese-language limitations, see [spacy-extraction.md](spacy-extraction.md).

---

## Model2Vec Classification

### `MODEL2VEC_ENABLED`

Enable static embedding-based text classification for articles and posts.

**Default:** `true`

**Note:** Requires `pip install model2vec`

```bash
MODEL2VEC_ENABLED=true
```

### `CURATE_CLASSIFY`

Auto-classify articles on every `--curate` run, equivalent to always passing `--classify` flag.

**Default:** `false`

```bash
CURATE_CLASSIFY=false
```

---

## SSI Focus Weights

Control the distribution of content across LinkedIn's four SSI pillars. **Values should sum to 100.**

### `SSI_FOCUS_ESTABLISH_BRAND`

Weight for "Establish your professional brand" pillar (completeness of profile, consistency of posting, saves/shares).

**Default:** `25`

```bash
SSI_FOCUS_ESTABLISH_BRAND=25
```

### `SSI_FOCUS_FIND_RIGHT_PEOPLE`

Weight for "Find the right people" pillar (profile searches, connection acceptance rate, right-audience reach).

**Default:** `25`

```bash
SSI_FOCUS_FIND_RIGHT_PEOPLE=25
```

### `SSI_FOCUS_ENGAGE_WITH_INSIGHTS`

Weight for "Engage with insights" pillar (shares, comments, reactions on industry content, thought leadership).

**Default:** `25`

```bash
SSI_FOCUS_ENGAGE_WITH_INSIGHTS=25
```

### `SSI_FOCUS_BUILD_RELATIONSHIPS`

Weight for "Build relationships" pillar (connection growth, message response rate, relationship depth).

**Default:** `25`

```bash
SSI_FOCUS_BUILD_RELATIONSHIPS=25
```

**Example: Boost a lagging pillar**

If your "Engage with insights" score is low, increase its weight:

```bash
SSI_FOCUS_ESTABLISH_BRAND=20
SSI_FOCUS_FIND_RIGHT_PEOPLE=20
SSI_FOCUS_ENGAGE_WITH_INSIGHTS=40  # Boosted
SSI_FOCUS_BUILD_RELATIONSHIPS=20
```

---

## Voice / Text-to-Speech (Wyoming Piper)

### `CONSOLE_USE_VOICE`

Enable Wyoming Piper TTS voice output in console mode. Voice output is **in addition to** text output, not replacing it.

**Default:** `false`

**Note:** Requires PulseAudio passthrough in Docker. Use `bash run.sh` to automatically configure audio.

```bash
CONSOLE_USE_VOICE=true
```

### `WYOMING_PIPER_HOST`

Wyoming Piper TTS server hostname.

**Default (Docker):** `piper`

**Default (local dev):** `localhost`

```bash
# Docker
WYOMING_PIPER_HOST=piper

# Local development
WYOMING_PIPER_HOST=localhost
```

### `WYOMING_PIPER_PORT`

Wyoming Piper TTS server port.

**Default:** `10200`

```bash
WYOMING_PIPER_PORT=10200
```

### `CONSOLE_VOICE_SPEAKER`

Speaker ID for multi-speaker voice models. Required for voices like `en_US-libritts_r-medium`.

**Example:** `896` for `en_US-libritts_r-medium`

```bash
CONSOLE_VOICE_SPEAKER=896
```

### `HOST_UID` and `PULSE_RUNTIME_DIR`

Set automatically by `run.sh` for PulseAudio passthrough. Do not set manually.

```bash
# Set automatically by run.sh
HOST_UID=1000
PULSE_RUNTIME_DIR=/run/user/1000/pulse
```

---

## Image Generation (FLUX.1-schnell)

### `CIVITAI_API_KEY` (required for full profile)

Civitai API key for downloading FLUX GGUF model weights. Get your key from [Civitai](https://civitai.com/).

```bash
CIVITAI_API_KEY=your_civitai_key_here
```

### `FLUX_MODEL_PATH`

Path to FLUX local model assets inside the container.

- Supports either a model directory (recommended) or a direct `.gguf` file path.
- Runtime now loads in strict offline mode and will not download configs from Hugging Face.

**Default:** `/app/models/flux`

```bash
FLUX_MODEL_PATH=/app/models/flux
```

### `FLUX_DIFFUSERS_CONFIG_DIR`

Path to a local diffusers config directory used for offline FLUX loading.

Required files:

- `model_index.json`
- `transformer/config.json`

**Default:** `/app/models/flux/diffusers_config`

```bash
FLUX_DIFFUSERS_CONFIG_DIR=/app/models/flux/diffusers_config
```

### `GENERATED_CONTENT_DIR`

Root directory where generated local artifacts are saved.

This is a system-wide local-first storage root for generated content
(YouTube scripts, Rei Toei outputs, and FLUX art-avatar image/story artifacts).

**Default:** `yt-vid-data` (relative to project root)

```bash
GENERATED_CONTENT_DIR=yt-vid-data
```

### `YOUTUBE_SCRIPTS_SUBDIR`

Subdirectory under `GENERATED_CONTENT_DIR` used for generated YouTube scripts.

**Default:** `youtube_scripts`

```bash
YOUTUBE_SCRIPTS_SUBDIR=youtube_scripts
```

### `REI_TOEI_SUBDIR`

Subdirectory under `GENERATED_CONTENT_DIR` used for Rei Toei generated artifacts.

**Default:** `rei_toei`

```bash
REI_TOEI_SUBDIR=rei_toei
```

---

## FLUX Capacitor Art Avatar

The `services/flux_capacitor` package orchestrates FLUX image generation with strict Ollama-first GPU sequencing. All variables below are optional — the feature is **disabled by default** (`FLUX_CAPACITOR_ENABLED=false`) so the core profile is unaffected.

### `FLUX_CAPACITOR_ENABLED`

Master switch. Set to `true` to enable art-avatar generation in the schedule, curate, and console (`/art`) flows.

**Default:** `false`

```bash
FLUX_CAPACITOR_ENABLED=true
```

### `FLUX_CAPACITOR_MINIMAL_MODE`

Skip FLUX rendering entirely and always return the text-only path. Useful for testing the integration wiring without GPU load.

**Default:** `false`

```bash
FLUX_CAPACITOR_MINIMAL_MODE=true
```

### `FLUX_CAPACITOR_STYLE_PRESET`

Active style preset name. Controls visual tone and composition language injected into the FLUX prompt.

**Default:** `corporate_minimal`

**Available presets:**

- `corporate_minimal` — Muted palette, shallow geometry, polished corporate-safe composition
- `sacred_geometry_light` — Subtle sacred geometry with soft light accents, still restrained
- `tech_dark` — Dark background, cyan/purple accent tones, grid-inspired tech aesthetic

```bash
FLUX_CAPACITOR_STYLE_PRESET=corporate_minimal
```

### `FLUX_CAPACITOR_STYLE_SYSTEM_PROMPT`

Custom style system prompt that appends to (or replaces) the active preset's suffix. Override to inject your own visual identity.

**Default:** `"Minimalist corporate-art hybrid aesthetic. Muted palette, shallow sacred-geometry hints, restrained symmetry. Polished but corporate-safe composition. No excessive saturation, no disturbing imagery."`

```bash
FLUX_CAPACITOR_STYLE_SYSTEM_PROMPT="Clean isometric tech illustration, monochrome with single blue accent"
```

### `FLUX_CAPACITOR_REALISM_HINT`

Optional photographic/realism phrase appended at the end of every FLUX prompt.

Leave **unset** (default) to let the active style preset drive the image direction — this is the recommended default because photographic language can conflict with corporate-minimal and illustration presets.

Set this only when you explicitly want photographic quality, for example for headshots or product shots.

**Default:** `` (empty — realism is off)

**Range:** Any short comma-separated directive string, for example:

- `photorealistic, studio lighting, high detail` — strong photographic push
- `highly detailed, soft diffuse lighting` — quality boost without full realism

Can also be set per-request as `style_overrides["realism_hint"]` in code without affecting the global default.

```bash
# Off by default — preset-driven art direction is primary
# FLUX_CAPACITOR_REALISM_HINT=photorealistic, studio lighting, high detail
```

### Style Clamp Variables

Hard limits enforced at render time — cannot be overridden by individual caller requests.

| Variable                               | Default | Range     | Description                                     |
| -------------------------------------- | ------- | --------- | ----------------------------------------------- |
| `FLUX_CAPACITOR_SATURATION_CAP`        | `0.55`  | `0.0–1.0` | Maximum colour saturation allowed in the prompt |
| `FLUX_CAPACITOR_GEOMETRY_DENSITY_CAP`  | `0.40`  | `0.0–1.0` | Maximum geometric complexity in the scene       |
| `FLUX_CAPACITOR_SURREAL_INTENSITY_CAP` | `0.30`  | `0.0–1.0` | Maximum surrealism / abstract distortion        |

```bash
FLUX_CAPACITOR_SATURATION_CAP=0.55
FLUX_CAPACITOR_GEOMETRY_DENSITY_CAP=0.40
FLUX_CAPACITOR_SURREAL_INTENSITY_CAP=0.30
```

### GPU Policy Variables

Control single-GPU sequencing on RTX 3060.

| Variable                                    | Default | Description                                                       |
| ------------------------------------------- | ------- | ----------------------------------------------------------------- |
| `FLUX_CAPACITOR_OLLAMA_FIRST`               | `true`  | Ollama jobs always take priority over FLUX jobs                   |
| `FLUX_CAPACITOR_FLUX_AFTER_OLLAMA`          | `true`  | FLUX rendering only starts after Ollama work drains               |
| `FLUX_CAPACITOR_MAX_CONCURRENT_GPU_JOBS`    | `1`     | Hard cap on simultaneous GPU jobs (FLUX + Ollama combined)        |
| `FLUX_CAPACITOR_QUEUE_WAIT_TIMEOUT_SECONDS` | `120`   | Seconds to wait for a free GPU slot before deferring to text-only |

```bash
FLUX_CAPACITOR_OLLAMA_FIRST=true
FLUX_CAPACITOR_FLUX_AFTER_OLLAMA=true
FLUX_CAPACITOR_MAX_CONCURRENT_GPU_JOBS=1
FLUX_CAPACITOR_QUEUE_WAIT_TIMEOUT_SECONDS=120
```

### Render Dimension Variables

| Variable                       | Default | Description                                                                                                 |
| ------------------------------ | ------- | ----------------------------------------------------------------------------------------------------------- |
| `FLUX_CAPACITOR_RENDER_WIDTH`  | `768`   | Output image width in pixels                                                                                |
| `FLUX_CAPACITOR_RENDER_HEIGHT` | `768`   | Output image height in pixels                                                                               |
| `FLUX_CAPACITOR_RENDER_STEPS`  | `4`     | Diffusion steps (higher = slower but sharper; 4 is schnell-optimal)                                         |
| `FLUX_MAX_SEQUENCE_LENGTH`     | `192`   | Max token sequence length for FLUX text encoding (lower reduces memory usage)                               |
| `FLUX_KEEP_PIPELINE_LOADED`    | `true`  | Keep FLUX pipeline loaded between requests (recommended for service mode to avoid per-request memory creep) |
| `FLUX_LOG_MEMORY`              | `false` | Log CUDA allocated/reserved/peak memory before and after FLUX inference                                     |

```bash
FLUX_CAPACITOR_RENDER_WIDTH=768
FLUX_CAPACITOR_RENDER_HEIGHT=768
FLUX_CAPACITOR_RENDER_STEPS=4
FLUX_MAX_SEQUENCE_LENGTH=192
FLUX_KEEP_PIPELINE_LOADED=true
FLUX_LOG_MEMORY=false
```

### Artifact Storage Variables

| Variable                        | Default          | Description                                                                   |
| ------------------------------- | ---------------- | ----------------------------------------------------------------------------- |
| `FLUX_CAPACITOR_SUBDIR`         | `flux_capacitor` | Subdirectory under `GENERATED_CONTENT_DIR` for art-avatar images and metadata |
| `FLUX_CAPACITOR_STORIES_SUBDIR` | `stories`        | Subdirectory under `FLUX_CAPACITOR_SUBDIR` for story text artifacts           |

```bash
FLUX_CAPACITOR_SUBDIR=flux_capacitor
FLUX_CAPACITOR_STORIES_SUBDIR=stories
```

**Generated artifact layout:**

```
yt-vid-data/
  flux_capacitor/
    20260625_143000_linkedin_abc12345_req-id-fragment.png
    20260625_143000_linkedin_abc12345_req-id-fragment.json   ← image metadata
    stories/
      20260625_143000_linkedin_abc12345_req-id-fragment.txt  ← story text
      20260625_143000_linkedin_abc12345_req-id-fragment_meta.json
```

---

## Rei Toei Music Generation

### `REI_TOEI_LOG_PROMPTS`

Set to `true` to append the full system and user instructions and requested
output format for Rei's Suno
song concept, lyric drafts and retries, targeted repairs, Patois revoicing, and
Japanese hook translation to
`<GENERATED_CONTENT_DIR>/<REI_TOEI_SUBDIR>/rei_ollama_prompts.log`
(default `yt-vid-data/rei_toei/rei_ollama_prompts.log`). The log is separate
from the finished Suno song artifact and does not change screen output. It also
records requests during `--rei-preview` and console song generation. The
default is `false`; Strudel requests are not included. The output format is
the requested format, which Ollama may disable with `OLLAMA_STRUCTURED_OUTPUT=false`.
The file is appended
across runs, may contain private context or lyrics, and should be handled
accordingly. New files are created with owner-only permissions. Delete it
when no longer needed. Write failures are reported as warnings and do not
stop generation.

### `REI_LYRIC_LANGUAGE`

Controls the language policy for Rei's generated lyrics.

**Default:** `bilingual`

**Options:**

- `bilingual` — Request English plus the language selected by `REI_BILINGUAL_LANGUAGE`.
- `trilingual` — Write English, Japanese, and Spanish in the same song.
- `japanese` — Request Japanese lyrics; the probability setting is ignored.
- `english` — Request English lyrics; the probability setting is ignored.

The selected mode and bilingual language are carried from the song concept into
targeted section, chant, and language repairs. Existing sections are preserved
when possible; malformed repair replies retry the repair rather than discarding
the draft. English-first Japanese and Patois repairs remain in English before
the separate translation or revoicing step. Exhausted Patois draft language-line
repairs fail instead of requesting a complete new song.

English/Spanish and trilingual drafts must have at least two distinct sung
lines in each selected language and stay near their targets. Sung chants count
toward language coverage and are checked for unexpected Japanese or Chinese
script in English/Spanish mode. The offline checks
skip ambiguous lines and cues and use a 20-percentage-point tolerance (or
one line for very short songs). A failed draft is retried up to five total
attempts; if none qualifies, no song is returned. Review the generated lyrics
for idiom and grammar.

```bash
REI_LYRIC_LANGUAGE=bilingual
```

### `REI_BILINGUAL_LANGUAGE`

In `bilingual` mode, this selects which language is sung alongside English:
`japanese` (default), `spanish`, or `patois` (Jamaican Patois). `japanese` and
`spanish` have no effect in trilingual or single-language mode. `patois`
is routed to `jungle_ragga` by default. `jungle_dnb` defaults to English/Japanese
(en/jp); Patois there requires the explicit `--rei-allow-patois-jungle-dnb` CLI flag
or `REI_ALLOW_PATOIS_JUNGLE_DNB=true`.

```bash
REI_BILINGUAL_LANGUAGE=spanish
```

### `REI_ALLOW_PATOIS_JUNGLE_DNB`

Explicitly enables Jamaican Patois on the `jungle_dnb` profile when the lyric
configuration is bilingual Patois. The default is `false`; `jungle_dnb` otherwise
uses English/Japanese. The CLI equivalent is `--rei-allow-patois-jungle-dnb`.
Patois remains the default language lane for `jungle_ragga`.

```bash
REI_ALLOW_PATOIS_JUNGLE_DNB=true
```

### `REI_JAPANESE_LYRIC_PROBABILITY`

Target share of Japanese sung lines in English/Japanese bilingual or trilingual mode,
not the probability of choosing a language for the whole song.

**Default:** `0.25` (25% target Japanese mix)

**Range:** `0.0` to `1.0`

For English/Japanese, `0.50` targets a roughly even bilingual song. In `translate`
mode, hook availability, the selection limit, and failed translations can
reduce the final ratio. Each translated line is inserted alongside its English
echo, so an English-only draft cannot exceed 50% Japanese sung lines at the
translation step.
At `0.0`, `translate` selects no hooks; `generate` still requires both
languages. Use `english` mode when requesting English-only lyrics.

```bash
REI_JAPANESE_LYRIC_PROBABILITY=0.25
```

### `REI_SPANISH_LYRIC_PROBABILITY`

Target share of Spanish sung lines (`0.0` to `1.0`, default `0.25`) in
English/Spanish bilingual and trilingual modes. Both modes are written
directly, without hook translation. In trilingual mode, the Japanese and
Spanish targets must sum to less than `1.0`; English takes the remainder.
Japanese lines receive Romaji cues, but their English sung echoes are not
guaranteed: each language is prompted to advance the story rather than repeat
the same hook.
A low or zero target does not turn off a language selected by the mode.

```bash
REI_LYRIC_LANGUAGE=trilingual
REI_JAPANESE_LYRIC_PROBABILITY=0.25
REI_SPANISH_LYRIC_PROBABILITY=0.25
```

### `REI_PATOIS_LYRIC_PROBABILITY`

Share of sung lines, including chants, rewritten in Jamaican Patois when `REI_BILINGUAL_LANGUAGE=patois` (finite `0.0` to `1.0`, default `0.25`).
Patois is enabled by default only for the `jungle_ragga` profile; `jungle_dnb`
requires `--rei-allow-patois-jungle-dnb` (or `REI_ALLOW_PATOIS_JUNGLE_DNB=true`).
An English draft is written first; this share of its sung lines is rounded to a
line count and revoiced, and the rest stay English. `0.0` keeps the song in
English and `1.0` revoices every eligible sung line. Approved ragga sound-system
ad-libs in parentheses stay unchanged and do not count toward the share. Invalid values fail when Patois is
selected; other modes ignore this setting. See [Patois configuration and line
allocation](features/rei-toei/patois.md).

```bash
REI_LYRIC_LANGUAGE=bilingual
REI_BILINGUAL_LANGUAGE=patois
REI_PATOIS_LYRIC_PROBABILITY=0.25
# Optional explicit jungle_dnb override: --rei-allow-patois-jungle-dnb
```

### `REI_BILINGUAL_STRATEGY`

How English/Japanese bilingual songs are written. English/Spanish and
trilingual songs always use direct generation.

**Default:** `translate`

**Options:**

- `translate` — The structured pipeline writes the song in English, then
  chooses hooks toward the target and translates them in batches of 10 per
  Ollama call as numbered JSON. Valid Japanese lines are inserted above their
  English echoes, and assembly checks and backfills bracketed Romaji cues.
  Missing or rejected translations use offline Argos when available; lines
  that still fail stay English. An Ollama runtime error stops later Ollama
  batches while preserving earlier valid results. With a nonzero Japanese
  target, a song fails if no Japanese hook survives translation or no sung
  Japanese remains after formatting. Detected Spanish lines are repaired in
  place or cause failure after retries; language detection is not perfect.
  If the English draft is
  unusable after five total attempts, generation reports a failure without
  substituting canned lyrics or saving/submitting a song.
- `generate` — The model writes a bilingual draft directly. Language mix and
  language issues use targeted repairs within the five-attempt draft budget.
  Other checks can trigger retries; if validation ultimately fails, generation
  reports a failure without canned song, section, or Japanese rescue-hook replacements.

```bash
REI_BILINGUAL_STRATEGY=translate
```

### `REI_BILINGUAL_MAX_HOOK_LINES`

Hook-selection limit in structured `translate` mode. The number translated
depends on the ratio, eligible unique lines, and translation results. For a target
strictly between 0 and 1 and at least eight sung lines, the selector targets at
least two hooks even when this setting is 1. Lines are translated in batches
of up to 10 per Ollama call.

**Default:** `40`

### `REI_ARGOS_MODEL_DIR`

Directory of the unpacked Argos Translate `translate-en_ja` model used as the offline fallback. It runs with `ctranslate2` and `sentencepiece` only (no torch). Under both Docker profiles, `app` waits for the required `argos-init` service to reuse or download the model into `./models/argos/`; initialization failure prevents app startup. Outside Docker run `bash scripts/download-argos-en-ja.sh`. When the model is missing outside that startup path, Rei logs a hint and uses the Ollama translations alone.

**Default:** `models/argos/translate-en_ja`

> `--rei-generate`, a bare `/rei`, and `/rei` song requests share the
> structured composer, translation or ratio validation, and Suno assembly.
> A bare `/rei` has no explicit topic, so it picks from extracted themes like
> `--rei-generate` without `--rei-theme`. Without an explicit topic or
> extracted theme, the console chooses from Rei's metaphor library, or uses a
> general digital-creativity theme if the library is empty. A propagated
> generation error is reported rather than replaced by an unvalidated freeform
> song.
> General conversation does not write lyrics; a chat reply containing a lyric
> sheet is replaced by a structured song. Suno assembly forces ALL-CAPS only
> for `english` lyrics; `japanese`/`bilingual` lyrics preserve natural script
> and casing.

### `SUNO_API_KEY` (required for Suno integration)

Suno API key from [sunoapi.org](https://sunoapi.org/api-key) — a third-party proxy for Suno AI with a stable v1 REST interface.

**Note:** Suno API integration enables full music generation with vocal synthesis. Without this key, Rei Toei will only generate prompts (no actual audio).

```bash
SUNO_API_KEY=your_suno_api_key_here
```

### `SUNO_API_BASE_URL` (optional)

Base URL for the sunoapi.org proxy. Do **not** change this to `api.suno.ai` — that is a different provider and your sunoapi.org key will be rejected with a 503.

**Default:** `https://api.sunoapi.org`

```bash
SUNO_API_BASE_URL=https://api.sunoapi.org
```

### `SUNO_MODEL` (optional)

Model version passed to sunoapi.org. Current options include `V6`, `V6_WILD`, and `V6_MINI`; legacy model values may be retained by the proxy for backward compatibility. See [the SunoAPI generation docs](https://docs.sunoapi.org/suno-api/generate-music) for the current model list.

**Default:** `V6_MINI`

```bash
SUNO_MODEL=V6_MINI
```

### `REI_TOEI_USE_SAM_PERSONA`

Enable Rei Toei to access Sam's persona graph for project knowledge inspiration.

**Default:** `true`

When enabled, Rei can organically reference Sam's GitHub projects, skills, and company experience in song concepts and lyrics. This is **additive** to Rei's own persona graph, domain knowledge, and pattern library — she always uses her own knowledge files.

**When true:** The LLM receives Sam's project context as optional inspiration during song concept and lyric generation. Rei may naturally weave project references into metaphors if thematically relevant.

**When false:** Rei only uses her own knowledge sources (rei_toei_persona_graph.json, rei_toei_domain_knowledge.json, rei_toei_strudel_patterns.json).

```bash
# Enable Sam's persona graph for richer context
REI_TOEI_USE_SAM_PERSONA=true

# Disable to use only Rei's baseline knowledge
REI_TOEI_USE_SAM_PERSONA=false
```

## Strudel Music Generation

### `OLLAMA_HOST`

Ollama server URL for Strudel agent. Automatically overridden to `http://ollama:11434` in Docker.

**Default (local):** `http://localhost:11434`

**Docker:** `http://ollama:11434` (automatic override)

```bash
# Docker (override handled automatically)
OLLAMA_HOST=http://ollama:11434
```

### `STRUDEL_MCP_COMMAND`

Command used by the Strudel agent to launch the MCP server over stdio.

**Default (Docker recommended):** `bash /app/scripts/strudel_mcp_patched.sh`

The wrapper preloads the MCP package and patches a known upstream runtime issue where media resources are blocked by Playwright routing, which can cause silent playback.

**Alternative (upstream direct):** `npx -y @williamzujkowski/live-coding-music-mcp`

```bash
# Docker recommended
STRUDEL_MCP_COMMAND="bash /app/scripts/strudel_mcp_patched.sh"

# Upstream direct command (without local patch)
# STRUDEL_MCP_COMMAND="npx -y @williamzujkowski/live-coding-music-mcp"
```

### `STRUDEL_PLAYBACK_HOLD_SECONDS`

How long the MCP subprocess stays alive after `playback` is triggered, so audio has time to become audible before teardown.

**Default:** `8`

```bash
STRUDEL_PLAYBACK_HOLD_SECONDS=8
```

### `STRUDEL_SAFE_FALLBACK_PATTERN`

Safe Strudel code used when known runtime-invalid constructs are detected (for example `.wrap(...)`).

The runtime is strict about workshop-style syntax:

- Use `sound(...)` and `.sound(...)`
- Do not use legacy aliases `s(...)` or `.s(...)`

**Default:** `sound('bd*2,hh*3').gain(1).fast(1)`

```bash
STRUDEL_SAFE_FALLBACK_PATTERN="sound('bd*2,hh*3').gain(1).fast(1)"
```

Known-good smoke test pattern:

```bash
sound("bd*2,hh*3")
```

### `STRUDEL_SHOW_BROWSER_WINDOW`

When `true`, the MCP flow calls `browser_window` with `action=show` after `init` and before writing/playing a pattern. This helps establish first-run audio context gesture in some Linux/Playwright environments.

**Default:** `true`

```bash
STRUDEL_SHOW_BROWSER_WINDOW=true
```

### `STRUDEL_WRITE_AUTO_PLAY`

Controls whether `edit_pattern` includes `auto_play=true` when writing code.

**Default:** `true`

```bash
STRUDEL_WRITE_AUTO_PLAY=true
```

### `STRUDEL_CALL_PLAYBACK_AFTER_WRITE`

Controls whether the agent sends an additional `playback(action=play)` call after writing a pattern. In some sessions this can interrupt/toggle playback when `auto_play` is already enabled.

**Default:** `false`

```bash
STRUDEL_CALL_PLAYBACK_AFTER_WRITE=false
```

---

## Database Integration (PostgreSQL)

### `DATABASE_ENABLED`

Enable PostgreSQL dual-write mode. When `false`, system uses file-based storage (JSON/JSONL).

**Default:** `false`

```bash
DATABASE_ENABLED=true
```

### `POSTGRES_USER`

PostgreSQL database username.

**Default:** `ssi_booster`

```bash
POSTGRES_USER=ssi_booster
```

### `POSTGRES_PASSWORD` (required when DATABASE_ENABLED=true)

PostgreSQL database password. Use a strong password for production.

```bash
POSTGRES_PASSWORD=your_secure_password_here
```

### `POSTGRES_DB`

PostgreSQL database name.

**Default:** `linkedin_ssi_booster`

```bash
POSTGRES_DB=linkedin_ssi_booster
```

### `DATABASE_URL` (required when DATABASE_ENABLED=true)

Full PostgreSQL connection string. Must match the user/password/db settings above.

**Format:** `postgresql://user:password@host:port/database`

**Docker:** Use `postgres` as hostname

**Local:** Use `localhost` as hostname

```bash
# Docker
DATABASE_URL=postgresql://ssi_booster:your_password@postgres:5432/linkedin_ssi_booster

# Local development
DATABASE_URL=postgresql://ssi_booster:your_password@localhost:5432/linkedin_ssi_booster
```

---

## Persona Configuration

### `PERSONA_SYSTEM_PROMPT` (required)

Your persona system prompt. This is the foundation of your avatar's voice and grounding behavior.

**Example:**

```bash
PERSONA_SYSTEM_PROMPT="You are Sam, a senior software engineer specializing in AI/ML automation and backend systems. You have 10+ years of experience building production-grade applications in Java, Python, and cloud infrastructure."
```

See [docs/persona-and-avatar.md](persona-and-avatar.md) for persona design best practices.

---

## Console Grounding Keywords

### `CONSOLE_GROUNDING_TECH_KEYWORDS`

Comma-separated list of technical terms that trigger tech-tag grounding in console mode. Extend this list to include your project stack and domain vocabulary.

**Default:** Built-in keywords include `java`, `spring`, `python`, `fastapi`, `rag`, `llm`, `bm25`, `vector search`, `microservices`, etc.

```bash
CONSOLE_GROUNDING_TECH_KEYWORDS=spring ai,sentence transformers,pubsub+,fastmcp
```

### `CONSOLE_GROUNDING_TAG_EXPANSIONS`

Umbrella term expansions for broad queries. Format: `term:related1|related2|related3`

**Example:**

```bash
CONSOLE_GROUNDING_TAG_EXPANSIONS=java:spring|jms|oracle|weblogic,python:fastapi|scikit-learn
```

---

## Curator Keywords

### `CURATOR_KEYWORDS`

Comma-separated list of keywords for RSS article filtering during curation. Articles must match at least one keyword to be considered.

**Example:**

```bash
CURATOR_KEYWORDS=artificial intelligence,machine learning,llm,retrieval,rag,vector search,semantic search,prompt engineering,ai agent
```

### `CURATOR_RSS_FEEDS_EXTRA`

JSON array of `{"name": "...", "url": "..."}` objects that is **appended** to the active feed list (built-in defaults, or `CURATOR_RSS_FEEDS` when set). Duplicate URLs are skipped. Use this instead of `CURATOR_RSS_FEEDS` when you want to add sources without discarding the defaults.

### `CURATOR_KEYWORDS_EXTRA`

Comma-separated keywords **appended** to the active keyword list (case-insensitive dedup). Matching is substring-based on title and summary. Spanish AI terms are in the built-in defaults, but an explicit `CURATOR_KEYWORDS` replaces those defaults; append relevant Spanish terms here when using an override. Japanese sources similarly need Japanese keywords.

For Spanish sources, add trusted URLs with `CURATOR_RSS_FEEDS_EXTRA`, configure `es_core_news_md`, and run `python main.py --curate --learn`. No Spanish feeds are enabled by default.

#### Japanese (Shinjuku / Tokyo) music feed set

Adds Japanese-language music media so the `ja_core_news_md` spaCy pipeline gets exercised end-to-end (NER, similarity, fact extraction) during `--curate --learn`.

| Source                                | Feed URL                            | Focus                                    |
| ------------------------------------- | ----------------------------------- | ---------------------------------------- |
| Real Sound 音楽                       | `https://realsound.jp/music/feed`    | Broad JP music news, reviews, interviews |
| CINRA                                 | `https://www.cinra.net/feed`         | Music + culture, Tokyo scene coverage    |
| Spincoaster                           | `https://spincoaster.com/feed`       | Indie / new-release curation             |
| FNMNL                                 | `https://fnmnl.tv/feed`              | Tokyo hip-hop and club culture           |
| Arban                                 | `https://www.arban-mag.com/feed`     | Jazz — Shinjuku Pit Inn / live-house beat |
| block.fm                              | `https://block.fm/feed`              | Tokyo dance music and DJ culture         |
| Higher Frequency                      | `https://higher-frequency.com/feed`  | Club / DJ gear and electronic scene      |
| Qetic                                 | `https://qetic.jp/feed`              | Music, festivals, interviews             |

```bash
CURATOR_RSS_FEEDS_EXTRA=[{"name":"Real Sound 音楽","url":"https://realsound.jp/music/feed"},{"name":"CINRA","url":"https://www.cinra.net/feed"},{"name":"Spincoaster","url":"https://spincoaster.com/feed"},{"name":"FNMNL","url":"https://fnmnl.tv/feed"},{"name":"Arban (ジャズ / 新宿ピットイン)","url":"https://www.arban-mag.com/feed"},{"name":"block.fm","url":"https://block.fm/feed"},{"name":"Higher Frequency","url":"https://higher-frequency.com/feed"},{"name":"Qetic","url":"https://qetic.jp/feed"}]

CURATOR_KEYWORDS_EXTRA=新宿,歌舞伎町,ライブハウス,新宿LOFT,ピットイン,クラブ,DJ,音楽,ライブ,フェス,テクノ,ハウス,ジャズ,アルバム,リリース,レーベル,シンセ,サウンド,生成AI,音楽AI
```

Make sure `SPACY_MODELS` includes `ja_core_news_md` so Japanese text is parsed with the Japanese pipeline rather than the English one.

---

## Curation dedup cache

### `IDEAS_CACHE_PATH`

Path to the published-ideas dedup cache file. Titles of articles already pushed to Buffer are stored here so the same article is never generated twice.

**Default:** `data/published_ideas_cache.json`

The default lives inside `data/`, which is bind-mounted into the Docker container (`./data:/app/data`). This means the cache persists correctly across `docker compose run --rm` invocations. If you change this path, make sure it resolves to a directory that is also mounted.

```bash
IDEAS_CACHE_PATH=data/published_ideas_cache.json
```

### `IDEAS_CACHE_TTL_DAYS`

Number of days before a cache entry is considered expired and pruned. Pruning happens automatically on each write so the cache never grows unboundedly and old articles can re-enter the pool after the TTL lapses.

**Default:** `30`

```bash
IDEAS_CACHE_TTL_DAYS=30
```

---

## Curation Performance

### `CURATOR_RSS_FETCH_WORKERS`

Maximum parallel workers used to fetch RSS feeds during curation. Capped at the number of configured feeds.

**Default:** `8`

```bash
CURATOR_RSS_FETCH_WORKERS=8
```

### `CURATOR_ARTICLE_FETCH_WORKERS`

Maximum parallel workers used to fetch full article bodies for keyword-matched entries. Capped at the number of articles to fetch.

**Default:** `4`

```bash
CURATOR_ARTICLE_FETCH_WORKERS=4
```

---

## Scheduling

### `SCHEDULER_POSTING_SLOTS`

Explicit weekly posting slots as a comma-separated list of `day@HH:MM` entries. When set, live non-YouTube `--schedule` runs cap the number of scheduled posts to the slot count. When unset or blank, no cap is applied and the content calendar defines the full week volume. Entries missing the `@` separator disable the cap with a warning.

**Default:** unset (no cap)

```bash
SCHEDULER_POSTING_SLOTS=monday@09:00,wednesday@12:30,friday@15:00
```

### `CONTENT_CALENDAR_PATH`

Path to a per-client JSON content calendar used by `--schedule`. When unset, `--schedule` falls back to the local `content_calendar.py` module. See [multi-client-runbook.md](multi-client-runbook.md) for the JSON shape.

**Default:** unset (uses `content_calendar.py`)

```bash
CONTENT_CALENDAR_PATH=data/client-acme/content_calendar.json
```

---

## Complete Example `.env` File

```bash
# Buffer API
BUFFER_API_KEY=your_buffer_api_key_here

# Ollama LLM
OLLAMA_MODEL=gemma4:e4b
OLLAMA_MODEL_FALLBACK=qwen3.5:9b
OLLAMA_BASE_URL=http://localhost:11434  # Override to http://ollama:11434 in Docker
OLLAMA_NUM_CTX=32768

# Truth Gate Thresholds
TRUTH_GATE_BM25_THRESHOLD=1.0
TRUTH_GATE_SPACY_SIM_FLOOR=0.10
TRUTH_GATE_FACT_SIM_FLOOR=0.05
TRUTH_GRADIENT_FLAG_THRESHOLD=0.35

# Continual Learning
EXTRACTED_CONTEXT_LIMIT=10
EXTRACTED_EVIDENCE_COUNT=2
TOPIC_SIGNAL_WINDOW=50

# Avatar Intelligence
AVATAR_CONFIDENCE_POLICY=balanced
AVATAR_LEARNING_ENABLED=true
AVATAR_MAX_MEMORY_ITEMS=200

# Model2Vec Classification
MODEL2VEC_ENABLED=true
CURATE_CLASSIFY=false

# SSI Focus Weights (sum to 100)
SSI_FOCUS_ESTABLISH_BRAND=25
SSI_FOCUS_FIND_RIGHT_PEOPLE=25
SSI_FOCUS_ENGAGE_WITH_INSIGHTS=25
SSI_FOCUS_BUILD_RELATIONSHIPS=25

# Voice / TTS (Docker only)
CONSOLE_USE_VOICE=true
WYOMING_PIPER_HOST=piper
WYOMING_PIPER_PORT=10200
CONSOLE_VOICE_SPEAKER=896

# Image Generation (FLUX.1-schnell + Art Avatar)
CIVITAI_API_KEY=your_civitai_key_here
FLUX_MODEL_PATH=/app/models/flux
FLUX_DIFFUSERS_CONFIG_DIR=/app/models/flux/diffusers_config
GENERATED_CONTENT_DIR=/app/yt-vid-data
YOUTUBE_SCRIPTS_SUBDIR=youtube_scripts
REI_TOEI_SUBDIR=rei_toei

# FLUX Capacitor Art Avatar (optional — disabled by default)
FLUX_CAPACITOR_ENABLED=false
FLUX_CAPACITOR_STYLE_PRESET=corporate_minimal
FLUX_CAPACITOR_SATURATION_CAP=0.55
FLUX_CAPACITOR_GEOMETRY_DENSITY_CAP=0.40
FLUX_CAPACITOR_SURREAL_INTENSITY_CAP=0.30
FLUX_CAPACITOR_OLLAMA_FIRST=true
FLUX_CAPACITOR_FLUX_AFTER_OLLAMA=true
FLUX_CAPACITOR_MAX_CONCURRENT_GPU_JOBS=1
FLUX_CAPACITOR_QUEUE_WAIT_TIMEOUT_SECONDS=120
FLUX_CAPACITOR_RENDER_WIDTH=768
FLUX_CAPACITOR_RENDER_HEIGHT=768
FLUX_CAPACITOR_RENDER_STEPS=4
FLUX_CAPACITOR_SUBDIR=flux_capacitor
FLUX_CAPACITOR_STORIES_SUBDIR=stories

# Strudel Music Generation (Docker)
OLLAMA_HOST=http://ollama:11434
STRUDEL_MCP_COMMAND="bash /app/scripts/strudel_mcp_patched.sh"

# Database Integration (optional)
DATABASE_ENABLED=false
POSTGRES_USER=ssi_booster
POSTGRES_PASSWORD=your_secure_password_here
POSTGRES_DB=linkedin_ssi_booster
DATABASE_URL=postgresql://ssi_booster:your_password@postgres:5432/linkedin_ssi_booster

# Persona
PERSONA_SYSTEM_PROMPT="You are Sam, a senior software engineer..."
```

---

## Troubleshooting

### Docker URL Overrides Not Working

**Problem:** Services can't connect to Ollama or other services in Docker.

**Solution:** Ensure you're using service names from `docker-compose.yml` where applicable (e.g., `ollama`, `piper`) and that `STRUDEL_MCP_COMMAND` is valid in the runtime image.

### Voice Output Silent

**Problem:** `CONSOLE_USE_VOICE=true` but no audio in Docker.

**Solution:** Use `bash run.sh --profile core up -d` instead of `docker compose` directly. `run.sh` exports `USER_UID` and mounts the PulseAudio socket.

### Truth Gate Too Strict/Permissive

**Problem:** Too many sentences removed OR weak claims passing through.

**Solution:** Adjust threshold env vars incrementally:

- Lower `TRUTH_GATE_BM25_THRESHOLD` to be more permissive
- Raise `TRUTH_GRADIENT_FLAG_THRESHOLD` to be stricter
- Lower `TRUTH_GATE_SPACY_SIM_FLOOR` to allow more paraphrasing

### Database Connection Failed

**Problem:** `DATABASE_ENABLED=true` but connection fails.

**Solution:**

1. Verify PostgreSQL container is running: `docker ps | grep postgres`
2. Check `DATABASE_URL` matches your credentials
3. Test connection: `docker exec -it ssi_booster_postgres psql -U ssi_booster -d linkedin_ssi_booster -c '\dt'`

---

## See Also

- [Setup Guide](setup.md) — Full environment setup walkthrough
- [Docker & Deployment](docker-deployment.md) — Docker Compose configuration and profiles
- [Usage Guide](usage-schedule-curate-console.md) — CLI commands and workflows
