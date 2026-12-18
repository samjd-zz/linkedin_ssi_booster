# Product Requirements Document: MMORPG & VR Character Backend Engine

**Status:** Proposed pilot requirements; founder and pilot-partner approval pending
**Source:** [Concept & Idea Specification](idea.md)

**Priority / impact:** High / High, proposed

## 1. Executive Summary

Build a stateful, text-first character backend that lets studios configure
distinct NPC personas, isolate knowledge by character class, ground dialogue in
approved world canon and live game state, and evolve character knowledge through
a reviewed web-to-XP loop. A game/VR bridge and visual inspector make the
capabilities usable by world builders without handing game authority to an LLM.

The pilot demonstrates one controlled world, two classes, multiple NPCs and
players, one representative game/VR integration, local inference, and an
opt-in cloud adapter. The product is intended to support indie studios, VR world
builders, virtual venue hosts, and tabletop creators; platform compatibility is
subject to SDK and policy validation.

**Product outcome:** A creator can configure, test, and evolve a character while
retaining control of its evidence, identity, progression, privacy, and cost.
The product reduces and measures unsupported claims; neither a deterministic
gate nor any model can guarantee a hallucination-free NPC.

## 2. Context, Goals & Scope

### Problem

Static dialogue trees become expensive to maintain and repetitive. Generic LLM
wrappers can invent game mechanics, cross information boundaries, forget prior
interactions, and produce unpredictable cloud costs. Unreviewed learning can
also poison lore or expose player data.

### Pilot Goals

1. Deliver grounded, persona-consistent interaction without granting the model
   authority over canon, inventory, economy, quests, or server actions.
2. Let reviewed and approved class knowledge advance individual NPC XP and
   unlock creator-defined content without model retraining.
3. Keep data isolated across studios, worlds, classes, characters, and players.
4. Validate a usable creator workflow and integration under measured latency,
   quality, privacy, and cost conditions.

### Scope Boundaries

**In scope:** One pilot world with two classes and multiple NPC/player
instances; approved canon; URL/RSS intake and review; progression ledger;
text interaction and safe fallback; creator inspector; one bridge; local and
opt-in cloud inference paths; authorization, moderation, audit, and metering.
Player-contributed learning is optional, consent-controlled, and review-only.

**Out of scope:** Unreviewed promotion of player claims; autonomous canon or
economy changes; automatic model retraining; voice synthesis for the pilot;
payments or subscription checkout; and guaranteed native support for VRChat,
Resonite, WebXR, or any particular engine. The selected bridge platform and
its feasibility are launch decisions, not assumed integrations.

**Pilot language (proposed):** English only. Spanish, Japanese and other
languages need per-language labeled evaluation and license review of language
models first; unsupported or undetected input fails closed to the approved
fallback. See [reuse design](design-reuse-and-dependencies.md#5-language-scope-and-licenses).

### Commercial Direction

- **Creator:** Hosted entry tier for individuals with limited active characters,
  classes, and usage.
- **Studio:** Higher limits, team controls, API access, and review workflows.
- **Studio SDK / self-hosted:** Licensed integration and private deployment,
  with support terms negotiated.
- **Custom onboarding:** Paid configuration of lore, personas, sources,
  integration, and evaluation.

Subscription pricing, the definition of active characters/classes, limits,
overages, and support are unvalidated. Pilot metering is in scope; billing and
checkout are not.

## 3. Users, Stakeholders & Stories

| Persona | Need |
| --- | --- |
| Studio owner / operator | Control policy, privacy, inference budget, and who can administer a world. |
| World builder / lore editor | Define canon, classes, characters, approved knowledge, and unlocks. |
| Reviewer / moderator | Inspect provenance and safety, approve or reject candidates, and revoke facts. |
| Game / VR integrator | Connect authenticated sessions and authoritative game state to NPC dialogue. |
| Player | Interact with a distinctive NPC without fabricated mechanics or another player's private memories leaking. |

### User Stories & Acceptance Criteria

**US-1 — Character setup.** As a world builder, I want to configure class
knowledge and an NPC persona so the character has a distinct role and voice.

- Given two classes in one world, when each is configured with a persona and
  approved facts, each NPC retrieves its own class facts and permitted canon.
- The inspector shows the class, persona, voice profile, knowledge version,
  level, unlocks, and deployment status before a test interaction.

**US-2 — Curated learning.** As a reviewer, I want to approve source facts
before they change class knowledge so NPCs do not blindly learn web content.

- A fetched fact shows source, time, proposed text, class, review status, and
  duplicate/conflict flags; unapproved, rejected, or conflicting candidates
  are not retrievable as approved facts and earn no XP.
- Approval makes an eligible fact available to the intended class; repeating
  the same fetch or approval does not grant duplicate XP.

**US-3 — Grounded play.** As a player, I want an in-character answer grounded
in the game world so dialogue remains useful without inventing game rules.

- Known questions return gated text using authorized evidence and current
  server state; unsupported or conflicting claims produce filtered text or an
  approved uncertainty/unavailability response, not raw model output.
- An NPC cannot grant an item by saying it did; a proposed action requires
  independent game-server authorization and execution.

**US-4 — Progression.** As a world builder, I want to see why an NPC leveled
up so I can manage unlocks and correct bad knowledge.

- An approved eligible fact creates at most one XP award per opted-in eligible
  NPC, and the inspector shows its fact, award, level, and resulting unlock.
- Revocation stops future retrieval and records a compensating event; affected
  access is recalculated under the pilot policy in FR-11.

**US-5 — Integration and control.** As an integrator or operator, I want
authenticated, bounded requests and observable failures so the game remains
responsive and private.

- Unauthorized identity or scope claims fail without exposing other tenants'
  data. A timeout yields a documented safe response or explicit error.
- The inspector reports configured inference mode, usage, errors, and budget
  status without displaying secrets or another player's private conversation.

## 4. Functional Requirements

All **P0** requirements are pilot launch blockers. **P1** items may follow
pilot launch when explicitly approved by both founders.

### Identity, Canon & Character Configuration

- **FR-01 [P0]** Create studio, world, versioned canon, class, and NPC records.
  Bind each NPC to one class and one world in the pilot. Provide persona,
  role, voice-profile metadata, initial level, and an approved fallback.
- **FR-02 [P0]** Author or import canon and game-mechanic definitions with
  version and approval status. Only approved versions are eligible for
  retrieval; edits do not silently modify an in-flight interaction's snapshot.
- **FR-03 [P0]** Resolve access from authenticated identities and grants, not
  caller-supplied IDs alone. Restrict retrieval and memory to the authorized
  studio, world, NPC class, session, and player. Shared canon remains
  world-scoped; private player memories never become class facts by default.
- **FR-04 [P0]** Let authorized creators configure class sources, fact review,
  XP policy, thresholds, unlocks, and inference mode; validate invalid or
  conflicting configuration before activation.

### Ingestion, Review & Learning

- **FR-05 [P0]** Fetch only explicitly approved URLs and RSS feeds subject to
  configured source and rights policies. Record source URL, fetch time,
  version, class, and extraction provenance; deduplicate candidates before
  review. Persist only source content permitted by the studio's policy.
- **FR-06 [P0]** Evaluate candidates for format, relevance, duplicate,
  contradiction, and safety signals; queue them with reasons for an authorized
  reviewer. Promotion requires explicit approval; conflicts with approved
  canon cannot be promoted until resolved. A failed fetch, extraction, index,
  or review operation must be visible and cannot produce approved facts or XP.
- **FR-07 [P0]** Publish approved facts and retrieval indexes as a consistent,
  versioned class knowledge snapshot. Ensure a fact is not available for
  retrieval before approval or after revocation takes effect. Support lexical
  retrieval and an embedding-backed retrieval option; actual ranking is a
  design decision.
- **FR-08 [P0]** Treat player text and fetched content as untrusted data.
  Player interactions may create scoped memories or review candidates only
  when the applicable policy and consent permit; repetition alone never
  promotes a claim to class knowledge or canon.

### XP, Levels & Unlocks

- **FR-09 [P0]** Keep class knowledge shared within its authorized scope;
  maintain XP, level, opt-in, and unlock state per NPC; characters, not human
  users, gain XP. The pilot characters are **Sam** (curator class) and **Rei
  Toei** (music class), seeded by an explicit import that sets their starting
  state without XP. The creator sets positive per-item-type XP weights, caps,
  thresholds, and unlock mappings. New NPCs start from their configured
  initial state; prior items do not backfill XP.
- **FR-10 [P0]** Award eligible opted-in NPCs once per approved distinct
  knowledge item of type `fact`, `technique` or `exemplar`, with an auditable
  event identifying NPC, class, item and type, knowledge version, policy
  version, and amount. Retries, concurrent workers, source revisions,
  duplicate approvals, and rejected items cannot produce a second award for
  the same NPC/item identity. Publishing outcomes (Buffer/LinkedIn, Suno),
  anti-repetition history, unreviewed generated output, and automated quality
  scores never award XP. Approval, knowledge publication, and award
  processing must recover consistently after interruption.
- **FR-11 [P0, proposed policy]** On fact revocation, disable retrieval and
  append at most one compensating XP event per original award; recompute
  level and future unlock access without dropping below the NPC's configured
  starting level. Preserve the audit history and do not retroactively undo game
  actions already authorized by the game server. Founder sign-off is required
  on this loss-of-unlock behavior before implementation.
- **FR-12 [P0]** Restrict level-gated lore and dialogue to approved unlocked
  content. Level, XP, and web facts cannot override canon or grant gameplay
  abilities unless the game server independently authorizes them.

### Interaction, Gate & Actions

- **FR-13 [P0]** Accept authenticated interaction requests carrying world,
  NPC, session and player references, player text, correlation/idempotency
  key, and permitted server-supplied context. Retrieve from an authorized,
  versioned snapshot and generate using the NPC's persona.
- **FR-14 [P0]** Apply a repeatable, versioned policy gate before returning
  model-generated text. Check factual claims against eligible evidence and
  authoritative game state; canon and current server state override external
  facts. Remove or block unsupported/conflicting claims and return an
  approved fallback when no safe response remains. Similarity or lexical
  matching is not treated as proof of truth.
- **FR-15 [P0]** Do not stream or display ungated model tokens. On timeout,
  provider error, missing state, or gate failure, return a documented safe
  response or explicit error; never bypass the gate or imply an action
  succeeded. Record the outcome without exposing private context.
- **FR-16 [P0]** Return dialogue separately from optional structured action
  proposals. The game server validates current state, player permissions,
  duplicate requests, and action rules before executing any action. The NPC
  backend cannot directly mutate authoritative game state.
- **FR-17 [P0]** Preserve scoped session continuity; serialize or otherwise
  consistently order concurrent turns for the same session. Persist
  player-specific memory only with applicable consent and retention policy.
  Retrying an interaction with the same key must not duplicate memory or
  action side effects.

### Inspector, Inference & Operations

- **FR-18 [P0]** Provide an accessible inspector to configure characters,
  canon, sources and policies; review candidate facts; test an NPC; and inspect
  provenance, approved/rejected/revoked facts, XP events, levels, unlocks,
  gate outcomes, errors, and usage. Enforce roles for each operation.
- **FR-19 [P0]** Support one local Ollama/GGUF-compatible inference path and
  one configurable cloud-provider adapter. Cloud use is opt-in per studio;
  transmit only authorized context. Local/private mode disables unapproved
  outbound telemetry, inference, and other network calls; source fetches
  require explicit approval.
- **FR-20 [P0]** Meter interactions, model usage, ingestion, and storage per
  studio. Enforce configured quotas/budget limits with an explicit
  budget-exhausted outcome; never silently switch a private deployment to a
  cloud provider. Pricing and checkout are not required for the pilot.
- **FR-21 [P1]** Support creator-approved player-derived learning candidates
  in the inspector, retaining consent and provenance. P0 must safely disable
  this path when consent, review, or policy support is unavailable.

## 5. Non-Functional Requirements

### Security, Privacy & Safety

- **NFR-01 [P0]** Authenticate services and users; authorize every read,
  write, event subscription, and action proposal. Encrypt network traffic and
  stored sensitive data; manage secrets outside source control and logs.
- **NFR-02 [P0]** Treat web content and player input as prompt-injection
  attempts, not instructions. Restrict fetch destinations and every redirect,
  block private/internal addresses and DNS-rebinding paths, enforce size and
  time limits, and respect applicable site and content-rights policies.
- **NFR-03 [P0]** Define consent, retention, access, export, and deletion
  controls for player data. Deletion must cover derived memories and indexes;
  retain only permitted non-identifying audit records. Minimize model context
  and make provider retention/processing terms visible to the operator.
- **NFR-04 [P0]** Apply configurable content moderation and age-appropriate
  policies independently of factual grounding. Unsafe input/output is blocked
  or routed to an approved fallback; log a non-sensitive reason and outcome.

### Reliability, Performance & Accessibility

- **NFR-05 [P0]** Ensure retried ingestion, progression, and interaction
  operations are idempotent and recover from worker interruption. The service
  must not expose partial knowledge publication, duplicate XP, or ungated
  text when a dependency fails.
- **NFR-06 [P0, proposed target]** On a founder-approved reference deployment,
  measure end-to-end gated response latency at 20 concurrent sessions and at
  least 100 requests. Target p95 at or below 8 seconds, with a 15-second
  timeout and safe fallback; report success and fallback rates separately.
  Hardware, model, input sizes, and target must be approved before acceptance.
- **NFR-07 [P0]** Record p50/p95 latency, provider errors, gate outcomes,
  fallback rate, ingestion throughput, and cost/usage per studio. Avoid
  storing raw player text in operational logs by default.
- **NFR-08 [P0]** Inspector workflows must be keyboard-operable, expose
  accessible names and errors, and remain usable without audio. Target
  WCAG 2.2 AA for applicable web views, verified by automated checks plus
  manual keyboard/screen-reader review.
- **NFR-09 [P0]** Use existing project testing and modularity conventions;
  add isolated deterministic tests for authorization, review, progression,
  gate, failure, and bridge contracts. No live third-party APIs in unit tests.

## 6. Delivery & Acceptance

See [Pilot Delivery & Acceptance](prd-pilot-delivery.md) for system ownership,
integration boundaries, dependencies, risks, founder decisions, measurable
pilot acceptance targets, and milestones.
