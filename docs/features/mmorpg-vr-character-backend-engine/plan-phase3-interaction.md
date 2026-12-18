# Phase 3: Privacy and Gated Interaction

[Plan overview](plan.md) | [Architecture](design.md) |
[API design](design-api-operations.md) |
[Reuse and dependencies](design-reuse-and-dependencies.md) |
[Phase 2](plan-phase2-learning.md) | [Next: pilot](plan-phase4-pilot.md)

**Exit:** An authenticated server can receive a scoped, moderated, gated NPC
response or safe explicit failure; no model output or proposed action has game
authority. Estimates are approximate person-hours including focused tests.

## I3-01 — Session, Consent and Player Data Lifecycle

- [ ] **Status:** Not Started | **Owner:** Core founder | **Effort:** 20 h
- **Dependencies:** F1-01, F1-04–F1-06; approved privacy/age/consent policy.
- **Actions:** Add session, ordered turn, scoped memory, consent/retention and
  privacy-request records. Enforce player/NPC/session scope; persist
  player-specific memory only with applicable consent. Keep P1 player-derived
  shared learning disabled in P0. Provide authorized export and deletion,
  immediately stop pending use and invalidate replay, then track deletion
  across turns, memory, embeddings, indexes, caches, request results, exports
  and queued jobs. Store only permitted non-identifying audit.
- **Verification:** Test no-consent sessions, consent withdrawal during work,
  cross-player access, export scope, retries, expiry and incomplete deletion.
  Player claims never become canon/class facts by repetition; backup restore
  and tombstone recovery are tested in P4-04.

## I3-02 — Metering, Quota and Budget Reservations

- [ ] **Status:** Not Started | **Owner:** Core founder | **Effort:** 24 h
- **Dependencies:** F1-01, F1-04–F1-05, F1-08; approved limits/pricing policy.
- **Actions:** Add per-studio metering for interactions, model calls/tokens,
  ingestion requests/bytes, storage and failures in PostgreSQL. Atomically
  reserve a safe
  upper bound for configured quotas/budgets before the operation; reject if
  reservation cannot be made. Reconcile actual/unknown charges, release
  unused reservations and retain reported timeout/failure charges. Expose
  authorized usage/budget status and explicit exhaustion errors. Reuse only
  the content-free event shape and `(allowed, reason_code)` pattern from
  `katzilla_telemetry.py`; its JSONL rescan, global scope and non-atomic
  check-then-call are not suitable for tenant quotas.
- **Verification:** Concurrent reservations cannot bypass configured limits;
  tests cover missing price, unknown charges, failures, retries and provider
  reports. Quota exhaustion never triggers unapproved cloud fallback; report
  uncertainty rather than claim a precise external billing cap.

## I3-03 — Local and Opt-In Cloud Inference Adapters

- [ ] **Status:** Not Started | **Owner:** Core founder | **Effort:** 28 h
- **Dependencies:** F1-01, F1-02, F1-03, F1-05, I3-02.
- **Actions:** Build a neutral, typed `services/npc_engine/_inference.py`
  interface on the declared `ollama` package (`ollama.AsyncClient` or a bounded
  thread pool) rather than wrapping `ollama_service.py`, which is synchronous,
  reads global `OLLAMA_*` environment variables, retries silently on
  `OLLAMA_MODEL_FALLBACK` and carries persona-specific methods. Record the
  founder-approved exception to the single-Ollama-service rule. Provide
  deadline, cancellation, pinned model/version and usage data, and reuse
  `timed_stage`/`log_ollama_timings`. Add one approved cloud adapter with
  per-studio opt-in, region, processing/retention terms and secret-managed
  credentials. Minimize context, enforce provider quotas, and block unapproved
  inference, telemetry and egress in local/private mode. Do not scatter calls
  across unrelated services.
- **Verification:** Mock both providers; verify minimized authorized context,
  timeout/error behavior, per-studio isolation and quota reconciliation.
  Local/private mode never contacts a cloud provider or performs unapproved
  telemetry, even if the local model fails, and a failing primary model never
  silently switches to another model. Event-loop tests show a slow provider
  does not block other requests.

## I3-04 — Authorized Context and Evidence Retrieval

- [ ] **Status:** Not Started | **Owner:** Core founder | **Effort:** 32 h
- **Dependencies:** F1-05–F1-07, L2-04–L2-07, I3-01.
- **Actions:** Resolve the verified NPC, player/session, current server state,
  canon/class versions, persona, approved unlocks and eligible memory. Filter
  access and revoked facts before graph, lexical or vector retrieval; pin
  evidence IDs and version manifest. Keep signed game state and canon
  authoritative over domain facts; treat retrieved content and player input
  as data rather than instructions. Minimize context for each adapter.
- **Verification:** Adversarial two-studio/two-world/two-class/two-player
  tests detect no forbidden evidence in candidate sets, cache, prompt,
  diagnostics or response; locked or revoked knowledge is absent. Conflicting
  mechanics never resolve by overriding current server state.

## I3-05 — Moderation and Versioned Truth Gate

- [ ] **Status:** Not Started | **Owner:** Core founder | **Effort:** 24 h
- **Dependencies:** F1-01, F1-02, I3-04; approved moderation and gate policy.
- **Actions:** Adapt layers 1-3 of the existing truth gate (BM25 evidence,
  per-sentence Derivative of Truth gradient, spaCy similarity floor) as
  pluggable checkers for NPC canon and live mechanics, and replace layer 4: its
  ORG-name validation and persona/project false-positive lists do not fit
  fictional canon. Recalibrate every threshold on the NPC labeled set; do not
  copy the existing defaults or the conflicting documented values. Separate
  input/output moderation from factual checks; pin policy,
  checkers, normalization, evidence order and thresholds. Detect the language
  and fail closed when no validated checker exists for it; use
  `llm_output_guard.py` only as a language-aware optional signal because it
  falsely flags plain Spanish text. Buffer candidates,
  filter or block unsupported/conflicting claims and return a non-claiming
  creator-approved fallback or explicit error if no safe response remains.
  Missing required checkers/artifacts fail closed.
- **Verification:** Labeled unit cases cover supported, unsupported,
  conflicting, partial, unsafe and prompt-injection content, plus missing
  checker failures, fictional-name canon sentences, and Spanish/non-English
  input failing closed. Identical gate inputs/configuration yield the same gate
  outcome; similarity alone is not treated as proof. Measure actual end-to-end
  quality separately in P4-05.

## I3-06 — Ordered and Idempotent Interaction Orchestration

- [ ] **Status:** Not Started | **Owner:** Core founder | **Effort:** 24 h
- **Dependencies:** F1-02, F1-06, F1-08, I3-01–I3-05.
- **Actions:** Implement interaction/polling API and principal/scope-bound
  idempotency records with protected keyed request digests. Serialize session
  turns using a durable lease and fencing; do not hold a transaction while
  waiting for a model. Apply auth, signed-state and consent checks, quotas,
  retrieval, moderation, generation and gate in the designed order. Return
  bounded `200`/`202`/error contracts and never expose raw tokens or drafts.
- **Verification:** Test concurrent turns and duplicate retries, changed
  payload `409`, reconnect/polling, provider/gate errors and pending statuses.
  A retry appends at most one turn; a lost lease or timed-out late result
  cannot commit. Explicit errors and approved fallbacks never imply action.

## I3-07 — Revalidate Before Commit and Replay

- [ ] **Status:** Not Started | **Owner:** Core founder | **Effort:** 24 h
- **Dependencies:** L2-07, I3-01, I3-04, I3-06.
- **Actions:** Coordinate output commit with revocation, current grants,
  consent and unlock changes. Recheck all referenced evidence under the
  designed consistency boundary; discard unsafe candidates and retry only
  within the deadline or fail safely. Reauthorize and revalidate stored
  results at replay, including after deletion or policy changes. Do not claim
  already delivered network responses can be recalled.
- **Verification:** Race tests revoke facts/canon, remove consent, revoke
  grants and lower an unlock while inference is in progress and on replay;
  no newly invalid result is committed or replayed. A result committed before
  revocation follows the documented in-flight boundary.

## I3-08 — Separate Action Proposals from Game Authority

- [ ] **Status:** Not Started | **Owner:** Shared | **Effort:** 16 h
- **Dependencies:** F1-02, F1-06, I3-06–I3-07.
- **Actions:** Return optional, separately typed allowlisted proposals with
  stable IDs, bounded parameters and interaction/player/NPC scope. Do not
  provide game-state mutation credentials. Define the server-side validation
  and deduplication contract; delivery of a proposal is not execution.
- **Verification:** Reject unknown types/parameters and malformed proposals;
  replay preserves stable IDs. Contract tests and P4-01 bridge tests confirm
  live state, player permissions, duplicate requests and action rules are
  revalidated by the game server, not inferred from NPC dialogue.

## Phase 3 Integration Gate

- [ ] Exercise the complete authenticated interaction with local and simulated
  opted-in cloud providers, two players and isolated classes. Verify latency
  deadline behavior, safe fallback and no ungated tokens in every failure path.
- [ ] Test policy, consent and revocation races with PostgreSQL; document
  security limitations and evidence before enabling the bridge.
