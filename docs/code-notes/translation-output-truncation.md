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
