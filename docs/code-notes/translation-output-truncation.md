# Long-dictation translation truncation (investigated 2026-11-30)

## The original problem

Long dictations came back **partially translated**. The text stopped mid-sentence even though the source recording continued. It happened repeatedly, not once:

- History row **584**, `2026-11-29 23:02:54` (01:02 local), 12m11s, 832 words.
  Source (kept in `original_text`) 6,652 chars; delivered translation 4,602 chars.
  The delivered text ends `... So when we talk later or have a` while the source
  continues with a long passage about JavaScript/Python/Rust.
- 2026-11-28 rows **537** (8m03s) and **539** (9m13s), plus 524/526/528/529.
  Their translations cluster around 4,500–4,700 chars and end mid-sentence.
- It affects both the browser STT plugins (`chatgpt-web`) and local models:
  both call the same `voice_typer.server.translation.service.translate_text()`.

## Cause (identified, with evidence)

The translator uses a 4,096-token context and a **1,024-token output cap**
(`voice_typer/server/translation/chunking.py:17-24`). Input is grouped only
when `estimate_tokens(source) > SAFE_INPUT_TOKENS` (2,176). For row 584 the
measured estimate is **~1,917**, so the whole text went in **one call** with
`max_tokens: 1024` (`translation/service.py:298`). Arabic-to-English expansion
needed more than 1,024 output tokens, so llama.cpp stopped early.

llama.cpp reports this on `/v1/chat/completions` as
`finish_reason: "length"` (confirmed upstream: the chat endpoint signals
truncation correctly). Our `_complete()` ignored that field and returned the
partial text as a complete translation. The log recorded the symptom:

```
2026-11-30 01:02:54 WARN  [TRANSLATE] protected span ?VT0? missing from model output
2026-11-30 01:02:54 INFO  [PLUGIN] delivered asr_chars=6652 output_chars=4602 ... translated=True
```

The missing protected span means the model stopped before reaching text that
was near the end of the source. So the root cause is **unchecked output-cap
truncation**, not the input context window.

## Solution implemented (Option 1)

Detect truncation and retry only the affected input with smaller groups:

- `_complete()` now raises `TranslationOutputTruncatedError` when
  `finish_reason == "length"` (or, when that field is absent, when
  `usage.output_tokens == MAX_OUTPUT_TOKENS`). A complete answer that happens
  to use exactly the cap is **not** treated as truncated.
- `_translate_group()` retries a truncated group by splitting it again at
  sentence/paragraph boundaries with half the input budget
  (2,176 → 1,088 → 544 → 272 tokens, max 3 retries, floor 256), using the
  same loaded runtime, glossary and protected spans.
- If all retries truncate, translation **fails closed**: the original,
  complete source text is returned and the existing user notice fires. A
  cut-off translation is never delivered.
- Short dictations still use exactly one call when it succeeds. Nothing is
  translated or delivered during recording, so the end-only delivery contract
  is unchanged.

Why chosen: it fixes the actual defect at the shared call site, covers plugins
and local models with one change, preserves as much surrounding context as
sentence boundaries allow, needs no browser/session changes, and is cheap to
test with a fake runtime.

Verification: `tests/translation/test_translation_output_truncation.py` (4
tests: single-call retry, recursive group retry, fail-closed after retries,
no false positive on `finish_reason=stop`) plus the existing 89 translation
tests — all green. The full pytest suite was not run (owner rule).

## Alternatives considered and not implemented

- **Option 2 — translate every 1–2 minutes during recording.** Buffer the ASR
  text, translate each interval, merge at stop. Not implemented: it needs
  changes in the plugin session/browser bridge and the local pipeline, risks
  the "no text during recording" delivery contract, and gives up more context
  than sentence-boundary retry. The evidence does not show that starting
  earlier would prevent the output cap from being hit.
- **Raise `max_tokens` only.** One line, but a longer dictation would still
  truncate, and with a fixed 4,096 context a bigger output cap leaves less
  input room. It also leaves the ignored `finish_reason` bug in place.
- **Translate each 12–25s ASR chunk immediately.** Rejected earlier and still
  rejected: too little context for natural translation; quality loss.
- **Periodic translation as a replacement for Option 1.** Not chosen now.
  It remains a possible *addition* later (see below).

## If the problem persists or is only partially fixed

Keep this file as the first place to look. Check, in order:

1. Logs for `[TRANSLATE] output cap hit` and
   `[TRANSLATE] protected span ... missing from model output`. The first line
   means the retry path engaged; the second means a final answer still lost a
   marker.
2. History row's `original_text` length vs delivered `text` length, and
   whether the tail ends mid-sentence. A large gap or a mid-sentence tail
   means truncation continues.
3. Whether retries exhausted (log: `translation output still truncated after
   3 retries`). If yes, measure real token usage from the runtime and consider
   raising the context/output budget with an evidence-backed change, or add a
   fourth retry level.
4. If truncation only happens on very long recordings, **then** consider
   adding Option 2 (periodic 1–2 minute translation) *on top of* Option 1,
   with a final merge step and a test that the delivered text is complete.
   Do not replace Option 1 with it.
5. If the model output is complete but the wording is poor at chunk seams,
   improve boundary selection/glossary propagation rather than shortening
   chunks further.

A future agent asked "why does long dictation translation cut off?" should
read this note, the history evidence above, and
`tests/translation/test_translation_output_truncation.py` before changing any
code.

## Second incident — marker-instruction hijack (2026-11-30, row 587)

History row 587, 13m24s, source 7,577 chars, delivered **94 chars / 17 words**:

```
2026-11-30 16:52:58 INFO [PLUGIN] delivered asr_chars=7577 output_chars=94 ... translated=True
```

The final text was:

```
Here are the elements with bracketed markers preserved exactly as written:

0.0 12 12 12 12 12
```

This was not truncation. The source had 6 protected numbers (`0.0`, `12` ×5).
The old prompt put the marker-preservation instruction **before** the
translation instruction; a 2B model followed the first instruction and echoed
the marker list. No sanity check existed, so that nonsense was delivered as a
translation.

Fix (same file family):
- `prompt.py`: translation instruction comes first; the marker note is a
  trailing suffix after the source.
- `service.py`: `_plausible_translation()` rejects an answer that echoes the
  preservation instruction or contains only numbers/markers. A rejected
  answer is retried at smaller sentence-boundary groups (same bounded retry as
  truncation); if it still fails, the complete original text is returned and
  the user notice fires. Deliberately no length-ratio rule: terse correct
  translations are legitimate.

## Silence handling in the three transcription paths (investigated 2026-11-30)

- **Local**: `vad_policy.decide_vad_filter()` only trims *edges*, and only for
  2–30s recordings (`:92-94`). For a 5-minute recording it returns the audio
  unchanged, with engine VAD enabled. The GGUF adapter
  (`worker/asr_runner/engine.py:56-70`) ignores the `vad_filter` /
  `speech_pad_ms` kwargs entirely — it calls the runner with the raw array.
  Therefore **interior silence is NOT removed before local ASR today**, and
  there is no 1–2s tail padding; `trim_edge_silence()` cuts to the last sample
  above threshold.
- **Cloud**: `cloud/_engine.py:152-179` sends the full array to the provider;
  only empty audio and consent are checked locally. Provider-side VAD is the
  only silence handling.
- **Browser plugins**: the platform owns audio capture/silence; the app only
  receives finished text. `deliver_transcription()` passes text to the local
  translator; empty/whitespace text is returned unchanged by `translate_text`.
  Silence cannot reach the translation model as audio. The failures above came
  from model behaviour on the text, not from silence.

Removing interior silence with a 1–2s tail pad is a separate feature request,
not part of these fixes. Any implementation must keep E2E delivery contracts
and add tests for boundary words before changing `vad_policy`.
