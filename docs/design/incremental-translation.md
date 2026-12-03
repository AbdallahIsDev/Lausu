# Incremental translation design

Status: **Proposal only. No behavior changes are authorized by this document.**

## Goal

Translate stable portions of a long dictation while the user is still speaking. At stop, reuse translations whose source text still matches and translate only the changed portion and final tail. Keep all text hidden until the normal stop and delivery path completes.

The first release should be opt-in, target local ASR only, use the existing translation service and model lifecycle, and keep one translation runtime. It must not create another ASR model or a second translator process (ADR-0030, §§1–2).

## Existing decisions and current behavior

ADR-0021 already records the status of this idea:

> “(c) Live per-chunk translation DURING recording is NOT shipped. It remains a proposal pending an owner decision. Nothing in this note authorizes live partial text or a second translator runtime.”
>
> — `docs/adr/0021-transcription-translation-split.md:189–191`

The current product code also has a separate, stricter text-display rule:

> “Do NOT surface transcription text during recording or deliver it before the stop trigger, regardless of backend transport (one-shot POST, chunked upload, hidden streaming, realtime WS). The transcript is delivered once, at the end, after stop; realtime backends buffer and release at stop, never live partials.”
>
> — `AGENTS.md:1748`

However, local streaming currently publishes `transcription_partial` events and the bubble renders a live transcript preview. The config uses 12-second windows, 5-second steps, 3-second overlap, and a 1.5-second right guard (`voice_typer/server/config/_schema.py:90–96`; `voice_typer/server/streaming_broadcaster.py:1–32`; `voice_typer/client/src/renderer/src/bubble/BubbleModeContent.tsx:79–89`; `voice_typer/client/src/renderer/src/bubble/useBubbleStateMachine.ts:140–151`). This is a current code/docs conflict. This proposal does not widen it: translated text must remain hidden until stop, and implementation should not proceed until the owner resolves the existing partial-display rule.

The final translation path reserves 4,096 context tokens as 1,024 output tokens, 768 prompt/glossary tokens, and 128 safety tokens, leaving 2,176 input tokens. Before the first POST, current code groups complete sentence units using a 192-token output headroom, a 1.25 generic expansion factor, and the measured source/target script-density ratio; the resulting source-token budget varies by language direction (`voice_typer/server/translation/chunking.py:17–47,87–104,168–198`; `voice_typer/server/translation/service.py:730–744`). The output estimate is heuristic. A single sentence that exceeds the separate 2,176-token context budget still goes through the existing context splitter, which can split at whitespace or characters. If a response still ends with `finish_reason="length"`, the retry path halves input budget for up to three levels on each branch (`voice_typer/server/translation/service.py:562–654`); multiple child groups can make the total request count larger than three.

The 2026-12-02 sanitized run supplied for this design had 5,462 input characters, a first output-cap failure about 7 seconds after translation began, then delivery after 14.408 seconds of translation time. Removing that failed first attempt would save about 7 seconds, or 49% of that translation interval, if the remaining work took the same time. This is an estimate from one run, not a measured incremental-translation result; the actual run's backend and token rate were not established.

### Browser-plugin draft facts

The plugin bridge polls the browser draft every 1 second and switches to 3 seconds after three unchanged reads (`tools/internal_plugins/_common/bridge/session.py:27–40,1380–1414`). Its DEBUG “draft snapshot read” line is separately throttled to once per 5 seconds when the word count changes (`tools/internal_plugins/_common/bridge/session.py:1104–1110`). The requested run logged `reads=511, changes=398, final=1,038 words`; here `changes` counts word-count increases, not text rewrites (`tools/internal_plugins/_common/bridge/session.py:1125–1147`). The owner reports the final delivered text was about 1,038 words / 5,462 characters and matched the live draft closely. The successful stop response remains authoritative and supersedes the RAM snapshot (`tools/internal_plugins/_common/bridge/session.py:1279–1284`).

The live poll currently stores only longer snapshots in `_live_snapshot`; same-length or shorter revisions do not replace that field (`tools/internal_plugins/_common/bridge/session.py:1114–1131`). A future plugin hook must receive each raw poll result before that growing-only update, so it can see revisions even though the count-only `changes` metric does not report them. This is a design note only; `tools/internal_plugins/**` remains read-only in this round.

## Approaches considered

| Approach | Benefits | Costs and risks | Decision |
| --- | --- | --- | --- |
| Plugin-first: observe browser draft snapshots and reuse exact sentence matches at stop | Fits the owner's main workflow; recent final output closely matched the live draft; can overlap work with recording while keeping one translator. | Poll snapshots can be revised; the stop response can differ; speculative requests hold the shared translation lock, whose HTTP request can wait up to 120 seconds. Requires exact stop reconciliation and cancellation/latency bounds. | **Recommend first**, behind one default-off setting; keep translated text hidden until stop. |
| Stable sentence-prefix chunks, cached for the current dictation | Reuses completed work; keeps one runtime; bounds repeat work to changed chunks and the tail. | Needs stability detection, final-source reconciliation, and care around sentence changes and terminology. | Candidate for the local-ASR follow-up. |
| Translate only after stop, with sentence-aware pre-splitting | Simple and predictable; avoids speculative requests. | Does not reduce the wait while the user is speaking. | Keep as the fallback and current behavior. |
| Re-translate the whole draft on every poll | Tracks arbitrary edits with simple state. | Repeats most work, raises runtime and memory pressure, and competes with ASR for CPU/GPU. | Reject. |

Do not parallelize translation groups. The existing service owns one runtime behind one `RLock` and translates the group list serially. No measured parallel win supports adding slots (`voice_typer/server/translation/service.py:300,656–678`; `docs/design/translation-chunking.md:47–52`).

## Proposed behavior

### Plugin-first hook and stop reconciliation

Create one in-memory translation session for each plugin cycle. The smallest call site is `_poll_live_text()`: pass the freshly read draft text to `session.observe_snapshot(text)` on every poll, before the existing longer-only `_live_snapshot` update. The session can retain only complete, stable sentence prefixes and submit them serially through the existing translator. It must not log source text, translated text, or content hashes.

At stop, pass `res["text"]` from the successful stop response to `session.finish(final_text)`. The stop response is the source of truth. Reuse a cached translation only when its exact source sentence and translation configuration still match. Find the first mismatch and discard/retranslate that sentence and every later cached sentence, including the final tail; do not splice a stale translation into the delivered text. The ordinary stop delivery path remains responsible for the final text, history, clipboard, paste, and events.

The poller can observe a changed draft, but `_live_snapshot` intentionally ignores same-length or shorter revisions. Comparing the final response against cached exact sentence sources handles those revisions. Keep the translated draft internal until `finish` succeeds; show no incremental text in the browser bubble or paste target. At cancellation, discard the session and any speculative result.

The translator serializes start, request, and stop under one `RLock`. A speculative HTTP request can occupy it for up to 120 seconds and currently has no socket-level cancellation. Before implementation, bound speculative work or make stop wait behavior explicit; never let a stale request delay the authoritative stop path without a product decision (`voice_typer/server/translation/service.py:45–50,397–431`).

### Stable prefix and chunk boundaries

1. Read only the normal in-memory partial transcript. Do not log source text, translated text, or a source hash.
2. Keep the newest complete sentence as mutable. A prefix becomes eligible only after it has at least two complete sentences, at least 160 estimated source tokens, and has remained byte-identical for one full 12-second streaming window. These are starting values for an opt-in trial, not validated thresholds.
3. Pack eligible sentence units into chunks up to 512 estimated source tokens. Never cut a sentence in this feature. Reuse the existing tokenizer estimate, sentence units, and exact-source-whitespace join behavior where possible (`voice_typer/server/translation/chunking.py:79–82,95–142,145–175,178–193`).
4. If a sentence alone exceeds the limit, leave it in the mutable tail and let the existing final path handle it. Do not split it mid-sentence during recording.
5. Start the first request only after the threshold above is met. Short dictations stay on the existing stop-time path.

### Cache and stop-time reconciliation

Use a per-dictation in-memory cache. Its source key is a cryptographic hash of the exact source chunk, combined with the target language, translation service key/model, prompt version, and glossary configuration. Never persist this cache or emit the hash to logs.

At stop, obtain the final transcript from the existing stop path, build sentence chunks again, and reuse a cached result only when its complete source and translation configuration key match. Find the longest unchanged prefix; translate changed chunks and the final tail. If a changed boundary shifts the chunking, invalidate from the first changed chunk onward. The final transcript remains authoritative.

A final consistency pass could improve terminology and grammar across chunk seams, but it adds another model request and may erase much of the saved time. Keep it off in the first release. Consider it later only if an opt-in trial shows material cross-chunk inconsistency.

### Memory, CPU, and GPU behavior

Use the registered translation policy and its existing shared single-flight loader. Do not start another server or bypass the model lifecycle. The startup memory guard gates optional Fast Startup preloads at `available physical RAM > estimated private bytes + 512 MiB` and logs one decision per applicable model (`voice_typer/server/model_lifecycle/startup.py:17–65`; `voice_typer/server/model_lifecycle/memory.py:25,79–96`). The user-record hook separately starts applicable models in the background (`voice_typer/server/model_lifecycle/loading.py:138–166`); it does not repeat that memory check. Thus “deferred at app startup” is not a persistent state that prevents a later user-start load. This proposal adds no memory-policy override; any change to that lifecycle needs its own decision.

If the shared loader is still running, incremental work waits on the existing policy and request lock; it must not start a parallel translator. If the runtime is unavailable, the user stops, or a request fails, cancel pending speculative work and use the ordinary final translation/fallback path. Do not delay the mic or surface translation failure before stop.

CPU-only translation is measured at roughly 11–14 seconds per paragraph (`docs/design/model-lifecycle.md:152`; `docs/design/translation-chunking.md:47–52`). Running it during CPU speech recognition can compete for the same cores, and GPU translation can contend with local ASR for GPU time. Keep incremental translation disabled by default; the first trial should skip pre-stop requests when translation is configured for CPU and measure ASR latency when GPU translation is enabled.

### Cancellation, failure, and consistency

- Stop or cancel the in-flight chunk request when the dictation is cancelled; do not retain its partial output.
- If the final source or configuration differs, discard the affected cache entries and translate the changed text through the normal service.
- If any speculative request fails, use the existing final translation and fallback path, including its retry budget and original-text notice behavior. Never deliver a mixture of stale translation and untranslated source.
- Keep terminology settings fixed for the entire dictation. Include the same glossary and target language in every chunk; a later consistency pass is a separate opt-in decision.
- Translation stays serial through the existing one-slot service. Measure any future parallel design separately before proposing it.

## Local-ASR alternative

Local ASR only. One shared translator. One 12-second stability window, two sentences, minimum 160 estimated source tokens, maximum 512 estimated source tokens per sentence-aligned chunk, one mutable tail sentence, and session-only hash-keyed reuse. No consistency pass. No browser-plugin changes. No translated text is shown or delivered before stop.

Add one advanced setting, `incremental_translation_enabled`, default **OFF**. When off, make no speculative request and preserve current behavior. Ship to opt-in users first; keep a single setting to turn it off immediately. Compare stop-time translation duration, duplicate tokens/requests, ASR latency, memory, and fallback rate without recording text or hashes. Expand only after the results show a repeatable user-visible reduction with no ASR degradation.

## Test plan before implementation

- Unit tests: sentence boundaries across supported punctuation and whitespace; two-sentence/minimum-size/start and maximum-size thresholds; mutable tail; stability timer reset after edits; same source/config cache hit; target/model/glossary change invalidation; changed early sentence invalidates the suffix; exact final source whitespace.
- Lifecycle tests: memory-preload deferred then user-start load; already-loaded, loading, failed load, timeout, CPU-configured skip, stop/cancel during POST, and setting disabled.
- Real-path integration: enter through the production dictation start and final translation pipeline; fake only the clock and HTTP boundary. Verify no translated text is emitted before stop, unchanged chunks are reused, changed tail is translated, and any failure falls back to the existing final path.
- Manual trial: opt in on an isolated temporary config and pack profile; compare a 2-minute browser-plugin dictation with the setting off/on; record durations and resource use only, never transcript text or hashes. Include a short draft, a late same-length rewrite, a changed final stop response, cancellation, and an unavailable translator. Test local ASR separately if it becomes the next release path.

## Recommendation

Prioritize the plugin-first option because the browser plugin is the owner's main workflow and the recent final output closely matched its live draft. Keep it default **OFF**, keep all translated text hidden until stop, and require the final stop response to replace any speculative view of the source. Keep the local-ASR option as the next path if the plugin trial shows useful savings. Do not implement until the owner resolves the live-partial display rule and approves the design; ADR-0021 and AGENTS.md remain unchanged. The 10-minute example suggests about 7 seconds of avoidable retry time, while savings from translating during speech remain unmeasured until an opt-in comparison.
