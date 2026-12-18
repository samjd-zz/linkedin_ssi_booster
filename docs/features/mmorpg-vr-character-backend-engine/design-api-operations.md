# Technical Design: API, Integration & Operations

[Architecture overview](design.md) | [Data & Learning](design-data-learning.md) |
[Reuse & Dependencies](design-reuse-and-dependencies.md) | [Pilot acceptance](prd-pilot-delivery.md)

**Status:** Proposed pilot contracts; exact platform, authentication provider,
cloud adapter, hosting, budgets and acceptance thresholds require approval.
These APIs and services do not yet exist in the current repository.

```mermaid
flowchart LR
    I[Creator inspector] -->|User token| API[Versioned NPC API]
    G[Game server and bridge] -->|Service token and signed state| API
    API --> AUTH[Identity and authorization]
    API --> DB[(Scoped PostgreSQL)]
    API --> L[Local inference adapter]
    API -->|Explicit opt in| C[Cloud adapter]
    DB --> OUT[Transactional outbox]
    OUT --> B[Authenticated event consumer]
    F[Restricted fetch worker] --> DB
    OBS[Metrics and audit] --> DB
```

## 1. Identity, Authorization and Trust

Use TLS for all network connections. Proposed pilot authentication is
short-lived, issuer/audience-validated OAuth2/OIDC bearer credentials for
creator users and service identities; actual issuer and secret management are
deployment decisions. Creator roles are least-privilege combinations of
operator, world builder, reviewer, and read-only inspector. A scoped service
principal is granted only the worlds, NPCs and operations required by its
bridge. Authentication alone never grants access to a referenced object.

The authoritative game server signs a short-lived player/session/state
assertion using a registered issuer key, key ID, audience, issued/expiry times,
unique assertion ID, studio, world, session, player, NPC and permitted
state/version. Verify algorithm and signature with trusted keys, expiry,
audience, grants and subject bindings. Reject missing or stale context and
state-version mismatch; configure permitted clock skew and maximum age at
deployment. Bind assertion reuse to the same idempotent request; reject
cross-request replay. Transport authentication does not turn client-supplied
inventory, permissions, or claims into server state.

Separation of duties: by default the submitter of a candidate cannot approve
it. A studio policy may enable single-reviewer mode for small teams; each
self-approved decision is then recorded with `self_approved=true` in the audit
log and shown in the inspector.

For creator testing, require an authorized test identity and isolated
synthetic session/state signed by a designated test authority. Test
interactions are granted to world builders and reviewers; the inspector stays
read only and the operator may grant the permission explicitly. Never grant a
creator or browser access to player-private history merely to test an NPC.
Only permitted context reaches inference; authorize action proposals as
non-executable data, not game-server commands.

## 2. HTTP API Contract

All routes below are illustrative version 1 contracts under `/v1`. JSON is
UTF-8; IDs are opaque and resolved against caller grants. TLS, token validation,
request size limits and standard problem responses apply to all routes.
Detailed field limits, OpenAPI schemas and exact pagination bounds are
implementation deliverables, not assumed current interfaces.

| Method and route | Scope and purpose |
| --- | --- |
| `POST /studios/{studio}/worlds` | Authorized operator creates a world and policy defaults. |
| `PUT /worlds/{world}/canon/drafts/{draft}`; `POST .../{draft}/publish` | Create/revise canon and activate an explicitly approved version. |
| `POST /worlds/{world}/classes` | Create an isolated class and validated progression/source policies. |
| `POST /classes/{class}/npcs`; `PATCH /npcs/{npc}` | Configure NPC persona, voice metadata, initial level, opt-in and safe fallback. |
| `POST /classes/{class}/sources`; `POST /sources/{source}/fetches` | Register approved URL/feed and request a restricted fetch. |
| `POST /classes/{class}/candidates` | Reviewer or world builder submits a candidate (typically an `exemplar`) with item type and provenance; it enters the queue at 0 XP. |
| `GET /classes/{class}/candidates`; `POST /candidates/{candidate}/decisions` | Review provenance/signals and approve or reject; approval starts publication. |
| `GET /classes/{class}/snapshots/{version}`; `POST /facts/{fact}/revocations` | Inspect an authorized snapshot or revoke a fact. |
| `GET /npcs/{npc}/progress`; `GET /npcs/{npc}/xp-events` | Inspect current projection, unlocks and paginated event history. |
| `POST /worlds/{world}/npcs/{npc}/interactions` | Execute a bounded, truth-gated player interaction. |
| `GET /interactions/{interaction}` | Retrieve authorized committed result or current processing status. |
| `GET /worlds/{world}/events` | Read authorized progression events using a durable scoped cursor. |
| `GET /studios/{studio}/usage`; `GET /jobs/{job}` | Inspect scoped usage, budget and ingestion/publication status. |
| `GET /players/{player}/data`; `POST /players/{player}/deletions` | Authorized privacy export and deletion requests, with asynchronous status. |

Use optimistic version preconditions for edits to canon, policy, source, and
NPC configuration. `POST` mutations accept a scoped `Idempotency-Key`;
concurrent identical keys resolve to one logical operation. A reused key with
a different canonical request digest returns `409`. Use a keyed digest for
sensitive request content, protect retained results, and set a documented
idempotency retention period approved with the privacy policy. An expired key
is a new operation; clients must not retry a side-effecting operation after
expiry without reconciling its status.

### 2.1 Interaction Example

```http
POST /v1/worlds/w1/npcs/n1/interactions
Authorization: Bearer <service-token>
Idempotency-Key: 7da4d4d8-38e3-4145-9d8b-3a4b5c3c6023
Content-Type: application/json

{
  "session_id": "s1",
  "player_id": "p1",
  "text": "What do we know about the old tower?",
  "state_assertion": "<signed-short-lived-game-server-assertion>"
}
```

```json
{
  "interaction_id": "i1",
  "correlation_id": "c1",
  "turn_sequence": 7,
  "text": "The old tower appears in our approved records.",
  "gate": {"outcome": "accepted", "policy_version": "g3"},
  "snapshot": {"canon_version": "cv4", "knowledge_version": "kv9"},
  "action_proposals": []
}
```

`world`, `npc`, `session` and `player` must agree with the signed assertion
and database membership. Input is subject to moderation, length limits,
consent and per-studio rate/usage limits. A `200` response contains only gated
text or an approved non-claiming fallback, never raw inference. The snapshot
identifies evidence versions; detailed fact IDs and gate diagnostics are
available only to authorized inspectors. Generated text is rendered as text,
not executed or interpreted as trusted markup.

The pilot may respond synchronously within its deadline. If the connection
closes or processing is still pending, a retry with the same key returns the
same logical request's status/result; `202 Accepted` includes an interaction
ID and status URL. No raw draft is exposed via polling. Once a response is
committed, retries do not append another turn or create another proposal.
Result replay rechecks current authorization, consent and evidence
revocation/unlocks; if no longer safe, return a fallback or explicit error
rather than an old response. The game server owns any client-side timeout UI.

### 2.2 Action Proposals

Optional proposals are separate structured records containing a stable
`proposal_id`, allowlisted `type`, schema-validated `parameters`, NPC/player
scope and source interaction ID. Reject unknown types/parameters and enforce
limits; no string from generated text is executable. A proposal does not
represent an action or a promise of success. The game server independently
authorizes it against current live state and its own deduplication rules; only
the game server returns or broadcasts the execution result. The backend has no
game-state write credential.

### 2.3 Errors and Outcomes

| Condition | HTTP / stable code | Behavior |
| --- | --- | --- |
| Invalid input or configuration | `400 INVALID_ARGUMENT` or `422 INVALID_CONFIGURATION` | Explain the invalid field without leaking scope. |
| Missing/invalid identity | `401 UNAUTHENTICATED` | No operation. |
| Unauthorized object or operation | `403 FORBIDDEN` or `404 NOT_FOUND` | Apply a consistent non-enumerating policy. |
| Key reuse with different payload, stale config/state | `409 IDEMPOTENCY_CONFLICT`, `STALE_VERSION` or `STALE_STATE` | Client reconciles or submits refreshed state with a new key. |
| Quota or budget exhausted | `429 QUOTA_EXCEEDED` / `BUDGET_EXHAUSTED` | Explicit denial; no hidden cloud fallback. |
| Moderation block | `200` with `gate.outcome=blocked` and approved fallback, or a policy-defined explicit error | No unsafe input/output in logs. |
| Provider/gate unavailable or deadline | `503 INFERENCE_UNAVAILABLE`, `GATE_UNAVAILABLE`, or `504 DEADLINE_EXCEEDED` | Approved safe fallback may instead be returned as `200`; never return ungated text. |
| Accepted asynchronous work | `202` with job/interaction ID and status URL | Progress, retryable failures and terminal failures remain visible. |

Problem responses include stable `code`, safe `message`, `correlation_id` and
optional `retry_after`; detailed exception, secrets, prompts and other tenants'
IDs are not returned. Validation or failed index/review cannot appear as a
successful publication. Authorization applies to job polling and event reads.

## 3. Progression Event Contract

Outbox events carry `event_id`, `event_type`, `schema_version`, `occurred_at`,
studio/world/class/NPC IDs, `fact_id`, `knowledge_version`, `policy_version`,
`xp_event_id`, credited or compensated `amount`, resulting level and a
monotonic scoped cursor. Suggested types: `xp.awarded`, `xp.compensated`,
`npc.level_changed`, `npc.unlocks_changed`. Expose only authorized events,
without player text or restricted evidence content. A consumer persists its
cursor and deduplicates `event_id`; events are at least once, may be retried,
and must not be used to authorize an in-game action without server checks.

The event read API supports bounded pagination and a durable cursor; cursor
retention/expiry must be documented. If a cursor expires, consumers resync
from authorized current progress and event history rather than silently
missing transitions. Event ordering is guaranteed per NPC, not globally.

## 4. Inference, Budgets and Operations

- Configure model, embedding version, context/token limits, timeout and
  moderation/gate version per studio and deployment. Cloud mode requires
  explicit per-studio opt-in and approved provider region, retention,
  processing terms and credential. A disabled local/private mode has no
  unapproved telemetry or network access; approved source fetch is a separate
  egress permission.
- Before a model/fetch/storage operation, atomically reserve quota and an
  upper-bound budget based on configured usage limits and pricing policy;
  reject if a safe reservation cannot be made. Reconcile actual usage on
  completion, release unused reservations, and retain charges from failed or
  timed-out requests when reported. Enforce at the application and, where
  available, provider layer; report uncertain provider charges, pricing and
  reservation limits rather than promise a precise external billing cap.
- Meter interactions, provider tokens/calls, ingestion requests/bytes, storage
  and failures per studio. Dashboards expose p50/p95 total latency, provider
  errors, gate outcomes, fallback rate, ingestion throughput and usage/cost.
  Separate successful gated answers from fallbacks. Protect metrics labels
  from high-cardinality or private player text.
- Log structured correlation IDs, scope, model/policy versions, operational
  outcome and safe reason codes; no raw prompts, source bodies, sensitive
  state, provider credentials or player conversations by default. Reuse the
  content-free timers in `services/performance.py` (`timed_stage`,
  `log_ollama_timings`) for latency capture; log database errors by class and
  correlation ID, not exception text. Audit
  privileged access, review, publication, policy changes, deletion and
  revocation with controlled access.
- Monitor expired leases, stalled outbox, incomplete snapshot builds, XP
  reconciliation, revoked evidence access, deletion failures, quota
  exhaustion, and provider health. Alert owners; define on-call, retry,
  escalation and incident procedures before the pilot.
- Containerize API, workers, database, indexes and local inference as separate
  responsibilities. Use scoped service credentials, egress controls, resource
  limits, encrypted backups and health/readiness endpoints. Readiness is false
  if a mandatory policy gate, approved index or database dependency is
  unavailable; never bypass a required dependency for availability.
- **Compose and network:** add a new `npc` compose profile and Docker stage
  that reuse the existing `postgres` and `ollama` services; leave the `core`
  and `full` defaults and the SSI `app` image unchanged. Keep the compose
  override of `OLLAMA_BASE_URL` to `http://ollama:11434`. The cache-first flags
  `--no-build --pull never` are not an air gap, so local-mode egress control
  needs a network policy: an internal network for the API and workers, and a
  separate fetch worker that alone reaches an egress proxy.
- **Async and workers:** the Ollama client in the existing service is
  synchronous and its calls block. Use `ollama.AsyncClient` or a bounded thread
  pool so inference cannot monopolize API workers, enforce deadlines at the
  adapter, and run ingestion, publication and progression in separate worker
  processes. Record missing provider timings as unknown, not zero. When FLUX is
  enabled on the same GPU, Ollama-first sequencing applies; record Ollama
  concurrency settings in the reference hardware record.
- Deploy via reviewed versioned migrations, test restore, canary a policy or
  model version, and roll back using compatible schema/index manifests. Pause
  intake/publication on corruption; keep revocation and privacy controls
  effective during rollback. Define recovery objectives before launch.

## 5. Verification and Pilot Acceptance

Use deterministic `python -m pytest` tests in the existing project environment;
mock providers, clock, game server and network in unit tests. Integration tests
exercise PostgreSQL transactions, indexes, HTTP auth, worker crash/recovery and
the chosen bridge in isolated environments; they select PostgreSQL through
`NPC_TEST_DATABASE_URL` and skip when it is unset, so the default suite does
not require it. No live third-party APIs in unit
tests. Test the actual gate output rather than model-only output.

| Area | Required verification |
| --- | --- |
| Isolation and identity | Two studios, worlds, classes and players; malicious IDs, forged/expired assertions, unauthorized event access, cache/index and private-memory leakage. |
| Intake and review | URL/redirect/DNS-rebinding and private-address attacks; size limits, source rights, duplicates, unresolved conflicts, rejection and failed index publication. Assert the parser makes no network call of its own (no `feedparser.parse(url)`, no `trafilatura.fetch_url`). |
| Progression | Concurrent approval/retries, crashes at every publication/award boundary, opt-in timing, cap ordering, new NPC no-backfill, source revisions, duplicate merge and once-only compensation. |
| Interaction and safety | Concurrent turn ordering, key conflict/replay, state freshness, evidence revocation race, timeout/lease loss, input/output moderation, provider/gate failure, no ungated tokens, server-only action authority. |
| Privacy | Consent withdrawal and deletion across caches, results, jobs, vectors and restored backups; scoped exports and provider configuration. |
| Inspector | Role checks, keyboard and screen-reader review plus automated accessibility checks against applicable WCAG 2.2 AA criteria. |
| Operations | Quota reservations, uncertain cost reconciliation, outbox duplicates, consumer resync, disaster recovery and alerting. |

Before pilot launch, run the approved workload and corpus: at least 200 labeled
canon/mechanics cases; 20 concurrent sessions and 100 requests on named
hardware; record p95 latency, success/fallback rates, provider and storage
cost, and both unsupported-claim and false-rejection rates. Run the exact
isolation, progression, safety, creator usability and character-experience
targets in the [pilot acceptance table](prd-pilot-delivery.md). These are
proposed targets pending founder approval, not current measurements or SLAs.

## 6. Implementation Handoff and Open Decisions

1. Select the pilot bridge/transport and validate platform SDK and policies;
   decide whether it can supply a signed authoritative server assertion.
2. Select reference hardware, model, cloud provider, privacy terms, per-request
   limits and approved benchmark thresholds.
3. Approve source rights, reviewer roles, age/consent, retention, export,
   deletion and moderation policies; define deletion and backup deadlines.
4. Approve XP weights, cap periods/order, level thresholds, policy changes,
   revocation/unlock consequences, and notification visibility.
5. Specify exact OpenAPI and event schemas (Pydantic models generated through
   the chosen API framework), endpoint preconditions, secrets management,
   index implementation and migration/recovery procedures.
6. Deliver in the [PRD milestone order](prd-pilot-delivery.md): contract and
   foundation, learning loop, interactive bridge, then measured evaluation.
   The core founder owns AI/retrieval/progression; the co-developer owns the
   bridge and inspector; both own security, integration and acceptance.
