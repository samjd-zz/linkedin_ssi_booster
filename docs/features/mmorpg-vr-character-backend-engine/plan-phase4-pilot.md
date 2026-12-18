# Phase 4: Bridge, Inspector and Pilot Readiness

[Plan overview](plan.md) | [Pilot acceptance](prd-pilot-delivery.md) |
[API design](design-api-operations.md) | [Phase 3](plan-phase3-interaction.md)

**Exit:** Both founders review measured pilot evidence, documented operations
and remaining risks, then explicitly approve or block release. Estimates are
approximate person-hours including focused tests; pilot recruitment, external
approval waits and fixes discovered in evaluation are not included.

## P4-01 — Implement One Game/VR Bridge

- [ ] **Status:** Not Started | **Owner:** Game/VR founder | **Effort:** 32 h
- **Dependencies:** F1-01, F1-02, F1-06; I3-06–I3-08 for end-to-end operation.
- **Actions:** Validate the selected platform's SDK, terms, transport and
  server authority. Implement session lifecycle, service authentication,
  signed short-lived player/state assertions and idempotent API calls. Render
  gated text as text; handle pending, timeout, fallback and error results.
  Implement server-side proposal type/parameter, permission, live-state and
  duplicate checks, with game-side results separate from NPC dialogue.
- **Verification:** Contract and platform integration tests cover forged/stale
  state, reconnect/retry, unauthorized player, duplicate proposals, denied
  actions and simultaneous players. No proposal or dialogue modifies
  authoritative state without the game server's independent approval.

## P4-02 — Build Accessible Creator Inspector

- [ ] **Status:** Not Started | **Owner:** Game/VR founder | **Effort:** 40 h
- **Dependencies:** F1-02, F1-05, F1-07, L2-01, L2-03, L2-05–L2-07,
  I3-02, I3-06. UI shell/contract fixtures may begin after F1-02.
- **Actions:** Implement role-aware world/canon/class/NPC and persona/voice
  metadata configuration; source/policy setup; candidate provenance, signals
  and approve/reject/revoke workflow; snapshot/job/error states; and NPC test
  interactions using the authorized synthetic test identity. Show initial
  and current level, XP event/compensation, unlocks, inference mode, gate
  outcomes and usage/budget status without secrets or private conversations.
- **Verification:** End-to-end role tests exercise class onboarding, review,
  publication, XP, revoke and test response, including failures and blocked
  roles. Apply automated accessibility checks plus manual keyboard and
  screen-reader review for applicable WCAG 2.2 AA criteria.

## P4-03 — Complete Security, Observability and Budgets

- [ ] **Status:** Not Started | **Owner:** Shared | **Effort:** 24 h
- **Dependencies:** F1-05, F1-08, L2-02, L2-08, I3-01–I3-03, I3-06.
- **Actions:** Wire quota reservations into inference, fetch and storage
  paths before enabling external operations; configure provider-side limits
  where available. Add secret-safe structured audit and metrics for p50/p95
  latency (building on `services/performance.py` timers; select and approve a
  metrics exporter, none is installed), gate/fallback outcomes, provider
  errors, ingestion throughput and
  per-studio usage/cost. Alert on job leases, outbox stalls, index failures,
  reconciliation, revoked access, deletion failures and budget exhaustion.
  Define owners, escalation and incident response.
- **Verification:** Exhaust and race each quota; simulate unknown charges,
  job failures and outages and verify visible alerts. Inspect logs/metrics for
  secret, prompt, source body and player-text leakage; verify authorized
  operators see only their own usage. Separate gated answers from fallbacks.

## P4-04 — Deployment, Backup and Privacy Recovery

- [ ] **Status:** Not Started | **Owner:** Shared | **Effort:** 28 h
- **Dependencies:** F1-01, F1-03–F1-05, L2-05–L2-08, I3-01–I3-03, I3-05.
- **Actions:** Containerize separately scoped API, workers, database/index
  artifacts and local inference using the `npc` Docker stage and compose
  profile from F1-03, reusing the existing `postgres` and `ollama` services,
  with TLS, encryption, key management, approved egress and resource limits.
  Put the API and workers on an internal network and give only a separate
  fetch worker an egress proxy; the cache-first `--no-build --pull never`
  flags are not an air gap. Keep the `OLLAMA_BASE_URL` compose override. Create
  readiness checks for mandatory
  gate, approved index and database. Document migrations, canary, safe rollback,
  consistent backup/restore, source-rights removal, retention and deletion
  tombstones. Establish recovery objectives and backup-expiry/crypto-erasure
  policy; do not disrupt current SSI deployment.
- **Verification:** In isolated staging, restore a matching database/index
  snapshot, reapply deletion tombstones before traffic, and prove removed data
  is absent from restored indexes/caches. Exercise rollback, failed migration,
  gate/index unavailability and local-mode egress controls, including that the
  API container cannot reach the Internet; the existing `core` and `full`
  profiles still start unchanged. Readiness fails
  closed and deletion/revocation remain effective.

## P4-05 — Run Quality, Isolation and Load Evaluations

- [ ] **Status:** Not Started | **Owner:** Shared | **Effort:** 24 h
- **Dependencies:** F1-01, P4-01–P4-04; complete L2-08 and I3-08.
- **Actions:** Freeze the founder-approved reference hardware, model,
  provider, corpus, state/response sizes, workload, cost assumptions and
  metric definitions. Run an adversarial two-studio/two-world/two-class/
  two-player matrix, at least 200 labeled canon/mechanics cases, action
  denial tests, progression/revocation/recovery cases, and load at 20
  concurrent sessions with at least 100 requests. Include prompt-injection,
  consent/deletion, moderation and source-restriction cases.
- **Verification:** Report denominators, results and failures: proposed zero
  unauthorized reads/writes/actions, unsupported claims ≤5%, false
  rejections ≤15%, exact once-only awards and compensation for credited
  revoked facts, p95 ≤8 seconds, and ≥99% gated answers at nominal load.
  Use the 15-second deadline; report fallback, failure and cost separately.
  Do not declare unapproved targets or missing measurements as passes.

## P4-06 — Creator and Character Experience Validation

- [ ] **Status:** Not Started | **Owner:** Game/VR founder | **Effort:** 32 h
- **Dependencies:** F1-01, P4-01–P4-02; P4-03–P4-04 before real pilot data.
- **Actions:** Recruit at least three representative creators using approved
  pilot terms. Observe independent class setup, source/fact approval, XP
  inspection and NPC testing; record time, accessibility barriers and support.
  Run a blinded comparison against static dialogue and a generic wrapper;
  collect persona consistency, usefulness, diversity and overall preference.
- **Verification:** At least two of three creators complete the specified flow
  within 30 minutes without engineering help; target ≥70% overall reviewer
  preference for the pilot. Preserve sample sizes, methodology, failures and
  reviewer feedback; obtain any required consent.

## P4-07 — Release Review and Handoff

- [ ] **Status:** Not Started | **Owner:** Shared | **Effort:** 20 h
- **Dependencies:** P4-01–P4-06 and all P0 task gates.
- **Actions:** Run the affected suite and documented broader regression suite,
  with exceptions explicitly recorded. Update README, `.env.example`,
  `docs/environment-variables.md`, `docs/docker-deployment.md`,
  `docs/architecture.md`, `docs/testing-and-dev.md` (measured counts only), a
  feature-docs pointer, and, if the SSI version changes, every synchronized
  version reference. Also update operator docs, runbooks, provider
  and source terms, support and incident ownership. Review security/privacy
  findings, remaining known issues, recovery evidence, performance/cost,
  license and redistribution review, partner acceptance and changes to
  existing SSI behavior.
- **Verification:** Both founders sign an explicit go/no-go decision. All P0
  requirements and approved acceptance criteria pass; no known critical issue
  remains. Unmet criteria block release rather than being marked complete.
  Separately approve any future platform, TTS, billing or P1 learning scope.

## Phase 4 Integration and Post-Launch Gate

- [ ] Demonstrate one complete game-server → gated NPC → server-authorized
  action path, and one creator → source → review → XP → revocation path.
- [ ] Preserve the evaluation report, approved rollback procedure and named
  on-call/maintenance ownership; monitor initial pilot usage and incidents.
