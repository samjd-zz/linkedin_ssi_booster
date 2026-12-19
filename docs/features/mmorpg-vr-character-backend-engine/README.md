# MMORPG & VR Character Backend Engine

**Status:** Proposed (documentation only; no code yet). Founder decisions are
pending before implementation starts.

A stateful backend for AI characters (NPCs) in multiplayer games, virtual
worlds and VR. It replaces static dialogue trees with characters designed to
stay in persona, respect world canon, and **level up as they learn reviewed
knowledge**. It grows out of the SSI Booster's existing grounding, retrieval
and learning code.

```mermaid
flowchart LR
    S[Approved URLs and RSS] --> C[Candidate items]
    C --> R[Human review]
    R -->|Approve| P[Published class snapshot]
    P --> X[XP ledger per character]
    X --> L[Level and unlocks]
    L --> Q[Retrieval for gated replies]
```

## How It Works

1. **Character classes:** each character belongs to one class with its own
   knowledge graph, persona and voice profile, scoped to one world.
2. **Learning:** approved sources are fetched through a restricted fetcher and
   extracted into untrusted candidates. Nothing is learned without a reviewer.
3. **XP:** characters, not humans, gain XP: one award per approved distinct
   knowledge item. Levels unlock deeper lore; revocation compensates the award.
4. **Gated replies:** every reply is checked by a policy and truth gate against
   canon, approved knowledge and live game state. The game server alone
   executes any action.
5. **Inference:** local Ollama by default; one cloud adapter by explicit
   opt-in, with no silent fallback.

## Pilot Characters

| Character | Class | Learns mostly |
| --- | --- | --- |
| **Sam** | Curator / Archivist | `fact`: claims from approved articles |
| **Rei Toei** | Bard (music) | `technique` (genre profiles, stage cues, chant formats) and `exemplar` (approved songs and Strudel patterns) |

Both are seeded once from their existing `data/avatar/` files as a starting
snapshot that awards no XP. Posting (Buffer/LinkedIn), Suno/Strudel submission,
`title_history.jsonl`, unreviewed generated patterns and automated quality
scores **never** award XP.

## Reuse First

The engine reuses libraries already in `requirements-core.txt` (SQLAlchemy,
Alembic, httpx, rank_bm25, Model2Vec, NetworkX, spaCy, ollama) and adapts
existing modules such as `hybrid_retriever`, the truth gate and
`avatar_intelligence/_extraction.py`. Only an API framework, JWT library,
moderation and a metrics exporter are new. See the
[reuse map](design-reuse-and-dependencies.md) for verified hazards and
licenses.

## Plan at a Glance

| Phase | Focus | Hours |
| --- | --- | --- |
| [1 Foundation](plan-phase1-foundation.md) | Decisions, schema, identity, workers | 196 |
| [2 Learning](plan-phase2-learning.md) | Intake, review, snapshots, XP, revocation | 240 |
| [3 Interaction](plan-phase3-interaction.md) | Sessions, inference, quota, gate, actions | 192 |
| [4 Pilot](plan-phase4-pilot.md) | Bridge, inspector, operations, launch | 200 |

Total: **828 person-hours** before contingency (31 tasks). Open decisions
include pilot language (proposed English only), the runtime Python version,
new dependency and license approvals, the repository boundary, and XP and
revocation policy.

## Documents

| Read | For |
| --- | --- |
| [idea.md](idea.md) | Concept, market and differentiation |
| [prd.md](prd.md), [prd-pilot-delivery.md](prd-pilot-delivery.md) | Requirements, acceptance metrics, risks |
| [architecture.md](architecture.md) | System diagrams, data ownership, turn and XP lifecycles, deployment and recovery |
| [design.md](design.md) | Architecture, trust boundaries, pilot characters |
| [human-roles-and-player.md](human-roles-and-player.md) | Who does what, the player's role, and what triggers learning |
| [design-data-learning.md](design-data-learning.md) | Data model, review, XP ledger, privacy |
| [design-api-operations.md](design-api-operations.md) | API, security, deployment, testing |
| [design-reuse-and-dependencies.md](design-reuse-and-dependencies.md) | Reuse map, hazards, licenses, gap register |
| [plan.md](plan.md) | Phases, quality gates, checklist |
| [parallel-plan.md](parallel-plan.md) | Team work streams, dependencies and integration gates |
