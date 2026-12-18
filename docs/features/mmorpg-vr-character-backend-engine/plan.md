# Implementation Plan: MMORPG & VR Character Backend Engine

**Status:** Not started; proposed for founder review. No NPC service exists
yet, and this plan does not authorize implementation before required decisions.

## Overview

Deliver a text-first, stateful NPC pilot: one controlled world, two isolated
classes, multiple NPCs and players, reviewed URL/RSS knowledge, per-NPC XP,
gated dialogue, one game/VR bridge, an accessible inspector, local inference
and one explicitly opted-in cloud adapter.

**Inputs:** [Idea](idea.md) | [PRD](prd.md) | [Pilot acceptance](prd-pilot-delivery.md) |
[Architecture design](design.md) | [Data design](design-data-learning.md) |
[API design](design-api-operations.md) |
[Reuse and dependencies](design-reuse-and-dependencies.md)

## Implementation Phases and Status

| Phase | Deliverable | Dependencies | Plan |
| --- | --- | --- | --- |
| 1: Definition and foundation | Approved policies and contract; scoped storage, identity, configuration and durable workers. | Founder decisions and environment prerequisites. | [Phase 1](plan-phase1-foundation.md) |
| 2: Reviewed learning and XP | Safe intake, review, versioned retrieval, atomic publication, XP, revocation and reconciliation. | Relevant Phase 1 tasks; approved source and XP policies. | [Phase 2](plan-phase2-learning.md) |
| 3: Gated interaction | Scoped sessions, consent, model adapters, quota, moderation, truth gate and server-only actions. | Relevant Phase 1 and 2 tasks; approved privacy, model and safety policies. | [Phase 3](plan-phase3-interaction.md) |
| 4: Bridge, inspector and pilot | One validated integration, accessible creator workflows, operations, evaluation and launch decision. | Relevant foundation and learning tasks; complete interaction path for end-to-end testing. | [Phase 4](plan-phase4-pilot.md) |

Indicative task totals are 196, 240, 192 and 200 person-hours respectively:
**828 person-hours** across both founders before contingency and exclusions
below. This is not a calendar estimate; revisit after platform and policy
decisions, and allow for parallelism only where dependencies permit it.

All task checkboxes begin **Not Started**. Allowed statuses: Not Started,
In Progress, Blocked, Review Required, Quality Check Failed, Integration
Pending, and Complete. Each task records its owner, approximate person-hours,
prerequisites, actions and verification. Estimates include task-level tests
but exclude external approval wait, infrastructure provisioning uncertainty,
pilot recruitment, and rework. They are planning hypotheses, not commitments.
Use actual task dependencies rather than assuming phase order prevents parallel
work; each founder can only perform one task at a time.

## System Integration and Ownership

| Boundary | Ownership and integration |
| --- | --- |
| Core founder | Scoped data/retrieval, class graph, canon, ingestion/review, publication, XP ledger, inference, gate, privacy and audit. |
| Game/VR founder | Platform feasibility, bridge, authoritative game-server integration, accessible inspector, player presentation and bridge tests. |
| Shared | API/event contracts, identity and authorization, security/privacy review, end-to-end evaluation, deployment and operational readiness. |

The bridge presents signed server-authoritative state; the model cannot change
game state. Studio, world, class, NPC, session and player scope must be
enforced before retrieval and at every API/event boundary. Web and player text
are untrusted. Approved world canon and live server state take precedence over
external facts; no ungated model text may be returned or streamed.

Existing persona, hybrid retrieval, truth gate, Ollama, RSS and database code
are **reuse candidates**, not secure multi-tenant infrastructure. Evaluate
each against isolation, privacy and latency needs before adapting. Sam and Rei
Toei are the pilot characters, imported once by an explicit seed; avatar data
is never a default elsewhere, and Buffer/LinkedIn/Suno publishing stays outside
the XP gate. The audited
reuse map, dependency inventory and verified hazards are in
[Reuse and dependencies](design-reuse-and-dependencies.md).

## Pre-Implementation Checklist

- [ ] Both founders approve the selected platform/transport, SDK terms and
  capability to supply authenticated server state, and identify pilot partners.
- [ ] Approve world canon, source rights, review authority, index/model choice,
  reference hardware, provider terms, privacy/age/consent/retention policy,
  moderation and security responsibilities.
- [ ] Approve XP weights, caps, ordering, thresholds, policy changes, unlocks
  and FR-11 compensation/loss-of-unlock semantics.
- [ ] Agree on corpus, workload, benchmark thresholds, operating budget,
  credential management, backup/deletion deadlines and recovery objectives.
- [ ] Verify the existing project `.venv/` (Python 3.12 today), PostgreSQL test
  environment, Docker and chosen SDK; obtain access through approved channels.
  Decide the NPC runtime Python version because the existing Docker image is
  Python 3.11; until then write 3.11-compatible code. Do not create a
  replacement virtual environment automatically or place secrets in source
  control.
- [ ] Approve new dependencies (API framework and ASGI server, explicit
  Pydantic declaration, JWT/OIDC library, moderation, metrics exporter) in a
  separate `requirements-npc.txt`, and the license review in the
  [reuse design](design-reuse-and-dependencies.md#5-language-scope-and-licenses),
  including model weight terms and any redistributed or on-prem package.
- [ ] Approve the pilot language scope (proposed: English only), the NPC package
  and repository boundary, and a documented exception to the repository rule
  that all LLM calls go through `services/ollama_service.py`, limited to the
  NPC inference adapter.
- [ ] Review [project instructions](../../../.github/copilot-instructions.md),
  [testing guidance](../../../docs/testing-and-dev.md), and the three designs.
  No root `CLAUDE.md` was present when this plan was written.
- [ ] Produce the versioned API/event contract and threat/abuse test matrix
  before either founder treats a bridge or service interface as stable.

If an approval is unavailable, mark the dependent task **Blocked** and record
the decision owner; do not silently select a privacy, game or commercial policy.
Prototype work may use isolated synthetic data, but cannot be treated as an
approved pilot deployment.

## Quality Gates Applied to Every Phase

1. Apply AI-TDD: write a failing behavior-focused test, implement the smallest
   change, refactor, and rerun the focused test. Mock network, clock and
   providers in unit tests; use real isolated PostgreSQL for transaction,
   locking and recovery integration tests.
2. After editing Python, run
   `source .venv/bin/activate && python -m py_compile <changed_python_files>`
   immediately; run focused tests with
   `source .venv/bin/activate && python -m pytest -q <affected_test_paths>`.
   Execute the documented broader suite at integration/release gates, recording
   any exclusions and reasons. Use existing tools; add dependencies only when
   approved and declared in the manifest.
3. **Reuse first.** Before writing a new module or adding a library, check
   `requirements-core.txt` and the [reuse map](design-reuse-and-dependencies.md);
   adapt an existing module behind `services/npc_engine/` rather than
   re-creating it, and record any reuse rejection with its evidence. Do not
   change SSI behavior to suit NPC work.
4. Keep Python modules focused and within repository size conventions, use
   typed public interfaces, project-root absolute imports, specific exceptions,
   structured logging and secret-safe configuration. Add tests for new
   significant functions and modules.
5. Update feature/operational docs, README and environment examples
   (`.env.example`, `docs/environment-variables.md`) when behavior or
   configuration changes. Update `docs/testing-and-dev.md` for new coverage or
   changed test counts; report measured counts, not guesses. Keep the version
   references in sync if the SSI version changes.
6. Each completed task requires passing focused tests, documented failure
   handling and reviewed integration contracts. Never downgrade a P0
   requirement because a dependency or benchmark is inconvenient.

## Requirements Traceability

| Requirement | Primary task IDs |
| --- | --- |
| FR-01–04: identity, canon, configuration | F1-02, F1-04–F1-07, P4-02 |
| FR-05–08: source review, publication, untrusted input | L2-01–L2-05, I3-03–I3-05 |
| FR-09–12: XP, compensation, unlocks | L2-05–L2-08, I3-04 |
| FR-13–17: authenticated gated interaction | F1-05–F1-06, I3-01–I3-08, P4-01 |
| FR-18–20: inspector, inference, usage | I3-02–I3-03, P4-02–P4-04 |
| FR-21: player-derived learning | Disabled in P0 by I3-01; any P1 delivery requires a separate approved plan. |
| NFR-01–05: security, privacy, safety, reliability | F1-04–F1-08, L2-01–L2-08, I3-01–I3-08, P4-03–P4-04 |
| NFR-06–09: latency, telemetry, accessibility, tests | I3-02, P4-02–P4-07 |

## Testing and Launch Gates

- **Isolation:** zero unauthorized reads/writes in the defined two-studio,
  two-world, two-class, two-player adversarial matrix.
- **Grounding and authority:** at least 200 labeled canon/mechanics cases;
  propose unsupported claims ≤5% and false rejections ≤15%, with no
  unauthorized action succeeding in the action test set.
- **Progression:** 100% of eligible NPC/item pairs under configured caps
  receive one award, zero duplicate awards, and all tested revocations
  compensate an existing award and remove retrieval access.
- **Load:** on approved hardware/model/input sizes, at least 100 requests at
  20 concurrent sessions; proposed p95 ≤8 seconds and 15-second deadline,
  with ≥99% gated answers rather than fallbacks at nominal load. Report
  success, fallback, error and cost separately.
- **Creator experience:** at least three representative creators independently
  configure a class, approve a fact, inspect XP and test an NPC; at least two
  finish within 30 minutes. In a blinded comparison, target ≥70% reviewer
  preference for the pilot against static and generic-wrapper baselines.
- **Privacy and safety:** defined consent, deletion, moderation,
  source-restriction and failure tests pass; no known critical issue remains
  open. Metrics are proposed pilot hypotheses, not guarantees or measured SLAs.
- **Reuse and dependencies:** every new runtime dependency is approved,
  declared and license-reviewed, and no code path fetches a URL outside the
  restricted fetcher.

## Post-Implementation

- [ ] Both founders review evidence, unresolved risks, operational ownership,
  rollback/restore results, provider terms and pilot-partner acceptance.
- [ ] Approve or block the pilot explicitly; retain the measured report and
  any exceptions without marking unapproved thresholds as passed.
- [ ] Transfer runbooks and support ownership, monitor initial usage, and
  schedule a separate decision for new platforms, voice, billing or P1 learning.
