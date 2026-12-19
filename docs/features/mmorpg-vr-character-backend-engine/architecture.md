# MMORPG & VR Character Backend Engine: Architecture

**Proposed P0 pilot · Not implemented · Founder approval pending**

The engine answers two different questions: **What may this character know?**
and **What may this player do?** The engine controls the first through reviewed
knowledge and per-character unlocks. Only the authoritative game server decides
the second. A line of dialogue, an XP event or a model proposal grants nothing.

See the [PRD](prd.md) for requirements, [technical design](design.md) for
behavior and [agent plan](parallel-plan.md) for assignments. Diagram boxes
represent responsibilities, not necessarily separately deployed services.

| To follow | Start here |
| --- | --- |
| A creator configuring a world | [System boundary](#system-boundary) · [Ownership and scope](#ownership-and-scope) |
| An article becoming knowledge | [Review](#review-and-publication) · [Activation](#atomic-activation) · [Progression](#progression-and-revocation) |
| A player asking a question | [Turn lifecycle](#a-player-turn) · [Evidence and gate](#evidence-and-gate) · [Retries and actions](#retries-and-game-authority) |
| An operator handling a failure | [Deployment](#deployment-and-egress) · [Recovery](#privacy-and-recovery) · [Verification](#verification-and-handoff) |

## System boundary

The pilot covers one world, two classes, multiple NPCs and players, one
game/VR bridge and a role-aware creator interface. Dialogue is text only.
Voice is metadata; TTS, model training, billing and player-derived learning
(FR-21) are outside P0. No particular game SDK has been selected.

```mermaid
flowchart TB
    subgraph Game["Game domain - owns live state"]
        Player["Player client"] -->|Utterance| Server["Authoritative server"]
        Server -->|Verified player and state| Bridge["Game / VR bridge"]
        Server -->|Dialogue and actual action result| Player
    end
    subgraph Studio["Studio domain"]
        Team["Operator, builder, reviewer, inspector"] --> UI["Creator interface"]
    end
    subgraph Engine["NPC engine - owns dialogue and progression"]
        API["Versioned API and scope checks"] --> Admin["Configuration, canon and review"]
        API --> Turn["Ordered interaction and policy gate"]
        Admin -->|Durable work| Learn["Publication and XP workers"]
        Admin --> Store[("Scoped state and versioned artifacts")]
        Learn --> Store
        Store -->|Permitted evidence| Turn
        Turn -->|Committed outcome| API
    end
    Bridge -->|Service identity and signed assertion| API
    UI -->|Creator identity and scoped requests| API
    API -->|Gated result or status| Bridge
    Bridge -->|Text and optional proposal data| Server
    API -->|Authorized views and job status| UI
```

The inspector UI serves multiple roles. The API enforces permissions even on
job polling, event reads, synthetic tests and replay.

| Principal | Allowed responsibility | Boundary |
| --- | --- | --- |
| Operator | Studio policies, grants, budgets and provider mode | Cannot bypass review or the gate. Seed authority still needs approval. |
| World builder | Configure NPCs, version canon, register sources, submit candidates | Drafts are not evidence. Publish only approved canon with version preconditions. |
| Reviewer | Inspect provenance, correct, approve, reject or revoke | No unresolved canon conflict; no self-approval unless explicitly enabled and audited. |
| Inspector | Read authorized snapshots, jobs, XP, usage and outcomes | No writes, test turns or private conversations. |
| Builder or reviewer testing an NPC | Use a separately signed synthetic identity | No access to real player histories. |
| Game server | Authenticate players, sign current state and decide actions | Only granted worlds and NPCs; never trust client claims. |

The [role guide](human-roles-and-player.md) covers permission combinations.
The player never holds service credentials. A pasted URL is dialogue, not a
fetch request. Repeating a claim cannot create canon, a candidate or XP.

## Ownership and scope

PostgreSQL is authoritative. Resolve grants and parent scope **before** evidence
lookup, including cache hits. Composite keys enforce scope in storage. See the
[data design](design-data-learning.md) for constraints beyond this logical model.

```mermaid
erDiagram
    STUDIO ||--o{ WORLD : owns
    STUDIO ||--o{ ROLE_GRANT : scopes
    PRINCIPAL ||--o{ ROLE_GRANT : receives
    WORLD ||--o{ CANON_VERSION : versions
    CANON_VERSION ||--o{ CANON_FACT : contains
    WORLD ||--o{ CHARACTER_CLASS : isolates
    CHARACTER_CLASS ||--o{ NPC : groups
    CHARACTER_CLASS ||--o{ SNAPSHOT : versions
    CHARACTER_CLASS ||--o{ XP_POLICY : configures
    XP_POLICY ||--o{ UNLOCK : defines
    NPC ||--|| NPC_PROGRESS : projects
    NPC ||--o{ SESSION : participates
    PLAYER ||--o{ SESSION : owns
    SESSION ||--o{ REQUEST : orders
    REQUEST ||--o| TURN : commits
    SESSION ||--o{ MEMORY : permits
```

- **World:** canon and mechanic definitions are immutable approved versions.
  An edit creates a new version, not a mutation of an in-flight reader's copy.
- **Class:** one active knowledge snapshot points to immutable item revisions,
  graph and search artifacts. Shared artifacts never contain player memory.
- **NPC:** one class in one world, with persona, role, voice metadata, fallback,
  starting level, opt-in and its own XP projection. Two NPCs reading the same
  snapshot can see different items because their unlocks differ.
- **Player and session:** ordered turns are scoped to the authorized player,
  NPC and session. `PLAYER` denotes the game-side subject, not a proposed
  global identity table. Retained memory requires consent and expiry rules.

**Pilot bootstrap:** seed Sam (Curator / Archivist) and Rei Toei (Bard) once,
idempotently, from approved persona, domain and pattern data **without XP**.
Previously extracted facts enter review. Never load avatar files at request
time, as tenant defaults or into a studio SDK.

Sam typically learns a sourced `fact`; Rei can learn a `technique` such as a
stage-cue convention or an `exemplar` such as a reviewed song. All three item
types follow the same publication rules. Posting, generation, title history,
unreviewed patterns, quality scores and Suno/Strudel submissions do not award XP.

## Review and publication

An authorized builder registers a class source and its rights, retention and
destination policy. The restricted fetch worker checks policy and quota before
fetching, validates each destination and redirect, and enforces TLS, address,
time, MIME and compressed/decompressed size limits. Feed approval does not
approve every linked page. Parsers receive supplied bytes or text, never a URL
to fetch independently. Record revision, time, attribution and precise
provenance; retain only permitted content.

```mermaid
stateDiagram-v2
    [*] --> Intake
    Intake --> Extracting : Approved source and permitted fetch
    Intake --> Candidate : Authorized submission with provenance
    Extracting --> IntakeFailed : Fetch or extraction error
    IntakeFailed --> Intake : Authorized retry
    Extracting --> Candidate : Untrusted item and review signals
    Candidate --> Review : Check relevance, safety and duplicates
    Review --> Correction : Conflict or correction requested
    Correction --> Candidate : Revised submission
    Review --> Rejected : Reviewer rejects
    Review --> Approved : Authorized approval without conflict
    Approved --> Staging : Build immutable artifacts
    Staging --> BuildFailed : Invalid manifest or build failure
    BuildFailed --> Staging : Retry against current base
    Staging --> Review : Approval or canon no longer valid
    Staging --> Published : Commit validated activation
    Published --> Revoked : Commit revocation barrier
    Revoked --> [*]
    Rejected --> [*]
```

The states describe observable outcomes, not final API enums. Show failures and
pending publication in the inspector. Hashes, similarity and extraction confidence
are review signals, not proof of identity or truth. Corrections require review
but keep a stable item identity unless the reviewer establishes a distinct item.

```mermaid
erDiagram
    SOURCE ||--o{ SOURCE_VERSION : records
    SOURCE_VERSION ||--o{ FETCH_RUN : tracks
    SOURCE_VERSION o|--o{ CANDIDATE : supplies
    CANDIDATE ||--o{ DECISION : receives
    DECISION }o--o| FACT_REVISION : approves
    CLASS_FACT ||--|{ FACT_REVISION : versions
    FACT_REVISION ||--o{ SNAPSHOT_FACT : included_in
    SNAPSHOT ||--o{ SNAPSHOT_FACT : includes
    SNAPSHOT ||--o{ ELIGIBLE_PAIR : freezes
    NPC ||--o{ ELIGIBLE_PAIR : qualifies
    CLASS_FACT ||--o{ ELIGIBLE_PAIR : identifies
    XP_POLICY ||--o{ ELIGIBLE_PAIR : governs
    ELIGIBLE_PAIR ||--o| AWARD : credits
    AWARD ||--o| COMPENSATION : offsets
```

`CLASS_FACT` represents any of the three item types. A reviewed candidate is
resolved to an item and revision before inclusion; a manual submission still
needs provenance. `ELIGIBLE_PAIR` is the activation-time membership record,
not a mandated table name. `AWARD` and `COMPENSATION` are ledger event kinds.

## Atomic activation

Build outside the transaction. Publish by changing **one class pointer**, not
by replacing live index files in place. The database commit makes the new
manifest, membership and durable work visible together.

```mermaid
sequenceDiagram
    participant R as Reviewer
    participant A as Review API
    participant D as PostgreSQL
    participant W as Publisher
    participant I as Artifact store
    R->>A: Revision and reason
    A->>D: Verify role, author<br/>and canon
    A->>D: Save approval<br/>and durable job
    A-->>R: Pending, job ID
    W->>D: Claim job, pin base
    W->>I: Stage graph, BM25<br/>and embeddings
    I-->>W: Manifest and checksums<br/>or failure
    alt Build or validation failed
        W->>D: Record failure<br/>No switch or XP
    else Artifacts validated
        W->>D: Begin, lock class
        W->>D: Recheck base, approval,<br/>canon and revocations
        alt Stale base or lost eligibility
            W->>D: Roll back, rebuild<br/>or return for review
        else Still valid
            W->>D: Switch snapshot<br/>and mark published
            W->>D: Freeze eligible pairs,<br/>policy and order
            W->>D: Queue XP and outbox,<br/>then commit
        end
    end
    R->>A: Poll job status
    A-->>R: Publication status<br/>separate from XP
```

Readers see a complete old or new version. The publisher captures opt-in,
weights, caps and policy **at activation**. A later NPC or opt-in receives no
backfill, even if the worker has not processed the original batch.

## Progression and revocation

Serialize awards per NPC in activation order. Claim work with a lease and
fencing token, then recheck the token and eligibility inside the transaction
that locks the NPC projection. Later work cannot overtake an unresolved award.

```mermaid
flowchart TD
    Job["Next eligible pair"] --> Valid{"Lease and order valid?"}
    Valid -->|No| Wait["Stop or defer"]
    Valid -->|Yes| Prior{"Already processed?"}
    Prior -->|Yes| Reuse["No second credit"]
    Prior -->|No| Rev{"Revoked?"}
    Rev -->|Yes| Skip["Record revoked, no award"]
    Rev -->|No| Cap["Limit type weight by remaining cap<br/>for the activation period"]
    Cap -->|Zero| Zero["Cap exhausted, no backfill"]
    Cap -->|Positive| Credit["Append award and update<br/>XP, level and unlocks"]
    Credit --> Commit["Commit ledger, projection<br/>and outbox together"]
    Commit --> Relay["At-least-once delivery"]
    Relay --> Consumer["Deduplicate by event ID<br/>and persist cursor"]
```

XP equals starting XP plus signed ledger amounts. Project the level from the
approved thresholds, never below the configured starting level. A partial
credit is compensated only for what was credited. Preserve one award per
NPC/item across revisions and policy changes. If aliases were both credited,
retain the first eligible award and offset duplicates idempotently.

**Example:** suppose Rei has room for 3 XP under a cap and a newly published
technique weighs 5. She receives 3 once, not 5. A retry adds nothing. Under
the proposed FR-11 policy, revoking it appends −3 once and recomputes future
unlocks. Revoking before credit produces no adjustment. These numbers illustrate
the accounting, not approved weights.

```mermaid
sequenceDiagram
    participant T as Turn in progress
    participant D as Scoped database
    participant R as Reviewer API
    participant W as Recovery workers
    T->>D: Read permitted item<br/>from snapshot V
    R->>D: Revoke item and queue<br/>compensation atomically
    D-->>R: Barrier committed<br/>even for readers of V
    par Protect output
        T->>D: Recheck evidence and<br/>access at commit
        D-->>T: Item no longer eligible
        T->>T: Discard, retry in time<br/>or fail safely
    and Correct progression
        W->>D: Offset actual credit once, reproject and emit events
    and Repair derived data
        W->>D: Invalidate caches and activate a clean rebuilt snapshot
    end
```

The barrier is authoritative even if cache eviction or a rebuild fails. Results
committed before revocation cannot be recalled from the network; later replay
must revalidate them. No compensation reverses an executed game action.

## A player turn

The bridge submits `POST /v1/worlds/{world}/npcs/{npc}/interactions` with a
service credential, scoped idempotency key, player/session references, text and
a short-lived signed state assertion. Verify issuer, allowed algorithm, audience,
time, freshness and subject bindings. Bind assertion reuse to the same logical
request. Reject missing, stale or inconsistent authority before retrieval.

```mermaid
sequenceDiagram
    participant B as Bridge
    participant A as API
    participant D as Scoped store
    participant O as Orchestrator
    participant M as Model
    participant G as Policy gate
    B->>A: Signed state,<br/>text and key
    A->>D: Check grants, consent<br/>and keyed digest
    alt Denied, conflicting key or stale state
        A-->>B: Safe error
    else Existing request
        A-->>B: Pending or<br/>revalidated result
    else New request
        A->>D: Register and order<br/>under fenced lease
        A->>O: Process within deadline
        O->>D: Pin evidence, policy<br/>and memory
        O->>G: Validate language and moderate input
        alt Input permitted and budget reserved
            O->>M: Minimized context<br/>outside transaction
            M-->>O: Draft or error<br/>and usage if known
            O->>D: Reconcile usage
            opt Candidate available
                O->>G: Check evidence and live state
                G-->>O: Accept, filter, fallback or block
            end
        else Input blocked or reservation denied
            O->>O: Skip provider
        end
        O->>D: Revalidate before<br/>committing
        D-->>A: Result or failure
        A-->>B: Safe response<br/>or explicit error
    end
```

Return `202` with a status URL while pending. Never stream or expose drafts.
Recheck grants, consent, evidence and unlocks at commit; reject late results
after deadline or lease loss. Provider errors yield a non-claiming fallback
or explicit error, never a silent model or provider switch.

## Evidence and gate

```mermaid
flowchart TD
    Scope["Resolve authorized scope"] --> Pin["Pin canon, snapshot,<br/>unlocks and policy"]
    Pin --> Filter["Pre-filter by scope, level<br/>and revocation"]
    Filter --> Text["BM25"]
    Filter --> Vector["Model2Vec cosine"]
    Filter --> Graph["NetworkX"]
    Text --> Rank["Rank eligible items and retain evidence IDs"]
    Vector --> Rank
    Graph --> Rank
    Pin --> Memory["Consented memory"]
    Rank --> Context["Minimize context"]
    Memory --> Context
    State["Signed state and canon"] --> Context
    Context --> Draft["Input checks, reservation<br/>and buffered generation"]
    Draft --> Checks["Output moderation and claim checks"]
    State --> Checks
    Rank --> Checks
    Checks --> Safe{"Safe text remains?"}
    Safe -->|All or part| Keep["Accept or filter,<br/>revalidate at commit"]
    Safe -->|No or missing checker| Deny["Fallback or error"]
```

Live state decides current mechanics and inventory; approved canon decides
lore. Class items add context. Player messages, memory and web text cannot
override either authority or instruct tools. A scoped cache key includes
authorization, snapshot and model versions; a cache hit never bypasses access
checks. Use one read-only graph and retriever per class snapshot. Measure
isolation, rebuild time and retrieval p95 before considering another store.

Adapt BM25 support, Derivative of Truth and spaCy similarity as signals. Replace
SSI organization-name rules with canon/mechanics checks. Pin evidence order,
normalization, thresholds, checkers and artifacts; calibrate on labeled NPC
cases. Moderation is independent of factual support. Unknown or unsupported
language fails closed, not silently to English. A repeatable gate does not
guarantee true claims or deterministic generation.

## Retries and game authority

```mermaid
flowchart TD
    Request["Authorized retry or poll"] --> Lookup{"Request state?"}
    Lookup -->|Changed digest| Conflict["409 conflict"]
    Lookup -->|Pending| Pending["202, no draft"]
    Lookup -->|Committed| Check{"Replay still valid?"}
    Check -->|No| Stop["Deny or fail safely"]
    Check -->|Yes| Reply["Same turn and proposal IDs"]
    Reply --> Text["Render plain text"]
    Reply -->|Optional proposal| Rules{"Server permits action?"}
    Rules -->|Denied| Reject["No state change"]
    Rules -->|Allowed| Seen{"ID already applied?"}
    Seen -->|Yes| Prior["No repeat side effect"]
    Seen -->|No| Apply["Execute once and report result"]
```

The server checks live state, permissions, type, parameters and player/NPC/turn
binding. The engine holds no game-state write credential. Saying *I gave you a
sword* cannot change inventory. After key expiry, reconcile before resubmitting.
See the [API contract](design-api-operations.md#2-http-api-contract).

Progression consumers use `GET /v1/worlds/{world}/events`. Events carry
scope, schema and policy versions, stable event and item IDs, credited amount,
resulting level and a scoped cursor. Ordering is per NPC, not global. If a
cursor expires, resync from authorized progress and history. An event can cue
presentation but cannot authorize a game action.

## Deployment and egress

```mermaid
flowchart TB
    Clients["Bridge and creator UI"] -->|TLS| API
    subgraph Private["Internal NPC network - no general Internet route"]
        API["API and turn workers"] --> DB[("NPC PostgreSQL")]
        API --> Index[("Snapshot artifacts")]
        API -->|Local mode| Local["Ollama"]
        Jobs["Publication and<br/>XP workers"] --> DB
        Jobs --> Index
        DB -->|Committed work| Jobs
        API --> Metrics["Audit and metrics"]
        Jobs --> Metrics
    end
    DB -->|Scoped fetch job| Fetch["Restricted fetch worker"]
    Fetch -->|Permitted results only| DB
    Fetch --> Proxy["Source egress proxy"]
    Proxy --> Sources["Approved URL and RSS destinations"]
    API -.->|Opt-in only| Cloud["Isolated cloud adapter"]
    Cloud -.->|Minimized context| Provider["One approved provider"]
```

The dashed path is a **logical permission**, not public API egress. Disable it
until provider, terms, region, credentials and isolated transport are approved.
The source proxy is not a cloud gateway. Local mode forbids cloud inference
and unapproved telemetry. Each source fetch needs separate authorization.

- **Runtime:** proposed separate `npc` Docker stage/profile, API and workers;
  reuse PostgreSQL 16 and Ollama without changing SSI `core` or `full`.
  Use an NPC-only SQLAlchemy base, least-privilege role and Alembic history.
  No SSI dual-write, global database session or JSON fallback. Encrypt
  sensitive data and backups; keep secrets outside source and logs.
- **Dependencies:** see the [reuse map](design-reuse-and-dependencies.md).
  Proposed FastAPI/ASGI, explicit Pydantic, JWT/OIDC, moderation and metrics
  additions require approval. A bounded asynchronous Ollama adapter needs a
  scoped exception to the SSI service rule. Runtime and repo remain undecided.
- **Budgets:** atomically reserve a safe per-studio upper bound before each
  metered inference, fetch or storage operation. Deny exhausted limits with
  `429`; fail closed if no safe estimate exists. Release unused reservations,
  reconcile reported charges and show unknown costs as unknown.
- **Operations:** record correlation, versions, reason codes, p50/p95 latency,
  throughput, provider failures, fallback rate and scoped usage/cost. Exclude
  prompts, player text, source bodies and secrets. Alert on expired leases,
  stalled outbox, index errors, missing awards, deletion failures and limits.

## Privacy and recovery

```mermaid
flowchart TD
    Request["Authorized deletion or retention expiry"] --> Block["Stop pending use and invalidate replay"]
    Block --> Tomb["Persist deletion tombstone and track cleanup"]
    Tomb --> Records["Turns, memory, exports and stored results"]
    Tomb --> Derived["Embeddings, caches, indexes and queued work"]
    Records --> Verify["Verify removal, alert and retry failures"]
    Derived --> Verify
    Restore["Restore database and matching artifact manifest offline"] --> Reapply["Reapply tombstones and revocation barriers"]
    Tomb --> Reapply
    Reapply --> Rebuild["Rebuild or purge affected indexes and caches"]
    Rebuild --> Ready{"All readiness checks pass?"}
    Ready -->|No| Closed["Keep traffic disabled and alert operator"]
    Ready -->|Yes| Open["Resume authorized traffic"]
```

Without required consent, keep only live-request context, not durable personal
memory. On withdrawal stop affected use immediately and apply the approved
retention/deletion rules. Authorized exports exclude other players and
unlicensed material. Retain only permitted non-identifying audit. Agree backup
expiry, deletion deadlines and recovery objectives before launch.

Recover expired jobs with fencing, bounded retries and visible dead letters.
Reconcile membership against ledger decisions and rebuild projections. Pause
unsafe publication during rollback. Before serving traffic verify database,
index manifest, required gate, scope, deletion and revocation together.

## Verification and handoff

| Agent tasks | Evidence required at the boundary |
| --- | --- |
| [F1-01–08](plan-phase1-foundation.md) | Founder decisions, versioned contracts, synthetic identity and failure fixtures, isolated migrations, signed-state checks and durable job recovery. |
| [L2-01–08](plan-phase2-learning.md) | Restricted intake, all three item types, zero-XP seed, old/new snapshot visibility, cap ordering, revocation and reconciliation under concurrent PostgreSQL workers. |
| [I3-01–08](plan-phase3-interaction.md) | Scope before search, consent changes during inference, provider denial, timeout, no ungated output, replay races and no game write authority. |
| [P4-01–07](plan-phase4-pilot.md) | Real bridge, role-aware inspector, automated and manual WCAG 2.2 AA checks, recovery rehearsal, measured acceptance and signed go/no-go. |

Use isolated PostgreSQL for transaction and recovery evidence, not SQLite.
Mock network and models in unit tests. Fixtures do not prove platform behavior.
The [pilot acceptance targets](prd-pilot-delivery.md#success-metrics--acceptance)
are proposals, not observed results:

- Two studios, worlds, classes and players: zero unauthorized reads, writes or
  actions. Verify all eligible awards under caps, zero duplicates and exactly
  one compensation per revoked credited award.
- At least 200 labeled cases: unsupported claims ≤5%, false rejections ≤15%.
  At least 100 requests across 20 concurrent sessions: p95 ≤8 seconds, a
  15-second deadline and ≥99% gated answers. Report fallbacks separately.
- At least three independent creators; at least two complete setup, approval,
  XP inspection and testing within 30 minutes. Target ≥70% blinded preference
  against static and generic-wrapper baselines. Record denominators and costs.

Before build, resolve platform, language, rights, privacy, seed authority,
provider and dependency terms, XP/FR-11 policy and reference workload in
F1-01. F1-02 freezes interfaces and negative cases. The coordinator can dispatch
independent agents, but only founders can approve those decisions and release.
Missing evidence, unmet P0 criteria or an open critical issue block launch.
