"""Incremental ("live") translation: translate stable sentences while speaking.

One engine instance per dictation. It observes the source text as it grows,
translates only sentences that are COMPLETE, not the newest, and unchanged for
a stability window, and at stop hands the caller a reusable prefix so the
normal stop-time path only has to translate the tail.

Nothing this module produces is shown or delivered before stop. It holds no
globals: the clock and the translate function are injected, so a later round
can replay saved originals at a realistic pace and get the same decisions.

Quality rules that shape the code:

* never cut a sentence — chunks are whole sentence units;
* never translate the newest sentence (it is still changing);
* a sentence longer than the chunk ceiling stays in the tail for the normal
  path, because splitting it mid-sentence is exactly what this feature must
  not do;
* at stop the FINAL text is authoritative: reuse is by exact source match,
  and anything that does not match is re-translated, never spliced.
"""

from __future__ import annotations

import hashlib
import logging
import queue
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from voice_typer.server.translation.chunking import (
    SAFE_INPUT_TOKENS,
    boundary_separator,
    estimate_tokens,
    join_translations,
    output_input_token_budget,
)

log = logging.getLogger(__name__)

# ── Tuning constants (one place, with reasons) ────────────────────────────────
#
# The plugin bridge polls the browser draft every 1 s (3 s after three
# unchanged reads), so a draft sentence usually stops changing within a few
# seconds of being finished. 6 s covers one slow poll plus the platform's own
# re-render lag.
STABILITY_S_PLUGIN = 6.0
# Local ASR rewrites its tail for up to one streaming window (12 s) before a
# sentence settles, so the same rule needs a full window there.
STABILITY_S_LOCAL_ASR = 12.0
# Below this a pre-stop request is not worth the runtime time: it would hold
# the single translator for a chunk the stop path is about to finish anyway.
# 13h measured 160-token chunks against the real production chunks and found
# four repeating model errors; 512-token chunks removed all four without a
# protected-span or number regression on the two replay dictations.
MIN_CHUNK_TOKENS = 512
# Explicit ceiling for callers that need a hard cap. Production leaves this
# unset and uses the target-language-aware output budget instead, up to the
# same single-request input ceiling the normal path uses.
MAX_CHUNK_TOKENS = 512
# How long finalize waits for a chunk that is already in flight before
# cancelling it and translating normally.
INFLIGHT_WAIT_S = 5.0

_PROMPT_VERSION = "incremental-v1"
_MARKER_RE = re.compile(r"\u27e6VT\d+\u27e7")

# The ONLY values allowed in ``fallback=failed fail_reason=...``. No free text,
# no source, no model answer. ``contract`` means the caller broke the
# ``translate_fn(text, cancel_event)`` shape; that is what hid in the 13d replay.
FAIL_REASONS = frozenset(
    {
        "none",
        "cancelled",
        "load_wait",
        "output_cap",
        "plausibility",
        "protected_span",
        "request_error",
        "contract",
        "unknown",
    }
)


def _failure_reason(exc: BaseException) -> str:
    """Classify one speculative failure into the fixed vocabulary above."""
    # Imported lazily: service is a heavier module and this helper only runs
    # after a failed request, never during engine construction.
    from voice_typer.server.translation import service as svc

    if isinstance(exc, svc.TranslationCancelledError):
        return "cancelled"
    if isinstance(exc, svc.TranslationRuntimeUnavailableError):
        return "load_wait"
    if isinstance(exc, svc.TranslationOutputTruncatedError):
        return "output_cap"
    if isinstance(exc, svc.TranslationError):
        message = str(exc).lower()
        if "implausible" in message:
            return "plausibility"
        if "protected span" in message or "digit guard" in message:
            return "protected_span"
        if "output cap" in message:
            return "output_cap"
        return "request_error"
    if isinstance(exc, (svc.HTTPError, svc.URLError)):
        return "request_error"
    if isinstance(exc, (TypeError, AttributeError)):
        return "contract"
    return "unknown"


class _Job:
    __slots__ = (
        "source",
        "done",
        "translation",
        "failed",
        "ordinal",
        "tokens",
        "started",
        "started_at",
        "remaining_s",
        "dropped",
        "split_retry",
    )

    def __init__(self, source: str, ordinal: int = 0, tokens: int = 0, *, split_retry: bool = False) -> None:
        self.source = source
        self.done = threading.Event()
        self.translation: str | None = None
        self.failed = False
        self.ordinal = ordinal
        self.tokens = tokens
        self.started = False
        self.started_at = 0.0
        self.remaining_s = 0.0
        self.dropped = False
        # True for the one smaller-split retry of a failed chunk; a failed
        # retry is never split again (bounded speculation).
        self.split_retry = split_retry


@dataclass
class IncrementalResult:
    """What the stop path can reuse, plus what it still has to translate."""

    prefix_source: str
    prefix_translation: str
    tail_source: str


@dataclass
class _Counters:
    chunks: int = 0
    reused: int = 0
    translated_at_stop: int = 0
    pre_stop_tokens: int = 0
    stop_wait_s: float = 0.0
    fallback: str = "none"
    # Fixed vocabulary from FAIL_REASONS. A bare ``failed`` hid the difference
    # between a dead runtime, a bad model answer and a caller contract bug
    # (round 13e); the INFO summary now says which one ended speculation.
    fail_reason: str = "none"
    fail_chunk: int = 0
    # Token and queue accounting added in 13f. ``pre_stop_tokens`` remains the
    # compatibility name for source tokens put on the wire; the split below
    # explains where those tokens actually went.
    queued: int = 0
    queued_tokens: int = 0
    completed_tokens: int = 0
    reused_tokens: int = 0
    discarded: int = 0
    discarded_tokens: int = 0
    discard_reasons: dict[str, int] = field(default_factory=dict)
    finish_times: list[float] = field(default_factory=list)
    queued_at_stop: int = 0
    inflight_at_stop: int = 0
    reasons: list[str] = field(default_factory=list)


def _source_key(
    protected_chunk: str,
    *,
    target: str,
    runtime_key: str,
    glossary: str,
    spans_digest: str,
) -> str:
    """Cache key: exact source plus every configuration input that shapes it."""
    payload = "\x1f".join(
        (
            protected_chunk,
            target,
            runtime_key,
            _PROMPT_VERSION,
            hashlib.sha256(glossary.encode("utf-8")).hexdigest(),
            spans_digest,
        )
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def split_units(text: str) -> list[str]:
    """Sentence units, each carrying its own trailing whitespace.

    ``"".join(split_units(t)) == t`` always. A unit that ends with terminal
    punctuation is a finished sentence; any earlier unit is finished too,
    because the next one has started.
    """
    from voice_typer.server.translation.chunking import sentence_units

    raw = sentence_units(text)
    units: list[str] = []
    pending = ""
    for part in raw:
        pending += part
        if not part.isspace():
            # The separator that follows belongs to this sentence's unit.
            continue
        units.append(pending)
        pending = ""
    if pending:
        units.append(pending)
    return units


_TERMINAL = ("." , "!", "?", "\u3002", "\uff01", "\uff1f", "\u061f")


def _is_finished(unit: str) -> bool:
    stripped = unit.rstrip()
    return bool(stripped) and stripped.endswith(_TERMINAL)


def pack_units(units: list[str], max_tokens: int = MAX_CHUNK_TOKENS) -> list[str]:
    """Greedy sentence packing; stops at the first sentence over the ceiling.

    Deterministic from the start of the text, so the chunks of a prefix are a
    prefix of the chunks of the final text whenever the source is unchanged.
    """
    chunks: list[str] = []
    current: list[str] = []
    used = 0
    for unit in units:
        tokens = estimate_tokens(unit)
        if tokens > max_tokens:
            break
        if current and used + tokens > max_tokens:
            chunks.append("".join(current))
            current, used = [], 0
        current.append(unit)
        used += tokens
    if current:
        chunks.append("".join(current))
    return chunks


def _effective_max_tokens(text: str, target: str, explicit: int | None) -> int:
    """Production chunk ceiling: the language-aware output budget."""
    if explicit is not None:
        return explicit
    return max(MIN_CHUNK_TOKENS, min(SAFE_INPUT_TOKENS, output_input_token_budget(text, target)))


class IncrementalTranslationEngine:
    """Per-dictation stable-prefix translator.

    ``translate_fn(text, cancel_event) -> str`` must raise on failure; the
    engine treats any exception as "stop speculating and fall back".
    """

    def __init__(
        self,
        *,
        translate_fn: Callable[[str, threading.Event], str],
        target: str,
        runtime_key: str,
        glossary: str = "",
        protect: Callable[[str], tuple[str, list[tuple[str, str]]]] | None = None,
        restore: Callable[[str, list[tuple[str, str]]], str] | None = None,
        stability_s: float = STABILITY_S_PLUGIN,
        clock: Callable[[], float] = time.monotonic,
        min_chunk_tokens: int = MIN_CHUNK_TOKENS,
        max_chunk_tokens: int | None = None,
        inflight_wait_s: float = INFLIGHT_WAIT_S,
        remaining_s_fn: Callable[[str], float] | None = None,
        normal_overhead_s: float = 0.25,
        path: str = "plugin",
    ) -> None:
        self._translate_fn = translate_fn
        self._target = target
        self._runtime_key = runtime_key
        self._glossary = glossary
        self._protect = protect
        self._restore = restore
        self._stability_s = stability_s
        self._clock = clock
        self._min_tokens = min_chunk_tokens
        self._max_tokens = max_chunk_tokens
        self._inflight_wait_s = inflight_wait_s
        self._remaining_s_fn = remaining_s_fn
        self._normal_overhead_s = normal_overhead_s
        self._path = path

        self._lock = threading.Lock()
        self._cancel = threading.Event()
        # unit text -> last time it was seen byte-identical
        self._seen_at: dict[str, float] = {}
        # Units already handed to the worker. They are never re-packed with
        # newer units, which is what stops a growing last chunk from causing
        # 25/78 distinct speculative requests in the 13e replay.
        self._locked_units: list[str] = []
        self._requested: set[str] = set()
        self._cache: dict[str, str] = {}
        # cache key -> the exact protected source it translates, so the stop
        # path can match by SOURCE PREFIX rather than by chunk index.
        self._sources: dict[str, str] = {}
        self._tokens: dict[str, int] = {}
        self._jobs: dict[str, _Job] = {}
        self._queued = 0
        self._queue: queue.Queue[_Job | None] = queue.Queue()
        self._thread: threading.Thread | None = None
        # ``_failed`` stops speculation outright (runtime down only): every
        # later chunk would just pay the same dead startup again.
        self._failed = False
        # ``_speculation_failed`` remembers any chunk failure for the stop
        # summary without poisoning the good prefix. Speculation continues
        # only until a region's final failure (its split retry failed too,
        # or it was unsplittable); then ``_failed`` stops every later
        # request and the failed region stays in the normal tail.
        self._speculation_failed = False
        self._cancelled = False
        self._snapshot = ""
        self._counters = _Counters()
        self._started_logged = False

    # ── lifecycle ────────────────────────────────────────────────────────────
    def _ensure_worker(self) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(
            target=self._run,
            name="IncrementalTranslation",
            daemon=True,
        )
        self._thread.start()

    def _run(self) -> None:
        while True:
            job = self._queue.get()
            if job is None:
                return
            if job.dropped:
                job.done.set()
                continue
            if self._cancel.is_set() or self._failed:
                job.failed = True
                job.done.set()
                continue
            job.started = True
            job.started_at = self._clock()
            if self._remaining_s_fn is not None:
                try:
                    job.remaining_s = max(0.0, float(self._remaining_s_fn(job.source)))
                except Exception:
                    job.remaining_s = 0.0
            try:
                translation = self._translate_fn(job.source, self._cancel)
            except Exception as exc:
                # Cancellation after the bounded stop wait is normal: a slow
                # queued chunk is abandoned, not an engine failure. It must not
                # overwrite a successful reused prefix with fail_reason.
                reason = _failure_reason(exc)
                if reason == "cancelled" and self._cancel.is_set():
                    job.failed = True
                    job.done.set()
                    continue
                # A bad model answer gets one smaller-split retry for its
                # region; if that also fails the failure is final and all
                # speculation stops (below). A dead runtime (load_wait) is
                # final immediately — retrying it per chunk would repay the
                # startup wait every time.
                # The fixed reason is written once, in the INFO summary.
                log.debug("[TRANSLATE] incremental chunk failed; falling back", exc_info=True)
                with self._lock:
                    self._speculation_failed = True
                    if reason == "load_wait":
                        self._failed = True
                    if self._counters.fail_reason == "none":
                        self._counters.fail_reason = reason
                        self._counters.fail_chunk = job.ordinal
                job.failed = True
                # One smaller-split retry per region. Its failure (or an
                # unsplittable chunk with no retry at all) is FINAL: stop
                # all further speculation. Queued jobs are then dropped by
                # the worker without a request and observe() emits nothing
                # new; the good cached prefix stays reusable and the stop
                # tail translates the rest normally. load_wait is final
                # immediately, as before.
                retry_enqueued = (
                    self._enqueue_split_retry(job) if reason != "load_wait" and not job.split_retry else False
                )
                if reason == "load_wait" or job.split_retry or not retry_enqueued:
                    with self._lock:
                        self._failed = True
                job.done.set()
                continue
            if translation:
                with self._lock:
                    key = self._key_for(job.source)
                    self._cache[key] = translation
                    self._sources[key] = job.source
                    self._tokens[key] = job.tokens
                    self._counters.chunks += 1
                    self._counters.completed_tokens += job.tokens
                    self._counters.finish_times.append(self._clock())
            job.translation = translation or None
            job.done.set()

    def _enqueue_split_retry(self, job: _Job) -> bool:
        """Retry a failed chunk once, as smaller whole-sentence pieces.

        Bounded both ways: a split-retry job is never split again, and an
        unsplittable chunk (one sentence, or a first sentence over the half
        budget) is left in the normal stop tail instead of being cut
        mid-sentence here. Returns whether any retry was actually queued,
        so the caller can tell a final failure from a pending retry.
        """
        if job.split_retry or not job.source:
            return False
        subs = pack_units(split_units(job.source), max(1, job.tokens // 2))
        if len(subs) < 2 or "".join(subs) != job.source:
            return False
        pending: list[_Job] = []
        with self._lock:
            if self._cancelled:
                return False
            for sub in subs:
                key = self._key_for(sub)
                if key in self._cache or key in self._requested:
                    continue
                self._requested.add(key)
                tokens = estimate_tokens(sub)
                self._tokens[key] = tokens
                self._counters.pre_stop_tokens += tokens
                self._counters.queued_tokens += tokens
                self._counters.queued += 1
                self._queued += 1
                child = _Job(sub, job.ordinal, tokens, split_retry=True)
                self._jobs[sub] = child
                pending.append(child)
        for child in pending:
            self._queue.put(child)
        return bool(pending)

    def cancel(self) -> None:
        """Abandon all work. Safe to call twice, and after finalize."""
        with self._lock:
            self._cancelled = True
            # No fail_reason here: finalize owns the one failure reason and
            # ``fallback=cancelled`` already describes an explicit abandon.
        self._cancel.set()
        self._queue.put(None)
        thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=2.0)
        self._thread = None

    # ── observation ──────────────────────────────────────────────────────────
    def _key_for(self, protected_chunk: str) -> str:
        # The marker list IS the protected-span configuration of this chunk;
        # reading it off the text avoids re-running the protector on every
        # key computation.
        markers = ",".join(_MARKER_RE.findall(protected_chunk))
        spans_digest = hashlib.sha256(markers.encode("utf-8")).hexdigest()
        return _source_key(
            protected_chunk,
            target=self._target,
            runtime_key=self._runtime_key,
            glossary=self._glossary,
            spans_digest=spans_digest,
        )

    def _protected(self, text: str) -> tuple[str, list[tuple[str, str]]]:
        if self._protect is None:
            return text, []
        return self._protect(text)

    def _lock_chunks(self, units: list[str], chunks: list[str]) -> None:
        """Remember the exact sentence units behind every emitted chunk."""
        index = 0
        for chunk in chunks:
            consumed = ""
            while index < len(units) and consumed != chunk:
                consumed += units[index]
                index += 1
            if consumed == chunk:
                self._locked_units.extend(units[:index])
                units = units[index:]
                index = 0

    def observe(self, snapshot_text: str, now: float | None = None) -> None:
        """Feed the full source text so far. Cheap and never blocking."""
        if not snapshot_text or self._cancelled or self._failed:
            return
        timestamp = self._clock() if now is None else now
        with self._lock:
            self._snapshot = snapshot_text
            protected, spans = self._protected(snapshot_text)
            units = split_units(protected)
            if len(units) < 2:
                # One sentence is the newest by definition; nothing to do.
                return
            stable: list[str] = []
            for index, unit in enumerate(units[:-1]):
                if not (_is_finished(unit) or index < len(units) - 2):
                    break
                first_seen = self._seen_at.get(unit)
                if first_seen is None:
                    self._seen_at[unit] = timestamp
                    break
                if timestamp - first_seen < self._stability_s:
                    break
                stable.append(unit)
            if not stable:
                return
            common = 0
            while (
                common < len(self._locked_units)
                and common < len(stable)
                and self._locked_units[common] == stable[common]
            ):
                common += 1
            if common < len(self._locked_units):
                # An earlier sentence was edited: abandon its stale lock so
                # the changed chunk is translated again, not spliced.
                self._locked_units = self._locked_units[:common]
            new_units = stable[common:]
            if not new_units:
                return
            chunks = pack_units(
                new_units,
                _effective_max_tokens(snapshot_text, self._target, self._max_tokens),
            )
            if not chunks:
                return
            # A greedy last chunk may still grow, but once a chunk is emitted
            # its units are locked (see _lock_chunks), so it is never packed
            # again with newer units. The minimum still avoids tiny requests.
            if len(chunks) > 1 and estimate_tokens(chunks[-1]) < self._min_tokens:
                chunks = chunks[:-1]
            elif len(chunks) == 1 and estimate_tokens(chunks[0]) < self._min_tokens:
                return
            emitted = list(chunks)
            pending: list[str] = []
            for chunk in chunks:
                key = self._key_for(chunk)
                if key in self._cache or key in self._requested:
                    continue
                self._requested.add(key)
                tokens = estimate_tokens(chunk)
                self._tokens[key] = tokens
                self._counters.pre_stop_tokens += tokens
                self._counters.queued_tokens += tokens
                self._counters.queued += 1
                pending.append(chunk)
            self._lock_chunks(new_units, emitted)
        if pending:
            self._ensure_worker()
            for chunk in pending:
                with self._lock:
                    self._queued += 1
                    key = self._key_for(chunk)
                    job = _Job(chunk, self._queued, self._tokens.get(key, estimate_tokens(chunk)))
                    self._jobs[chunk] = job
                self._queue.put(job)

    # ── stop ─────────────────────────────────────────────────────────────────
    def _reusable_prefix(self, final_protected: str) -> tuple[list[str], list[str]]:
        """Longest run of cached chunks that the final text starts with.

        Matching by SOURCE PREFIX, not by chunk index: the last speculative
        chunk is a prefix of the final chunk it will become, so an index match
        would reject work that is in fact still valid. Every accepted source
        must be byte-identical to the final text at that offset, which is what
        makes splicing safe.
        """
        matched: list[str] = []
        translations: list[str] = []
        offset = 0
        used: set[str] = set()
        while offset < len(final_protected):
            remaining = final_protected[offset:]
            best_key: str | None = None
            best_source = ""
            for key, source in self._sources.items():
                if key in used or key not in self._cache:
                    continue
                if not source or not remaining.startswith(source):
                    continue
                if len(source) > len(best_source):
                    best_key, best_source = key, source
            if best_key is None:
                break
            used.add(best_key)
            matched.append(best_source)
            translations.append(self._cache[best_key])
            offset += len(best_source)
        return matched, translations

    def _wait_for_inflight(self) -> float:
        """Wait only when finishing beats starting the same work again.

        Queued-but-not-started jobs are dropped immediately: the stop path can
        translate that text itself without paying for a cold queued request.
        A started job is waited for only when its estimated remaining
        generation time is cheaper than a fresh normal-path request. The hard
        cap is still INFLIGHT_WAIT_S.
        """
        started = self._clock()
        deadline = started + self._inflight_wait_s
        for job in list(self._jobs.values()):
            if job.done.is_set():
                continue
            if not job.started:
                job.dropped = True
                job.done.set()
                self._counters.discard_reasons["queued_dropped"] = (
                    self._counters.discard_reasons.get("queued_dropped", 0) + 1
                )
                continue
            remaining = max(0.0, job.remaining_s - max(0.0, self._clock() - job.started_at))
            fresh_cost = job.remaining_s + self._normal_overhead_s
            if not job.remaining_s or remaining > self._inflight_wait_s or remaining > fresh_cost:
                job.dropped = True
                self._cancel.set()
                self._counters.discard_reasons["cost"] = self._counters.discard_reasons.get("cost", 0) + 1
                break
            wait_for = min(remaining, max(0.0, deadline - self._clock()))
            if not job.done.wait(wait_for):
                self._cancel.set()
                self._counters.discard_reasons["timeout"] = self._counters.discard_reasons.get("timeout", 0) + 1
                break
        return max(0.0, self._clock() - started)

    def _account_discarded(self, final_protected: str) -> None:
        """Attribute source tokens to reuse or to a named discard reason."""
        matched, _translations = self._reusable_prefix(final_protected)
        matched_sources = set(matched)
        for key, source in self._sources.items():
            tokens = self._tokens.get(key, estimate_tokens(source))
            if source in matched_sources and key in self._cache:
                self._counters.reused_tokens += tokens
                continue
            job = self._jobs.get(source)
            if job is not None and job.failed:
                reason = "failed"
            elif job is not None and job.dropped:
                reason = "dropped"
            elif not final_protected.startswith(source):
                reason = "source_changed"
            elif any(cached.startswith(source) for cached in matched_sources):
                # The same sentence grew into a longer cached chunk; the old
                # source is still a prefix but its boundary moved.
                reason = "boundary_shift"
            else:
                reason = "source_changed"
            self._counters.discarded += 1
            self._counters.discarded_tokens += tokens
            self._counters.discard_reasons[reason] = self._counters.discard_reasons.get(reason, 0) + 1

    def finalize(self, final_text: str) -> IncrementalResult | None:
        """Reconcile against the authoritative final text, or ``None``.

        ``None`` means "use the normal path unchanged" — the engine had
        nothing to reuse, or anything at all looked inconsistent.
        """
        if self._cancelled:
            self._counters.fallback = "cancelled"
            return None
        # A failed chunk (or a dead runtime mid-dictation) no longer voids
        # the cache: the exact-match prefix below is still safe to reuse,
        # and everything from the first miss onward is the normal tail.
        protected, spans = self._protected(final_text)
        chunks = pack_units(
            split_units(protected),
            _effective_max_tokens(final_text, self._target, self._max_tokens),
        )
        if not chunks:
            return None
        # Wait BEFORE looking at the cache: a chunk that is still in flight has
        # no entry yet, and bailing here would throw away work that is about to
        # land inside the budget.
        self._counters.queued_at_stop = sum(
            1 for job in self._jobs.values() if not job.started and not job.done.is_set()
        )
        self._counters.inflight_at_stop = sum(
            1 for job in self._jobs.values() if job.started and not job.done.is_set()
        )
        waited = self._wait_for_inflight()
        self._counters.stop_wait_s = waited
        self._account_discarded(protected)
        if not self._cache:
            self._counters.fallback = "failed" if self._speculation_failed else "no-cache"
            return None
        matched, translations = self._reusable_prefix(protected)
        if not matched:
            self._counters.fallback = "failed" if self._speculation_failed else "no-prefix"
            return None
        prefix_source = "".join(matched)
        if not protected.startswith(prefix_source):
            # Should be impossible; treat it as an inconsistency, not a guess.
            self._counters.fallback = "prefix-mismatch"
            return None
        tail = protected[len(prefix_source) :]
        prefix_translation = join_translations(matched, translations)
        self._counters.reused = len(matched)
        self._counters.translated_at_stop = 0
        return IncrementalResult(
            prefix_source=prefix_source,
            prefix_translation=prefix_translation,
            tail_source=tail,
        )

    def no_chunk_reason(self, final_text: str) -> str:
        """Fixed-vocabulary reason when this dictation produced nothing to reuse.

        Returns ``""`` when the engine was active and had work — a cache miss
        is not an inert dictation and already has its own ``fallback=`` value.
        """
        if self._cancelled:
            return "cancelled"
        if self._counters.chunks:
            return ""
        if self._speculation_failed or self._failed:
            return "failed"
        return "single_sentence" if len(split_units(final_text)) <= 1 else "no_stable_sentences"

    def tail_join_separator(self, prefix_source: str, tail_source: str) -> str:
        """The exact whitespace between the reused prefix and the tail."""
        return boundary_separator(prefix_source, tail_source)

    # ── reporting ────────────────────────────────────────────────────────────
    def log_start(self, reason: str = "enabled") -> None:
        if self._started_logged:
            return
        self._started_logged = True
        # Field names stay short: the log redactor masks any bare 20+ char
        # word= token (round 12p), so a long name would print as ***=.
        log.info("[TRANSLATE] incremental %s (path=%s, stability=%.0fs)", reason, self._path, self._stability_s)

    def log_summary(self) -> None:
        c = self._counters
        log.info(
            "[TRANSLATE] incremental done: chunks=%d reused=%d translated_at_stop=%d "
            "pre_stop_tokens=%d queued=%d discarded=%d reused_tokens=%d discarded_tokens=%d "
            "qdepth=%d inflight=%d stop_wait_s=%.1f fallback=%s fail_reason=%s fail_chunk=%d",
            c.chunks,
            c.reused,
            c.translated_at_stop,
            c.pre_stop_tokens,
            c.queued,
            c.discarded,
            c.reused_tokens,
            c.discarded_tokens,
            c.queued_at_stop,
            c.inflight_at_stop,
            c.stop_wait_s,
            c.fallback,
            c.fail_reason,
            c.fail_chunk,
        )

    def counters(self) -> _Counters:
        return self._counters


def inert_engine(reason: str, *, path: str = "plugin") -> IncrementalTranslationEngine:
    """An engine that does nothing, used to log the ONE reason it is inert."""
    engine = IncrementalTranslationEngine(
        translate_fn=lambda _text, _cancel: "",
        target="",
        runtime_key="",
        path=path,
    )
    engine.log_start(f"off: {reason}")
    return engine
