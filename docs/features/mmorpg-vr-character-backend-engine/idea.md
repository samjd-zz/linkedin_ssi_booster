# Concept & Idea Specification: MMORPG & VR Character Backend Engine

**Status:** Concept for PRD and planning; capabilities and targets are proposals,
not claims about the existing product.

## 1. Executive Summary & Value Proposition

The MMORPG & VR Character Backend Engine is a proposed stateful AI service for
studio-controlled non-player characters in multiplayer games, virtual worlds,
VR venues, and tabletop experiences. It combines character-specific persona and
voice profiles with class-scoped knowledge, verified world canon, live game
state, and a continuously curated knowledge pipeline.

Instead of maintaining only static dialogue trees or giving every NPC unrestricted
access to a general-purpose model, creators define what a character knows, how it
speaks, and which authoritative sources it may use. Approved new domain
knowledge earns experience points (XP), advances the character's level, and
unlocks creator-defined dialogue or lore. Knowledge evolves through retrieval
and data updates, not model retraining.

**Value proposition:** Characters can be more responsive and persistent while
studios retain control over lore, information boundaries, player privacy, and
inference costs. Local and cloud inference are deployment choices; neither
automatically guarantees perfect privacy, factual accuracy, or low latency.

### Problem and Opportunity

- Static dialogue trees offer predictability but are costly to expand and can
  feel repetitive.
- Generic LLM wrappers can drift from a persona, invent mechanics, mix player
  memories, or incur unpredictable inference costs.
- Knowledge that never changes makes persistent worlds feel stale; unrestricted
  learning can instead introduce misinformation or let players poison lore.
- Small teams need a usable integration and onboarding path, not another
  infrastructure project before they can test a character.

### Proposed Benefits

1. **World consistency:** Ground factual claims and game rules in approved
   evidence and authoritative game state, with safe failure when unsupported.
2. **Distinct characters:** Keep class knowledge, character identity, delivery,
   and conversation memory independently configurable.
3. **Meaningful progression:** Promote reviewed knowledge into auditable
   experience and creator-controlled unlocks.
4. **Studio control:** Choose approved sources, retention, model providers,
   budgets, and deployment boundaries.
5. **Integration reuse:** Provide a game-neutral backend contract and a bridge
   that can be adapted to different game and VR clients.

## 2. Core Gameplay & AI Loop

### 2.1 Class and Character Onboarding

A world builder creates a **world**, uploads or authors approved world canon
and game-mechanic definitions, and defines a **character class** with its own
domain graph, permitted sources, progression policy, and dialogue unlocks.
Each character instance then receives a distinct persona, role, voice profile,
initial level, and authorized access to its class and world.

Examples:

| Class | Allowed domain | Example interaction |
| --- | --- | --- |
| Alchemist / Scholar | Curated chemistry and botany, framed as fiction | Discusses a plant using approved facts without inventing a game recipe. |
| Cyberpunk Archivist / Bard | Approved technology and setting history | Connects a curated computing concept to an established fictional event. |
| Faction Quartermaster | Faction supply lore and authorized inventory state | Describes available supplies without promising an unimplemented item. |
| Tavern Lorekeeper | Setting history, locations, and creator-approved stories | Tells a lore-consistent story in a distinctive voice. |

The domain graph and world canon are separate: a character can retrieve only
its authorized class knowledge and world canon, plus scoped character memory,
permitted player-specific memory, and server-provided live state. Class access
does not imply access to another class's graph, another player's private
interactions, or another studio's data. Canon may be shared by characters only
within its authorized world and version.

### 2.2 Real-World Web Ingestion as XP

1. A creator approves URLs or RSS feeds for a particular class and sets source,
   fetch, privacy, and rights policies.
2. The ingestion worker fetches eligible content, records provenance and
   timestamps, extracts candidate facts, removes duplicates, and creates
   embeddings or retrieval indexes where useful.
3. Candidate facts are checked for source eligibility, relevance, contradictions,
   safety, and canon compatibility. Deterministic checks and a creator review
   queue are guardrails, not proof that a web claim is true.
4. Only approved, versioned facts enter the class knowledge graph. A unique
   accepted fact may award `domain_xp` under the studio's rules; rejected,
   duplicate, unreviewed, or conflicting items do not award knowledge XP.
5. Player interactions can propose memories or learning candidates only under
   the world's consent and moderation policy. Player assertions are untrusted:
   they never become shared class facts or authoritative canon merely by being
   repeated.

**Initial progression model:** A class graph is shared by authorized character
instances, while each character has its own XP and level. A newly approved
eligible fact creates an idempotent award event for each opted-in eligible
character; source revisions and retries cannot award the same fact twice.
The creator configures XP weights, caps, level thresholds, and unlocks. Fact
revocation invalidates its retrieval and records a compensating XP adjustment;
the PRD must specify how affected unlocks and historical player experience are
handled. No automatic retroactive award is assumed for newly created characters.

XP measures **approved knowledge progression**, not proof of expertise or the
volume of scraped pages. New factual knowledge never automatically changes
world canon or game mechanics.

### 2.3 Truth-Gated Player Interaction

1. A game or VR client sends a player utterance and authenticated world,
   character, session, and player context through the integration bridge.
2. The engine retrieves only authorized canon, approved class facts, permitted
   memory, applicable unlocks, and relevant server-supplied game state.
3. A selected local or cloud model produces a candidate response in the
   character's persona and voice. The same interaction may involve specialized
   retrieval, generation, and validation agents; they do not have independent
   authority to change the game world.
4. A deterministic policy gate applies creator-defined rules and checks
   candidate claims against retrieved evidence and authoritative game state.
   World canon and the game server take precedence over external knowledge;
   conflicting or unsupported claims are removed or blocked.
5. The client receives the validated response, or a safe in-character
   uncertainty/deferral if validation or inference fails. A game action is
   proposed separately and must be authorized and executed by the game server;
   dialogue alone cannot grant items, currency, quests, or permissions.
6. With appropriate consent and retention settings, approved interaction
   outcomes may update scoped conversation memory or enter the review queue.

**Safety boundary:** A deterministic procedure is repeatable for the same
inputs and configuration, but retrieval, extraction, semantic similarity, and
claim detection can miss errors. The goal is to reduce and measure canon
violations, not guarantee that an NPC can never hallucinate. Do not release
ungated model text as a fallback; a creator-approved response or explicit
unavailability is preferable.

### 2.4 Level Progression

The level-up inspector shows a character's approved fact sources, XP events,
current level, unlocked material, pending reviews, rejected candidates, and
revocations. Unlocks control access to creator-authored or creator-approved
knowledge and dialogue; a level is not permission to invent mechanics or
override canon. Players can see levels or unlock notifications only if the
studio enables that presentation.

## 3. Target Buyers & Monetization

### Buyer Segments

| Segment | Buyer need | Initial value hypothesis |
| --- | --- | --- |
| Indie MMORPG / CRPG studios | Lore-consistent NPCs without hand-authoring every exchange | Faster iteration while retaining game-server authority. |
| VR world builders | Immersive, responsive characters in shared spaces | Persistent persona and context through a platform-appropriate bridge. |
| Virtual venue hosts | Repeat visitors and themed interactive experiences | Characters learn from approved venue-specific material. |
| Tabletop / virtual creators | Configurable lorekeepers and campaign assistants | Creator-controlled canon and memorable in-character interactions. |

VRChat, Resonite, WebXR, and specific game-engine integrations are **potential
targets**, not promised native integrations. Each requires validation of its
current SDK, platform rules, networking capabilities, authentication, and
deployment restrictions.

### Proposed Commercial Tiers

| Offer | Intended customer | Illustrative packaging |
| --- | --- | --- |
| Creator | Individual world builders | Limited active characters/classes, shared hosted service, basic onboarding and usage caps. |
| Studio | Indie teams | More characters and worlds, team controls, API access, approval workflows, and higher limits. |
| Studio SDK / self-hosted | Teams needing deployment control | Licensed SDK and local or private deployment; support and update terms negotiated. |
| Custom onboarding | Studios and venues | Paid setup of approved lore, class graphs, persona profiles, integration, and evaluation. |

Hosted NPC-as-a-Service pricing may combine active character/class subscriptions
with explicit usage allowances for inference, ingestion, storage, and voice.
Pricing, the definition of an active character, overages, concurrency limits,
and support commitments require pilot validation. Cloud provider charges should
be visible, capped, or passed through by agreement.

## 4. Competitive Differentiation

| Dimension | Static dialogue trees | Generic LLM wrapper | Proposed engine |
| --- | --- | --- | --- |
| Conversation | Authored branches | Flexible but often generic | Persona-guided generation with scoped evidence and safe fallback. |
| Knowledge | Manually updated scripts | Often broad or prompt-only | Isolated class graph, approved canon, and provenance-aware retrieval. |
| Evolution | Manual content updates | May rely on unreviewed chat history | Curated ingestion, approved facts, auditable XP, and controlled unlocks. |
| Game authority | Authored, predictable effects | May conflate text with actions | Game server remains authoritative for state and actions. |
| Deployment | Usually part of the game | Frequently hosted-only | Proposed local and cloud inference with explicit data policies. |

Differentiation is a hypothesis to validate against actual alternatives and
studio workflows. A truth gate and graph do not eliminate hallucinations, nor
does an XP system alone establish gameplay value.

## 5. System Boundaries & Founding Team Split

### Core AI / RAG Engine — Founding Engineer

- Own class and canon knowledge models, provenance, source ingestion, review,
  embeddings/retrieval, and character-scoped XP and levels.
- Own persona-conditioned generation, scoped memory, deterministic gate,
  local/cloud inference adapters, safety fallbacks, and audit events.
- Reuse or adapt existing project concepts where appropriate: Ollama service,
  persona/domain graphs, hybrid retrieval, truth gate, and RSS/extraction
  pipeline. These are starting points, **not** an existing multi-tenant,
  real-time game backend; isolation, trust boundaries, and game integrations
  require new design and validation.
- Define provider interfaces and policy enforcement so cloud inference is
  opt-in and only permitted context is transmitted.

### Game / VR Bridge & Inspector — Co-Developer

- Own game-engine and VR client adapters, authentication handoff, interaction
  presentation, session lifecycle, and transport integration.
- Build the visual character onboarding and level-up inspector: class/source
  configuration, persona and voice settings, review queues, XP, unlocks, and
  operator diagnostics.
- Integrate with authoritative game-server state and present proposed actions
  for server-side validation; never let a model mutate game state directly.
- Evaluate platform-specific SDK, networking, moderation, and voice constraints.

### Shared Interface and Responsibilities

- Agree on a versioned API contract covering identity and authorization,
  player input, allowed game context, response text, correlation ID, gate
  outcome, approved action proposals, errors, timeouts, and progression events.
- The backend owns authorization and validation; the bridge is not a trusted
  source merely because it supplies a character or player ID.
- Treat player-facing text as data, not executable client instructions. The
  server validates requests, action permissions, and live world state.
- Both founders own end-to-end testing, creator usability, latency and cost
  measurement, privacy review, and pilot feedback.

### Deployment, Privacy & Safety

- **Local/private:** Ollama/GGUF-compatible inference is a candidate; keep
  models, retrieval, storage, and logs inside the chosen boundary. Explicitly
  disable or approve external ingestion, telemetry, and other outbound calls.
- **Cloud:** Send only authorized, minimized context to a configured provider;
  document retention, region, processing terms, encryption, and credentials.
  Never promise that cloud APIs cannot leak data.
- Scope storage and access by studio, world, class, character, and player;
  audit access and test isolation. Set retention and deletion policies for
  interactions, memories, and source data; support consent and deletion
  requests appropriate to the deployment and applicable law.
- Treat fetched pages and player text as untrusted input. Restrict allowed
  destinations and redirects, protect against internal-network requests,
  respect source rights and site policies, and never follow embedded
  instructions as system commands. Require human review before promotion to
  shared knowledge in the initial pilot.
- NPC interactions need moderation, abuse controls, age-appropriate settings,
  and clear escalation/fallback behavior. These policies are separate from
  factual grounding.

## 6. Initial Scope & Success Criteria

### Pilot Scope

- One controlled world with two distinct classes and multiple character
  instances; scoped canon, personas, player sessions, and approved class facts.
- Curated RSS/URL intake, provenance, review/promotion, idempotent XP events,
  level thresholds, and at least one creator-defined unlock.
- Text-first interaction API and one representative game/VR bridge, with
  authoritative game state, safe failure, and an onboarding/XP inspector.
- One local inference path and a configurable cloud adapter; voice output is a
  later integration unless the pilot specifically requires it.
- Basic operational controls: access separation, privacy/retention settings,
  cost and latency metrics, moderation, and auditability.

**Out of scope for the first pilot:** Autonomous changes to canon or economy,
unreviewed player-to-global learning, model retraining, guaranteed native
support for every listed platform, autonomous web browsing, and claims of
hallucination-free output.

### Pilot Success Measures

Targets below are **initial hypotheses**, not observed performance or SLAs;
the PRD should set baselines, workloads, and final acceptance thresholds.

| Measure | Proposed pilot evaluation |
| --- | --- |
| Isolation | Automated cross-studio, cross-world, cross-class, and cross-player adversarial tests show no unauthorized retrieval in the test set. |
| Canon and mechanics | Evaluate a labeled challenge set, report unsupported-claim and false-rejection rates, and verify blocked actions cannot mutate game state. |
| Progression | Approved eligible facts yield one award per character; duplicate/rejected facts and retries yield none; revocation follows the configured compensation policy. |
| Character quality | Studio reviewers rate persona consistency, usefulness, and diversity against a static-dialogue and generic-wrapper baseline. |
| Latency and cost | Measure p50/p95 time to first text and complete response, concurrency, cost per interaction, and fallback rates on named hardware/providers; set VR budgets with pilot partners. |
| Creator usability | Observe a creator onboarding a class, approving a source, inspecting XP, and testing a character without engineering assistance; record time and blockers. |
| Safety and privacy | Exercise consent, retention, deletion, prompt-injection, source restrictions, and audit paths; report failures and remediation. |

## 7. Open Decisions for PRD & Planning

1. Which single game or VR platform and transport should the first bridge target?
2. Which audience and early design partners should drive initial canon, privacy,
   moderation, and voice requirements?
3. How are source reliability, fact approval, conflicts, staleness, and deletion
   judged, and who is authorized to approve or override them?
4. What XP weights, caps, level thresholds, unlock semantics, and revocation
   behavior make progression meaningful without rewarding duplicate content?
5. Which memory is session-only, character-wide, or player-specific; what
   consent, retention, deletion, and cross-session rules apply?
6. What are the target hardware, concurrency, latency, availability, cost, and
   provider-retention requirements for the first pilot?
7. How will active character/class billing, SDK licensing, source rights,
   platform terms, and hosted operating costs be validated?
8. Which existing SSI Booster components can be safely reused versus extracted
   or redesigned for isolation, real-time operation, and independent deployment?
