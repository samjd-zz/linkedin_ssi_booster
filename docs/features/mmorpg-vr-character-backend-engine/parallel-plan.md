# Parallel Execution Plan: MMORPG & VR Character Backend Engine

**Status:** Proposed; founder approval is required before implementation. This
is a scheduling companion to [plan.md](plan.md), not permission to start or a
replacement for the four phase plans. The phase plans remain authoritative for
task details, effort, prerequisites and verification.

## 1. Agent Team and Scheduling Rules

This plan is for an **agent team with unlimited concurrent threads**. A
coordinator assigns one implementation agent per task ID in the tables below;
the agent ID is the task ID (for example, `F1-07` or `L2-02`). The original
core-founder and game/VR-founder ownership describes human accountability,
not a limit on agent concurrency. Both founders retain the decisions and
approvals assigned to them; agents prepare evidence and implementation but
cannot approve policies, spend, external access or launch on their behalf.

Launch every ready agent concurrently, without an arbitrary stream limit.
Readiness requires its actual prerequisites and approvals, a reviewed interface,
an exclusive edit scope and a usable integration baseline. Agents can prepare
tests or isolated synthetic prototypes against approved contracts earlier only
where explicitly noted; that does not complete the task or authorize live
data. If a dependency is missing, mark the task Blocked and identify its owner.

The original estimate is **828 person-hours**: foundation 196, learning 240,
interaction 192 and pilot 200. Estimates include task-level tests but exclude
approval waits, provisioning uncertainty, recruitment and evaluation rework.
They are not elapsed time, agent-hours or a commitment. Partial bridge/inspector
work is part of its original task estimate, not additional hours. Unlimited
agents do not remove critical-path dependencies, integration work, verification,
external waits or human approval. Re-estimate after the founders make decisions.

Every work item remains Not Started until assigned. Use the statuses and
quality gates in [plan.md](plan.md#quality-gates-applied-to-every-phase).
The following diagram shows the main dependency chain and representative
parallel branches. It is not a complete dependency graph: the **Start after**
column and original phase plans govern actual dispatch.

```mermaid
flowchart TD
    D["F1-01 decisions and founder approval"] --> C["F1-02 contract"]
    C --> B["F1-03 service and F1-04 schema"]
    C --> U0["P4-02 inspector shell"]
    B --> A["F1-05 authorization"]
    A --> GS["F1-06 state verification"]
    A --> CFG["F1-07 configuration"]
    A --> JOB["F1-08 jobs"]
    GS --> BR["P4-01 bridge fixture work"]
    GS --> PRIV["I3-01 privacy"]
    CFG --> L["L2-01–07 learning chain"]
    JOB --> L
    L --> REC["L2-08 reconciliation"]
    JOB --> Q["I3-02 quota and I3-03 adapters"]
    L --> R["I3-04 retrieval and I3-05 gate"]
    PRIV --> R
    R --> O6["I3-06 interaction"]
    Q --> O6
    O6 --> O78["I3-07–08 revalidation and actions"]
    BR --> GI["P4-01 bridge integration"]
    O78 --> GI
    U0 --> UI["P4-02 inspector integration"]
    L --> UI
    O6 --> UI
    O6 --> OP3["P4-03 security and observability"]
    R --> OP4["P4-04 deployment and recovery"]
    REC --> OP3
    REC --> OP4
    GI --> E["P4-05 evaluation"]
    UI --> E
    OP3 --> E
    OP4 --> E
    GI --> V["P4-06 creator validation"]
    UI --> V
    OP3 --> V
    OP4 --> V
    E --> H["P4-07 release and founder decision"]
    V --> H
```

In particular, F1-06, F1-07 and F1-08 can start in parallel after F1-05; I3-01,
learning work, quota work and bridge work can overlap once their respective
prerequisites are satisfied. P4-02 can integrate available non-interaction
screens earlier, but complete end-to-end testing waits for all its dependencies.

### Coordinator dispatch protocol

1. Assign an agent to F1-01 to gather decision evidence and draft the decision
   record. Obtain both founders' sign-off; do not let an agent make the
   decisions. Then assign F1-02 to produce and get approval for the versioned
   contract and threat matrix. Independent evidence-gathering agents may work
   in parallel, without making unapproved external calls or choices.
2. Maintain the full dependency table and task status. After each accepted
   merge or decision, dispatch **all** tasks whose listed prerequisites,
   necessary approvals and exclusive edit scopes are ready. Do not use phase
   order as an artificial barrier; do not substitute a mock for a required
   prerequisite.
3. Give each agent its task ID, exact phase-plan section, applicable approved
   decisions and contract version, exclusive paths, prerequisite commit or
   integration baseline, test commands, expected outputs and stop conditions.
   The agent must inspect the named source material and existing patterns,
   implement only that scope, run its tests, and report results and blockers.
4. Prefer separately provisioned isolated worktrees/branches when supported;
   never assume a separate filesystem for agents. Otherwise allocate
   nonoverlapping paths in the shared worktree. Only the coordinator integrates
   changes and resolves shared files; agents must not overwrite one another's
   work, commit, merge or create worktrees without authorization.
5. Accept a handoff only after checking its stated prerequisites and evidence.
   Integrate against the current baseline, run the affected tests, then unlock
   dependent tasks. Revise downstream agents if a contract changes. The
   coordinator tracks partial fixture work separately from task completion.

**Agent assignment template:** “Execute task `<ID>` in `<phase-plan link>`.
Read its dependencies, the approved decisions and contract `<version>`.
Use only `<owned paths>`; propose shared-file changes to the coordinator.
Start from `<baseline>`. Apply the repository's test-first and compile rules,
and run `<focused tests>` plus the task's required integration checks. Do not
access live services or data without approval. Return changed paths, contract
version, test commands and results, required shared patches, unresolved risks
and status; stop as Blocked if a prerequisite or approval is missing.”

Start with F1-01 and its independent decision-evidence gathering. F1-02 remains
blocked until F1-01 is approved; after F1-02, dispatch F1-03 and the P4-02
shell concurrently. When F1-04 and F1-05 finish, dispatch the independent
F1-06, F1-07 and F1-08 agents together, subject to their shared-file handoffs.
Continue dispatching as dependencies clear rather than waiting for an entire
phase or wave.

## 2. Shared Prerequisites and Contract Freeze

1. **F1-01 — Pilot definition (16 h, shared):** approve platform/SDK
   feasibility and authoritative state, pilot partners, canon and source rights,
   reviewer roles, privacy/age/consent/retention, moderation, XP and FR-11,
   budgets, recovery and acceptance thresholds. Decide pilot language,
   Python runtime, package/repository boundary, new dependencies and licenses,
   model weights and the limited NPC inference-service exception. Record
   decision owners and blockers. Both founders sign off.
2. **F1-02 — Contracts and threat matrix (20 h, shared):** after F1-01,
   specify versioned API/problem responses, identity and scope, signed state,
   retries/idempotency and retention, action proposals, event cursors and
   synthetic identities. Review success, stale, unauthorized, blocked and
   replay fixtures against the PRD. Both founders accept the version.
3. Before implementation, satisfy the
   [pre-implementation checklist](plan.md#pre-implementation-checklist),
   including approved test infrastructure, SDK access and source/provider
   terms. If an approval is absent, mark dependent work **Blocked**; isolated
   synthetic prototypes are not approved pilot deployment.

**Contract change control:** the F1-02 agent is the single writer for versioned
schemas, common fixtures and the threat matrix; founders approve the contract.
Any agent may propose a change, but F1-02 (or the coordinator after handoff)
integrates it only after the accountable reviewers accept scope, versioning,
migration and negative cases. Mocks must implement the agreed contract, not
invent missing security or progression behavior.

## 3. Backend Agents: Foundation, Learning and Interaction

**Dispatch:** a separate agent for each task ID in these tables. The core
founder remains accountable; tasks marked shared need the shared reviews in
their phase plans. Suggested code boundary is `services/npc_engine/`, subject
to F1-01. The coordinator assigns nonoverlapping module and test paths before
dispatch. Reuse SSI components
only as described in the [reuse map](design-reuse-and-dependencies.md);
do not alter SSI behavior or assume existing code provides tenant isolation.
Real PostgreSQL is required for locking, fencing, transaction and recovery
claims. Task numbers and hours below include their focused tests.

### Foundation

Agent IDs below refer to the full task instructions in
[phase 1](plan-phase1-foundation.md).

| Task | h | Start after | Delivery and verification |
| --- | ---: | --- | --- |
| F1-03 service and harness | 24 | F1-01–02 | Isolated NPC package, approved dependencies/config, health, Docker profile and PostgreSQL fixture; SSI smoke tests unchanged. |
| F1-04 schema and migrations | 36 | F1-02–03 | Separate metadata, engine and Alembic history; verify scoped constraints and upgrade/restore on PostgreSQL without touching SSI tables. |
| F1-05 identity and authorization | 24 | F1-01–02, F1-04 | **Shared:** roles, scoped grants, non-enumerating errors and self-approval/test-identity rules; adversarial cross-scope tests. |
| F1-06 signed game state | 20 | F1-01–02, F1-05 | **Shared:** verify issuer, bindings, freshness and replay; test tampering, mismatches and synthetic authority isolation. |
| F1-07 configuration and canon | 32 | F1-01–02, F1-04–05 | Authorized world/class/NPC and immutable reviewed canon; test scope, invalid config and pinned versions. |
| F1-08 jobs and outbox | 24 | F1-02, F1-04–05 | Scoped leases/fencing, retries, outbox and cursors; test crashes, duplicates, recovery and authorization. |

Dispatch F1-06, F1-07 and F1-08 concurrently after their prerequisites and
file boundaries are satisfied. Coordinate any common migrations and API
registration through the designated single writer in section 6. Complete the
[foundation integration gate](plan-phase1-foundation.md#phase-1-integration-gate).

### Reviewed learning and progression

Agent IDs below refer to the full task instructions in
[phase 2](plan-phase2-learning.md).

| Task | h | Start after | Delivery and verification |
| --- | ---: | --- | --- |
| L2-01 sources and rights | 20 | F1-01, F1-05, F1-07–08 | Class-scoped registration and approved fetch policy; reject unapproved destinations and rights violations. |
| L2-02 restricted fetching | 36 | F1-08, L2-01, approved egress/source policy | Fetch only through the restricted fetcher. First verify the proposed pinned-IP/TLS approach; test rebinding, redirects, IPv6, size limits and parser no-network behavior. Failure of the spike blocks unsafe fetching. |
| L2-03 candidates and review | 32 | F1-07, L2-01–02, approved seed scope | Review, dedup and explicit Sam/Rei seed; verify seed is scoped, idempotent and awards no XP, and unreviewed content never publishes. |
| L2-04 scoped indexes | 28 | F1-04, F1-07, L2-03, selected backend | Snapshot-scoped graph, lexical and embedding retrieval with pre-search authorization/level filters; measure isolation, rebuild and retrieval latency. |
| L2-05 atomic publication | 32 | F1-08, L2-03–04, approved XP eligibility | Stage and activate immutable snapshots with activation-time membership and durable work; test concurrency and crashes. |
| L2-06 XP and unlocks | 36 | F1-01, F1-07–08, L2-05, approved XP/caps | Ordered, capped per-NPC ledger and projection; PostgreSQL retry/race tests prove no duplicate awards or prohibited award sources. |
| L2-07 revocation | 32 | F1-01, L2-04–06, approved FR-11 | Immediate retrieval barrier, compensation and level recomputation; test concurrent awards, aliases, failed rebuilds and cache invalidation. |
| L2-08 reconciliation | 24 | F1-08, L2-05–07 | Recover missing/pending work and rebuild projections; fault-inject lease/commit boundaries and expose failures. |

Complete the [learning integration gate](plan-phase2-learning.md#phase-2-integration-gate)
before claiming the whole learning loop works. It exercises approved source,
review, publication, XP, unlock and revocation across two classes and
multiple NPCs. Confirm with founders that compensation targets refer to
**credited awards**: revoked pending or zero-credit work must not invent an
award or compensation.

### Privacy, inference and gated interaction

Agent IDs below refer to the full task instructions in
[phase 3](plan-phase3-interaction.md).

| Task | h | Start after | Delivery and verification |
| --- | ---: | --- | --- |
| I3-01 session and privacy | 20 | F1-01, F1-04–06, approved privacy policy | Scoped sessions, consent, export and deletion; test withdrawal, cross-player isolation and pending-use cancellation. P1 player learning remains disabled. |
| I3-02 quota and metering | 24 | F1-01, F1-04–05, F1-08, approved limits | Atomic reservations and reconciliation; test concurrency, unknown charges and explicit exhaustion. |
| I3-03 inference adapters | 28 | F1-01–03, F1-05, I3-02 | Local and explicitly opted-in cloud adapters, deadlines and usage; mocked tests prove no silent fallback or unapproved cloud egress. |
| I3-04 authorized retrieval | 32 | F1-05–07, L2-04–07, I3-01 | Pinned, scoped canon/evidence and consented memory; verify no locked, revoked or cross-tenant evidence reaches prompts. |
| I3-05 moderation and truth gate | 24 | F1-01–02, I3-04, approved policy | Versioned output moderation and calibrated evidence checks; unsupported language or unavailable required checks fail closed. |
| I3-06 interaction orchestration | 24 | F1-02, F1-06, F1-08, I3-01–05 | Ordered, fenced, idempotent turns with bounded responses; no raw drafts or late commits. |
| I3-07 commit/replay revalidation | 24 | L2-07, I3-01, I3-04, I3-06 | Recheck grants, consent, revocation and unlocks; race-test in-flight work and replay. |
| I3-08 action proposals | 16 | F1-02, F1-06, I3-06–07 | **Shared:** bounded, typed, scoped proposals; verify replay and game-server-only action authority. |

Dispatch I3-01–03 as soon as each agent's own prerequisites are satisfied,
independently of ready learning agents. I3-03 waits for I3-02.
Complete the [interaction integration gate](plan-phase3-interaction.md#phase-3-integration-gate)
with local and simulated opted-in cloud providers, including failure, deadline,
privacy and revocation races.

## 4. Game/VR Agents: Bridge and Inspector

**Dispatch:** agent P4-01 owns the platform bridge; agent P4-02 owns the
inspector, including both its early shell and final integration. Agent P4-06
prepares and conducts the creator evaluation with the accountable humans.
The game/VR founder remains accountable. Use the F1-02 contract and synthetic
fixtures; do not change backend implementation, schemas, shared contracts or
deployment files independently. Respect the boundary selected in F1-01.
Full instructions are in [phase 4](plan-phase4-pilot.md).

| Task | h | Start after | Delivery and verification |
| --- | ---: | --- | --- |
| P4-02 inspector shell | Part of 40 | F1-02 | Build accessible shell and role-aware screens against contract fixtures; exercise keyboard, screen reader and automated checks. No real data or assumed working endpoints. |
| P4-01 bridge | 32 | F1-01–02, F1-06; I3-06–08 for end-to-end | Validate SDK/transport and implement server-authenticated state, retries and text rendering. Test with fixtures first; finish against the actual API after interaction/proposal gates. Game server independently validates and executes actions. |
| P4-02 inspector completion | Remainder of 40 | F1-02, F1-05, F1-07, L2-01, L2-03, L2-05–07, I3-02, I3-06 | Integrate authorized configuration, source/review, publication, progression, revocation, budgets and synthetic test interactions. Run role-aware end-to-end and WCAG 2.2 AA checks, including failures. |
| P4-06 creator experience | 32 | F1-01, P4-01–02; P4-03–04 before real pilot data | Recruit under approved terms; observe at least three creators and blinded comparison. Record timing, accessibility, consent, sample size and failures. |

The shell can overlap F1-03–04; bridge fixture work can overlap any ready
backend agents after F1-06. P4-01 and P4-02 run concurrently in separate
paths. These are parts of the tasks, **not completed tasks** until their full
dependencies and checks pass. Actual backend integration remains blocked until
its prerequisites pass. Coordinate I3-08 and the final bridge tests before
claiming action safety.

## 5. Shared Integration, Operations and Release

Dispatch a distinct agent for each task ID. Shared accountability means
coordinated review and explicit founder decisions, not serial execution.
Agents P4-03 and P4-04 must use separate implementation paths and route shared
deployment, dependency and configuration changes to the integration owner.

| Task | h | Start after | Required evidence |
| --- | ---: | --- | --- |
| P4-03 security, observability and budgets | 24 | F1-05, F1-08, L2-02, L2-08, I3-01–03, I3-06 | Enforce reservations on inference/fetch/storage; test quota races, alerts, scoped usage and secret/content-free telemetry. |
| P4-04 deployment and recovery | 28 | F1-01, F1-03–05, L2-05–08, I3-01–03, I3-05 | Isolated staging restore and tombstones, failed migration, rollback, readiness and actual egress controls; SSI profiles stay unchanged. |
| P4-05 quality and load evaluation | 24 | F1-01, P4-01–04, L2-08, I3-08 | Freeze approved reference setup; run isolation, at least 200 labeled cases and at least 100 requests at 20 concurrent sessions. Report denominators, p95, gated answers, fallbacks, failures and cost separately. |
| P4-07 release and handoff | 20 | P4-01–06 and all P0 gates | Run affected and broader suites, update docs and runbooks, review security/privacy, license, recovery, partner and operational evidence; both founders sign go/no-go. |

P4-03 and P4-04 can run concurrently once their respective prerequisites and
exclusive file boundaries are satisfied.
P4-05 requires **both** bridge and inspector completion plus both operations
tasks. P4-06 may prepare using synthetic data, but P4-03 and P4-04 must pass
before real pilot data is used. Do not infer a production-ready bridge or
pilot from fixture-only tests.

### Final integration checklist

- [ ] Complete all three phase gates and the
  [phase 4 gate](plan-phase4-pilot.md#phase-4-integration-and-post-launch-gate).
  Demonstrate creator → source → review → atomic publication → XP → revoke,
  and game server → gated reply → independently authorized action.
- [ ] Run the two-studio/two-world/two-class/two-player adversarial matrix,
  authorization and no-ungated-output tests, PostgreSQL recovery/races,
  source restrictions, consent/deletion/restore and accessibility checks.
- [ ] Against founder-approved definitions, report proposed targets: zero
  unauthorized reads/writes/actions; unsupported claims ≤5% and false
  rejections ≤15%; correct once-only eligible awards and compensation for
  credited revoked awards; p95 ≤8 seconds, a 15-second deadline and ≥99%
  gated answers at nominal load. No fallback is counted as a gated answer.
- [ ] Record creator completion and blinded preference results, the actual
  corpus/hardware/costs, exclusions, failed targets, risks and accountable
  operations/incident owners. Targets are hypotheses until approved and
  measured; no known critical issue may remain open for launch.
- [ ] Obtain both founders' explicit go/no-go, preserve evidence and rollback
  procedures, and separately approve future platforms, TTS, billing or P1
  player-derived learning.

## 6. Shared-File and Handoff Rules

Before dispatch, the coordinator translates these logical ownership boundaries
to concrete paths in the F1-01-approved repository and records them in each
assignment. Names below describe components, not mandatory new directories.
Each agent also owns its task-specific tests; common fixtures belong to the
coordinator. Agents must not edit another agent's component.

| Agent | Exclusive component boundary |
| --- | --- |
| F1-01 / F1-02 | Decision record / contract and contract fixtures, respectively. |
| F1-03 / F1-04 | Service bootstrap and test harness / base schema and migration infrastructure. |
| F1-05 / F1-06 | Identity and authorization / signed-state validation and synthetic authority. |
| F1-07 / F1-08 | Configuration and canon / jobs, outbox and recovery infrastructure. |
| L2-01 / L2-02 | Source registration and rights / restricted fetching and parser boundary. |
| L2-03 / L2-04 | Candidate review and seed import / snapshot graph and retrieval indexes. |
| L2-05 / L2-06 | Snapshot activation / XP ledger and level projections. |
| L2-07 / L2-08 | Revocation and compensation / learning reconciliation and recovery. |
| I3-01 / I3-02 | Sessions and player-data lifecycle / quota and metering. |
| I3-03 / I3-04 | Inference adapters / authorized interaction-context retrieval. |
| I3-05 / I3-06 | Moderation and gate checkers / interaction orchestration and polling. |
| I3-07 / I3-08 | Commit and replay revalidation / action proposal validation. |
| P4-01 / P4-02 | Platform bridge / creator inspector, respectively. |
| P4-03 / P4-04 | Security observability and budget integration / deployment and recovery. |
| P4-05 / P4-06 / P4-07 | Technical evaluation / creator evaluation / release evidence and handoff. |

- F1-02 owns contract/fixture changes; F1-04 owns base metadata, migration
  infrastructure and scope constraints. The coordinator is the single writer
  for shared metadata registration and the migration chain after F1-04.
  Task agents propose their required schema changes and isolated migration
  drafts; the coordinator orders, applies and tests them against the current
  head before accepting dependent work. Agents never edit the same migration
  or concurrently create competing heads on the integration branch.
- F1-03 owns the initial NPC dependency manifest, config, Docker stage,
  compose profile and shared test harness. After its handoff, the coordinator
  is the single writer for these shared files; P4-03/P4-04 and other agents
  submit reviewed patches for integration rather than editing them in parallel.
- Agents own task-specific modules and tests within coordinator-assigned
  nonoverlapping paths. P4-01 owns bridge paths; P4-02 owns inspector paths.
  The coordinator owns shared route registration, test fixtures and package
  exports after initial handoff. Cross-boundary changes go through contract
  review. Final documentation, environment examples, test-count updates and
  release references are coordinated in P4-07, not edited concurrently.
- An agent requiring a shared-file change sends the coordinator the intended
  interface and patch. It can continue on independent files against an agreed
  fixture, but its task is not complete and dependents remain blocked until
  the shared change is merged and tested.
- Each handoff includes the contract version, tests run and results, known
  gaps, pending decisions and explicit integration status. Never mark a task
  complete based only on mocks when its phase requires PostgreSQL, actual
  platform integration, accessibility review or recovery evidence.

## 7. Coverage and Open Dependencies

All **31 original tasks** are assigned: F1-01–08, L2-01–08, I3-01–08 and
P4-01–07. The two slices of P4-02 are one task and one 40-hour estimate.
Consult the linked phase plans for each full task and all acceptance details.

Do not silently resolve these uncertainties: selected SDK's authoritative
state capability; pinned-IP/TLS behavior in the chosen fetch transport;
platform and package/repository boundary; runtime and dependency/license
approval; source rights, consent and moderation; XP caps/ordering/FR-11;
cloud terms and outbound controls; named hardware, corpus, thresholds and
pilot partners. Assign an owner and due decision in F1-01. A failed spike or
unapproved policy blocks the affected implementation and any dependent
integration; it is not a reason to weaken the gate.
