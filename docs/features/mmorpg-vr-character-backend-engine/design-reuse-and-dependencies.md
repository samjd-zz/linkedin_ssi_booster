# Technical Design: Reuse, Dependencies & Conventions

[Architecture overview](design.md) | [Data & Learning](design-data-learning.md) |
[API & Operations](design-api-operations.md) | [Plan](plan.md)

**Status:** Proposed. Audited against SSI Booster `beta-v0.0.4.4`
([`services/shared.py`](../../../services/shared.py)). "Reuse" means a
candidate verified by reading code and running small checks; none of it is
proof of multi-tenant security, real-time readiness, or NPC-grade quality.
Library and model choices marked *decision* need founder approval in F1-01.

```mermaid
flowchart LR
    subgraph Declared[Already declared in requirements-core.txt]
        DB[SQLAlchemy 2, psycopg2, Alembic]
        NET[httpx, aiohttp, feedparser, trafilatura]
        NLP[rank_bm25, model2vec, networkx, spaCy, langdetect]
        LLM[ollama client]
        TST[pytest, pytest-asyncio]
    end
    subgraph Adapt[Existing modules to adapt]
        HR[hybrid_retriever, knowledge_graph]
        TG[console_grounding, derivative_of_truth]
        PERF[performance, _language_detection]
        AV[avatar extraction and loaders]
    end
    subgraph New[New to this repository]
        API[FastAPI, ASGI server, Pydantic declared]
        JWT[JWT or OIDC library]
        MOD[Moderation, metrics exporter]
        NPC[services/npc_engine package]
    end
    Declared --> NPC
    Adapt --> NPC
    New --> NPC
    NPC --> PG[(NPC PostgreSQL schema)]
    NPC --> OLL[Ollama service]
```

## 1. Reuse-First Rules

1. **Declared before new.** Before proposing a library, check
   [`requirements-core.txt`](../../../requirements-core.txt). A new runtime
   dependency needs a named gap, a license check, and approval recorded in
   F1-01 or the task that adds it.
2. **Optional stacks stay split.** The repository already separates heavy or
   optional stacks ([`requirements-flux.txt`](../../../requirements-flux.txt)).
   Server-only additions go in a new `requirements-npc.txt`, not in the core
   file that the SSI CLI installs.
3. **Adapt behind an NPC interface.** Wrap an existing module in
   `services/npc_engine/`; do not edit SSI behavior to suit NPCs. Existing
   tests must keep passing unchanged.
4. **Pattern-only is not reuse.** Where a module is tied to a global file,
   singleton, or personal-persona assumption, copy the idea, not the code path.
5. **Avatar data only through the pilot seed.** Sam and Rei Toei are the pilot
   characters. Their `data/avatar/*` persona and domain files enter the pilot
   world only through an explicit, versioned seed import; they are never
   defaults for other tenants and never ship in a studio SDK artifact. Buffer,
   LinkedIn SSI routing, Suno/Strudel submission and FLUX stay outside the
   engine and outside the XP gate.
6. **Record the evidence.** Each reuse decision below names the verified fact
   it depends on. Re-verify it when the dependency version changes.

## 2. Dependency Inventory

| Need | Already in repo | Decision | Evidence and caveats |
| --- | --- | --- | --- |
| ORM and PostgreSQL driver | `sqlalchemy>=2`, `psycopg2-binary>=2.9` | **Reuse.** Own `DeclarativeBase` and engine factory. | Installed SQLAlchemy 2.0.49. The existing engine in [`session.py`](../../../services/database/session.py) is a global singleton on `DATABASE_URL`. |
| Schema migrations | `alembic>=1.13.0` declared | **Reuse, first-time setup.** | No `alembic.ini` or migrations directory exists; `init_db()` uses `Base.metadata.create_all`. NPC migrations need their own config and version table so autogenerate never touches SSI tables. |
| HTTP server and routing | None (Flask only in `requirements-flux.txt`, for `flux_server.py`) | **New:** FastAPI plus one ASGI server (decision). | fastapi, uvicorn and starlette are not installed. Flask is a sync, FLUX-only dependency and is not adopted. A separate idea doc proposes FastAPI for a CLI wrapper; it is not an NPC decision. |
| Request and response schemas | Pydantic 2.13 installed transitively, **not declared** | **Declare explicitly** with the API stack. | Relying on a transitive install can break silently. |
| Outbound HTTP for fetching | `httpx>=0.27`, `requests`, `aiohttp>=3.9` | **Reuse `httpx`** for the restricted fetcher. | Existing fetch code uses `requests` with default redirects and no address checks (see H-02). |
| Feed and article parsing | `feedparser`, `trafilatura>=2.0` | **Reuse parsing only**, on bytes already fetched by the restricted fetcher. | `feedparser.parse(url)` performs its own network fetch; `trafilatura.fetch_url` must not be used. `trafilatura.extract` on supplied text is fine. |
| Lexical retrieval | `rank_bm25` | **Reuse**, per class snapshot. | Wrapped by [`HybridRetriever`](../../../services/hybrid_retriever.py). |
| Embeddings | `model2vec` (`minishlab/potion-base-8M`), `numpy` | **Reuse; no pgvector or external vector DB in P0** unless L2-04 measurement fails. | Store an immutable embedding matrix in each snapshot artifact and score scope- and level-filtered candidates with numpy cosine. Multilingual quality of the default model is unverified (G-13). |
| Graph | `networkx>=3.2` | **Reuse as a read-only graph per snapshot**, LRU-cached by snapshot ID. No Neo4j in the pilot. | README notes NetworkX strains near ~100k nodes/edges; HOPL docs also defer a graph database. |
| NLP and extraction | `spacy[ja]>=3.8,<3.9` | **Reuse** for English in P0. | See language scope in section 5. |
| Language identification | `langdetect` | **Reuse** [`_language_detection.py`](../../../services/_language_detection.py). | Seeded (`factory.seed = 0`) and cached, so deterministic; returns `None` when the top probability is below 0.9 or text is under 20 characters. |
| Local LLM client | `ollama>=0.4` | **Reuse the package**, not the service class (H-05). | Installed 0.6.1 provides `ollama.AsyncClient`. |
| Scheduling | `APScheduler>=3.10.4` | **Optional** tick source only. | Durable work lives in PostgreSQL jobs/outbox per the data design; a default in-memory job store is not durable. |
| Authentication tokens | None | **New:** one JWT/OIDC library, e.g. PyJWT with crypto or Authlib (decision in F1-05). | No JWT library is installed. Candidates are unevaluated. |
| Moderation | None | **New:** policy plus checker or provider (decision in I3-05). | No moderation library is installed. |
| Metrics export | None | **New:** exporter undecided (P4-03). | Reuse [`performance.py`](../../../services/performance.py) timers for latency capture. |
| Settings | `python-dotenv` | **Reuse**; no `pydantic-settings`. | Frozen dataclass loader in `_config.py` that raises `ValueError` (the project's fail-fast pattern). |
| Test tooling | `pytest-asyncio>=0.23` | **Reuse.** | [`tests/conftest.py`](../../../tests/conftest.py) uses in-memory SQLite, which cannot test row locks, composite foreign keys or `FOR UPDATE` (H-07). |

## 3. Existing Module Reuse Map

| Module | Verdict | What to take | Verified hazard or limit |
| --- | --- | --- | --- |
| [`services/performance.py`](../../../services/performance.py) | **Reuse** | `timed_stage`, `log_ollama_timings`. Content-free. | Missing server timings are `None`, not `0`. |
| [`services/_language_detection.py`](../../../services/_language_detection.py) | **Reuse** | Deterministic language ID. | Ambiguous or short text returns `None`; treat as "unknown", not English. |
| [`services/hybrid_retriever.py`](../../../services/hybrid_retriever.py) | **Adapt** | `find_facts(query, candidates, limit)` over a caller-supplied candidate list, so scope and level filtering happens first. | Weights are 0.60 BM25, 0.15 semantic, 0.15 graph, 0.10 claim support; it has a per-instance BM25 cache, so build one per class snapshot, never a process-global. No RRF exists in code. |
| [`services/knowledge_graph.py`](../../../services/knowledge_graph.py) | **Adapt** | Graph build and traversal helpers. | In-memory, 610 lines; one instance per snapshot. |
| [`services/model2vec_service.py`](../../../services/model2vec_service.py) | **Adapt** | `batch_semantic_similarity`, content-hash encode cache. | Process singleton; keep cache keys free of tenant text beyond the hash. |
| [`services/console_grounding/`](../../../services/console_grounding/) and [`derivative_of_truth/`](../../../services/derivative_of_truth/) | **Adapt layers 1-3; replace layer 4** | BM25, gradient and spaCy-similarity checks as pluggable checkers. | Layer 4 validates ORG names against persona/project false-positive lists, which fictional canon names would break. Recalibrate every threshold on the NPC labeled set. |
| [`services/llm_output_guard.py`](../../../services/llm_output_guard.py) | **Optional, language-aware only** | Garble detection as one signal. | See H-01. |
| [`services/ollama_service.py`](../../../services/ollama_service.py) | **Do not wrap; use the `ollama` package** | Timing and structured-output ideas. | See H-05. |
| [`services/evidence_relevance.py`](../../../services/evidence_relevance.py) | **Pattern only** | Informative-overlap idea. | Imports English stopwords and avatar evidence classes. |
| [`services/katzilla_telemetry.py`](../../../services/katzilla_telemetry.py) | **Pattern only** | Content-free hashed-query events and `(allowed, reason_code)` results. | See H-03. |
| [`services/avatar_intelligence/_extraction.py`](../../../services/avatar_intelligence/_extraction.py) | **Adapt** | `extract_and_append_knowledge` sentence split and spaCy theme extraction; `_make_extracted_fact_id(source_url, statement)` SHA-256 ID; [`ExtractedFact`](../../../services/avatar_intelligence/_models.py) fields (`statement`, `source_url`, `entities`, `tags`, `confidence`, `primary_category`) as the `fact` candidate shape. | Appends straight to the global `extracted_knowledge.json` with no review, and Model2Vec stamps an SSI component. Return candidates instead; the ID is a dedup signal, `confidence` a reviewer signal (never approval); classify into the character class. |
| [`services/avatar_intelligence/_loaders.py`](../../../services/avatar_intelligence/_loaders.py), [`services/rei_toei/_loaders.py`](../../../services/rei_toei/_loaders.py) | **Adapt for the pilot seed** | `load_avatar_state` (Sam: persona graph, domain packs, extracted knowledge); `load_rei_persona`, `load_rei_domain_knowledge`, `load_strudel_patterns` (Rei). | File-path and env driven (`ReiToeiConfig`). Read once by the seed importer, never at request time. Seeded persona and domain items form the starting snapshot (no XP); extracted knowledge enters as unreviewed `fact` candidates. |
| [`services/avatar_intelligence/`](../../../services/avatar_intelligence/) (other modules) | **Pattern only** | Moderation-event and confidence-decision vocabulary; bounded memory. | File-path singletons; personal persona assumptions. |
| `title_history.jsonl`, `rei_toei_generated_patterns.jsonl`, Buffer/LinkedIn post state, Suno submissions, Rei lyric/Patois quality checks, truth gradient and confidence scores | **Never an XP source** | Signals for reviewers only. | Title history is anti-repetition state; saved patterns are unreviewed output; publishing measures posting, not learning. A generated song or pattern earns XP only after a reviewer approves it as an `exemplar` candidate. |
| [`services/content_curator/_rss_fetcher.py`](../../../services/content_curator/_rss_fetcher.py) | **Adapt parsing; do not reuse fetching** | Feed entry and article text extraction. | See H-02. |
| [`services/database/`](../../../services/database/) | **Pattern only** | `JSONType` (JSON/JSONB `TypeDecorator`), repository style. | See H-06. The 17 SSI tables are not the NPC schema. |
| `services/shared.py`, selection-learning JSONL storage, dual-write writers | **Do not reuse** | None. | Import-time `os.getenv` constants; JSONL and dual-write are not concurrency-safe. |
| `services/pln_inference.py` | **Not needed in P0** | None. | Overlaps unstarted HOPL work. |

## 4. Verified Hazards

- **H-01 Spanish false positive.** `analyse_garble` counts accented lowercase
  Latin words as anomalies. A plain 157-character Spanish paragraph returned
  `garbled=True` (10 accented words, density 6.37), while English returned
  `False`. Do not apply it to non-English NPC output without a language-aware
  variant or a skip.
- **H-02 Fetch bypass.** `_rss_fetcher.py` calls `requests.get(url, timeout=10,
  ...)` with default redirects and no address validation, and
  `feedparser.parse(feed_url)` fetches by itself. No `ipaddress`/private-range
  checks exist anywhere in the repository. The restricted fetcher must own all
  network I/O and hand bytes to parsers. L2-02 spikes connecting to the
  validated IP with a hostname-bound TLS check (`httpx` SNI extension plus Host
  header); this technique is unverified until that spike passes.
- **H-03 Katzilla budget.** The daily check rescans a JSONL file, is a
  non-atomic check-then-call, and is global rather than per tenant. Use
  PostgreSQL atomic reservations for NPC quotas.
- **H-04 English-only helpers.** Stopword and noise filters assume English;
  Japanese extraction is noisier and bypasses the English filters.
- **H-05 Ollama service.** 748 lines (over the repository limit); a sync
  `ollama.Client`; global `OLLAMA_MODEL`, `OLLAMA_NUM_CTX` and
  `OLLAMA_STRUCTURED_OUTPUT` env reads; silent retry on
  `OLLAMA_MODEL_FALLBACK`, which would change the model behind a pinned gate
  version; many persona/LinkedIn/FLUX methods; and a cached global singleton.
  Blocking calls in an async handler can stall workers, so the NPC adapter
  uses `ollama.AsyncClient` or a bounded thread pool.
- **H-06 Database session.** A single global engine that does not set
  `hide_parameters`, and `get_session()` logs the exception text, which could
  include player text. The NPC factory sets
  `hide_parameters=True`, a statement timeout, and logs only error class and
  correlation ID.
- **H-07 SQLite blind spot.** In-memory SQLite cannot verify locking, composite
  foreign keys or `FOR UPDATE`. Add a PostgreSQL fixture gated by
  `NPC_TEST_DATABASE_URL` and skipped when unset, so the default suite stays
  green and CI can opt in.
- **H-08 Python version.** The dev venv is Python 3.12.3, but the `Dockerfile`
  `core_base` stage pins 3.11 (see
  [`docs/docker-deployment.md`](../../../docs/docker-deployment.md)). Until the
  NPC image is decided, write 3.11-compatible code; the recommended path is an
  `npc` Docker stage on the dev Python version after verifying wheel
  availability, leaving the SSI stages unchanged.

## 5. Language Scope and Licenses

**Proposed pilot language: English only** (decision). It avoids the license
review below, the unverified multilingual quality of the default embedding
model, the H-01 false positive and the weaker Japanese extraction. Spanish and
Japanese become a P1 candidate after per-language labeled evaluation and legal
review. Detected-language `None` or an unsupported language **fails closed** to
the creator-approved fallback; it never silently applies English-only checks to
other-language text.

| Component | License (verified) | Note |
| --- | --- | --- |
| spaCy, `en_core_web_md`, model2vec, SQLAlchemy, Alembic, langdetect, APScheduler, `ollama`, Pydantic | MIT | Permissive. |
| rank-bm25, trafilatura 2.0.0, aiohttp | Apache-2.0 (aiohttp Apache-2.0/MIT) | Permissive. |
| networkx, httpx | BSD-3-Clause | Permissive. |
| feedparser | BSD-2-Clause | Permissive. |
| psycopg2-binary | LGPL with exceptions | Review before redistribution in a studio SDK or on-prem bundle. |
| `es_core_news_md` 3.8.0 | **GNU GPL 3.0** | Legal review before any redistributed or on-prem package. |
| `ja_core_news_md` 3.8.0 | **CC BY-SA 4.0** | Legal review before redistribution. Not installed in the dev venv; the Docker image downloads it. |
| Gemma / Qwen model weights | **Not verified** | Add commercial hosting and redistribution terms to the F1-01 approval checklist. |

Licenses were read from installed package metadata and the upstream spaCy model
metadata; they are not legal advice.

## 6. Conventions for `services/npc_engine/`

- **Persistence:** PostgreSQL is the sole system of record. No dual-write, no
  JSON/JSONL fallback. Own `DeclarativeBase` and `MetaData`; Alembic with its
  own version table; `NPC_DATABASE_URL`; a least-privilege role distinct from
  the SSI database user; `hide_parameters=True`; reuse `JSONType`.
- **Configuration:** `NPC_`-prefixed variables loaded after `load_dotenv()`
  into a frozen dataclass that raises `ValueError` on invalid values. Do not
  add NPC settings to `services/shared.py`. Document every variable in
  `.env.example` and [`docs/environment-variables.md`](../../../docs/environment-variables.md).
- **Code rules:** absolute imports (`from services.npc_engine import ...`),
  type hints, `logging.getLogger(__name__)`, specific exceptions, no `print()`,
  no `sys.path` edits, and files under 500 lines. Split into private modules
  with `__init__` re-exports before a file approaches the limit.
- **LLM-call rule:** the repository instruction says all LLM calls go through
  `services/ollama_service.py`. A neutral, tenant-aware adapter conflicts with
  that rule. Recommend a documented exception limited to
  `services/npc_engine/_inference.py` (decision in F1-01); SSI code keeps the
  rule.
- **Logging:** content-free. Log scope IDs, model and policy versions, timings
  and reason codes, never prompts, player text, source bodies or secrets.
- **Tests:** flat `tests/test_npc_<module>.py` files, run as
  `source .venv/bin/activate && python -m pytest -q <paths>` after
  `python -m py_compile <changed_files>`. Mock Ollama, cloud providers, network
  and clock. PostgreSQL integration tests use `NPC_TEST_DATABASE_URL`.
- **Docs and versioning:** update README, `docs/testing-and-dev.md` (measured
  counts only), `docs/docker-deployment.md` and `docs/architecture.md`. If the
  SSI version is bumped, keep `services/shared.py`, README, `.clinerules` and
  `.github/copilot-instructions.md` in sync; `tests/test_version.py` checks it.
- **Repo boundary (decision):** the new package can live in this repository
  under `services/npc_engine/` or in a separate one. This documentation's
  location does not decide that. A separate repository avoids shipping SSI
  personal data and Buffer/Rei generation code with a studio SDK; the Sam and
  Rei pilot seed is imported data, not packaged code.

Proposed layout; split further when a module nears 500 lines:

```text
services/npc_engine/
├── __init__.py            # public re-exports
├── _config.py             # NPC_* settings loader
├── _models.py             # typed domain dataclasses and enums
├── _db_models.py          # own DeclarativeBase and tables
├── _db.py                 # engine/session factory
├── _repositories.py       # scope-enforcing repositories
├── _auth.py               # token and signed-assertion verification
├── _ingestion.py          # restricted fetcher, extraction, candidates
├── _seed.py               # one-time Sam and Rei pilot seed import
├── _retrieval.py          # per-snapshot BM25, embeddings, graph
├── _gate.py               # moderation and truth-gate checkers
├── _xp.py                 # ledger by item type, projection, compensation
├── _inference.py          # Ollama and cloud adapters
├── service.py             # orchestration facade
├── api/                   # routers and Pydantic schemas
└── migrations/            # Alembic environment and versions
```

## 7. Gap Register

| ID | Gap found | Resolved in |
| --- | --- | --- |
| G-01 | Design implied every runtime dependency was new; SQLAlchemy, Alembic, httpx and others already exist. | [Design §2.2 and §5](design.md); section 2 above. |
| G-02 | Alembic is declared but has no configuration, and the codebase uses `create_all`. | F1-03, F1-04; [data design §6](design-data-learning.md). |
| G-03 | Pydantic is installed transitively but not declared. | F1-03. |
| G-04 | Python 3.12 dev venv vs Python 3.11 Docker image. | H-08; F1-01, F1-03, P4-04. |
| G-05 | No SSRF-safe fetch exists; `requests` and `feedparser.parse(url)` bypass any guard. | H-02; L2-02. |
| G-06 | Existing DB session can log parameter text and uses a global engine. | H-06; F1-04. |
| G-07 | In-memory SQLite cannot test locking or composite keys. | H-07; F1-03. |
| G-08 | Garble guard falsely flags Spanish text. | H-01; I3-05. |
| G-09 | Stopword and relevance helpers are English-only. | H-04; L2-03, I3-05. |
| G-10 | Katzilla budget check is global and not atomic. | H-03; I3-02. |
| G-11 | Ollama service has silent model fallback, a sync client and global env reads; the repo LLM-call rule needs an exception. | H-05, section 6; F1-01, I3-03. |
| G-12 | Vector backend was an open item. | Section 2 (Model2Vec matrices by default); L2-04; [data design §2](design-data-learning.md). |
| G-13 | Language scope, Spanish/Japanese model licenses, multilingual embedding quality and LLM weight terms. | Section 5; [PRD companion](prd-pilot-delivery.md); F1-01. |
| G-14 | Env-var, README, testing-doc and version-sync obligations were not planned. | Section 6; P4-07. |
| G-15 | No compose profile, network policy or egress separation for the NPC service. | [API design §4](design-api-operations.md); P4-04. |
| G-16 | Truth-gate layer 4 does not fit fictional canon; thresholds need recalibration. | Section 3; I3-05. |
| G-17 | Sync model calls can block async API workers. | H-05; [API design §4](design-api-operations.md); I3-03. |
| G-18 | No JWT, moderation or metrics library is installed. | Section 2; F1-05, I3-05, P4-03. |
| G-19 | Package and repository boundary was undecided. | Section 6; F1-01. |
| G-20 | Design never named who levels up or modeled Sam and Rei; a blanket no-avatar-data rule blocked them as pilot characters. | Rule 5; [design §1](design.md); FR-09; L2-03. |
| G-21 | XP unit was fact-only, which fits Sam's articles but not Rei's craft. | `fact`/`technique`/`exemplar` items in [design §1](design.md) and [data design §4](design-data-learning.md); FR-10; L2-06. |
| G-22 | Existing `--learn` extraction (`_extraction.py`, `ExtractedFact`) was not in the reuse map. | Section 3; L2-03. |
| G-23 | Publishing outcomes, anti-repetition history and unreviewed generated patterns could be mistaken for learning. | Section 3 "Never an XP source" row; FR-10; L2-06. |

**Existing documentation drift, noted but not changed by this work:** the
truth-gate BM25 threshold default is `1.0` in code and `.env.example`, while
[`docs/derivative-of-truth.md`](../../../docs/derivative-of-truth.md) and the
project instructions say `0.75`; [`docs/knowledge-graph.md`](../../../docs/knowledge-graph.md)
describes 70/20/10 retrieval weights while code uses 0.60/0.15/0.15/0.10; and
recorded test counts differ between `.clinerules` and the project instructions.
Do not copy any of these numbers into NPC work; measure them.
