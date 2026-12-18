# Phase 2: Reviewed Learning, Knowledge & XP

[Plan overview](plan.md) | [Data design](design-data-learning.md) |
[Reuse and dependencies](design-reuse-and-dependencies.md) |
[Phase 1](plan-phase1-foundation.md) | [Next: interaction](plan-phase3-interaction.md)

**Exit:** A reviewer can safely ingest, approve, publish and revoke class
knowledge items (`fact`, `technique`, `exemplar`); the Sam and Rei pilot
characters and other eligible NPCs gain auditable, idempotent XP and only
access unlocked knowledge.

All work uses isolated synthetic test data unless pilot sources and rights have
been approved. Estimates are approximate person-hours including focused tests.

## L2-01 — Source Registration and Rights Policy

- [ ] **Status:** Not Started | **Owner:** Core founder | **Effort:** 20 h
- **Dependencies:** F1-01, F1-05, F1-07, F1-08.
- **Actions:** Add class-scoped source/source-version records, source approval,
  allowed URL/feed destinations, fetch schedules, attribution, rights and
  retention policy; implement authorized registration, configuration and
  fetch-job APIs with optimistic versions. Feed links are not implicitly
  approved for unrestricted fetches.
- **Verification:** Scoped API tests reject another class's source, invalid or
  unapproved URLs and unlicensed retention. Disabled/deleted sources cannot
  schedule fetches; operators see policy and fetch failures.

## L2-02 — Harden Fetching and Extraction

- [ ] **Status:** Not Started | **Owner:** Core founder | **Effort:** 36 h
- **Dependencies:** F1-08, L2-01; approved egress and source policies.
- **Actions:** Build a dedicated restricted fetcher on the declared `httpx`
  (not the existing `requests`-based fetch code, which follows redirects with
  no address checks). The fetcher owns all network I/O and passes bytes or text
  to parsers; never call `feedparser.parse(url)` or `trafilatura.fetch_url`.
  Check scheme, approved
  destination, DNS result and redirect on every hop; connect only to an
  approved resolved address while verifying TLS hostname. Spike first whether
  connecting to the validated IP with an `httpx` SNI extension and Host header
  achieves this; the technique is unverified. Reject private,
  loopback, link-local, metadata, multicast and IPv6 equivalents. Enforce
  egress firewall/proxy restrictions, port, hop, MIME, compressed/decompressed
  byte and timeout limits; do not execute page scripts or forward credentials.
  Record fetch version/time and allowed provenance/content. Treat page
  instructions as data and do not send them to privileged tools.
- **Verification:** Mocked transport tests cover DNS rebinding, redirects,
  internal/IPv6 addresses, oversized/compressed bodies, timeouts and rights
  denial. A test proves feed parsing of supplied bytes makes no network call.
  Every failure is visible, retryable as appropriate and creates no
  approved fact or XP; no live external endpoints in unit tests.

## L2-03 — Candidate Extraction, Review and Deduplication

- [ ] **Status:** Not Started | **Owner:** Core founder | **Effort:** 32 h
- **Dependencies:** F1-07, L2-01, L2-02; approved pilot seed scope (F1-01).
- **Actions:** Extract candidates with class, item type (`fact`, `technique`,
  `exemplar`), source revision, timestamp and precise provenance, reusing
  `feedparser`, `trafilatura.extract` on supplied text, spaCy and the
  deterministic `_language_detection.py` helper. Adapt
  `avatar_intelligence/_extraction.py`: keep its sentence/theme extraction,
  SHA-256 ID and `ExtractedFact` fields, but return candidates instead of
  appending to `extracted_knowledge.json`, classify into the character class
  rather than an SSI component, and pass `confidence` to reviewers as a signal.
  Accept `technique` candidates (genre profiles, stage-cue conventions, chant
  formats, structure rules) and reviewer-submitted `exemplar` candidates
  (approved song, Strudel pattern, curated post draft) through
  `POST /classes/{class}/candidates`. Build `_seed.py` to
  import Sam (`load_avatar_state`) and Rei (`load_rei_persona`,
  `load_rei_domain_knowledge`, `load_strudel_patterns`) once as the
  founder-approved starting snapshot; existing extracted knowledge enters as
  unreviewed `fact` candidates. Never ingest `title_history.jsonl`, Buffer or
  Suno state, or `rei_toei_generated_patterns.jsonl` automatically. Keep the
  English-only stopword and noise filters out of non-English paths and treat an
  undetected language as unknown. Assess format, relevance, duplicate,
  contradiction and
  safety signals; require informative lexical overlap, since graph connectivity
  cannot rescue unrelated facts. Store stable item identities, revisions,
  aliases and review decisions; use similarity/hash as signals rather than
  truth. Implement reviewer-only approve/reject/correct and auditable reasons.
  Block unresolved canon conflicts and keep approval separate from publication.
- **Verification:** Fixtures cover repeated pages, corrections, near duplicates,
  source revisions, conflicting canon, malicious text and review concurrency
  for each item type. Seed import is idempotent, scoped to the pilot world and
  awards no XP. Unapproved/rejected/conflicting candidates, title history and
  unreviewed generated patterns never become retrievable or earn XP; reviewer
  errors are visible.

## L2-04 — Build Scoped Graph and Retrieval Indexes

- [ ] **Status:** Not Started | **Owner:** Core founder | **Effort:** 28 h
- **Dependencies:** F1-04, F1-07, L2-03; selected embedding/index backend.
- **Actions:** Reuse, do not re-create: `rank_bm25` and the existing
  `HybridRetriever` (one instance per class snapshot, fed a pre-filtered
  candidate list), Model2Vec embeddings (check multilingual quality before
  any non-English use), and NetworkX as a read-only graph per snapshot with an
  LRU keyed by snapshot ID. Build versioned, immutable class graph and
  BM25/embedding artifacts from approved fixtures, with provenance, model
  version, manifest and checksums; store the embedding matrix in the snapshot
  and score it with numpy cosine rather than adding pgvector or a vector
  database. Measure isolation, rebuild time and p95 retrieval; only a failed
  measurement justifies an indexed store. Implement
  server-side scope, snapshot and level filters *before* candidate
  selection; include relevant scope/version/authorization in cache keys and
  keep player memory separate from shared indexes.
- **Verification:** Lexical, vector, graph and cache tests assert no cross-class
  or cross-tenant candidates, no locked facts in prompts, and no leakage from
  approximate search. Artifact failures fail closed. Concurrent snapshot
  visibility and revocation tests complete in L2-05 and L2-07.

## L2-05 — Atomically Publish Reviewed Snapshots

- [ ] **Status:** Not Started | **Owner:** Core founder | **Effort:** 32 h
- **Dependencies:** F1-08, L2-03, L2-04; approved XP eligibility policy.
- **Actions:** Build and validate new graph/index artifacts in staging. In a
  class-locked activation transaction recheck review, canon, revocations and
  base version, then switch the active snapshot, mark publication, capture
  eligible NPC/item/policy membership at activation and enqueue durable
  progression/outbox work. Rebuild stale staging versions; preserve the old
  snapshot on failure. Ensure batch fan-out retains the activation-time
  membership boundary and later NPCs/opt-ins get no backfill.
- **Verification:** With concurrent approvals, opt-in changes, NPC creation
  and crash injection at each boundary, readers see only complete old or new
  indexes, no failed candidate earns XP, eligible pairs are neither lost nor
  duplicated, and pending or failed publication is visible.

## L2-06 — Award XP and Project Levels/Unlocks

- [ ] **Status:** Not Started | **Owner:** Core founder | **Effort:** 36 h
- **Dependencies:** F1-01, F1-07, F1-08, L2-05; approved cap and XP policies.
- **Actions:** Add ledger, constraints and per-NPC projection migrations for
  the Sam and Rei pilot characters and any further NPCs. Apply per-item-type
  weights (`fact`, `technique`, `exemplar`) from the policy version.
  Serialize pending awards per NPC in activation order, apply caps by
  activation-time period, and record actual credited amount or zero-credit
  disposition. Within a locked transaction enforce unique NPC/item awards,
  update level/unlocks and emit versioned outbox events. Support authorized
  XP/event inspection and policy-versioned recomputation without dropping
  below configured starting level. Accept awards only from published snapshot
  membership; there is no award path from publishing, quality-score or
  generation events.
- **Verification:** Real PostgreSQL race/retry tests cover same-item approval
  for each type, policy changes, opted-out/new NPCs, partial/exhausted caps,
  ordering and worker lease loss; one eligible item gives at most one award.
  Negative tests show Buffer/LinkedIn sends, Suno submissions, title history,
  unreviewed generated patterns and high quality scores create no award.
  Inspector data explains the item type, amount, policy, snapshot and unlock
  change.

## L2-07 — Revoke Facts and Compensate Awards

- [ ] **Status:** Not Started | **Owner:** Core founder | **Effort:** 32 h
- **Dependencies:** F1-01, L2-04–L2-06; founder approval of FR-11.
- **Actions:** Atomically register authorized revocation, block future
  retrieval regardless of old index, invalidate caches/replay and enqueue
  compensation for credited awards. Append at most one adjustment per award;
  recompute level and future unlocks, never below starting level. Handle
  revocation before pending award execution, duplicate fact merges and
  historical actions without rolling back game-server effects. Rebuild a
  clean snapshot asynchronously; retain a durable revocation barrier.
- **Verification:** Test concurrent revoke/award, double revoke, rebuild
  failure, duplicate aliases with prior awards and cache/index access.
  Credited awards are compensated once, unawarded work is skipped, revoked
  facts disappear immediately, and repeated work cannot restore access.
  In-flight output/replay revalidation is integrated and tested in I3-07.

## L2-08 — Reconcile and Recover the Learning Loop

- [ ] **Status:** Not Started | **Owner:** Core founder | **Effort:** 24 h
- **Dependencies:** F1-08, L2-05–L2-07.
- **Actions:** Reconcile activation-time eligible pairs against awarded,
  skipped, revoked and pending dispositions; check compensation and rebuild
  projections from ledger. Retry expired jobs with fencing, bounded backoff,
  dead-letter status and operator-visible recovery. Preserve at-least-once
  event delivery with stable IDs, scoped cursors and consumer resync.
- **Verification:** Fault-injection integration tests restart at every commit/
  lease boundary, verify eventual consistency without duplicate XP, detect
  deliberately missing work and restore projections; failed jobs never
  masquerade as success. Confirm access control on reports and events.

## Phase 2 Integration Gate

- [ ] Exercise approved source → candidate → reviewer → atomic snapshot →
  per-NPC XP → level unlock → revocation through the API and worker using
  two classes and multiple NPCs.
- [ ] Run PostgreSQL concurrency/recovery and scoped index tests. Capture
  failure evidence, remaining risks and approved XP policy before integration
  with interaction and inspector workflows.
