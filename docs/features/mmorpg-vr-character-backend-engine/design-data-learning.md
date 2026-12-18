# Technical Design: Data, Knowledge & Progression

[Architecture overview](design.md) | [API & Operations](design-api-operations.md) |
[Reuse & Dependencies](design-reuse-and-dependencies.md) | [PRD](prd.md)

**Status:** Proposed pilot design. Terms, thresholds, retention, and revocation
behavior require founder approval. The existing SSI Booster data is not a
multi-tenant NPC data store.

```mermaid
flowchart LR
    S[Approved source] --> F[Restricted fetch]
    F --> C[Untrusted candidates]
    C --> V[Checks and review]
    V -->|Reject or conflict| H[Review history]
    V -->|Approve| I[Build and validate snapshot]
    I -->|Failure| E[Visible failure and retry]
    I -->|Atomic activation| K[Published class snapshot]
    K --> J[Durable XP work]
    J --> L[Per NPC award ledger]
    L --> U[Level and unlock projection]
    R[Authorized revocation] --> K
    R --> L
```

## 1. Data Model and Constraints

The following is a logical PostgreSQL model, not an existing schema or a
complete physical DDL. Identifiers are opaque UUIDs; each scoped row includes
its parent scope and timestamps. Enforce ownership using composite unique
keys and composite foreign keys, not only application-supplied IDs.

| Entity | Important fields and invariants |
| --- | --- |
| `studio`, `world` | World belongs to one studio; policies and encryption keys have explicit ownership. |
| `principal`, `grant` | Principal type, studio/world scope, role, status; role bindings resolve from authenticated credentials. |
| `character_class`, `npc` | Class belongs to a world; NPC belongs to the same world and one class; NPC stores persona, voice metadata, fallback, initial level and opt-in. |
| `canon_version`, `canon_fact` | Immutable version and fact identity, approval/status, provenance, mechanics/lore type; active version selected per world. |
| `source`, `source_version`, `fetch_run` | Class scope, approved URL/feed and rights/fetch policy, fetch timestamp/status and content digest; persisted content subject to policy. |
| `candidate`, `review_decision` | Source/version, extracted text and provenance, duplicate/conflict/safety signals, reviewer, decision, time, reason, and audit history. |
| `class_fact`, `fact_revision` | Stable knowledge-item identity, `item_type` (`fact`, `technique`, `exemplar`) and class scope; revisions, provenance, review outcome, eligibility, level requirements, and revocation status. Items and source revisions are distinct identities. |
| `graph_node`, `graph_edge` | Approved, typed entities and relationships with same-world/class scope, provenance, and snapshot membership; cross-class edges and unapproved endpoints are prohibited. |
| `knowledge_snapshot`, `snapshot_fact` | Immutable, versioned class membership with fact revision and index/model manifest; one active snapshot pointer per class. |
| `progression_policy`, `unlock` | Immutable policy version: positive weights, caps, thresholds and approved lore/dialogue unlock mappings. Validate ordering and bounds before activation. |
| `xp_event`, `npc_progress` | Immutable award or compensation, NPC/item/item type/policy/snapshot and amount; unique award per NPC/item and unique compensation per award. Projection contains XP, level and revision for each character, including the Sam and Rei pilot characters. |
| `session`, `turn`, `memory` | Studio/world/NPC/player scope, turn sequence, consent/retention reference and expiry; player-specific records remain private to the authorized player/session. |
| `interaction_request`, `job`, `outbox` | Scoped idempotency digest, execution status and bounded result reference; durable work, lease/fencing, retries and event delivery state. |
| `usage_event`, `audit_event` | Metered resource dimensions, actor/action, scope, timestamp and bounded reason; no secrets or raw player text in ordinary logs. |

Use schema migrations and database constraints for status transitions,
nonnegative configured caps and XP amounts, ordered level thresholds, allowed
roles, and relationships. Define `studio_id` on every tenant-owned record;
enforce world/class/NPC relationships in composite foreign keys. A stable fact
ID is retained across source revisions and fact corrections; a genuinely new
fact gets a new identity after duplicate review. Hash/similarity signals assist
deduplication but do not alone prove two statements have the same meaning.
Merging a duplicate must preserve prior awards and prevent new awards for
either identity; record aliases and perform the merge under class lock. If
both identities were already credited to one NPC, retain the first eligible
award and append an auditable, idempotent adjustment for each duplicate award.

## 2. Scope Enforcement and Retrieval

- Authorize every request against current principal grants and resolved
  studio/world/class/NPC/session/player membership. Missing or ambiguous scope
  fails closed. Never accept scope exclusively because it appears in a request.
- Fetch approved canon from the authorized world, approved facts from the
  NPC's class and selected snapshot, and memories from the authorized player
  and NPC/session only. Filter level-gated items before they enter the search
  candidate set, prompt, or evidence response.
- Lexical and vector indexes are physically partitioned by scope or provide
  server-enforced pre-search filters with equivalent isolation. Verify that
  approximate search never ranks across unauthorized scopes. Use composite
  scope plus snapshot, embedding version, and authorization context for cache
  keys. Do not mix private player memory into shared class indexes.
- Defense in depth may include PostgreSQL row-level security with request
  context set transaction-locally; it does not replace authorization or
  secure indexes. Background work receives explicit scopes, not a bypassing
  application superuser.
- Source/index artifacts inherit their tenant scope and access policy. Index
  rebuilds use immutable manifests and an atomic active-pointer switch.
  Version and authorization checks apply to inspection, search, events and
  idempotent result replay as well as ordinary reads.
- **Pilot vector backend (proposed default):** no external vector database or
  pgvector. Each snapshot artifact holds an immutable Model2Vec embedding
  matrix (model name and version in the manifest); retrieval scores only the
  scope- and level-filtered candidate set with cosine similarity, and BM25 and
  graph objects are built per snapshot, never as process-globals. L2-04 must
  measure isolation, rebuild time and p95 retrieval at pilot scale; only a
  failed measurement justifies an indexed store.
- **Language policy:** the proposed pilot language is English. Detect the
  language of player input and candidate text; an unsupported or undetectable
  language fails closed to the creator-approved fallback rather than applying
  English-only checks. Multilingual support needs per-language labeled
  evaluation and a license review of language models first.

## 3. Source Intake, Review and Publication

### 3.1 Intake

1. An authorized creator registers an explicit URL or RSS feed, class, fetch
   schedule, allowed content handling, attribution, and rights policy. Feed
   entries may be fetched only under explicit approved destination rules; a
   feed does not grant unrestricted access to the Internet.
2. Before each request and redirect, validate the scheme and approved
   destination. Resolve and reject loopback, private, link-local, metadata,
   multicast and otherwise prohibited addresses, including IPv6 variants;
   connect to an approved resolved address and verify TLS/hostname to prevent
   DNS rebinding. Recheck redirects and enforce port, hop, byte, MIME type,
   decompression, and deadline limits. Do not forward credentials or execute
   page scripts. Apply egress firewall/proxy restrictions independently.
3. Check source policy and applicable site/rights rules before fetch and
   retention. A blocked or unverifiable source is visible as a failure, not a
   successful empty fetch. Store only permitted artifacts and attribution.
4. Extract candidates with source revision and precise provenance. Evaluate
   format, relevance, duplicate/conflict and safety signals; checks are
   advisory rather than truth proofs. Store a reviewable result, or a visible
   failure without publishing facts or awarding XP.

### 3.2 Review and Atomic Publication

- Reviewers see source, timestamp, class, extracted text, origin, status and
  reasons. An authorized reviewer may reject, request correction, or approve
  a nonconflicting candidate. Unresolved canon conflict prevents approval.
- Approval is a request to publish, not immediate retrievability. Build a new
  immutable class snapshot and lexical/embedding indexes in staging; validate
  the membership, manifest, scope, embedding model and checksums. A failed
  build remains visible/retryable; the old snapshot stays active and no XP
  is created for the failed candidate.
- In one database transaction, lock the class activation row; recheck candidate
  approval, current canon, revocations and base snapshot. If stale, rebuild
  against the latest state. Otherwise persist the new snapshot and active
  pointer, mark decisions published, capture eligible NPC/item/policy pairs,
  and enqueue durable progression jobs/outbox events. A reader sees either the
  old fully validated snapshot or the new one, never an intermediate index.
- Capture eligible NPCs and their opt-in, weights, caps, and policy version at
  activation. NPCs created or opted in later receive no retroactive awards.
  Large batches must preserve this activation-time boundary using an immutable
  membership snapshot; do not silently omit eligible NPCs.
- Repeated fetches, approvals and source revisions resolve to existing fact
  identity. A material correction needs review and a new fact revision;
  corrections do not automatically award XP again. An approved genuinely
  distinct item may receive its own identity and award.

### 3.3 Revocation and In-Flight Work

An authorized reviewer revokes a fact by recording the reason, disabling its
eligibility, and enqueueing one compensating operation for each original award
in the same transaction. The revocation registry is checked independently of
the current index, so an old index cannot return it after revocation commits.
Rebuild and atomically activate a clean snapshot asynchronously; failures are
visible and do not reactivate the fact. Apply the same control to revoked
canon and disable stale cached evidence and response replay.

Before committing an interaction, revalidate its evidence and access against
current revocation, consent, and level state while coordinating with revocation
updates. An answer committed before a revocation cannot be recalled from an
already-sent client or network buffer; replays after revocation must revalidate
and return a safe result rather than disclose stale text. Regeneration after a
failed revalidation must remain within the request deadline.

## 4. XP, Levels and Recovery

### 4.1 Proposed Ledger Semantics

- An eligible, approved **distinct knowledge item** (`fact`, `technique` or
  `exemplar`; see [design §1](design.md)) is the unit of award, not a page,
  fetch, embedding, player message, post, or song submission. Every NPC/item
  pair has at most one award across all snapshot, source and policy versions;
  the policy sets a weight per item type. The pilot seed import is the starting
  snapshot and awards nothing. Publishing outcomes, `title_history.jsonl`,
  unreviewed generated patterns and automated quality scores never create
  candidates or awards on their own.
- The activation transaction captures the policy version, NPC opt-in, fact
  identity, activation time, configured weight and ordering key. Apply caps
  deterministically per NPC in activation order. Serialize each NPC's
  pending awards in that order; later jobs cannot overtake unresolved earlier
  jobs. Attribute cap periods using activation time, not worker execution
  time. Record a zero-credit
  cap-exhausted disposition where applicable; it is not later backfilled.
  A partially capped award records the amount actually credited.
- In one transaction per NPC, lock its progression row; use uniqueness on
  `(studio_id, npc_id, fact_id, award_type)` and on compensation's original
  event reference; insert the award, update the projection, and create
  level/unlock outbox events atomically. Duplicate work checks the existing
  decision and does not apply the amount again.
- Derive XP from configured starting XP plus the sum of ledger amounts.
  Thresholds map XP to a level, never below the NPC's configured starting
  level. Store the policy/threshold version used and recompute projections
  atomically on approved policy changes. Current level gates retrieval and
  does not grant game actions.
- On revocation, append at most one negative compensation equal to each
  original credited award; recompute XP, level and future unlock access.
  If revocation precedes award execution, the worker records a revoked/no-award
  disposition. No compensation is created for an award that did not occur.
  Historical game-server actions are not rolled back.
- Founders must approve FR-11's loss-of-unlock behavior and all policy-change,
  cap-period and ordering semantics before the build. Inspector shows
  pending, credited, skipped, compensated and failed status distinctly.

### 4.2 Concurrent Workers and Failure Handling

Jobs are claimed with leases and fencing tokens; workers revalidate job and
fact status inside the transaction that changes the ledger. A recovery worker
reclaims expired leases. Failed attempts retain bounded retry counts, backoff,
error codes and dead-letter visibility; operators can retry the same work
without changing its identity. Store publication and work creation atomically,
and publish events through a transactional outbox with at-least-once delivery.
Consumers deduplicate stable event IDs and can replay from a durable cursor.

Reconciliation compares published eligible pairs against awarded, skipped,
revoked and pending work; checks each revocation for its compensation; rebuilds
projections from the ledger and alerts on discrepancies. A downstream
notification may be delivered twice; ledger effects and game actions must not
be. No system promises that an external inference call is executed exactly once.

## 5. Privacy, Retention and Recovery

- Separate session continuity needed for an active request from retained
  player-specific memory. Define consent purpose, age/guardian policy,
  retention duration, access, export and deletion with the pilot operator.
  Without required consent, process only what is needed for the live request;
  do not create persistent player-specific memory.
- Encrypt sensitive records, artifacts and backups at rest and use TLS in
  transit. Restrict key access, rotate credentials, separate tenant
  authorization, and avoid raw utterances, prompts, model output and secrets in
  ordinary operational logs. Pseudonymous IDs are still personal data when
  linkable and follow the same retention rules.
- Delete or anonymize player data on request/expiry across turns, memory,
  embeddings, indexes, caches, request results, exports and queued jobs; stop
  pending use and invalidate replay immediately. Track asynchronous deletion
  completion and failures. Non-identifying audit is retained only if policy
  permits and cannot be re-linked to the player.
- Establish and test backup expiry and restore procedures: deletion
  tombstones must survive restore, reapply before serving traffic, and cover
  derived indexes. Define how backups expire or are cryptographically erased
  to meet the approved retention policy.
- Data portability exports only records the requester is authorized to access;
  do not include another player's data or copyrighted source content outside
  licensed rights. Source removal and rights changes trigger review and, when
  required, revocation/deletion plus index rebuild.
- Back up PostgreSQL and immutable artifacts consistently; restore a matching
  snapshot/index manifest and verify audit, scope and revocation state before
  accepting traffic. Recovery-point and recovery-time objectives are pending
  pilot operator approval.

## 6. Persistence Conventions

- PostgreSQL is the sole system of record for NPC state. Do not use the
  existing opt-in dual-write or JSON/JSONL fallbacks, which are not
  concurrency-safe or tenant-scoped.
- Use a dedicated SQLAlchemy `DeclarativeBase`/`MetaData` and an NPC engine
  factory driven by `NPC_DATABASE_URL`, with `hide_parameters=True`, a
  statement timeout, and a least-privilege role separate from the SSI user.
  The existing global engine and `get_session()` must not be reused; they log
  exception text. Reuse the existing `JSONType` for JSON/JSONB columns.
- Alembic is declared in `requirements-core.txt` but unconfigured and the
  repository currently uses `create_all`. Create an NPC-only Alembic
  environment with its own version table so autogenerate never alters SSI
  tables, and test upgrade, approved downgrade and restore against a real
  PostgreSQL instance.
- In-memory SQLite is acceptable for pure-unit repository tests but cannot
  verify row locks, composite foreign keys or `FOR UPDATE`. Locking, fencing,
  constraint and concurrency tests run against a PostgreSQL fixture selected by
  `NPC_TEST_DATABASE_URL` and skipped when it is unset.
