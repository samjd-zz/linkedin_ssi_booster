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

Also set `lyrical_structure.stage_cues.active_profile` to `jungle_dnb` in
[Rei's music domain knowledge](../../../data/avatar/rei_toei_domain_knowledge.json).
The mode is rejected before generation with any other profile or language mode.
Restart a running process after changing environment settings.

Patois mode pairs English with Jamaican Patois only, and
`REI_PATOIS_LYRIC_PROBABILITY` is the only setting that controls its Patois
share. Other language modes, including trilingual, keep their existing rules.
All existing stage profiles are unchanged, including shamanic's 138 BPM default
and cyberpop.

Jungle/DnB starts at **170 BPM**, with a **160-176 BPM** range. In this Patois
mode only, lyric-density fitting also respects the 176 BPM ceiling.

## Probability and composition

`REI_PATOIS_LYRIC_PROBABILITY` defaults to **0.25** when unset. When the mode is
selected, nonnumeric, nonfinite and out-of-range values raise `ValueError`;
they are not silently clamped or replaced. Unselected modes ignore this setting.

1. Compose and validate an English music draft using the existing section gates.
2. Count sung lines across enabled sung sections, including same-line chants.
   Instrumental directions and section labels do not count.
3. Select `floor(line_count * probability + 0.5)` positions uniformly without
   replacement and ask the local LLM to revoice those lines in Jamaican Patois.
4. Replace selected lines in place. Keep the other English lines, original section
   order and chant tags; do not add translated echoes, glosses or pronunciation.

For 12 sung lines, `0.25` requests three Patois replacements. `0.0` leaves all
lines English without a revoicing call; `1.0` requests Patois for every sung line.
Very small nonzero targets may round to zero in short songs. This is a line-share
target, not a coin flip selecting an entire song, nor a word-level mix.

`REI_BILINGUAL_STRATEGY`, Japanese hook limits and Argos do not control this mode.
The English draft retains its five-attempt limit. Patois revoicing allows three
attempts using the same selected positions and original draft. Missing/extra
IDs, copied English lines, multiline replacements, invalid formatting or detected
language leakage trigger a retry; exhaustion reports failure, not an English-only
success. Model/transport errors propagate rather than becoming canned lyrics.

## Formatting and safeguards

- Section and direction tags are on their own lines.
- Chants are plain sung text, not parentheses:

  ```text
  [Chorus]
  LIFT THE ROOF TONIGHT
  [Chant]
  Draw di people closer
  ```

- Verse and Bridge lines develop grounded thoughts; hooks and MC chants stay punchy.
- No Japanese translation, Romaji inference/backfill or learning annotations.
- Drafts and final lyrics reject non-Latin scripts (including Kanji, Hiragana,
  Katakana and halfwidth Kana), recognized Romaji signals, unknown bracket cues,
  parenthetical echoes and confidently identified Spanish lines.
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
