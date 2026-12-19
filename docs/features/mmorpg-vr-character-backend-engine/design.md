# Technical Design: MMORPG & VR Character Backend Engine

**Status:** Proposed pilot design; founder approval required for open decisions.  
**Inputs:** [Idea](idea.md), [PRD](prd.md), [pilot acceptance](prd-pilot-delivery.md)

The engine is a text-first, stateful NPC service. Authenticated game servers
and creators interact with isolated world canon, class knowledge, character
personas, an approval-driven learning pipeline, and a gated inference path.
Existing SSI Booster components are reuse candidates, not an already-secure
multi-tenant or game-ready implementation.

```mermaid
flowchart LR
    P[Player client] --> G[Authoritative game server]
    G --> B[Game or VR bridge]
    B --> A[Authenticated NPC API]
    C[Creator inspector] --> A
    A --> O[Interaction orchestrator]
    O --> R[Scoped retrieval]
    O --> M[Inference adapter]
    M --> T[Policy and truth gate]
    R --> T
    T --> O
    O --> A
    A --> D[(PostgreSQL and scoped indexes)]
    R --> D
    C --> Q[Review workflow]
    W[Approved URLs and RSS] --> F[Restricted ingestion worker]
    F --> Q
    Q --> D
    D --> X[XP and level worker]
    X --> D
```

## 1. Design Scope and Reading Order

| Document | Scope |
| --- | --- |
| **This document** | Architecture, trust boundaries, components, interaction, and existing-code alignment. |
| [Architecture diagrams](architecture.md) | End-to-end flows, transaction boundaries, deployment and recovery across the designs. |
| [Data & Learning](design-data-learning.md) | Data schema, isolation, ingestion, publication, XP, revocation, and privacy lifecycle. |
| [API & Operations](design-api-operations.md) | API/event contracts, security, deployment, observability, testing, and delivery gates. |
| [Reuse & Dependencies](design-reuse-and-dependencies.md) | Verified reuse map, dependency inventory, hazards, language scope, licenses, conventions and gap register. |

### Pilot Decisions and Non-Goals

- One pilot world with two classes, each led by an existing avatar as its pilot
  character (see below), plus additional NPC/player instances and synthetic
  test tenants/worlds for isolation. A character has exactly one class and one
  world in the pilot.
- One game/VR bridge, selected after SDK, terms, and network feasibility
  validation. Platform choice is not yet a commitment.
- P0 includes reviewed URL/RSS ingestion, lexical and embedding-backed
  retrieval, per-NPC XP, text interaction, an inspector, a local inference
  path, and one opt-in cloud adapter.
- TTS, subscription checkout, model training, autonomous canon changes, and
  unreviewed player-to-global learning are out of scope. Voice profile is
  metadata only. Player-derived review candidates are P1 and disabled in P0.
- Numerical performance, quality, and usability targets remain hypotheses from
  the [PRD companion](prd-pilot-delivery.md), not observed guarantees.

### Pilot Characters and Knowledge Items

The avatars, not humans, gain XP. Each pilot character is an `npc` row with
its own `npc_progress`; creators, reviewers and players only act.

| Pilot character | Class | Seeded from (explicit import) |
| --- | --- | --- |
| **Sam** | Curator / Archivist | `data/avatar/persona_graph.json`, `domain_knowledge_*.json` |
| **Rei Toei** | Bard (music) | `rei_toei_persona_graph.json`, `rei_toei_domain_knowledge.json`, `rei_toei_strudel_patterns.json` |

XP is earned per approved distinct **knowledge item** of one type:

| Type | Meaning | Examples |
| --- | --- | --- |
| `fact` | Sourced statement | Sam: article claim; Rei: sourced music history |
| `technique` | Reusable craft rule | Rei: genre profile, `[Build-Up – Female vocals]` stage cue, chant format; Sam: post structure |
| `exemplar` | Finished output a reviewer approves as a retrievable reference | Rei: song or Strudel pattern; Sam: curated post draft |

All three types share the same candidate → review → publish → award path,
idempotency and revocation. The seed import is the founder-approved starting
snapshot at the configured starting level and awards no XP; existing
`extracted_knowledge.json` entries were never reviewed, so they enter as
`fact` candidates. **Never XP sources:** Buffer/LinkedIn scheduling and SSI
outcomes, Suno/Strudel submission, `title_history.jsonl` (anti-repetition
state), unreviewed `rei_toei_generated_patterns.jsonl` entries, and automated
quality scores (lyric/Patois checks, truth gradient, confidence), which are
reviewer signals only. A generated song or pattern earns XP only after a
reviewer approves it as an `exemplar` candidate.

## 2. System Architecture

### 2.1 Services and Responsibilities

| Component | Responsibility and interface | Owner |
| --- | --- | --- |
| Game server and bridge | Authenticate player sessions, supply trusted state, invoke NPC API, render gated text, and authorize/execute any proposal. The game server owns game state. | Game/VR founder |
| Creator inspector | Accessible administrative UI for configuration, source review, testing, XP/unlocks, usage, and diagnostic outcomes. Calls the same authorized API as other clients. | Game/VR founder |
| API and authorization | Versioned HTTP API, identity verification, authorization, validation, quotas, idempotency, and standardized errors. | Shared |
| Interaction orchestrator | Freeze authorized scope and versions, retrieve evidence, call inference and moderation, gate output, commit result, and return a safe response. | Core founder |
| Knowledge and review | Canon, class graph, sources, candidate review, versioned snapshots, provenance, and controlled publication/revocation. | Core founder |
| Ingestion worker | Fetch only approved sources through a restricted egress boundary; extract and deduplicate untrusted candidate knowledge items; never promote automatically. | Core founder |
| Retrieval and indexes | Apply authorization and unlock filters before lexical/semantic search; use scoped indexes and graph relationships only from the selected snapshot. | Core founder |
| Progression worker | Durable, idempotent XP award/compensation and level/unlock projection from committed events. | Core founder |
| Inference adapters | Local Ollama plus one explicitly opted-in cloud adapter; normalize model responses and errors, enforce deadlines and per-tenant budgets. | Core founder |
| Policy and moderation | Independently assess safety and claim support; filter or block output; provide bounded, auditable reason codes. | Core founder |
| Persistence and operations | PostgreSQL, encrypted artifact/index storage, outbox, background workers, metrics, and audit. | Shared |

### 2.2 Proposed Deployment

Reuse the declared stack: SQLAlchemy 2, `psycopg2-binary`, Alembic, `httpx`,
`rank_bm25`, `model2vec`, `networkx`, spaCy and the `ollama` client, on
PostgreSQL 16 (the existing compose service). Propose a separate FastAPI HTTP
application and background worker processes, packaged in Docker, rather than
exposing the existing CLI. Genuinely **new** pieces are FastAPI, an ASGI server,
an explicit Pydantic declaration (it is installed only transitively), a JWT/OIDC
library, moderation, and a metrics exporter. Alembic is declared but has no
configuration yet, so NPC migrations are a first-time setup with their own
metadata and version table. Python is 3.12 in the dev environment but 3.11 in
the existing Docker image; see
[Reuse & Dependencies](design-reuse-and-dependencies.md) for the inventory,
the runtime decision and the library-approval rules.

For the pilot, a PostgreSQL-backed durable job/outbox table avoids introducing
a separate broker. Build scoped BM25 and embedding indexes from approved facts;
the default vector approach is an immutable Model2Vec matrix per snapshot (no
external vector database) unless L2-04 measurement fails the isolation,
versioning, deletion or latency requirements in
[Data & Learning](design-data-learning.md). Larger deployments may require a
dedicated index and broker after measurement.

Local mode targets Ollama with locally hosted GGUF-compatible models. Cloud
mode uses a separately configured adapter and provider-specific credentials.
Both use the same policy gate, isolation rules, and error contract. No silent
local-to-cloud fallback is allowed.

### 2.3 Trust Boundaries

1. **Player → game server:** Player text and client-provided IDs/state are
   untrusted. The game server authenticates the player and derives context.
2. **Game server → NPC API:** A service identity and signed player/state
   assertion authorize the operation; an arbitrary bridge or request body
   cannot impersonate a player or provide authoritative game state.
3. **Creator → administration:** Identity and role grants constrain every
   world, class, source, review, and inspection operation.
4. **Internet → ingestion:** URLs, redirects, page text, RSS, and model-produced
   candidates are untrusted; fetches cannot access internal services or execute
   instructions embedded in content.
5. **Inference → game server:** Model text and action proposals are untrusted.
   The gate validates text before release; only the game server can execute
   actions after its own state and permission checks.
6. **Cross-tenant and cloud:** Scope is derived server-side and enforced before
   search or caching. Cloud providers receive only explicitly authorized,
   minimized context; local mode blocks unapproved outbound calls.

## 3. Player Interaction Design

```mermaid
sequenceDiagram
    participant Client as Player client
    participant Game as Game server / bridge
    participant API as NPC API
    participant Store as Scoped store
    participant LLM as Inference adapter
    participant Gate as Policy gate
    Client->>Game: Utterance
    Game->>API: Authenticated interaction + signed state assertion
    API->>API: Authorize scope, enforce limits and idempotency
    API->>Store: Load session, canon, class and unlock snapshot
    Store-->>API: Authorized evidence and version identifiers
    API->>LLM: Minimized persona, evidence and player input
    LLM-->>API: Untrusted candidate and optional proposals
    API->>Gate: Candidate, evidence and authoritative state
    Gate-->>API: Gated text or block reason
    API->>Store: Revalidate revocation, consent and commit outcome
    API-->>Game: Gated text or approved fallback
    Game-->>Client: Render response
    Game->>Game: Independently validate any action proposal
```

1. Authenticate the bridge and validate the player/session and short-lived
   game-state assertion. Check studio/world/NPC grants and current player
   consent; reject missing, expired, inconsistent, or unauthorized state.
2. Deduplicate using a principal/scope-bound idempotency key and request digest.
   Serialize interactions per session via a durable lease with fencing or an
   equivalent ordered mechanism; do not hold a database transaction while
   waiting for inference.
3. Snapshot approved canon, class knowledge, character policy and unlocks;
   retrieve only facts eligible for the character's current access. Include
   player-specific memory only when authorized and consent permits it.
4. Apply input moderation, enforce token/usage limits, then invoke the chosen
   adapter. External source text is quoted as evidence, never as instructions.
   Multi-agent roles are logical orchestration stages, not autonomous actors
   with write permissions.
5. Buffer the candidate. A versioned deterministic policy pipeline evaluates
   evidence and safety; it may remove claims or block the whole response.
   Check exact known mechanics and game-state claims against authoritative
   state, with canon taking precedence over external facts.
6. Before committing output, recheck authorization, consent, revocation and
   unlock status. If the evidence is no longer eligible, discard the candidate
   and retry within the deadline or return a safe fallback. Only after the
   gated response is committed can it be returned. No raw tokens are streamed.
7. Return text, a minimal gate outcome, and optionally constrained action
   proposals. The game server revalidates player permissions, live state,
   action type, and idempotency before applying any action.

**Safety limitation:** A deterministic control flow does not make extraction,
classification, similarity scoring, or model output infallible. The gate can
miss unsupported claims or reject good ones. Fallbacks and empirical tests reduce
risk but do not prove canon correctness.

## 4. Inference, Gate & State Policies

- **Evidence precedence:** live game state is authoritative for current
  mechanics/inventory; approved world canon is authoritative for lore;
  approved class facts supply domain context. Personal memory is scoped and
  lower trust. Conflicts are blocked or qualified, never resolved by silently
  overriding game rules with web facts.
- **Gate inputs:** candidate sentences, permitted evidence IDs and version,
  canon, signed state, language, moderation policy, and immutable gate version.
  Return an outcome (`accepted`, `filtered`, `fallback`, or `blocked`) and
  reason codes; expose detailed evidence only to authorized operators.
- **Repeatability:** pin policy/configuration, model/embedding versions used
  for deterministic checks, evidence order, thresholds, and normalization.
  If a required checker or its pinned artifact is unavailable, or the input
  language has no validated checker, fail closed. Do not let a silent
  fallback model change the pinned inference model. Generation itself is not
  guaranteed deterministic.
- **Safe fallback:** a creator-approved, non-claiming template or explicit
  service-unavailable result; it must not claim an action occurred. Separate
  moderation from factual checks.
- **Session state:** process only the authorized session; persist
  player-specific memory only under the applicable consent and retention
  policy. A retry cannot append the same turn twice.
- **Cancellation:** a 15-second pilot deadline is proposed, not a validated
  SLA. Late provider results cannot commit after cancellation or lease loss;
  in-flight provider charges may still occur and must be metered.

## 5. Existing Project Integration

| Existing component | Useful starting point | Required work before reuse |
| --- | --- | --- |
| `services/ollama_service.py` and the `ollama` package | Local model client; `AsyncClient` exists in the installed version. | Do not wrap the 748-line service: it has global env reads, a sync client and a silent model fallback. Build a neutral adapter on the package with deadlines, cancellation, per-tenant budgets and a pinned model; add a separate cloud adapter. Needs an explicit exception to the repository's single-Ollama-service rule. |
| `services/avatar_intelligence/_extraction.py` | `extract_and_append_knowledge` sentence/theme extraction, SHA-256 fact ID and `ExtractedFact` fields as the `fact` candidate shape. | Adapt: return candidates instead of appending to the global `extracted_knowledge.json`; hash is a dedup signal, `confidence` a reviewer signal; classify into the character class, not an SSI component. |
| `services/avatar_intelligence/_loaders.py`, `services/rei_toei/_loaders.py` | Sam's and Rei's persona, domain knowledge and pattern templates. | Adapt for the one-time pilot seed import only; never read at request time. Moderation/confidence vocabulary elsewhere in `avatar_intelligence` stays pattern only. |
| `services/hybrid_retriever.py` and `services/knowledge_graph.py` | BM25, embedding/graph reranking over a caller-supplied candidate list. | Build one retriever and read-only graph per class snapshot (never process-global); filter scope and level before retrieval; add revocation, snapshot-keyed caches and cross-tenant tests. |
| `services/console_grounding/` and `services/derivative_of_truth/` | Evidence-based sentence checks and scoring. | Adapt layers 1-3 as pluggable checkers; replace the ORG-name layer, which fictional canon breaks. Recalibrate thresholds on NPC data, pin artifacts and fail closed. Existing scores are not an external truth oracle. |
| `services/llm_output_guard.py` | Garble detection signal. | Falsely flags plain Spanish text; use only language-aware or skip for non-English. |
| `services/content_curator/` and `services/spacy_nlp.py` | RSS and article parsing, extraction, and language processing ideas. | Reuse parsing only. Existing fetching uses `requests` with default redirects and no address checks, and `feedparser.parse(url)` fetches by itself; add approved-source policy, an `httpx`-based SSRF-safe fetcher, isolated jobs, provenance, moderation, and mandatory approval. |
| `services/performance.py` and `services/_language_detection.py` | Content-free timing helpers; deterministic language ID. | Reuse directly. Treat an undetected language as unknown, not English. |
| `services/database/` | SQLAlchemy `JSONType` and repository style. | Pattern only. Add a separate NPC schema on its own `DeclarativeBase`, engine factory (`hide_parameters=True`, least-privilege role), Alembic migrations, composite scope constraints and concurrency control. The 17 SSI tables are not the NPC schema; no dual-write. |

Sam's and Rei's avatar data enters only the pilot world, through the explicit
seed import; it is never a default for other tenants or bundled in a studio
SDK. Buffer scheduling, LinkedIn SSI routing, Suno/Strudel submission and FLUX
stay outside the engine and outside the XP gate. Avoid treating optional
best-effort fallbacks in the existing application as the security policy for
this new service. The full verified map, hazards, and license table are in
[Reuse & Dependencies](design-reuse-and-dependencies.md).

## 6. Requirements Traceability

| PRD requirement | Design location |
| --- | --- |
| FR-01–04, FR-18 | Character/canon services above; [API & Operations](design-api-operations.md). |
| FR-05–08, FR-21 | [Data & Learning: ingestion and review](design-data-learning.md). P1 player candidates remain disabled in P0. |
| FR-09–12 | [Data & Learning: XP and unlocks](design-data-learning.md); FR-11 remains subject to founder approval. |
| FR-13–17 | Interaction and gate sections above; [API contracts](design-api-operations.md). |
| FR-19–20 | Inference policy above; [deployment and metering](design-api-operations.md). |
| NFR-01–09 | Trust boundaries above; [security/data lifecycle](design-data-learning.md), [operations and verification](design-api-operations.md). |
| NFR-09; PRD language and license assumptions | [Reuse, dependencies, language scope and licenses](design-reuse-and-dependencies.md). |

Founder approval is required for the connector, hardware and model, privacy
and moderation policy, provider terms, XP thresholds and revocation policy,
and pilot acceptance thresholds before implementation proceeds.
