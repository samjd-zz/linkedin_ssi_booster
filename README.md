<p align="center">
  <img src="media/favicons/logo1.png" alt="LinkedIn SSI Booster Logo" width="150">
</p>

# SSI Booster - 🦄 - POWERED - 💪 - by Buffer.com!

<details>
<summary>🇯🇵 <b>日本語の概要はこちら (Click to expand Japanese summary)</b></summary>

### 🗾 概要 (Overview)

**LinkedIn SSI Booster** は、ペルソナの知識とRSS記事をもとに投稿案を作り、Bufferでレビューや予約投稿を行うツールです。ブランド構築、適切な相手の発見、知見を通じた交流、関係づくりというSSIの4指標を支援します。

- **ハイブリッド検索と根拠検証** — BM25、Model2Vec、NetworkXで根拠を検索し、Truth GateがspaCyやDerivative of Truth（DoT）を使って、裏付けのない主張を除きます。
- **ペルソナと公開結果からの学習** — ペルソナグラフ、ドメイン知識、記事から得た事実、ナラティブメモリを生成に活用します。公開結果を次の候補選びに反映し、`--avatar-explain` や `--dot-report` で判断の根拠を確認できます。
- **レビューと公開の振り分け** — 信頼度ポリシーに従って、投稿の予約、Buffer Ideasでのレビュー、公開の見送りを判断します。
- **ローカル実行** — Ollamaで文章や歌詞を生成します。Piperでの読み上げ、FLUX.1での画像生成、PostgreSQLへの二重書き込みも利用できます。

### 🌍 日本語とスペイン語のNLP・継続学習

- **原文から学習** — spaCyは `SPACY_MODELS` に設定した英語の `en_core_web_md`、日本語の `ja_core_news_md`（SudachiPy）、スペイン語の `es_core_news_md` を自動で使い分けます。日本語では文分割、固有表現・名詞句の抽出、原形を使ったBM25検索にも対応します。
- **RSSの設定** — `CURATOR_RSS_FEEDS` でフィード一覧を置き換えられます。既存の一覧に追加するなら `CURATOR_RSS_FEEDS_EXTRA`、キーワードの追加には `CURATOR_KEYWORDS_EXTRA` を使います。`python main.py --curate --learn` は投稿せず、抽出・重複排除した事実と出典URLを `data/avatar/extracted_knowledge.json` に保存します。
- **抽出の注意点** — 短い文や判定が難しい文は英語モデルに回ることがあり、サイトのメニューなどが抽出結果に残る場合もあります。詳細は [spaCyの言語判定と抽出](docs/spacy-extraction.md#language-routing) を参照してください。

### 📚 Samの日本語学習 (Japanese Learning Curriculum)

Samは日本語の知識パックを統合し、**ローマ字 → ひらがな → カタカナ → 漢字の構造と読み → 実用漢字200**の順に学習を支援します。文法、助詞、活用、モーラやピッチアクセントも扱い、読解と産出を分けて想起練習や間隔反復に活用します。漢字の読み・意味・用例は知識パックを参照し、読みの補助には `pykakasi` のヘボン式ローマ字を使います。必要に応じて辞書で確認してください。FLUX Capacitorを有効にすれば、`/art [topic]` や `draw`、`render` で書道や字形の視覚教材も作れます。

### 🎶 音楽アバター Rei Toei（東江麗）

- **多言語の歌詞** — 英語・日本語の単独モードに加え、英語＋日本語、英語＋スペイン語、3言語混合に対応します。英語＋スペイン語は `REI_LYRIC_LANGUAGE=bilingual` と `REI_BILINGUAL_LANGUAGE=spanish`、3言語混合は `REI_LYRIC_LANGUAGE=trilingual` を指定します。
- **言語の配分と発音** — `REI_SPANISH_LYRIC_PROBABILITY` でスペイン語の歌詞行の目安を設定でき、整形後にも各言語の有無と配分を検証します。スペイン語のアクセント記号を残し、日本語の歌詞には角括弧付きのローマ字読みを添えます。英語＋日本語は、既定では英語の下書きから選んだフックを日本語に訳します。
- **作曲とプレビュー** — ウィリアム・ギブスンの小説『アイドル（Idoru）』に着想を得たReiは、スタイルに応じたSuno向けの楽曲プロンプトやStrudel用のパターンを作ります。CLIとコンソールで同じ歌詞生成処理を使い、`python main.py --rei-generate --rei-preview` で楽曲を保存・送信せずに歌詞を確認できます。

[セットアップ](docs/setup.md) · [歌詞の言語設定](docs/environment-variables.md#rei_lyric_language) · [LinkedIn](https://linkedin.com/in/shawn-jackson-dyck-52aa74358/) · [Reiの楽曲（Suno）](https://suno.com/@samjd42)

</details>

<details>
<summary>🇪🇸 <b>Resumen en español (Click to expand Spanish summary)</b></summary>

### 🧭 Qué hace LinkedIn SSI Booster

**LinkedIn SSI Booster** prepara publicaciones a partir del conocimiento de tu avatar y de artículos RSS. Usa Buffer para revisar o programar el contenido y ayudarte a trabajar los cuatro componentes del SSI: marca profesional, búsqueda de las personas adecuadas, interacción con contenido relevante y desarrollo de relaciones.

- **Búsqueda y verificación** — combina BM25, Model2Vec y NetworkX para recuperar evidencia. El filtro Truth Gate usa spaCy y el sistema de puntuación Derivative of Truth (DoT) para descartar afirmaciones sin respaldo. `--avatar-explain` muestra la evidencia seleccionada y `--dot-report` detalla la puntuación.
- **Control editorial** — según la confianza del borrador, el sistema puede programarlo, enviarlo a Buffer Ideas para revisión o bloquearlo. Los resultados de publicación ayudan a seleccionar futuros artículos.
- **Ejecución local** — Ollama genera texto y letras; Piper lee en voz alta y FLUX.1 genera imágenes. PostgreSQL es opcional: permite guardar datos también en la base de datos sin sustituir el almacenamiento en archivos.

### 📰 Aprendizaje continuo en español

- **Artículos en su idioma original** — spaCy elige entre los modelos configurados en `SPACY_MODELS`: `en_core_web_md` (inglés), `ja_core_news_md` (japonés) y `es_core_news_md` (español). El avatar aprende de las fuentes en español sin traducirlas.
- **Cómo activarlo** — instala `es_core_news_md` si ejecutas el proyecto fuera de Docker, inclúyelo en `SPACY_MODELS` y añade tus canales con `CURATOR_RSS_FEEDS_EXTRA`. No se activan fuentes en español por defecto. Puedes añadir palabras clave con `CURATOR_KEYWORDS_EXTRA`, por ejemplo `inteligencia artificial,aprendizaje automático`.
- **Aprender sin publicar** — `python main.py --curate --learn` guarda los datos extraídos y sus URL de origen en `data/avatar/extracted_knowledge.json`. Los textos breves o ambiguos pueden procesarse con el modelo inglés; conviene revisar lo que se extrae de fuentes nuevas. Consulta [el aprendizaje a partir de fuentes en español](#learning-from-spanish-sources).

### 🎶 Rei Toei: letras y música

- **Canciones bilingües o trilingües** — para inglés y español, usa `REI_LYRIC_LANGUAGE=bilingual` y `REI_BILINGUAL_LANGUAGE=spanish`. Para inglés, japonés y español en una canción, usa `REI_LYRIC_LANGUAGE=trilingual`. El modo predeterminado es inglés y japonés.
- **Proporción configurable** — `REI_SPANISH_LYRIC_PROBABILITY` indica la proporción aproximada de versos cantados en español en ambos modos. El sistema comprueba la presencia y el equilibrio de los idiomas, conserva las tildes y añade lecturas en rōmaji entre corchetes a los versos japoneses.
- **Vista previa local** — Rei prepara letras y estilos para Suno y patrones para Strudel. Los perfiles musicales orientan la estructura y el tempo inicial. Ejecuta `python main.py --rei-generate --rei-preview` para revisar una letra sin guardar la canción ni enviarla a Suno.

[Guía de instalación](docs/setup.md) · [Configuración de idiomas](docs/environment-variables.md#rei_lyric_language) · [Canciones de Rei en Suno](https://suno.com/@samjd42)

</details>

> **⚙️ Project Status:** Stable and actively maintained. Core features are production-ready, with ongoing refinement in image styling, music workflows, and research integrations. See [ROADMAP.md](ROADMAP.md) for longer-term directions.

##### <u>— Persona-Grounded Truth-Gated Adaptive-Continual-Learning Hybrid-RAG Multi-Avatar Content-Creation platform with Domain-Knowledge-Graph. Not your average [llm-wiki · GitHub](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f) 🤪

<p align="center">
  <a href="CHANGELOG.md"><img src="media/version-badge.svg" alt="Version beta-v0.0.4.5"></a>
  <a href="https://developer.nvidia.com/cuda-toolkit"><img src="https://img.shields.io/badge/CUDA-13.2.0-76B900.svg?logo=nvidia" alt="CUDA 13.2.0"></a>
  <a href="QUICKSTART.md#windows-wsl-2-nvidia-first-install"><img src="https://img.shields.io/badge/NVIDIA-WSL2%20%2F%20Docker-76B900.svg?logo=nvidia&logoColor=white" alt="NVIDIA GPU with Windows WSL 2 and Docker setup"></a>
  <a href="docs/amd-linux-quickstart.md"><img src="media/amd-radeon-vulkan.svg" alt="AMD Radeon Vulkan support on Linux"></a>
  <a href="docs/docker-deployment.md#auto-detection-recommended-runsh"><img src="https://img.shields.io/badge/Intel-iGPU%20%2F%20WSL2-0071C5.svg?logo=intel&logoColor=white" alt="Intel iGPU and WSL2 support"></a>
  <a href="https://spacy.io/"><img src="https://img.shields.io/badge/spaCy-NLP-09A3D5.svg?logo=spacy&logoColor=white" alt="spaCy"></a>
</p>

<p align="center">
  <a href="https://buffer.com/"><img src="https://img.shields.io/badge/Buffer-API-0EA5E9.svg?logo=buffer&logoColor=white" alt="Buffer API"></a>
  <a href="https://buffer.com/"><img src="https://img.shields.io/badge/Buffer-MCP-14B8A6.svg?logo=buffer&logoColor=white" alt="Buffer MCP"></a>
  <a href="https://github.com/williamzujkowski/live-coding-music-mcp"><img src="https://img.shields.io/badge/Strudel-MCP-7C3AED.svg" alt="Strudel MCP"></a>
  <a href="https://suno.com/"><img src="https://img.shields.io/badge/Suno-AI%20Music-0F172A.svg" alt="Suno"></a>
  <a href="https://github.com/black-forest-labs/flux"><img src="https://img.shields.io/badge/FLUX.1-Image%20Gen-E85D75.svg" alt="FLUX.1"></a>
  <a href="https://katzilla.dev/"><img src="https://img.shields.io/badge/Katzilla.dev-USGov%20Data-0057B8.svg" alt="Katzilla.dev"></a>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-2563EB.svg" alt="License MIT"></a>
  <a href="docs/testing-and-dev.md"><img src="https://img.shields.io/badge/tests-2480%20passed%20%7C%202%20deselected-16A34A.svg" alt="Tests: 2480 passed, 0 failed, 2 live API tests deselected"></a>
  <a href="docs/testing-and-dev.md"><img src="https://img.shields.io/badge/coverage-80%25-green.svg" alt="Source statement coverage: 80% (13805 of 17203 statements), measured December 24, 2026"></a>
</p>

<p align="center">
  <a href="https://lounge.ai/@samjd-zz"><img src="https://lounge.ai/api/badge/samjd-zz" alt="Shawn Jackson Dyck on AI Lounge" height="28"></a>
</p>

<img src="media/favicons/2-score-ring_256x256.png" alt="SSI Score Ring" width="80" align="right">
<img src="media/favicons/2-score-ring_256x256.png" alt="SSI Score Ring" width="80" align="left">

**SSI Booster** is more than a prompt wrapper. It is an adaptive, continual-learning automation system for content, curation, and persona growth. It combines spaCy NLP, a persona graph, BM25 retrieval, a truth gate, confidence scoring, a NetworkX knowledge graph, and local memory to generate, curate, rank, and route posts.

Sign up for Buffer with my partner link — http://join.buffer.com/samjd42 — to schedule, publish, and analyze your social posts in one place while supporting this project.

---

## 🧠 Intelligence Stack

##### Why this is smarter than "AI writes posts"

- 🧠 **Advanced multi-language NLP with spaCy** — theme/claim extraction, semantic similarity, and offline routing for English `en_core_web_md`, Japanese `ja_core_news_md` (SudachiPy), and Spanish `es_core_news_md`. Configured Japanese and Spanish RSS sources can teach the avatar directly from native-language articles. See [docs/spacy-extraction.md](docs/spacy-extraction.md) and [docs/knowledge-extraction-improvement.md](docs/knowledge-extraction-improvement.md).
- ⚡ **Model2Vec semantic intelligence** — ultra-fast local embeddings (`minishlab/potion-base-8M`) support article categorisation, query-to-fact semantic reranking, category alignment checks, and truth-gate fallback similarity. Strong semantic matches can rescue valid paraphrases that lexical BM25 or spaCy checks would otherwise under-score, without API or GPU requirements.
- 🇯🇵 **Japanese language intelligence** — Rei combines SudachiPy's contextual readings with pykakasi's Hepburn conversion to check learner cues and add Romaji to every Japanese line, keeping verb endings joined (`sareru`, `hikatte`). Unreadable characters trigger a warning; generated Japanese and translations still need review.
- **Japanese proper names** — Known Latin names embedded in Japanese lyrics, such as `Fraser`, are converted using Rei's Japanese glossary before Romaji is generated. Unknown names remain in both the lyric and its reading rather than being dropped; their pronunciation still needs review.
- 🌍 **Multilingual songwriting** — Rei can compose in English/Japanese, English/Spanish, English/Jamaican Patois for jungle/DnB or ragga jungle, or English/Japanese/Spanish. Configurable sung-line targets and final formatted-song validation guide the mix; review generated lines for natural phrasing.
- 🈶 **Domain-backed Kanji teaching** — when Sam is asked to teach Kanji, he combines the loaded domain knowledge with pykakasi Hepburn readings, meanings, and source notes in the LLM grounding context instead of relying on generic language-model knowledge.
- 🎨 **Multimodal teaching with FLUX Capacitor** — Sam lessons stay text-first by default, then hand the grounded reply to FLUX.1 for a visual when the request includes `draw`/`render` or when `/art [topic]` is used. Enable with `FLUX_CAPACITOR_ENABLED=true` for the full Kanji-to-visual learning loop.
- 🧬 **Persona-grounded generation** — every post uses facts, projects, and outcomes from your private persona graph and domain knowledge packs — not a bio blurb.
- 🧠 **Avatar intelligence and continuity** — confidence scoring, moderation learning, narrative memory, explainability reports, and policy routing turn the persona into a learning digital representative rather than a static prompt.
- 🕸️ **Hybrid RAG + agent pipeline** — BM25 retrieval, Model2Vec semantic similarity, graph proximity, claim support, deterministic validation, and multi-step orchestration work together for high factuality and variety.
- 🛰️ **Katzilla evidence intelligence** — optional access to cited government datasets through a bounded `/katzilla` console route, with source URLs, retrieval timestamps, licenses, hashes, credibility tiers, and daily budget controls.
- 🗄️ **Local-first data durability** — optional PostgreSQL dual-write across 17 tables adds queryable persistence and migration tooling while preserving JSON/JSONL storage as a non-breaking rollback path.
- 🔄 **Curation learning loop** — Beta-smoothed acceptance priors per source/topic/SSI component; the system learns from what you actually publish.
- 🛡️ **Truth gate** — four-layer post-generation filter: BM25 evidence scoring → Derivative of Truth gradient → spaCy semantic similarity floor with Model2Vec fallback → spaCy NER org-name validation. Removes unsupported claims while preserving semantically grounded paraphrases before anything reaches Buffer. See [docs/derivative-of-truth.md](docs/derivative-of-truth.md).
- 🎯 **Confidence scoring & policy routing** — grounding, novelty, and repetition score routes each post to `post`, `idea`, or `block`.
- 📐 **DoT + Probabilistic Logic Networks** — probabilistic logic scoring with truth trajectory tracking (`dT/dt`) and dual-mode comparison. Use `--dot-report` for full gradient and evidence breakdowns.
- 🧠 **Memory & repetition penalty** — recent themes and claims penalised to keep your feed fresh.
- 🔍 **Explainability** — `--avatar-explain`, `--avatar-learn-report`, and `--dot-report` give full visibility into grounding, learning, and truth scoring.
- 🏠 **No cloud AI keys required** — all generation runs locally via Ollama.
- 💻 **Laptop-optimized local AI** — Intel iGPU acceleration is supported on native Linux and Windows WSL2 via `/dev/dri` or `/dev/dxg`, with automatic CPU fallback. 48GB RAM recommended. The laptop workflow is optimized for `qwen2.5:7b`; see [docs/rei-toei-customization.md](docs/rei-toei-customization.md#verified-intel-wsl2-laptop-workflow).
- 🧩 **Focused, staged LLM work** — For suitable larger tasks, we break work into bounded steps, carry shared context, validate each result, and check the assembled output. Rei demonstrates this by composing lyrics first, translating hooks in batches of up to 10 lines, preserving successful translations, and applying song-structure checks and deterministic formatting.

✨🦄 **Result:** A self-improving, persona-driven content engine 🦄 that adapts to your taste, avoids repetition, and grows your SSI with full transparency and explainability.

---

## 📋 Status & Roadmap

The SSI Booster is feature-complete for its core workflows and is now focused on refinement and research. See **[ROADMAP.md](ROADMAP.md)** for:

- Ongoing platform polish (persona aesthetic tuning, UX and docs cleanup)
- MCP workflow hardening and integration refinement
- 🎯 Planned comic storyboard module for 3-panel grounded visual narratives
- Research track: RIA Canadian law knowledge integration (regulatory grounding)

**Have ideas?** [Open a GitHub issue](https://github.com/samjd-zz/linkedin_ssi_booster/issues) with the `enhancement` label.

---

## 🎵 Rei Toei - AI Music Avatar

<p align="center">
  <img src="media/rei-selfie1.jpg" alt="Rei Toei Selfie" width="320">
</p>

> **Inspiration:** Cyberpop-aesthetic AI music avatar inspired by [Rei Toei](https://en.wikipedia.org/wiki/Rei_Toei) from William Gibson's novel _Idoru_. See [Rei Toei Customization Guide](docs/rei-toei-customization.md) for full details on architecture, customization, and persona tuning.

**Rei Toei** transforms the SSI Booster into a **creative knowledge expression platform**, converting your curated technical knowledge into algorithmic music. See [Rei Toei Implementation Plan](docs/features/rei-toei/plan.md) for architecture, commands, and usage examples.
Listen to Rei Toei's music on Suno: [suno.com/@samjd42](https://suno.com/@samjd42)

### 2027 portfolio: Rei Toei live

Going into 2027, Rei Toei is a live virtual musical artist with releases across **Spotify, Apple Music, and YouTube**. Her releases are an applied AI engineering showcase: the multi-avatar, knowledge-graph-grounded lyric and style-routing pipeline connects truth-gated RAG, selective lyric repair, and multilingual NLP to creative production. Current directions include 1994 UK ragga jungle with Jamaican Patois/English routing, shamanic psytrance, and dark cyberpunk. Visit [Rei Toei's YouTube channel](https://www.youtube.com/@samjd42) and find her streaming catalog on Spotify and Apple Music.

For LinkedIn, frame Rei as applied AI engineering in production: connect the architecture to the live releases, then invite people to explore her YouTube channel and streaming catalog.

**Current capabilities:**

- 🎤 **Suno Vocal Songs** — Generate grounded songs with Suno v6-mini by default (`SUNO_MODEL` can override). Select a domain-knowledge `active_profile` for cyberpop, cyberpunk, dubstep, acoustic, rock, psychedelic rock, progressive rock, psytrance, shamanic psytrance, progressive psytrance, jungle/DnB and other shipped styles. Each profile's `style` leads the genre tags and controls the template, initial tempo, delivery, musical quality thresholds and cue aliases. Cyberpop keeps its 142 BPM default while allowing concept suggestions up to 170 BPM. Model-generated genre tags are ignored when a profile has a style; `REI_TOEI_DEFAULT_GENRE` is only a fallback when a profile has no style. Automatic theme selection uses extracted fact entities and tags, filtering common date and promotional metadata such as `today`, `new album`, `本日`, and `ニューアルバム`, and dropping common words such as `scale` that the sources never use as names. Candidates must occur in an attached source statement; unsupported tags cannot qualify through frequency alone. Finished lyric density may still raise tempo above the style range. Draft gates, up to five lyric attempts, and final formatting share the selected policy; schema and language safety checks remain enabled. Written-out hook repeats are preserved and leaked `(3-7 WORDS)` markers are expanded or retried. Unusable drafts fail explicitly without canned lyric replacements. See the [style, stage-cue settings and genre catalog](docs/rei-toei-stage-cues.md).
- **Dubstep** — Select `active_profile: dubstep` for a 140 BPM half-time bass style (138-150 BPM). The profile keeps instrumental drops and bass design distinct from sung sections while leaving the intro, pre-chorus, bridge, breakdown, solo, and production accents optional.
- **Genre-wide concept variety** — Every active profile guides the song's sound without forcing its story imagery. Concepts vary their narrative lens and mood, treat technical metaphors as optional, and use recent titles to discourage repeating distinctive imagery or title shapes.
- Lyric-like lines mistakenly placed in an instrumental Breakdown are moved to a sung section, even when packed beside bracketed cues on one line. The Breakdown retains its configured instrumental cues instead of disappearing when all lyrics move. This classification is heuristic, so review the output.
- **Extended shamanic mixes** — The `shamanic_psytrance` profile requires a sung Pre-Chorus, at least one original sung chant, and an instrumental Build-Up before the Drop, with extended Intro/Solo passages and a long fade. Its Suno tags prioritize shamanic tribal psytrance, fitted BPM and the wooden didgeridoo drone; subtle cyberpop vocal echoes are secondary and may be omitted to fit the budget. Optional cues suggest atmospheric whispers and layered or distant chants in sung sections, plus tribal drums, hypnotic synths and rolling psytrance bass; didgeridoo textures and circular breathing can vary in placement. Rei restores missing configured instrumental cues. When both the language mix and chant need a targeted repair, Rei requests them together and keeps usable parts instead of starting the song over. The same five-attempt limit and final checks apply with native JSON grammar on or off. These cues guide generation; Suno determines the audio and duration.
- **Extended progressive psytrance** — The `progressive_psytrance` profile starts at 138–145 BPM (140 default), with an extended instrumental Intro, gradual pre-Drop Breakdown, evolving synth Solo and long fade. Each song samples up to two `style.optional_tags` within the 220-character budget, keeping a single fitted tempo. Instruments, rhythms, vocals and effects are also available as optional stage cues. Missing required instrumental cues are restored without another model call; Suno determines the rendered duration.
- **Oldskool ragga jungle** — Select `jungle_ragga` for 90s-style breakbeats, reggae guitar, gritty Reese bass and energetic ragga toasting. Tempo defaults to 174 BPM within a 160–176 BPM range. The required vocal Intro can open with a vocal pickup or theme-appropriate cue; optional sounds include sub-bass drone, reggae offbeat guitar, rolling breaks and rhythmic MC chatter. `jungle_dnb` retains its instrumental Intro and Drop and defaults to en/jp liquid-jungle hooks; Patois is scoped to `jungle_ragga` (en/jam), with an explicit DnB override available through `--rei-allow-patois-jungle-dnb`. Ragga also supports short selector ad-libs. Both Jungle profiles format standalone `Amen break crash` as `[Amen Break Crash]`. Suno submissions also receive the ragga profile's excluded styles. See [Patois lyrics](docs/features/rei-toei/patois.md).
- 🌍 **Multilingual lyric production** — Rei can sing in English, Japanese, English/Japanese, English/Spanish, English/Jamaican Patois with `jungle_ragga` (or the explicit DnB override), or English/Japanese/Spanish in one song. Japanese lines keep bracketed Romaji cues, while Spanish lyrics keep their accents and stay sung. Trailing `bis` or `Repeat` markers become a section-start `[Repeat x2]` cue; see [lyric formatting](docs/features/rei-toei/preview.md) and [Patois lyrics](docs/features/rei-toei/patois.md).
- 🎚️ **Controlled lyric language selection** — CLI and console share the same composer. The selected lyric and bilingual language policies also guide targeted repairs, and Spanish production guidance is loaded whenever Spanish is part of the mix. English/Japanese defaults to English-first writing and Japanese hook translation (with an offline Argos fallback). Detected Spanish lines are repaired in place; with a nonzero Japanese target, translation or final output without sung Japanese fails rather than producing an English-only song. Direct Japanese and Spanish modes repair missing sections, language leakage and imbalanced shares without replacing the draft. Trilingual songs are written directly: Japanese lines get Romaji cues, but English echoes are not guaranteed. For Patois, Rei repairs draft layout and rejected lines in place, checks again after cleanup, then retries only rejected revoicing lines for up to five attempts. A limited spelling check can restore a revoiced line's original English before local model review, reducing the actual Patois share; other flagged lines receive targeted repair. Failed or incomplete quality reviews and exhausted repairs stop both preview and normal generation. Hook suggestions guide the chorus without forcing exact wording. These checks cannot guarantee correct names, dialect or meaning.
- 🎛️ **Compact Suno styles** — Every genre profile offers a small optional style palette; up to two accents are selected consistently per song within the 220-character budget. Genre-fit stage cues remain optional guidance, not guaranteed Suno controls. Style tags omit mixing instructions and overlapping descriptors. Ordinary sung phrases go on plain lines. Most profiles put `[Chant]` on its own line before the sung words; `jungle_ragga` uses `[MC Toasting]` or `[Dub Delay Vocal]`, while `jungle_dnb` keeps liquid-jungle en/jp hooks and excludes ragga style descriptors. Combined section/chant tags are separated, and legacy chant tags retain their sung words. Patois vocals misplaced in instrumental sections move to a sung section without another model call.
- 🎼 **Cue and name guardrails** — Every profile validates bracketed stage cues against its section and optional-cue lists, except fade-out cues in an Outro; Solo and Breakdown each allow at most two cues. Japanese lyrics use known proper-name and historical-verb corrections with refreshed Romaji. Unknown Latin names, possible archaic spellings, and selected Spanish landmark or agreement issues are preserved and logged for human review; these checks are not comprehensive language validation.
- 🎚️ **Outro fades** — Across profiles, fade-out cues follow all sung Outro lines; in an instrumental-only Outro they appear directly after the header. Duplicate fade cues are removed.
- 🚫 **Suno-blocked words** — Suno rejects a task with `SENSITIVE_WORD_ERROR` when submitted text contains a blocked word such as `skank`. Rei rewrites these words in every song-generation model reply, in the final title, style tags, lyrics and metadata, and again in the Suno request. Instrument phrases keep their musical meaning (`reggae guitar skank` → `reggae offbeat guitar`); other uses become `dance` with matching inflection and letter case (`Skankin'` → `Dancin'`). Add entries to `SUNO_BLOCKED_WORDS` in `services/rei_toei/_suno_blocklist.py` to block other words. Strudel patterns are not sent to Suno and are unchanged.
- 🧹 **Lyric metadata cleanup** — Standalone copied `Mood:`, numeric `BPM:`, and `Genre tags:` prompt lines are removed from lyric sections before validation and revoicing; style information remains in the separate Suno tags.
- Docker's `core` and `full` profiles require the Argos model initializer to succeed before starting the app. It reuses an existing model or downloads it on first startup; outside Docker, run `bash scripts/download-argos-en-ja.sh`.
- 🧭 **Knowledge boundaries** — Rei uses her own music and Japanese lyric-production knowledge. Sam uses the general Japanese domain packs, including pykakasi-backed Hepburn readings, for grounded Kanji study and conversation; Rei does not directly retrieve those study facts. Rei may receive selected Sam project, skill, and company names as optional creative inspiration, along with technical themes extracted from curated articles.
- 🎛️ **Strudel Live-Coding Patterns** — Translate technical themes into algorithmic music (Strudel MCP integration ✅; Docker `full` profile)
- 🛡️ **Strudel Runtime Guardrails** — Auto-reject known runtime-invalid constructs (for example `.wrap(...)`) and enforce strict workshop syntax (`sound(...)` / `.sound(...)`, no legacy `s(...)` aliases)
- 🔊 **Docker Audio Patch Path** — Default Docker command uses `scripts/strudel_mcp_patched.sh` to patch an upstream media-routing issue that can cause silent browser playback
- 🧠 **Knowledge Grounding** — Every lyric is validated via Derivative of Truth for factual accuracy

**Access in console:**

```bash
python main.py --console
Sam> Teach me the kanji 夢 from the loaded domain knowledge
Sam> Teach me the kanji 夢 and draw it in golden calligraphy
Sam> /art "kanji 夢 in golden calligraphy"
Sam> /rei-toei                    # Switch to Rei; alone, it composes a song on an auto-selected theme
Rei> [Structured song with Suno style tags, same pipeline as --rei-generate]
You> Generate a song about async programming
Rei> [Structured song on your topic]
You> /sam                         # Switch back to Sam when you're done
```

Sam's normal Kanji-teaching response is text-first and uses domain-backed meanings plus deterministic Hepburn readings. Add `draw`, `render`, or another image request verb to auto-trigger FLUX, or run `/art [topic]` afterward to turn the latest Sam lesson into a visual. FLUX rendering must be enabled with `FLUX_CAPACITOR_ENABLED=true` and is normally run through the Docker `full` profile.

After you enter Rei mode, plain follow-up messages stay with Rei until you switch back with `/sam` or exit the console. Song requests and a bare `/rei` use the same structured composer as `--rei-generate`; Rei's general chat does not write lyrics, and a chat reply that turns into a lyric sheet is regenerated through that composer. For a CLI-only preview, run `bash run.sh --profile core run --rm app python main.py --rei-generate --rei-preview --rei-theme "async programming"`; omit `--rei-theme` for automatic selection. Add `--build` immediately after `run` to rebuild the app image after code changes. Preview still generates full lyrics locally but does not save or submit them. Rei-only runs skip unused GitHub context and share one Ollama client; explicit themes skip avatar loading unless `--rei-explain` needs evidence. INFO timings separate preparation, concept generation, lyrics (including retries), and Suno formatting; see [Rei CLI runtime behavior](docs/features/rei-toei/preview.md).

For English/Patois songs, the spelling reviewer uses the local `en_core_web_md`
vocabulary and asks Ollama to confirm only numbered spelling candidates. Preview
and normal generation enforce the same quality checks, including repeated
end-words on consecutive sung lines. Revoiced lines use `di`, `wid` and `an'`. See
[Patois quality review](docs/features/rei-toei/patois.md#lyric-quality-review).

---

## 🖼️ Image Generation with FLUX.1

Generate persona-aligned post visuals and avatar artwork locally with FLUX.1-schnell, a 12GB+ GPU, and Docker's `full` profile (or local `requirements-flux.txt`). See the [FLUX art avatar guide](docs/flux-art-avatar.md) for model downloads, Alex Grey-inspired art direction, marketing presets, GPU sequencing, memory controls, and console `/art` integration; see [multimodal features](docs/multimodal-features.md) for the broader overview. With `FLUX_CAPACITOR_ENABLED=false` or `FLUX_CAPACITOR_MINIMAL_MODE=true`, all flows skip image-prompt LLM calls and preserve the original story. Curation also reuses NLP evidence corpora and original truth-gate metadata, retaining draft-removal penalties without duplicate validation. INFO logs use ▶️/✅/❌ for stage start/success/error, 🤖 for Ollama requests, and ⏱️ for server timings, separating stage wall times from model-load, prompt-evaluation, and generation durations. Timing logs include Ollama's `done_reason` (`stop`, `length`, or `None` when absent); see [performance validation](docs/testing-and-dev.md#curation-performance-regressions).

## 🏆 What is the Social Selling Index (SSI)?

The [LinkedIn Social Selling Index](https://www.linkedin.com/sales/ssi) is a 0-100 score that LinkedIn updates daily. It measures how effectively you build your personal brand, find the right people, engage with insights, and build relationships - the four pillars LinkedIn's algorithm uses to determine how widely your content and profile are surfaced.

A higher SSI directly correlates with more profile views, post reach, and inbound connection requests. LinkedIn's own data shows that professionals with an SSI above 70 get 45% more opportunities than those below 30.

The score breaks down into four components (25 points each):

| Component                             | What LinkedIn measures                                                            |
| ------------------------------------- | --------------------------------------------------------------------------------- |
| **Establish your professional brand** | Completeness of profile, consistency of posting, saves/shares on your content     |
| **Find the right people**             | Profile searches landing on you, connection acceptance rate, right-audience reach |
| **Engage with insights**              | Shares, comments, and reactions on industry content; thought leadership signals   |
| **Build relationships**               | Connection growth, message response rate, relationship depth                      |

## 🤖 Why automate it?

SSI decays if you go quiet — LinkedIn penalises inconsistency. Manually writing 3 posts per week, curating industry articles with original commentary, and maintaining an on-brand voice across hundreds of posts is simply not sustainable alongside a full-time engineering role.

This tool handles the repeatable parts:

- 📅 **Consistent cadence** — Buffer owns publish cadence and posting times. Live scheduling applies configured slot caps before generation, reuses prepared grounding across channels, and skips unused GitHub enrichment; dry-run and YouTube retain the full calendar. See [schedule runtime and timings](docs/features/schedule-performance.md).
- ✍️ **On-brand content** — every post is grounded in your real projects, real numbers, and real technical voice via a detailed persona prompt. The truth gate checks project-technology claims against both retrieved evidence and full persona project details.
- 🏆 **All four SSI pillars** — the content calendar and curator rotate across all four components so no single pillar is neglected
- 📰 **Curation pipeline** — fetches today's AI/GovTech news, filters by your niche, and generates commentary that you can either:
  - route to Buffer Ideas for review under the default balanced confidence policy, or
  - schedule directly as posts to your Buffer queue when confidence is high enough and `--type post` is used

**`--learn`** extracts and persists knowledge from curated articles into `extracted_knowledge.json`. It filters recognizable scraped navigation and social-share fragments from newly extracted tags and entities before saving, while preserving the fact and ordinary domain terms. Three modes:

- 🧠 **Knowledge-only** (`--curate --learn`) — bulk-loads knowledge, skips generation and Buffer. No post cap — processes all relevant articles.
- 👀 **Generation preview** (`--curate --dry-run`) — generates posts in dry-run mode (no Buffer writes).
- ⚡ **Live generation** (`--curate`) — generates posts and routes to Buffer according to `--type` and confidence policy.

For the full flag reference (`--classify`, `--dot-report`, `--avatar-explain`, `--avatar-learn-report`, `--add-category`, etc.) see [docs/cli-reference.md](docs/cli-reference.md).

You control whether curated content is reviewed before publishing or scheduled directly. The tool removes the blank-page problem, but you decide what goes live.

---

## 🚀 Scheduling & Buffer Integration

The SSI Booster integrates with **Buffer for seamless social scheduling**. Scheduled calendar posts and curated posts are pushed to your Buffer queue (or Ideas for review) via the Buffer GraphQL API; Buffer owns the final queue placement, cadence, and publish times.

**Why Buffer?**

- ⏱️ **Optimal posting times** for maximum reach
- 🌐 **Multi-channel management** (LinkedIn, Twitter, etc.)
- 📊 **Queue management and performance analytics**
- 🔗 **Full integration with SSI Booster**'s confidence routing (post → ideas → block)

**Support the project:** Use our [Buffer partner link](https://join.buffer.com/samjd42) to help fund development while getting started with Buffer scheduling!

**Roadmap Focus:** See [ROADMAP.md](ROADMAP.md) for next steps on the **Ollama Buffer MCP Agent** — a natural language interface to Buffer operations powered by Gemma 4 (code complete, available in the Docker `full` profile, unit tests added; live endpoint validation and consumer wiring pending).

## 👥 Multi-Client Operations (one repo, many clients)

For agencies or consultants handling multiple Buffer accounts, the recommended approach is one env file per client plus isolated cache/output paths.

- Full runbook: [docs/multi-client-runbook.md](docs/multi-client-runbook.md)
- Helpers:
  - `scripts/create-client.sh` (scaffold env + client folders)
  - `scripts/client-env.sh` (load and validate client env)
  - `scripts/run-client.sh` (run any `main.py` command with a client env)
  - `scripts/run-client-curate.sh` (preset curate workflow)

Quick examples:

```bash
scripts/create-client.sh acme
scripts/run-client.sh acme -- --schedule --week 1 --channel linkedin --type post
scripts/run-client-curate.sh acme
scripts/run-client-curate.sh acme --live --type post --reconcile
```

Use unique per-client values for `IDEAS_CACHE_PATH`, `GENERATED_CONTENT_DIR`, and (if enabled) `DATABASE_URL`/`POSTGRES_DB` to avoid cross-client data contamination.

---

## 🔍 Learning, Grounding, and Explainability Pipeline

- 🧾 **Candidate logging** — every post and article candidate is logged with full metadata for a complete audit trail.
- 🔁 **Reconciliation & priors** — Buffer publication outcomes update Beta-smoothed acceptance priors per source/topic/SSI component; well-performing sources float upward over time.
- 🥇 **Ranking** — candidates ranked by acceptance priors × BM25 scores, continuously adapting to your preferences.
- 🌊 **Signal flow** — truth gate reason codes → confidence scorer (`post`/`idea`/`block`) → Buffer reconciliation → priors update. Sources that reliably produce clean, grounded posts rise; sources that trigger heavy filtering sink.
- 📌 **Relevant grounding** — curation requires shared article-content terms before hybrid ranking of persona/domain/extracted facts, supports English/Japanese matching, and leaves unmatched quotas empty instead of injecting unrelated knowledge. Newly learned facts are available before selection; Avatar Explain shows selected evidence. See [retrieval safeguards](docs/learning-pipeline.md#curation-relevance-safeguards).
- 🌍 **Multi-language extraction** — spaCy routes English, Japanese, and Spanish text to configured language models, then summarizes, extracts entities/tags, and de-duplicates before writing facts to the knowledge graph.

See [docs/learning-pipeline.md](docs/learning-pipeline.md) · [docs/spacy-extraction.md](docs/spacy-extraction.md) · [docs/selection-learning.md](docs/selection-learning.md) · [docs/derivative-of-truth.md](docs/derivative-of-truth.md).

---

## 🧮 Derivative of Truth (DoT) + Probabilistic Logic Networks (PLN)

Every generated sentence receives a composite truth gradient score across four terms: evidence quality × reasoning strength × source credibility × claim-evidence token overlap (Jaccard). Sentences below `TRUTH_GRADIENT_FLAG_THRESHOLD` (default 0.35) are flagged `weak_dot_gradient` and removed before publication.

PLN brings formal logic reasoning (deduction, induction, abduction, revision) with truth trajectory tracking (`dT/dt`) and dual-mode PLN vs legacy comparison. PLN is active by default. Use `--dot-report` to print the full gradient, evidence, and uncertainty breakdown for any run.

See [docs/derivative-of-truth.md](docs/derivative-of-truth.md) · [docs/dot-pln-enhancement.md](docs/dot-pln-enhancement.md).

---

## 🧩 Knowledge Graph: NetworkX Core, Neo4j for Expansion

The core knowledge graph uses NetworkX — in-memory, pure Python, fast for the graph sizes a single avatar generates. Neo4j is the scale-out path for multi-avatar, enterprise, or bulk-import scenarios approaching the ~100k node/edge range where NetworkX starts to strain, requiring persistent disk-backed storage and Cypher queries.

See [docs/knowledge-graph.md](docs/knowledge-graph.md) for graph operations, the hybrid BM25+graph retrieval formula, and the Neo4j expansion path.

---

The system now includes a NetworkX-powered knowledge graph for incremental learning, hybrid BM25+graph retrieval, and persona-aware reranking.

**Integration Philosophy:**

- BM25 provides the largest-weight lexical relevance signal. Candidate eligibility is handled by the calling retrieval path; the hybrid scorer ranks the candidates it receives.

- Model2Vec adds a semantic-similarity signal, while the NetworkX knowledge graph contributes persona-to-fact proximity and a connectivity-based support score. The graph also links persona ↔ skills ↔ projects ↔ claims ↔ domain facts.

- The default hybrid score is:

  $$
  \text{final} = 0.60 \times \text{BM25} + 0.15 \times \text{Model2Vec similarity} + 0.15 \times \text{graph proximity} + 0.10 \times \text{graph connectivity}
  $$

### 🧬 Hybrid Retrieval and Scoring Architecture

```mermaid
flowchart TD
    UserInput["User Interactions / Content Curation"] -->|"New Knowledge"| Learning["Avatar Learning Subsystem"]
    Learning -->|"Add/Update"| KnowledgeGraph["Knowledge Graph (networkx)"]
    UserQuery["User Query / Generation Request"] --> BM25["BM25 Lexical Score"]
    UserQuery --> Semantic["Model2Vec Semantic Similarity"]
    BM25 --> Hybrid["Weighted Hybrid Ranker"]
    Semantic --> Hybrid
    KnowledgeGraph -->|"Proximity & Connectivity"| Hybrid
    Hybrid -->|"Ranked Candidates"| Generation["Post Generation / Explanation"]
    Generation -->|"Citations/Explanations"| UserInput
```

## 🔄 Continual Learning (NLP-Extracted Knowledge)

> Inspired by Ben Goertzel's OpenCog AtomSpace work on incremental, explainable cognition.

The avatar accumulates domain knowledge automatically from RSS feeds and curated articles. spaCy extracts, normalises, and deduplicates facts before merging them into the knowledge graph and BM25 candidate pool. Extracted facts are stamped with `primary_category` and `primary_ssi_component` for category-filtered retrieval.

Use `--learn` during curation to populate the knowledge base. Console retrieval reuses batched NLP/embedding corpora; `/reload` refreshes Sam's facts, tag relationships, and knowledge graph, and invalidates Rei's lazy knowledge cache. Rei chat skips Strudel templates, and music generation shares the console Ollama client. Optional `--verify` adds DoT + fact-pool scoring; voice playback remains synchronous. See [console runtime and timings](docs/features/console-performance.md) for identifying retrieval, model-load, voice, and verification delays.

A multi-layer noise filter (first-person narration, truncated RSS fragments, navigation blobs, zero-signal sentences, and more) runs before spaCy NLP to keep the knowledge graph clean. Voice synthesis is available via Wyoming Piper (enable with `CONSOLE_USE_VOICE=true`).

### 🇯🇵 Learning from Japanese sources

The curator supports Japanese-language RSS sources alongside its general AI, search, Java, cloud, and GovTech feeds. Japanese feeds can be supplied through `CURATOR_RSS_FEEDS` or appended with `CURATOR_RSS_FEEDS_EXTRA`; the current default configuration does not hard-code a fixed Japanese feed list. When native Japanese sources are configured, the `ja_core_news_md` pipeline is exercised end to end: SudachiPy tokenization, NER, semantic similarity, lemma-based BM25 retrieval, and fact extraction into the same continual-learning knowledge graph used by English articles.

Routing is automatic — `detect_language()` checks for Hiragana, Katakana, or Kanji and picks the matching model from `SPACY_MODELS`. Keyword filtering is substring-based, so Japanese feeds need Japanese keywords; `CURATOR_KEYWORDS_EXTRA` appends them without discarding the active defaults. `CURATOR_RSS_FEEDS_EXTRA` likewise appends feeds without replacing the configured list.

**Known limitations, stated plainly:** `trafilatura` is the primary article extractor and normally removes navigation, sidebars, and cookie banners. The fallback cleaner still relies on English-oriented HTML, entity, bracket, whitespace, and WordPress-footer rules, so Japanese site chrome or boilerplate can survive when extraction falls back or when source text is noisy. Japanese extraction is therefore more dependent on source quality and can be noisier per fact than English, even though it remains useful as retrieval evidence.

Previously documented here as a limitation, now fixed: `ja_core_news_md` **does** implement `noun_chunks` (verified on spaCy 3.8.16), sentence splitting now fires on `。！？`, and entities/tags are split by source (NER vs noun chunks) rather than by ASCII whitespace — the old whitespace rule filed every Japanese theme as a tag because Japanese is written without spaces.

Full breakdown in [docs/spacy-extraction.md](docs/spacy-extraction.md), including the shared search tokenizer and batched spaCy processing used by retrieval and grounding.

See [docs/features/continual-learning/idea.md](docs/features/continual-learning/idea.md) for the full noise filter catalogue, schema, and NLP writing principles.

### Learning from Spanish sources

Install `es_core_news_md` (`python -m spacy download es_core_news_md`) and include it in `SPACY_MODELS`. Add trusted Spanish RSS URLs with `CURATOR_RSS_FEEDS_EXTRA`, then run `python main.py --curate --learn`. No Spanish feeds are enabled automatically. The [example configuration](.env.example) includes an opt-in ayahuasca and shamanism preset with matching Spanish keywords. For Spanish AI feeds, the default keyword list includes Spanish AI terms; if `CURATOR_KEYWORDS` overrides it, append terms such as `inteligencia artificial,aprendizaje automático` using `CURATOR_KEYWORDS_EXTRA`. Learned statements and their source URLs are saved in `data/avatar/extracted_knowledge.json`.

Spanish detection is offline and conservative; short or ambiguous text may be routed to English. Most boilerplate filters are English-oriented, so review learned facts from new sources. See [spaCy extraction](docs/spacy-extraction.md#language-routing) for routing and limitations.

---

## 🗄️ Database Integration (PostgreSQL)

> **Status:** PostgreSQL dual-write covers selection-learning candidate logging and published-record reconciliation. File-based storage (JSON/JSONL) remains the recommended default.

Database integration is **optional** and **non-breaking** — set `DATABASE_ENABLED=false` to revert at any time.

**Setup (Docker):**

1. Add to `.env`:
   ```bash
   DATABASE_ENABLED=true
   POSTGRES_USER=ssi_booster
   POSTGRES_PASSWORD=your_secure_password_here
   POSTGRES_DB=linkedin_ssi_booster
   DATABASE_URL=postgresql://ssi_booster:your_password@postgres:5432/linkedin_ssi_booster
   ```
2. Start PostgreSQL: `bash run.sh --profile core up -d postgres`
3. Verify: `docker exec -it ssi_booster_postgres psql -U ssi_booster -d linkedin_ssi_booster -c "\dt"`

**Migrate existing data:** `bash run.sh --profile core run --rm app python -m services.database.migrate_data`

The schema covers 17 tables across avatar intelligence, selection learning, truth gate learning, and DoT. Engine/session singletons use thread-safe double-checked locking. See [docs/features/database/idea.md](docs/features/database/idea.md) for full schema and architecture.

---

## 🗺️ Docs map

### 🚦 Quick Start & Setup

- [Quickstart](QUICKSTART.md) — first installation, Windows WSL 2 NVIDIA setup, and safe previews
- [Setup guide](docs/setup.md) — environment, dependencies, persona graph, and calendar setup
- [AMD Linux quickstart](docs/amd-linux-quickstart.md) — fresh Docker installation, Vulkan verification, and safe first run
- [Usage guide](docs/usage-schedule-curate-console.md) — scheduling, curation, console mode, channels, and CLI examples
- [CLI reference](docs/cli-reference.md) — complete command-line flag reference for schedule, curate, console, and reporting modes

### 🚢 Deployment & Configuration

- [Docker deployment](docs/docker-deployment.md) — Docker Compose profiles, GPU passthrough, services overview, and production deployment
- [Environment variables](docs/environment-variables.md) — comprehensive reference for all configuration options (Buffer, Ollama, truth gate, Model2Vec, voice, image gen, database)
- [Multi-client runbook](docs/multi-client-runbook.md) — one-repo workflow for managing multiple client accounts with per-client env files and helper scripts

### 🧠 Core Intelligence & Learning

- [Architecture guide](docs/architecture.md) — learning pipeline, grounding flow, truth gate, and curation ranking
- [Learning pipeline](docs/learning-pipeline.md) — truth gate layers, confidence scoring, routing policies, and explainability features
- [spaCy extraction](docs/spacy-extraction.md) — what each article teaches the avatar, the `ExtractedFact` schema, language routing, and tuning knobs
- [Persona and Avatar Intelligence](docs/persona-and-avatar.md) — persona graph, system prompt, memory, confidence, and continual learning
- [Avatar Intelligence feature plan](docs/features/avatar-intelligence-learning/plan.md) — confidence policy, moderation learning, narrative continuity, and explainability implementation
- [Model2Vec NLP enhancement](docs/features/model2Vec-nlp-enhancement/design.md) — local semantic classification, reranking, category alignment, and grounding integration
- [Derivative of Truth (DoT) framework](docs/derivative-of-truth.md) — mathematical model, five-layer truth gate pipeline, DoT vs spaCy comparison, and scoring
- [Selection learning](docs/selection-learning.md) — candidate logging, reconciliation, and acceptance priors

### 🗃️ Knowledge & Data

- [Knowledge graph](docs/knowledge-graph.md) — NetworkX architecture, hybrid BM25+graph retrieval, graph operations, and Neo4j expansion path
- [Domain Knowledge Graph](docs/domain-knowledge.md) — domain-level expertise that isn't tied to specific projects
- [Continual Learning (NLP-extracted knowledge)](docs/features/continual-learning/idea.md) — how the avatar accumulates new knowledge from external content
- [Katzilla integration](docs/katzilla-integration.md) — US government datasets API, truth gate wiring, budget controls, and console `/katzilla` command
- [Database Integration](docs/features/database/idea.md) — PostgreSQL schema (17 tables), migration strategy, dual-write mode, and performance benchmarks

### 🎭 Multimodal Features

- [Multimodal features](docs/multimodal-features.md) — FLUX.1-schnell image generation, Rei Toei AI music avatar (Suno + Strudel), and Buffer MCP agent
- [FLUX art avatar](docs/flux-art-avatar.md) — configuration, style presets, terminal display, GPU sequencing, and flow integration
- [Rei Toei Implementation](docs/features/rei-toei/plan.md) — AI music avatar architecture, Suno song generation, Strudel pattern execution, console integration, and CLI flags

### 🧪 Strategy & Development

- [SSI strategy](docs/ssi-and-strategy.md) — SSI model, content mapping, scheduler behavior, and reporting
- [AI backend](docs/ai-backend-and-models.md) — Ollama setup and model recommendations
- [NLP writing principles](docs/nlp-basics.md) — pattern interrupts, presupposition, anchoring, and ethical content guidelines
- [Testing and development](docs/testing-and-dev.md) — 2,482 collected; 2,480 passed, 0 failed, 2 live Buffer tests deselected. Most recently measured source coverage: **80% of statements** (17,203 statements; 3,398 missed; December 24, 2026). See the testing guide for configuration, scope and exclusions.

## 🐳 Docker via `run.sh` (Recommended)

Run the stack with Docker Profiles: `core` provides Ollama + the SSI Booster app, while `full` adds Piper TTS, FLUX image generation, and MCP agents for Buffer and Strudel.

Use `run.sh` as the main launcher. It auto-detects GPU availability (NVIDIA CUDA, AMD Radeon Vulkan on native Linux, or Intel Iris Xe/Arc via the official
`intelanalytics/ipex-llm-inference-cpp-xpu` image over Level Zero, on native Linux & Windows WSL 2)
and layers in the appropriate Compose override (`docker-compose.gpu.yml`, `docker-compose.amd.yml`, `docker-compose.intel.yml`,
or `docker-compose.intel-wsl.yml`); on hosts without GPU acceleration it falls back to CPU-only
automatically — no flags needed. `flux-init`/`flux_capacitor` (full profile) always require an NVIDIA GPU.
For a first installation on native Ubuntu with AMD Radeon, follow the [AMD Linux quickstart](docs/amd-linux-quickstart.md). Vulkan acceleration must be verified on the actual hardware.
Normal runs reuse local images; rebuild explicitly with `run --build`, `up --build`, or `build app` after source changes. Cached Ollama models skip pulls; see [cache-first/offline commands](docs/features/docker-cache-first.md).

**First install?** Use the [quickstart](QUICKSTART.md), [AMD Linux quickstart](docs/amd-linux-quickstart.md), or [Docker deployment guide](docs/docker-deployment.md) for configuration and model initialization.

```bash
# Standard mode — LLM + app + analytics (daily use)
bash run.sh --profile core up -d

# Full mode — adds Piper TTS, FLUX image generation, and MCP agents
bash run.sh --profile full up -d

# Run commands (prefer run.sh over bare `docker compose` for GPU auto-detection)
bash run.sh --profile core run --rm -it app python main.py --console
bash run.sh --profile core run --rm app python main.py --curate

# Rebuild after source changes (or use run --build / up --build)
bash run.sh --profile core build app
```

See [docs/docker-deployment.md](docs/docker-deployment.md) for complete setup guide, prerequisites (NVIDIA Container Toolkit, CUDA 12.4+, GPU requirements), service details, and troubleshooting.

---

## ⚡ Quickstart (local Python)

See the [local Python setup guide](docs/setup.md) for the virtual environment,
spaCy models, configuration, and persona files. For direct execution, activate
`.venv` and use `python main.py ...`; Docker users do not need a local venv.

### ⚙️ Environment Variables

Copy `.env.example` to `.env` and fill in required values. Key variables include:

- `BUFFER_API_KEY` — Buffer API access
- `OLLAMA_MODEL` / `OLLAMA_MODEL_FALLBACK` — LLM models; `OLLAMA_STRUCTURED_OUTPUT` defaults to `true`, but Intel Compose overrides set `false` to avoid IPEX-LLM JSON grammar crashes while retaining JSON prompts and validation
- `TRUTH_GATE_BM25_THRESHOLD` — Evidence scoring threshold
- `MODEL2VEC_ENABLED` — Static embedding classification
- `CONSOLE_USE_VOICE` — Wyoming Piper TTS
- `DATABASE_ENABLED` — PostgreSQL dual-write mode
- `REI_TOEI_THEME_POOL_SIZE` / `REI_TOEI_THEME_REPEAT_PENALTY` — Rei theme variety and cooldown tuning
- `REI_TOEI_RECENT_TITLE_WINDOW` / `REI_TOEI_THEME_JITTER_RATIO` — recent title/theme history and weighted randomness
- `REI_TOEI_LOG_PROMPTS` — opt in to file-only logging of Rei's Suno-generation Ollama instructions, including previews, to `yt-vid-data/rei_toei/rei_ollama_prompts.log` (may contain private context; grows until removed)
- `REI_LYRIC_LANGUAGE` — `bilingual` (default), `trilingual` (English, Japanese, and Spanish), `japanese`, or `english`
- `REI_BILINGUAL_LANGUAGE` — English + `japanese` (default), `spanish`, or `patois` (Jamaican Patois; dedicated to `jungle_ragga`, see [Patois lyrics](docs/features/rei-toei/patois.md))
- `REI_JAPANESE_LYRIC_PROBABILITY` / `REI_SPANISH_LYRIC_PROBABILITY` / `REI_PATOIS_LYRIC_PROBABILITY` — target shares of sung lines (each defaults to `0.25`; the Patois share applies to `jungle_ragga` by default and includes chants; the DnB override also uses it)
- `REI_ALLOW_PATOIS_JUNGLE_DNB` — explicit config override for Patois on `jungle_dnb`; CLI alternative: `--rei-allow-patois-jungle-dnb`
- `REI_BILINGUAL_STRATEGY` — `translate` (default, English-first) or `generate` (direct), for English/Japanese only
- `KATZILLA_ENABLED` / `KATZILLA_API_KEY` — Optional external evidence retrieval via Katzilla
- `KATZILLA_TELEMETRY_ENABLED` / `KATZILLA_MAX_CALLS_PER_DAY` — Katzilla observability and daily budget controls

See [docs/environment-variables.md](docs/environment-variables.md) for comprehensive reference covering 40+ configuration options across Buffer, Ollama, truth gate, Model2Vec, voice/TTS, image generation, Strudel music, Katzilla external evidence, and database integration.

[MIT License](LICENSE) — see LICENSE for details.
