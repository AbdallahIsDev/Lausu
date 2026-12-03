# Incremental translation design

Status: **Approved by the owner as an opt-in setting, default OFF (2026-12-04).**

## What it does

While the user is speaking, translate the sentences that have already settled.
At stop, reuse those translations for the unchanged prefix and translate only
the rest. Nothing translated is shown, pasted or otherwise delivered before the
stop trigger — the delivery path is byte-for-byte the same as today (C-TRANS-1).

One engine per dictation, one translation runtime, strictly serial through the
existing service lock. No second process, no extra model, no memory-guard
change.

## Rules

1. **Whole sentences only.** Chunks are packed from sentence units; a sentence
   is never cut. A sentence longer than the chunk ceiling (512 estimated source
   tokens) stays in the tail for the normal path.
2. **The newest sentence is never translated early.** It is still changing.
3. **Stability.** A sentence is eligible when it is complete (terminal
   punctuation, or a later sentence has started), is not the newest, and has
   been byte-identical for `stability_s` — 6 s for the browser plugin (poll
   every 1 s) and 12 s for local ASR (one streaming window).
4. **Minimum size.** A speculative chunk must reach 160 estimated source tokens
   before it is worth a request.
5. **Cache.** In memory, per dictation, never persisted. Key = SHA-256 of the
   exact protected chunk, target code, runtime/model key, prompt version,
   glossary digest and the chunk's marker list. Keys and text are never logged.
6. **Stop is authoritative.** The final text is re-chunked and matched by
   SOURCE PREFIX: the longest run of cached chunks the final text starts with
   is reused verbatim, the rest goes through the ordinary path in one call. If
   a chunk is still in flight, wait up to 5 s, then cancel it.
7. **All or nothing.** If the tail falls back to the original text (failure,
   same language, empty answer), the whole result falls back. A stale
   translation is never spliced onto untranslated source.

## Paths

| Path | Source of the live text | Behaviour |
| --- | --- | --- |
| Browser plugin | the draft the bridge already polls (1 s, 3 s after three unchanged reads) | full support; the plugin hands each snapshot to the host |
| Local ASR | `transcription_partial` snapshots from the streaming broadcaster | full support |
| Cloud / one-shot STT | text exists only after stop | engine inert; only the existing pre-split applies |

## CPU / GPU policy

Pre-stop requests are skipped when translation is configured for CPU **and**
dictation is local ASR: they would compete for the same cores. Plugin and
cloud-ASR dictation on CPU translation is allowed (no local ASR to starve), and
GPU translation is allowed on every path.

## Setting

`incremental_translation_enabled`, default `false`, shown in Settings →
Post-Processing next to the translation controls. Off means zero requests and
zero behaviour change.

## Not in this release

- No cross-chunk consistency pass (another request, and it can undo the saved
  time).
- No "previous chunk as context" carry-over: it changes the prompt for every
  chunk, so it belongs to the quality round, not the plumbing round.
- No parallel groups: the service owns one runtime behind one lock, and no
  measured win supports adding slots.

## Measurements (2026-12-03, plugin path)

Stop-to-delivery 6 s total, of which translation was 4.1 s for 3,244 characters
in one group (prompt 1,063 tokens at 5,187 t/s, generation 774 tokens at
198.5 t/s). Those are the numbers the opt-in evaluation compares against.
