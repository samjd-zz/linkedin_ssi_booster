# PRD Companion: Pilot Delivery & Acceptance

[Back to the PRD](prd.md) | [Source idea](idea.md)

## System Integration & Ownership

| Boundary | Pilot responsibilities |
| --- | --- |
| Core AI / RAG founder | Persona, canon and class graphs; ingestion/review; XP ledger; retrieval, policy gate, model adapters, and audit. |
| Game / VR founder | One validated platform bridge, session transport, game-server integration, and onboarding/level-up inspector. |
| Shared | Versioned API/event contract, authorization model, end-to-end tests, privacy, cost/latency measurement, and pilot operations. |

The API contract must define request identity, idempotency, scope and snapshot
versions, state freshness, response/gate outcome, action proposal, error codes,
timeout, and progression events. The game server remains authoritative.
Text is the pilot output; persona voice is metadata until a separately approved
TTS integration exists.

Existing persona/domain graph, RSS, hybrid retrieval, Ollama, and truth-gate
components are **reuse candidates**, not proof of multi-tenancy, real-time
readiness, or secure isolation. Python (3.12 in development; the existing
Docker image uses 3.11, so the runtime is a decision), existing service
boundaries, pytest, local-first configuration, and secret-management practices
provide the starting project constraints. Database and API designs remain
downstream design decisions; existing JSON/PostgreSQL data must not be assumed
sufficient. The audited reuse map is in
[Reuse & Dependencies](design-reuse-and-dependencies.md).

## Dependencies, Risks & Decisions

**Dependencies:** Licensed/authorized source material; a chosen platform SDK
and permitted networking model; an authoritative game server/test harness;
pilot canon and reviewers; local model hardware; cloud provider terms and
credentials when enabled; a founder-approved privacy/moderation policy; and
license terms for third-party libraries, language models and LLM weights that
the chosen distribution model (hosted, SDK or on-prem) requires.

**Risks and mitigations:**

- **Hallucination or poisoned facts:** scoped review, gate, fallback, labeled
  evaluations, and incident review; none guarantees complete detection.
- **Cross-tenant/player exposure:** enforced authorization, adversarial tests,
  data minimization, encryption, and auditable access.
- **Latency or cost exceeds value:** benchmark named configurations, budget
  enforcement, safe timeouts, and a text-first pilot.
- **Platform restrictions or rights conflicts:** validate SDK terms, source
  permissions, and deployment model before committing to a connector.
- **Third-party license limits:** some language models carry copyleft or
  share-alike terms (the Spanish and Japanese spaCy models, verified); review
  before any redistributed or on-prem package, and keep SSI personal data out.
- **Unclear progression fairness:** idempotent ledger, configurable caps, and
  explicit approval of revocation/unlock policy.

**Founder decisions required before build:** pilot platform and transport;
reference hardware/model and measured budgets; first design partners; approved
sources and review authority; age/consent/retention policy; XP weights, caps,
thresholds and FR-11 behavior; commercial pricing and support terms; pilot
language scope; runtime and new-dependency approvals; license review; and the
code and repository boundary for the NPC service.

## Success Metrics & Acceptance

Targets are **pilot hypotheses**, not measured results or contractual SLAs.
Founders must approve the test corpus, workload, hardware, and thresholds
before declaring launch readiness.

| Measure | Proposed acceptance target |
| --- | --- |
| Isolation | 0 unauthorized retrievals or writes in an adversarial test matrix covering two studios, two worlds, two classes, and two players. |
| Canon / mechanics | On at least 200 labeled cases, report unsupported-claim rate and false-rejection rate; proposed targets ≤5% and ≤15%, respectively. No unauthorized action succeeds in the action test set. |
| Progression | 100% of eligible NPC/item pairs under the configured caps receive one award; 0 duplicate awards on retry/concurrency; 100% of tested revocations produce one compensation and remove retrieval access. |
| Operational quality | Meet NFR-06 on the approved reference configuration; at least 99% of nominal-load requests return a gated answer rather than fallback. Report both figures and cost per successful interaction. |
| Creator usability | At least 3 representative creators independently configure a class, approve a fact, inspect XP, and test an NPC; ≥2 complete within 30 minutes without engineering intervention. |
| Character experience | In a blinded comparison, collect persona-consistency, usefulness, and diversity ratings against static and generic-wrapper baselines; target ≥70% of reviewers preferring the pilot overall. |
| Privacy and safety | All defined consent, deletion, moderation, source-restriction, and failure-path tests pass; no known critical issue remains open for pilot. |

These are test-set results, not guarantees about all inputs or actual player
experience. Do not treat safe fallbacks as successful grounded answers.

## Milestones & Handoff

Sequence only; dates and staffing estimates require founder agreement.

1. **Definition:** Select platform, partners, governance, canon corpus,
   reference workload, acceptance thresholds, and API contract.
2. **Foundation:** Implement scoped identities, world/class/NPC configuration,
   canon, reviewable intake, and authorization tests.
3. **Learning loop:** Add approved knowledge snapshots, idempotent XP,
   configurable progression, revocation, and inspector workflows.
4. **Interactive pilot:** Integrate gated inference, safe fallback, game-server
   action boundary, one bridge, privacy controls, and operational metering.
5. **Evaluation:** Run the acceptance matrix, measure latency/cost and creator
   feedback, resolve blockers, and decide whether to expand platforms or voice.

The execution-plan agent should resolve the listed decisions, break each P0
requirement into testable tasks with ownership and dependencies, and preserve
the release gates and unresolved assumptions rather than treating this PRD as
evidence that the proposed engine already exists.
