# Rei CLI Preview Runtime Behavior

See the [feature overview](idea.md) for Rei's role and music-generation architecture.

```bash
# Explicit theme: --rei-theme requires a quoted value
bash run.sh --profile core run --rm app \
  python main.py --rei-generate --rei-preview --rei-theme "async programming"

# Automatic theme selection from extracted knowledge
bash run.sh --profile core run --rm app python main.py --rei-generate --rei-preview

# Rebuild the app image before previewing local code changes
bash run.sh --profile core run --build --rm app python main.py --rei-generate --rei-preview
```

Preview generates the song concept, full lyrics, and formatted Suno prompt using local Ollama. It does not save a finished song artifact, submit to Suno, download media, or render FLUX images. It is not a fast placeholder or a generation-free dry run. Title history is still recorded, and enabling `REI_TOEI_LOG_PROMPTS=true` also appends Ollama instructions to the local prompt log; see the [environment reference](../../environment-variables.md#rei_toei_log_prompts).

Automatic theme selection uses entities and tags attached to nonempty extracted-fact statements. Every candidate must occur in at least one attached statement; unsupported tags and entities are rejected even if they recur frequently. Theme candidates filter temporal and promotional metadata (for example, `today`, `new album`, `本日`, and `ニューアルバム`), release/event labels, decades, abbreviation fragments, and scraped site menus while retaining the supporting fact statements in the knowledge store. Single English words must be written as names in their own source statements (`Java`, `LSTM`, `NeRF`); mostly lowercase common nouns such as `scale`, `training`, or `agents` are not themes. Japanese terms need NER entity support (`フジロック`) unless they mix in Latin (`生成AI`). Phrases of up to four words can qualify without name casing. Theme names keep the casing used by the sources (`OpenAI`, `MCP`). This is a deterministic theme-quality heuristic, not a factual verification of the source articles.

Punctuation-only lyric placeholders such as `.` and incomplete English lines
ending in spaced punctuation (such as `Start with .`), plus standalone
`Start with` instruction fragments, are removed before
required-section validation and Suno formatting. If cleanup leaves a required
section empty, lyric generation retries instead of returning the placeholder.

For English drafts, including the English-first bilingual strategy, adjacent
short lyric lines (at most four words each) are joined when the first ends in a
comma. The join runs before draft validation and hook translation. It preserves
blank lines, cues, repeated phrases, longer lines, and ambiguous chains of
comma-ending lines. Japanese and directly generated bilingual drafts are not
joined; deliberate short comma-separated lines may still be combined.

The selected domain-knowledge `active_profile` controls both stage cues and its
configured musical `style`: template, initial BPM, arrangement, delivery and
quality thresholds. Its genre tags replace model-generated genre tags.
Concept prompts use the selected profile to guide sound without imposing a fixed
story template. They vary narrative lens and mood, treat technical metaphors as
optional, and use recent titles to discourage reused imagery and title
structures across genres.
`REI_TOEI_DEFAULT_GENRE` is only a fallback for profiles without `style`.
Lyric density may still raise the finished BPM above the style's initial range.
Compact Spanish/trilingual drafts and targeted repairs receive this musical
direction too. Cues are guided toward the selected arrangement rather than
switching profiles to follow unrelated model-generated instruments or rhythms.
Final style tags prioritize BPM, fitted vocal delivery, and template descriptors,
remove fully overlapping word fragments, and omit production-profile mixing
instructions and metadata. The complete style string is capped at 220 characters;
lower-priority phrases that do not fit are omitted, not cut mid-phrase.
See [style configuration](../../rei-toei-stage-cues.md).

## Preparation

Rei-only CLI runs skip GitHub profile enrichment because it is not used by the music prompts. Concept and lyric generation share the existing CLI Ollama client (including the configured model and host); the Rei default remains `gemma4:e4b` if `OLLAMA_MODEL` is unset. Recent titles are read once and reused for automatic theme selection and title uniqueness. Every generated concept title, including `--rei-preview` and console songs that are never saved, is appended to `<GENERATED_CONTENT_DIR>/<REI_TOEI_SUBDIR>/title_history.jsonl` (newest 200 kept); recent titles combine this log with saved `*_suno.json` songs. Explicit themes skip unused avatar-state loading, except that `--rei-explain` still loads extracted evidence for DoT validation. Strudel's explicit-theme path likewise avoids avatar loading and reuses the CLI client.

## Timings and Retries

INFO timing records distinguish `rei.preparation`, `rei.concept`, `rei.lyrics`, `rei.suno_formatting`, and optional `rei.dot_validation`; Strudel generation uses `rei.strudel`. Existing `ollama.chat` wall times and server timing metrics identify each underlying model request.

After structured bilingual lyrics pass validation, each attempted translation
batch logs `🌐 Bilingual lyric translation: batch 1/3 (line count: 10)` before
its Ollama request. The message includes counts, not lyric text. It appears
within the CLI's `rei.lyrics` or console's `console.rei.lyrics` timing stage;
no batch message is emitted when no hooks are selected or for batches skipped
after a runner failure.

The lyric composer allows up to five total attempts in every language mode,
including English-first bilingual drafting, with up to 4,096 generated tokens
per attempt. Malformed JSON, copied schema instructions, missing required
sections, a Chorus below the profile's sung-line minimum, and language/script failures
trigger retries; warning logs give the reason and revision prompts identify
what needs fixing. JSON repair is still attempted before regenerating.
Repetition checks can also request a rewrite.
Usable Japanese, Spanish, and trilingual drafts retain their existing sections
while missing sections or language problems are repaired. Patois draft and
revoicing retries request only the rejected lines; exhausted language repairs
fail explicitly rather than regenerating the song.
For Patois songs, a limited spelling check can restore an affected revoiced
line's original English before review, or request a targeted repair when no
usable original is available. Unresolved spelling repairs or an unavailable
quality review fail both preview and normal generation. See
[Patois lyrics](patois.md#lyric-quality-review).

Intro placement instructions such as `immediately after the intro header`
are rejected before bilingual hook translation, within the same five-attempt
budget. Final formatting also strips this text, recognized Japanese versions
such as `インロヘッダの直後`, and their standalone Romaji cues. Actual sung
intro lines, vocalization primers, and instrumental tags remain intact.

For an unreadable model response, the warning identifies the reason, the
failed attempt, and the next attempt without including lyric text. For example:
`Ollama lyric draft 3/5 was rejected: invalid backslash escape in JSON (line 3, column 118). Discarding it and requesting a fresh draft (attempt 4/5).`
The reported position is in the parser's last JSON candidate, which can differ
from the original model response after repair attempts.

If no usable draft is produced, composition raises `LyricCompositionError`
with the final reason. No canned song, Chorus, framing section, or Japanese
rescue hook is substituted, and malformed retries do not restore a rejected
draft. The CLI reports the error without a traceback and exits with status 1;
the console reports it and remains available. Failed songs are not formatted,
saved, or submitted to Suno, and the lyric timing stage records `status=error`.
Runner/API failures propagate immediately rather than retrying an unavailable
service. Formatting still performs deterministic Japanese/Romaji normalization
without another LLM call. Use timings to distinguish retries from CPU work.

The launcher performs its GPU passthrough probe before Python's stage logs. One-off runs reuse the existing app image unless `run --build` is supplied.

### Intel JSON Grammar Compatibility

IPEX-LLM can abort during JSON-constrained decoding with
`Unexpected empty grammar stack after accepting piece: G`. Both Intel Compose
overrides set `OLLAMA_STRUCTURED_OUTPUT=false` on the app, disabling the native
JSON/schema sampler for all OllamaService format requests, including fallback
models. Prompts still request JSON and existing parsing and validation remain
in place. Other runtimes retain native structured output by default. For a
host Python process using IPEX-LLM, set `OLLAMA_STRUCTURED_OUTPUT=false` yourself.

If a hook-translation call raises an error, the remaining Ollama batches are
skipped instead of repeatedly hitting a failed runner. Valid results from
earlier batches are retained; missing lines use Argos when available, or stay
English with the failed count reported. Rebuild the app image after updating
and start a new preview run to pick up both the code and Compose environment.

## Required Sections and Instrumental Solo

Suno assembly for CLI and console songs follows the selected section policy.
`cyberpop` uses a sung `[Intro Verse]` and `[Heavy Bass Drop]`; psychedelic rock
uses guitar cues and has no forced Drop. Required directions are repaired
without another model call; a required sung intro can reuse an existing lyric
hook while retaining its adjacent pronunciation cues. Optional sections are
not invented. Known cue aliases and semicolon variants are normalized so each
required cue appears exactly once. Across profiles, fade-out cues are placed
after sung Outro lines, or directly below the heading if there are no sung
lines; duplicate fade cues are removed. Exact standalone `Heavy Bass Drop` or `Bass Drop` lyric
lines are removed before hook translation and during final formatting; so are
recognized Japanese cue-only translations such as `重低音ドロップ` and their
adjacent Romaji. Descriptive lyrics about a bass drop remain sung. Exact
`(chaos)` or standalone `chaos` cues are formatted as `[Chaos]`, including
inside a lyric line, while ordinary lyric sentences containing the word stay
unchanged. A song with no usable hook fails explicitly instead of inventing an
intro. Metadata reflects the repaired output.

Shipped `[Solo]` sections are instrumental-only: directions use square brackets,
for example `[Synthesizer whispers in the mix]`. Existing bracketed cues stay
bracketed, and no Romaji is generated for instrumental instructions. Solo lines
are bracketed before bilingual hook selection so they are not counted as sung
lyrics. Ordinary console conversation is not formatted as a song.

Profiles with fixed solo cues use those directions rather than a conflicting
generic solo palette. Other arrangements can use the optional palette:
`[Epic Guitar Solo]`, `[Melodic Synth Solo]`,
`[Arpeggiated Synth Solo]`, `[Glitch Synth Solo]`, `[Industrial Percussion Solo]`,
and `[Modulated Bass Solo]`. The structured lyric prompt asks the model to pick
what suits the song, honor a requested instrument, or invent another fitting
style; guitar is not required in every song. These are suggestions, not a
guaranteed rotation, and they do not add another model call.

Customize the `lyrical_structure.solo.instrumental_options` list in
[Rei's domain knowledge](../../../data/avatar/rei_toei_domain_knowledge.json)
with unbracketed, single-line names. An empty list disables the suggestions;
malformed lists or names raise a configuration error. Known instrument-solo
cues are also recognized as stage directions so they are not copied as Romaji
when an intro is repaired.

Parenthetical production directions in `[Drop]` and `[Outro]` are converted to
square-bracket tags when they mention instruments, sounds, or production
actions, for example `(Frequency sync, glitch surge)` becomes
`[Frequency sync, glitch surge]`. Vocal ad-libs such as `(Ahh ahh ahh)` and
ordinary parentheticals in other sections remain unchanged; known instrument
solo cues can be tagged in any section.
Sung chants use a standalone `[Chant]` cue followed by plain lyrics on the next
line. Both `[Chant: Sana, sana]` and `[Chant] (Sana, sana)` convert to this
layout, and its repeated words are preserved. Nested or combined section/chant
tags such as `[Chorus [Chant]]` and `[Chorus Chant]` are split into separate
section and chant cues. Other repeated-word parenthetical
echoes are still removed.
In sung sections, a trailing `bis`, `(bis)` or `Repeat` applies to the whole
section and becomes `[Repeat x2]` immediately after its header. A mid-section
marker becomes `[Repeat]` in place because its scope is unclear. `Chant: words`
becomes `[Chant]` followed by the words, and `Pulse: words` becomes `[Pulsing]` followed by the
unchanged words. Suno may interpret repeat cues differently; write the lyrics
out twice when exact repetition is essential.
Recognized bare arrangement descriptions such as `Screaming acid synths, laser SFX`
and `Amen breaks clash with psytrance sub bass` are also bracketed in Intro,
Drop, and Outro; comma-separated directions become individual cues. This
conservative cleanup preserves ordinary lyrics, including personal lines about
instruments. It runs before required-section checks, so an arrangement-only
Drop cannot satisfy a profile's requirement for sung lines. Romaji remains
available as bracketed pronunciation cues; bracket formatting is not a guarantee
of how Suno will perform the text.

## Japanese Lyric Cues

CLI and console English/Japanese bilingual songs are written English-first by default
(`REI_BILINGUAL_STRATEGY=translate`), so structure and copied-line checks
apply before translation. The composer chooses eligible hooks (chorus first,
then verse stanza openers, alternating bridge lines, and other sections)
toward `REI_JAPANESE_LYRIC_PROBABILITY`, using
`REI_BILINGUAL_MAX_HOOK_LINES` (default 40) for selection. The final ratio can
be lower when hooks or translations are unavailable. Each valid Japanese line
is inserted above its English sung echo; with an English-only draft, the
translation step cannot exceed 50% Japanese sung lines.

Ollama translates hooks as numbered JSON in batches of up to 10, retaining
valid results from partial replies. Hook text is sent without emoji. Missing
or rejected lines (including Chinese grammar, leftover English, or emoji such
as `📐が揺れ動く`) use the offline Argos en→ja model when
available; it runs with CTranslate2 and is downloaded by the `argos-init`
Docker service, which must succeed before the app starts. Polite endings such as `します` or `消えます` become plain
`する` or `消える`; lines that still fail stay English. An Ollama runtime
error stops later batches without discarding earlier results.
Set `REI_BILINGUAL_STRATEGY=generate` for direct bilingual drafting and mix
validation. Both strategies fail explicitly if no usable draft is produced
within five attempts; neither uses built-in fallback lyrics. Argos remains
available for individual hook translations after a valid English draft.
Console song requests use
the same structured composer even when extracted knowledge is unavailable.
Without an explicit topic or extracted theme, Rei chooses from her metaphor
library, or uses a general digital creativity theme if it is empty. A
propagated generation error is reported instead of switching to an unvalidated
freeform song.

Set `REI_LYRIC_LANGUAGE=bilingual` and `REI_BILINGUAL_LANGUAGE=spanish` to
write directly in English and Spanish. Set `REI_LYRIC_LANGUAGE=trilingual`
to include both Japanese and Spanish. `REI_SPANISH_LYRIC_PROBABILITY`
targets the Spanish share in either mode; trilingual mode also uses the
Japanese target and gives the rest to English. Trilingual lyrics are generated
directly, with each language advancing the story rather than translating the
same hook. Japanese lines receive bracketed Romaji cues, but an English sung
echo after each Japanese line is not guaranteed. Unlike English/Japanese
`translate` mode, trilingual mode does not translate selected English hooks.
Spanish production guidance from `spanish_lyric_production` is loaded into
draft and repair prompts whenever Spanish is part of the selected mix.
It calls for intact English or consistently translated Spanish place names
and adjective agreement with the intended referent. Recognizable hybrids
such as `Canada Educación Park` and possible `parque`/`rodeada` agreement
issues generate review warnings without changing the lyrics. This limited
heuristic is not a comprehensive Spanish grammar checker.
The composer retries drafts
that omit a language or stray too far from the mix. It checks the formatted
song again so stage directions and pronunciation cues cannot supply the mix.
When a required section or language is missing, the next attempt asks only
for the missing section or original lines. When possible, severe mix drift is
repaired by rewriting selected overrepresented-language sections in the
underrepresented language while preserving their line count and story role.
The combined draft is checked again. Repairs share the existing five-attempt
limit; a failed check still prevents the song from being returned or submitted.
The draft prompt assigns languages to sections when available. With Ollama
structured output enabled, the active profile also supplies the JSON schema.
English-to-Japanese translation and direct Japanese lyric prompts share a fixed
proper-name glossary: `Rei Toei` → `レイ・トーエイ`, `Chilliwack` → `チリワック`,
`Yale Road` → `エール通り`, `Main Street` → `メインストリート`,
`Woolly Dog Alley` → `ウーリー・ドッグ・アレイ`,
`Thunderbird Lane` → `サンダーバード・レーン`,
`District 1881` → `ディストリクト1881`, and
`Sasquatch Alley` → `サスカッチ・アレイ`, and `Sardis Ridge` →
`サーディス・リッジ`. The glossary is used only when a
source name appears; known incorrect readings such as `レイトオトギ` and
`レール通り` are repaired before preview assembly, then adjacent bracketed
Romaji is refreshed from the corrected Japanese.

Bilingual mode pairs English with Jamaican Patois by default only for
`jungle_ragga`: select `bilingual` and `patois`. `jungle_dnb` stays English/Japanese
unless `--rei-allow-patois-jungle-dnb` or `REI_ALLOW_PATOIS_JUNGLE_DNB=true` is
explicitly set. `REI_PATOIS_LYRIC_PROBABILITY` (default `0.25`) selects sung lines
and chants to revoice after an English draft; no Japanese/Argos translation or
Romaji inference is used. The ragga profile uses `[MC Toasting]` and `[Dub Delay Vocal]`;
liquid jungle keeps its en/jp echo-hook phrasing. The Patois quality gate also checks consecutive sung-line
endings. It checks local spelling candidates and asks
the local model to confirm them by ID before targeted repairs. It does not
guarantee dialect fluency or preserved meaning. If review or repair cannot be completed,
both preview and normal generation fail. See
[Patois activation and validation](patois.md).

For Japanese, bilingual, and trilingual songs, Rei checks inline, bracketed, parenthesized,
and recognizable bare Romaji against their Japanese lyric lines. Every uncued
Japanese line receives a generated Romaji cue, with auxiliary verbs and
conjunctive particles joined to their verb (`segumentoka sareru`, `hikatte`).
Known Latin names embedded in Japanese phrases use the proper-name glossary
before cue generation (for example, `Fraser` becomes `フレーザー`). Unknown
names are retained in the lyric and its Romaji cue, not guessed into Katakana;
recognized unresolved names generate a pronunciation-review warning. Known
historical verb forms such as `溶け合ふ` are modernized to `溶け合う` before
Romaji is refreshed; other suspect forms are preserved and may be flagged.
These checks do not recognize every name or historical spelling. English lines and bracketed annotations are
not transliterated.
Existing cues that differ only by such splits, like `[segumentoka sa reru]`,
are re-joined while keeping their macrons and capitalization. Bare Romaji
written directly under a Japanese line is wrapped in `[]` so Suno does not
sing it, and an extra bare guess below an existing cue is kept but also
bracketed. Trilingual formatting uses matched readings rather than loosely
guessing extra Romaji, so accented Spanish lines remain sung. English
translation lines remain sung. Recognized
inline pronunciations count toward cue coverage; when only an English
translation is present, backfilling uses the Japanese phrase without
incorporating the translation. Explicit pronunciation/meaning pairs retain
their English meaning; ambiguous English lyrics and sound cues are handled
conservatively. Formatting also removes leaked quoted stage instructions and
keeps technical acronyms such as `SQL` attached to Japanese phrases. Common
simplified-Chinese words (for example `和谐`, `数据`, `连接`, `重组`) are
replaced with Japanese equivalents (`調和`, `データ`, `接続`, `再構成`) before
Romaji is added; other Chinese characters still need review. If the model adds
an English gloss inside the Japanese parentheses, such as `(データ (data))`,
only the Japanese is romanized (`[deeta]`). Japanese glossed in parentheses
after an English line, such as `Signal flux pulse (信號流脈 shingō ryūme)`,
is moved to its own sung line, because Suno sings parenthetical text. That moved
Japanese line is a translation of the English line, so it gets no Romaji cue:
the model's inline Romaji/pinyin and any cue line directly below it (for example
`[yori tsuyoi yóri tsuyoi.]`) are dropped. Other Japanese lyric lines keep
their bracketed learner cue. Traditional-Chinese characters and syntax
(`信號`, `由程式重塑`) become Japanese (`信号`, `プログラムで再構築`),
Chinese grammar such as `電子火花在空中` becomes `電子火花が空に舞う` and
the cue below it is regenerated (`[denshi hibana ga sora ni mau]`), and
kana-free lines with Chinese grammar (`在`, `了`, `们`, `吗`) trigger a retry;
and accented or doubled cues elsewhere are matched against the expected
reading. Instrument cues such as `(bass drop)`, `(heavy bass drop)`,
`(guitar solo)`, and `(chaos)` become Suno meta tags (`[Heavy Bass Drop]`,
`[Guitar Solo]`, `[Chaos]`); vocalizations like `(Ahh ahh ahh)` stay in
parentheses. If the Chorus, Verse 2, or Bridge
copies more than one line from an earlier section, the draft is retried with
the copied lines named (Drop and Outro may still reprise the Chorus); the
prompt also asks for natural rhymes and steady meter. Before translation and
assembly, a tidy pass removes emoji and pictographs such as `📐` or `✨`
(dropping lines that held only emoji; Japanese marks like `ー`, `〜`, and `・`
stay), removes echo parentheticals that repeat their line
(`PULSE CODE (Pulse Code)` becomes `PULSE CODE`), deletes drop cues outside
`[Drop]` so the drop plays once, removes Bridge lines copied from the Chorus
(unless nothing would remain), and strips a dangling `、` or `,` from Japanese
lines. Leaked prompt notes such as `(34 chars)`, `(38 chars, UPPERCASE)`, or
`(ALL-CAPS)` are removed whole, so no empty `()` is left for Suno to sing.
The lyric prompt requests the actual chorus hook words twice. If a draft still
contains `JAVA FLOW (3-7 WORDS)`, Rei expands it into two `JAVA FLOW` sung lines
before translation and preserves both through pronunciation cleanup. A
standalone marker repeats the preceding sung phrase in the same section,
including when a matching Romaji cue follows it. A marker without a preceding
sung phrase, or one in an instrumental-only section, triggers a draft retry
instead of inventing lyrics; formatting an invalid supplied song fails
explicitly. Writing the repetitions out does not guarantee Suno's performance.
Sung lines in the intro are moved under an `[Intro Verse]` tag after
`[Instrumental Build]`. Suno assembly strips any remaining emoji from every
section, including Solo and console freeform songs, before Romaji cues are
generated, so a cue never copies one. Romaji cleanup runs once, during Suno assembly after
section normalization, so formatting already-formatted lyrics adds nothing
(except that a line moved out of a gloss looks like an ordinary Japanese line
on a second pass). Console song output follows the same assembly path.

Readings use SudachiPy's contextual tokenization and pykakasi's Hepburn conversion; both are already included by the core requirements. If Sudachi is unavailable, Rei warns and falls back to pykakasi alone. If a Japanese character cannot be read, Rei warns and leaves its existing cue unchanged rather than producing a partial reading. These checks do not guarantee correct Japanese, resolve every ambiguous reading, or verify English translations: review the preview before submitting. They do not add an LLM call.

## Song Development

Concept prompts ask for a central chorus metaphor, an opening situation, a turning point, and what happens after it. Lyric prompts require Verse 2 to continue after the turning point without reusing Verse 1 lines, a chorus hook built on the metaphor, and a 6-8 line climactic bridge that leads into the final Drop; assembled songs place `[Bridge]` before `[Drop]`. For Japanese and bilingual songs, a Verse 2 that mostly repeats Verse 1 triggers a retry with revision feedback; English songs make one attempt and only log a warning. Bridge length is guided by the prompt, not enforced.

See [regression coverage](../../testing-and-dev.md#rei-cli-preview-preparation-and-timing) for isolated CLI tests and current suite results.
