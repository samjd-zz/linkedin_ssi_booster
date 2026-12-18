# Human Roles & the Player's Place

[README](README.md) | [Design](design.md) | [Data & Learning](design-data-learning.md) |
[API & Operations](design-api-operations.md) | [PRD](prd.md)

**Status:** Proposed pilot behavior, consolidated from the existing design and
plan. Items marked *gap* are not yet specified elsewhere and need founder
approval.

Humans never "drop in a feed and watch the character learn". Learning passes
through named roles with explicit gates, and **players do not trigger learning
or XP in P0**. Players talk *with* a character; they do not control its
persona, knowledge, level or game actions.

```mermaid
flowchart LR
    subgraph Admin[Creator-side roles]
        OP[Operator] --> WB[World builder]
        WB --> RV[Reviewer]
        IN[Inspector, read only]
    end
    subgraph Play[Live play]
        PL[Player] --> GS[Game server and bridge]
    end
    WB -->|Sources, seed| Q[Candidate queue, 0 XP]
    Q --> RV
    RV -->|Approve| SN[Published snapshot]
    SN --> XP[XP worker per character]
    GS -->|Signed state + utterance| NPC[Gated NPC reply]
    SN --> NPC
    XP -->|Level gates retrieval| NPC
    NPC -->|Text + non-executable proposals| GS
    IN -.->|Reads| XP
```

## 1. Roles at a Glance

Roles are least-privilege grants, scoped to a studio and world
([API design §1](design-api-operations.md#1-identity-authorization-and-trust),
F1-05). One person may hold several roles in the two-founder pilot.

| Role | Does | Cannot |
| --- | --- | --- |
| **Operator** (studio owner) | Creates worlds and policy defaults; controls budgets, inference mode, privacy and role grants. | Bypass review or the gate. |
| **World builder** | Drafts and publishes canon; configures classes and NPCs (persona, voice metadata, starting level, opt-in, fallback); sets XP weights, caps, thresholds and unlocks; registers approved URLs/RSS and requests restricted fetches; may submit exemplar candidates and run synthetic test interactions. | Make fetched content retrievable or award XP. |
| **Reviewer** | Works the candidate queue; submits exemplar candidates; approves, rejects or requests corrections; revokes items; runs synthetic test interactions. This is the only "learn" gate. | Approve a candidate that conflicts with canon, or approve their own submission unless single-reviewer mode is on (then audited). |
| **Inspector** (read only) | Views progress, XP events, unlocks, snapshots, jobs, usage and gate outcomes. | Change anything or run test interactions. |
| **Game server / bridge** (service identity) | Authenticates players, signs short-lived state assertions, sends utterances, renders gated text, decides on action proposals. | Act outside its granted worlds and NPCs. |
| **Player** | Converses with NPCs through the game. | Add sources, submit or approve candidates, change a character, or award XP. |

## 2. The Player's Role

### 2.1 What a player does

- **Talks.** The player's utterance goes to the game server, which adds a
  signed session/state assertion and calls
  `POST /worlds/{world}/npcs/{npc}/interactions`. The player never calls the
  NPC API directly and never holds its credentials.
- **Receives gated dialogue.** Every reply passes the policy and truth gate
  (FR-14/15). The player sees accepted or filtered text or an approved
  fallback, never raw model output or streamed tokens.
- **Receives proposals, not actions.** An NPC may return typed, allowlisted
  action proposals. They are data only; the game server alone checks live
  state and permissions and decides whether anything happens (FR-16,
  [API design §2.2](design-api-operations.md#22-action-proposals)). An NPC
  saying "here is your sword" grants nothing.
- **Gets continuity, privately.** With applicable consent, the session keeps
  ordered turns and player-specific memory (FR-17, I3-01). That memory is
  private to the player and session, never shared with other players, and
  never becomes class knowledge or canon, no matter how often it is repeated.
- **Exercises privacy rights.** Export and deletion run through
  `GET /players/{player}/data` and `POST /players/{player}/deletions`, called
  by an authorized studio or game-server identity on the player's behalf.
  Deletion reaches turns, memory, embeddings, caches, results and queued jobs.

### 2.2 How a player experiences progression

The player sees the effects of learning without causing it:

- A character's **level** decides which approved knowledge is retrievable
  (FR-12). A player talking to Rei at a low level does not get locked
  techniques; after reviewers approve and publish more items, the same
  question can get a deeper answer.
- **Canon and live game state win.** Web facts and XP never override canon or
  grant gameplay abilities.
- **Revocation is visible only as absence.** A revoked item stops being
  retrievable; old replies are not replayed if they relied on it.

### 2.3 What a player cannot do

| Player action | Result in P0 |
| --- | --- |
| Teach the character a "fact" by repeating it | Stays in that player's private memory at most; never a candidate, never XP. |
| Paste a URL or feed | Treated as untrusted text; no fetch, no source registration. |
| Claim inventory, permissions or quest state | Ignored; only the game server's signed assertion counts. |
| Instruct the NPC to perform a game action | At most a non-executable proposal for the game server to judge. |
| Read another player's history | Blocked by scope checks and tested in the isolation matrix. |

### 2.4 Later (P1, disabled in P0)

FR-21 allows **creator-approved player-derived learning candidates**: with
consent and provenance, a player contribution could enter the candidate queue.
It would still need reviewer approval and publication before any XP. P0 keeps
this path off (I3-01); a P1 delivery needs its own approved plan.

### 2.5 Making it fun without touching the ledger

Everything below lives in the game server, bridge and presentation layer. It
changes how learning *feels* to players, never what the character knows: no
player-authored canon and no player-earned XP in P0.

| Idea | How it works with existing contracts |
| --- | --- |
| **Level-gated banter and lore drops** | Each unlock tier maps to creator-authored dialogue banks, secrets and callbacks for Sam and Rei (FR-12 unlocks). Returning players notice new material after a reviewer publishes it. |
| **"Something changed" moments** | The bridge reads progression events (`GET /worlds/{world}/events`) and stages an in-world cue on level-up: Rei teases a new set, Sam pins a new bulletin. |
| **Toy action proposals** | Allowlisted, cosmetic proposal types such as lighting cues, a chant or drop callout, a quest hint or a UI ping. They stay non-executable; the game server validates and plays them (FR-16). |
| **Seasonal framing for Rei** | Batches of approved techniques and exemplars are presented as seasonal sets or festival lineups. The framing is presentation only; the items went through normal review. |
| **Rumors and requests (P1)** | Under FR-21, player submissions go to a separate, clearly labeled gossip/request queue that NPCs may mention *as rumor*. Nothing in it is canon or XP unless a reviewer later approves it as a normal candidate. |

Guardrail: if an idea needs a new action type, unlock mapping or event field,
add it to the allowlist or progression policy first; the bridge must not
invent state the engine never published.

## 3. What "Triggering Learn" Looks Like

| Step | Who | XP |
| --- | --- | --- |
| 1. Feed fetch or seed import | World builder (fetch); operator (seed, *gap* below) | 0 |
| 2. Candidate queue: extraction and signals, unreviewed | System | 0 |
| 3. Decision: approve, reject, correct, or submit an exemplar | Reviewer | 0 |
| 4. Snapshot build and atomic publish | System | 0 until activation |
| 5. Progression worker: one idempotent award per character per item, level/unlock projection, outbox event | System | Awarded |
| 6. Optional revocation: one negative offsetting entry per original award, snapshot rebuild | Reviewer, then system | Offset |

The seed import of Sam and Rei Toei is their approved starting snapshot and
awards no XP ([design §1](design.md#pilot-characters-and-knowledge-items)).
Posting, Suno/Strudel submission, title history, unreviewed generated patterns
and quality scores never award XP. Players appear nowhere in this table.

## 4. Example: One Session with Rei Toei

1. A player asks Rei, "How do you build a psytrance drop?"
2. The game server signs the session and state assertion and calls the API.
3. The engine retrieves only Rei's published items unlocked at her current
   level, for example a `technique` describing a
   `[Pre-Drop – Male tribal chanting]` cue.
4. The gate checks the draft against that evidence; the player gets the gated
   reply. With consent, the turn is stored in the player's private session.
5. The player says "Actually, drops always come at 2:00." Rei may answer in
   character, but the claim stays private, creates no candidate and awards no
   XP.
6. Separately, a reviewer approves a new stage-cue `technique` from an approved
   source. After publication Rei earns XP; if she levels up, the next player who
   asks may get the newly unlocked material.

## 5. Gaps Found While Consolidating

| ID | Gap | Proposed resolution |
| --- | --- | --- |
| R-01 | The API table had no route to **submit** a candidate, which reviewer-submitted `exemplar` items need (L2-03). | **Resolved:** `POST /classes/{class}/candidates` for reviewer and world builder, with provenance and item type ([API §2](design-api-operations.md#2-http-api-contract); L2-03). |
| R-02 | No role or entry point is named for the **seed import** (`_seed.py`). | Operator-only, one-time, founder-approved command or job; idempotent and scoped to the pilot world. |
| R-03 | **Self-approval** was unspecified. | **Resolved:** submitter ≠ approver by default; studio single-reviewer mode allows it with an audited `self_approved` flag shown in the inspector ([API §1](design-api-operations.md#1-identity-authorization-and-trust); F1-05). |
| R-04 | **Test interactions** use a synthetic identity (F1-06, P4-02), but no role was named; the inspector is read only. | **Resolved:** granted to world builder and reviewer; inspector stays read only (API §1; F1-05). |
| R-05 | Player-facing **privacy request** flow is described as API calls only. | The studio or game server relays player requests; document this in the integration guide (P4-07). |

## 6. Traceability

| Topic | Source |
| --- | --- |
| Personas and roles | [PRD §3](prd.md#3-users-stakeholders--stories); [API design §1](design-api-operations.md#1-identity-authorization-and-trust); F1-05 |
| Player interaction, gate, proposals | FR-13–17; [design §3](design.md#3-player-interaction-design) |
| Player memory, consent, deletion | FR-17, NFR-03; I3-01 |
| Learning gate, XP and revocation | FR-05–11; [data design §3–4](design-data-learning.md#3-source-intake-review-and-publication) |
| Player-derived learning (P1) | FR-21; [plan](plan.md) |
