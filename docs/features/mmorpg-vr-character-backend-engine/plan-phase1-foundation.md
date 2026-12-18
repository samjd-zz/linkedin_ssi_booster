# Phase 1: Definition and Secure Foundation

[Plan overview](plan.md) | [Architecture](design.md) |
[API design](design-api-operations.md) |
[Reuse and dependencies](design-reuse-and-dependencies.md) |
[Next: learning and XP](plan-phase2-learning.md)

**Exit:** Founders accept the contracts and policies; an authorized creator
can configure isolated worlds, classes, NPCs and approved canon against a
versioned database. Background work can be recovered without losing jobs.

Estimates are approximate person-hours including focused tests; approval and
external setup wait are excluded. A task may start only when its listed
prerequisites and applicable decisions are satisfied.

## F1-01 — Approve Pilot Definition

- [ ] **Status:** Not Started | **Owner:** Shared | **Effort:** 16 h
- **Dependencies:** Pilot partners, platform/SDK feasibility and governing
  decisions are available for founder review.
- **Actions:** Record the world, the Sam (curator) and Rei Toei (music) pilot
  classes and seed-import scope, per-item-type XP weights, sample canon, sources/rights,
  reviewer roles, age/consent/retention and moderation policies; select one
  game/VR bridge, hardware/model, cloud provider and terms. Approve privacy,
  source and network rules, XP caps/ordering/thresholds, FR-11 unlock-loss
  behavior, budget, recovery objectives and measurable acceptance thresholds.
  Also decide, using the [reuse design](design-reuse-and-dependencies.md):
  pilot language scope (proposed English only), new-dependency and license
  approvals (including Gemma/Qwen weight terms), the NPC runtime Python version
  (existing Docker image is 3.11), the package/repository boundary, and the
  exception to the single-Ollama-service rule for the NPC inference adapter.
  Identify an owner and due decision for any unresolved item.
- **Verification:** Both founders sign off on the decision record and SDK's
  ability to provide trusted state; blocked decisions identify dependent tasks.
  The record names each approved library with its license, and the language
  and Python decisions. No production data or external services are used
  without approval.

## F1-02 — Define Versioned Contracts and Threat Matrix

- [ ] **Status:** Not Started | **Owner:** Shared | **Effort:** 20 h
- **Dependencies:** F1-01 for platform, policy and reference decisions.
- **Actions:** Specify OpenAPI request/response/problem schemas for the routes
  in the API design, field limits, pagination, status transitions, optimistic
  versions and correlation/idempotency behavior. Define signed-state claims,
  issuer/audience, expiry/replay rules, action proposal schemas and versioned
  progression events/cursors. Agree on non-enumerating authorization errors,
  synthetic test identity, retention of request results and timeout behavior.
  Create an attack/abuse matrix for each trust boundary.
- **Verification:** Both founders validate example success, blocked, stale,
  retry and unauthorized cases against the PRD; contract fixtures cover
  player/session mismatch, event authorization and safe error shapes.

## F1-03 — Bootstrap Isolated Service and Test Harness

- [ ] **Status:** Not Started | **Owner:** Core founder | **Effort:** 24 h
- **Dependencies:** F1-01, F1-02.
- **Actions:** Validate the proposed FastAPI/ASGI dependencies and declare
  only approved additions, including an explicit Pydantic pin, in a new
  `requirements-npc.txt` (the `requirements-flux.txt` split is the precedent),
  leaving `requirements-core.txt` unchanged. Create the `services/npc_engine/`
  package skeleton, a typed `NPC_*` frozen-dataclass configuration loader that
  raises `ValueError` on invalid values, health/readiness endpoints, and an
  `npc` Docker stage and compose profile that reuse the existing `postgres` and
  `ollama` services and keep the `core`/`full` defaults and SSI image intact.
  Reconcile the Python version decision (dev venv 3.12, existing image 3.11).
  Add a PostgreSQL integration-test fixture selected by `NPC_TEST_DATABASE_URL`
  and skipped when unset. Document new variables in `.env.example` and
  `docs/environment-variables.md`. Keep existing SSI CLI and optional
  PostgreSQL behavior unchanged.
- **Verification:** Focused startup/config tests reject missing or invalid
  required configuration; with the variable set, a clean test database starts
  and stops safely, and without it the default suite still passes; existing SSI
  smoke tests pass and `tests/test_version.py` is unaffected. No secrets or
  avatar data are loaded as NPC defaults; Sam and Rei enter only via the L2-03
  seed import.

## F1-04 — Create Scoped Schema and Migrations

- [ ] **Status:** Not Started | **Owner:** Core founder | **Effort:** 36 h
- **Dependencies:** F1-02, F1-03.
- **Actions:** Create an NPC-only Alembic environment (declared but not yet
  configured in this repository) with its own version table, and a dedicated
  SQLAlchemy `DeclarativeBase`/engine factory using `NPC_DATABASE_URL`,
  `hide_parameters=True`, a statement timeout and a least-privilege role;
  reuse the existing `JSONType`, not the global SSI engine or `get_session()`.
  Implement versioned PostgreSQL migrations and repositories for
  studios, principals/grants, worlds, classes, NPCs, persona, canon, graph,
  policy, session and audit identities. Include tenant keys, composite
  foreign/unique keys, immutable versions and validation constraints from the
  data design. Add task-specific learning/progression tables with their later
  migrations rather than pretending they already exist. Define backup and
  rollback/forward migration procedure.
- **Verification:** Real PostgreSQL tests reject cross-tenant/class references,
  invalid thresholds and duplicate keys; migration upgrade and approved
  rollback/restore leave existing SSI tables/data intact, and NPC autogenerate
  produces no SSI table changes. Unit tests cover repository error behavior
  without relying on SQLite for locking semantics, and a test confirms database
  errors are logged without parameter or player text.

## F1-05 — Authenticate and Authorize Every Scope

- [ ] **Status:** Not Started | **Owner:** Shared | **Effort:** 24 h
- **Dependencies:** F1-01, F1-02, F1-04.
- **Actions:** Select and approve one JWT/OIDC library (candidates such as
  PyJWT with crypto or Authlib are unevaluated; none is installed) and
  integrate the approved issuer and key management; validate
  service/user credentials, issuer, audience, expiry and roles. Resolve grants
  and parent relationships server-side on every creator/API read, write,
  job/event read and proposal operation. Implement least-privilege operator,
  builder, reviewer and inspector roles; prohibit body IDs as authority.
  Grant synthetic test interactions to builder and reviewer (never the
  inspector) and enforce submitter ≠ approver unless studio single-reviewer
  mode is on, auditing each `self_approved` decision.
  Use TLS and secret-safe configuration.
- **Verification:** API tests across two studios/worlds/classes reject forged,
  expired, revoked and wrongly scoped credentials and enumerate no protected
  data. Mutations, event reads and job polling enforce the same checks.
  Inspector test interactions are rejected; self-approval is rejected by
  default and audited when single-reviewer mode allows it.

## F1-06 — Verify Authoritative Game-State Assertions

- [ ] **Status:** Not Started | **Owner:** Shared | **Effort:** 20 h
- **Dependencies:** F1-01, F1-02, F1-05.
- **Actions:** Validate signed state using trusted issuer keys, allowed
  algorithms, audience, expiry, freshness, key rotation and session/player/
  world/NPC binding. Bind assertion replay to one idempotent request; reject
  reuse with another request. Provide a separately authorized synthetic
  server/test authority for creator testing.
- **Verification:** Contract tests reject tampered, stale, wrong-audience,
  replayed and mismatched assertions; an identical retry is accepted without
  trusting player-supplied inventory or permissions. Synthetic test credentials
  cannot access real player histories.

## F1-07 — Implement Configuration and Canon Lifecycle

- [ ] **Status:** Not Started | **Owner:** Core founder | **Effort:** 32 h
- **Dependencies:** F1-01, F1-02, F1-04, F1-05.
- **Actions:** Implement authorized studio/world, class and NPC APIs with
  persona, role, voice metadata, initial level and approved non-claiming
  fallback. Add validated creator configuration for sources, XP, thresholds,
  unlocks and inference mode. Support canon/mechanic draft, review, versioned
  publish/import and optimistic edit preconditions; preserve old snapshots for
  already-started interactions.
- **Verification:** Tests prove each NPC belongs to one class/world; unauthorized
  writes and invalid/conflicting configuration fail; unpublished canon is
  unavailable and edits do not mutate a pinned version. Repository tests
  enforce class scope; L2-04 separately verifies end-to-end retrieval.

## F1-08 — Add Durable Jobs, Outbox and Recovery

- [ ] **Status:** Not Started | **Owner:** Core founder | **Effort:** 24 h
- **Dependencies:** F1-02, F1-04, F1-05.
- **Actions:** Add scoped job, lease/fencing, retry/backoff, failure/dead-letter
  state and transactional outbox infrastructure. Implement authorized job
  status and event cursors, per-NPC ordering, consumer deduplication and
  expired-cursor resync contract. Workers use explicit scope and least
  privilege; transactionally-created events are at-least-once.
- **Verification:** Inject worker death before/after commit, lease expiry and
  duplicate delivery; jobs recover, only committed effects are visible, and
  consumers deduplicate event IDs. Unauthorized cursor/job reads fail.

## Phase 1 Integration Gate

- [ ] Run affected unit and real-PostgreSQL integration tests and contract
  fixtures. Review migrations, scoped query patterns, error responses and
  existing SSI behavior with both founders.
- [ ] Confirm decisions and threat matrix are approved; record remaining
  conditional blockers before proceeding with dependent work.
