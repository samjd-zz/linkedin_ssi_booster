# Rei Toei: Jamaican Patois + English Jungle/DnB

This opt-in capability is **music only**: lyrics, MC chants, hooks and rhythmic
phrasing for chopped breakbeats, rolling Reese bass, dub/sound-system energy
and half-time breakdowns. It does not add language lessons, vocabulary drills
or grammar teaching to Rei or the other avatars.

## Activation

Set these values in your local `.env`:

```dotenv
REI_LYRIC_LANGUAGE=bilingual
REI_BILINGUAL_LANGUAGE=patois
REI_PATOIS_LYRIC_PROBABILITY=0.25
```

Patois is enabled by default only when `lyrical_structure.stage_cues.active_profile`
is `jungle_ragga` in
[Rei's music domain knowledge](../../../data/avatar/rei_toei_domain_knowledge.json).
Restart a running process after changing environment settings. `jungle_dnb` is
strictly English/Japanese (en/jp) by default. To explicitly opt in to Patois on
that profile, pass `--rei-allow-patois-jungle-dnb` or set
`REI_ALLOW_PATOIS_JUNGLE_DNB=true` along with the bilingual Patois settings.

Patois mode pairs English with Jamaican Patois only, and
`REI_PATOIS_LYRIC_PROBABILITY` is the only setting that controls its Patois
share. Other language modes, including trilingual, keep their existing rules.
`jungle_ragga` is the dedicated English/Patois (en/jam) lane. `jungle_dnb`
uses English/Japanese echo hooks and liquid-jungle phrasing; Patois/ragga cues
are stripped unless the explicit override is enabled.

Jungle/DnB starts at **170 BPM**, with a **160-176 BPM** range. Ragga jungle
starts at **174 BPM**, with a **160-176 BPM** range. In Patois mode,
lyric-density fitting respects the selected profile's ceiling.

The separate ragga profile combines 90s rolling Amen breaks, reggae offbeat guitar,
a gritty Reese bassline over a centered mono sub drone, sirens, rising filters,
rapid snare rolls and energetic ragga toasting. Its vocal style guidance is
gender-neutral. Its required Intro and Drop can contain sung lyrics. The
Intro can start with just a vocal pickup or a theme-appropriate sound cue; Dub
Siren and Vinyl Crackle are available but not automatically inserted. A
standalone `Chopped Amen Break Fill` is formatted as `[Chopped Amen Break Fill]`,
not sung; the legacy `Chopped Amen Break` cue maps to the same required Drop cue.
Both Jungle profiles also bracket standalone `Amen break crash` as
`[Amen Break Crash]`, leaving sung lines that mention it unchanged. Optional
`[Reverb-heavy Jamaican MC Toasting]` and `[Gunshot Rimshot]`
cues are available, along with sub-bass drone and echo, reggae offbeat guitar,
rolling jungle breaks, snare roll, rising synth filter, and rhythmic MC chatter.
These are optional, not a fixed sequence. Ragga ad-libs include
`(Pull it up, selector... rewind!)`.
Patois guidance favors natural, meaningful phrasing and warns against malformed
hybrids such as `fii thrilling` or `gwan na tight`; it steers rather than
guarantees idiomatic output. For direct Suno API submission, it sends
`modern EDM, clean pop vocals,
neurofunk, liquid dnb, future bass` as `negativeTags`; the same string is saved as
`metadata.negative_tags` for manual entry into Suno's Exclude Styles box.
These are model directions, not guarantees about the rendered sound.
Suno rejects the word `skank`, so Rei rewrites it before submission: Patois
`skankin'` becomes `dancin'`, and a guitar skank becomes an offbeat guitar.
See the README's Suno-blocked words feature.

## Probability and composition

`REI_PATOIS_LYRIC_PROBABILITY` defaults to **0.25** when unset. When the mode is
selected, nonnumeric, nonfinite and out-of-range values raise `ValueError`;
they are not silently clamped or replaced. Unselected modes ignore this setting.

1. Compose an English music draft using the existing section gates. The draft
   prompt is English-only; Japanese bilingual instructions are not included.
   When the theme suggests a hook, the prompt asks the chorus to develop its
   imagery and meaning, but does not require the exact wording.
2. Count sung lines across enabled sung sections, including same-line chants.
   Instrumental directions, section labels and approved ragga parenthetical
   sound-system ad-libs do not count.
3. Select `floor(line_count * probability + 0.5)` positions uniformly without
   replacement and ask the local LLM to revoice those lines in Jamaican Patois.
4. Replace selected lines in place. Keep the other English lines, original section
   order and chant tags; do not add translated echoes, glosses or pronunciation.
5. Before model review, check sung lines for known spelling artifacts, suspicious
   near-duplicate hyphenated words, and some doubled-letter errors using the local
   English vocabulary. If a revoiced line is flagged and its original English
   line has no detected artifact, restore the original and remove it from the
   revoiced count. The restored line still needs model review. Otherwise, request
   a targeted line repair. Chants retain their cue; other tags and ad-libs are
   not rewritten. If repair is exhausted, both preview and normal generation
   fail. A missing vocabulary limits doubled-letter checks and is logged.
6. Use the local English vocabulary to nominate suspected spelling errors on
   eligible English and Patois lines. Send only those candidates and their line
   context to the local LLM for confirmation by ID. Detect recognizable
   standalone name labels locally. Repair flagged lines individually and check
   them again. Cues and ad-libs are excluded; restored chants are checked
   without their cue.

For 12 sung lines, `0.25` requests three Patois replacements. `0.0` leaves the
draft English without a revoicing call, but still runs quality review; `1.0`
requests Patois for every eligible sung line.
Very small nonzero targets may round to zero in short songs. This is a line-share
target, not a coin flip selecting an entire song, nor a word-level mix. Restoring
lines after spelling checks can bring the actual share below the target, including
zero. The log reports the number of replacements retained.

`REI_BILINGUAL_STRATEGY`, Japanese hook limits and Argos do not control this mode.

### Line repair before any redraft

Every draft line is checked individually. Valid lines are never changed, and a
rejected line is repaired in place instead of discarding the draft:

1. **Layout, no model call.** In `jungle_dnb` with the explicit Patois override, parentheses are unwrapped into sung words; in `jungle_ragga`, only approved short ad-libs are retained and other parentheticals are repaired by line ID. Approved
   cues inside a sung line move to their own line, inline section labels such
   as `[Chorus] REBUILD!` keep only the words. Recognizable malformed chants such
   as `[Chant Fourteen years]` become `[MC Toasting]` followed by `Fourteen years`, preserving the
   sung words. Chants misplaced in instrumental sections move to the next sung
   section (or the nearest preceding one), retaining configured instrumental cues.
   This chant repair also runs before final assembly, without mutating its input
   or requesting another model response. Other unknown bracketed cues are
   dropped because Suno would not sing them. An instrumental section emptied by
   this step gets its configured cue, such as `[Jungle Breakbeat Drop]`.
   Standalone copied `Mood:`, numeric `BPM:`, and `Genre tags:` lines are removed
   before sung lines are counted or selected for revoicing; these remain in the
   separate Suno style information rather than the lyrics.
   Cleanup keeps bare sung vocalizations such as `Oh` unparenthesized in Patois
   mode, while preserving approved ragga ad-libs. Draft lines are checked again
   after cleanup; any newly invalid line receives the same bounded in-place
   repair before revoicing. Unrepairable lines still stop generation.
2. **Language and copied lines, targeted rewrite.** Lines that still fail
   (non-Latin script, Romaji or detected Spanish) are sent to the local LLM as
   individual line IDs for an English rewrite. When a draft copies more lines
   from earlier sections than the profile allows, only those copied lines are
   rewritten the same way. Up to two attempts re-request only the IDs still
   rejected; the rest of the draft is kept. If a copied line cannot be rewritten,
   the existing borrowed-line rule decides, as before.
3. **Missing sections.** Required sections that are absent are requested on their
   own, keeping the existing sections.

If a language line remains invalid after the two targeted attempts, composition
fails without requesting a fresh song. The English draft keeps its five-attempt
limit for other draft-level checks.

### Revoicing retries

Patois revoicing allows five attempts with the same selected positions and
original draft. Each retry re-requests only the line IDs still rejected; accepted
Patois lines are kept. A reply that echoes the request object, such as
`{"section": "chorus", "text": "..."}`, is reduced to its `text`; any other
braces are rejected. Missing IDs, copied English lines, multiline replacements,
invalid formatting, duplicate lines within a section or detected language leakage
keep that ID pending. Retries explicitly request a JSON object with the pending
IDs as keys and rewritten lines as string values, including when native JSON
grammar is disabled. Exhaustion reports failure, not an English-only success.
Model/transport errors propagate rather than becoming canned lyrics.

### Lyric quality review

The spelling review requires the local `en_core_web_md` vocabulary. When there
are no spelling candidates, the reviewer makes no Ollama call. Known vocabulary,
theme words and recognizable compound proper names are not nominated. An
out-of-vocabulary word is not an error by itself: the reviewer confirms candidate
IDs, not arbitrary words from the song. It accepts `{"typos":[]}` or `{}` as a
review with no findings, and retries replies with unknown IDs or an invalid
shape. Targeted repairs and rechecks can add latency; they try to preserve
other Patois words and proper names. In both normal generation and
`--rei-preview`, invalid or unresolved reviews and exhausted repairs fail
explicitly without returning a song. Preview output is never saved or submitted.
Repairs that violate chorus or length limits fail in both modes. Existing prompt
metadata carrying unresolved quality warnings remains blocked from submission.

The review flags adjacent sung lines in the same section that end with the
same word, ignoring case and punctuation. It also checks likely typos such as
`mountan` and asks the model to judge context-sensitive candidates such as
`flues` and `swashes` rather than treating every use as an error. Revoicing and
Patois-line repairs standardize standalone `da`/`de`, `wit` and `an` to `di`,
`wid` and `an'`; untouched English draft lines are not normalized.

The model's judgment and name recognition are heuristic: valid Patois may be
misidentified, some names may be missed, and a plausible correction can change
the intended meaning. The spelling check is also limited and may miss errors or
flag intentional spellings, and the model review cannot flag words that were
not nominated. It is not a Patois dictionary or grammar checker.
Known theme wording is protected, but name recognition is not guaranteed. Review
lyrics before submission; a restored English line is not automatically certified
as meaningful or correct.

## Formatting and safeguards

- Section and direction tags are on their own lines.
- The ragga profile uses `[MC Toasting]` or `[Dub Delay Vocal]`, not `[Chant]`.
  The DnB profile uses plain en/jp sung hooks. Put the sung words on a plain line:

  ```text
  [Chorus]
  LIFT THE ROOF TONIGHT
  [MC Toasting]
  Draw di people closer
  ```

- In `jungle_ragga` only, a standalone parenthesized sound-system ad-lib may
  contain up to five approved words, such as `(Booyaka!)`, `(Brrrrap!)`, or
  `(Pull up, pull up, rewind!)`. Ad-libs stay unchanged and do not consume
  Patois revoicing slots. Multiple parentheses on one line, long phrases and
  unrecognized directions are rejected and repaired rather than sung as-is.
- Verse and Bridge lines develop grounded thoughts; hooks and MC chants stay punchy.
- No Japanese translation, Romaji inference/backfill or learning annotations.
- Final lyrics reject non-Latin scripts (including Kanji, Hiragana,
  Katakana and halfwidth Kana), recognized Romaji signals, unknown bracket cues,
  non-approved parenthetical echoes and confidently identified Spanish lines. In drafts these
  lines are repaired first (see [Line repair](#line-repair-before-any-redraft)).
- These text checks are **not a complete language or dialect verifier**. Arbitrary
  Latin-script Romaji and mislabeled English can evade lexical checks. The ratio
  counts requested replacements, not certified fluent Patois. Review idiom,
  language purity and rhythmic fit before submission; Suno's singing and
  pronunciation still require listening.
- Formatted lyrics over **5,000 characters** fail explicitly, including tags.
  Existing style tags remain capped at **220 characters** (within the 1,000-character
  API limit); submission retains the **80-character title cap** and default
  **`V6_MINI`** model. No new dependencies or online language services are used.

## Preview and offline vault

With the settings above:

```bash
source .venv/bin/activate
python main.py --rei-generate --rei-theme "a neighbourhood sound system" --rei-preview
```

Preview displays the song without saving or submitting. To save locally without
requesting Suno audio, explicitly disable the key for that invocation:

```bash
SUNO_API_KEY= python main.py --rei-generate --rei-theme "a neighbourhood sound system"
```

The existing `GENERATED_CONTENT_DIR` / `REI_TOEI_SUBDIR` location is retained.
Saved JSON includes the existing song fields plus `metadata`, including the
language pair, selected profile and target Patois probability. Local Ollama is
still required; "offline" means no Suno submission, not no model.
Console song requests use the same composer and formatter.

## Regression coverage

See [testing results](../../testing-and-dev.md). The focused tests mock model/API
calls, switch profiles only in isolated fixtures and verify CLI saving and console
output. They do not certify Patois fluency or test rendered Suno audio.

```bash
source .venv/bin/activate && python -m pytest -q tests/test_rei_patois.py
```
