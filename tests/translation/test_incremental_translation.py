"""Unit tests for the incremental ("live") translation engine.

The clock and the translate function are injected, so every test is
deterministic and replayable — the same shape the owner's next round needs to
replay saved originals at a realistic pace.
"""

from __future__ import annotations

import threading
import time

import pytest
from voice_typer.server.translation import incremental as inc


class FakeClock:
    def __init__(self, start: float = 100.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class Recorder:
    """Translate function that records what it was asked to translate."""

    def __init__(self, mapping: dict[str, str] | None = None, *, delay: float = 0.0) -> None:
        self.calls: list[str] = []
        self.mapping = mapping or {}
        self.delay = delay
        self.lock = threading.Lock()
        self.started = threading.Event()
        self.fail = False

    def __call__(self, text: str, cancel_event: threading.Event) -> str:
        with self.lock:
            self.calls.append(text)
        self.started.set()
        if self.delay:
            cancel_event.wait(self.delay)
        if self.fail:
            raise RuntimeError("chunk failed")
        return self.mapping.get(text, "T:" + text)


_CREATED: list[inc.IncrementalTranslationEngine] = []


@pytest.fixture(autouse=True)
def _cancel_engines():
    """Every engine this module builds is cancelled, even after a failure."""
    yield
    while _CREATED:
        _CREATED.pop().cancel()


def _engine(translate=None, *, clock=None, **kwargs):
    clock = clock or FakeClock()
    fn = translate or Recorder()
    defaults = dict(
        translate_fn=fn,
        target="en",
        runtime_key="model:gpu",
        stability_s=0.0,
        clock=clock,
        min_chunk_tokens=1,
        max_chunk_tokens=512,
        inflight_wait_s=0.2,
    )
    defaults.update(kwargs)
    engine = inc.IncrementalTranslationEngine(**defaults)
    _CREATED.append(engine)
    return engine, fn, clock


def _wait_for_calls(fn: Recorder, count: int, timeout: float = 2.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        with fn.lock:
            if len(fn.calls) >= count:
                return
        time.sleep(0.01)


def _settle(engine, clock, *snapshots: str) -> None:
    """Observe the same shape repeatedly so each sentence clears the timer.

    A sentence becomes stable only after it has been seen twice (the first
    sighting starts its clock), so a test that wants two stable sentences
    feeds three snapshots.
    """
    for snapshot in snapshots:
        engine.observe(snapshot, now=clock.now)
        clock.advance(0.1)


# ── sentence units and packing ───────────────────────────────────────────────
def test_split_units_round_trips_and_keeps_separators():
    text = "First sentence.  Second one!\nThird?  "
    units = inc.split_units(text)
    assert "".join(units) == text
    assert units[0] == "First sentence.  "


def test_pack_units_never_cuts_a_sentence_and_stops_at_an_oversize_one():
    units = ["A" * 40 + ". ", "B" * 40 + ". ", "C" * 4000 + ". ", "D" * 10 + ". "]
    chunks = inc.pack_units(units, max_tokens=60)
    assert all("C" * 4000 not in chunk for chunk in chunks)
    assert "".join(chunks) == "".join(units[:2])


def test_pack_units_is_prefix_stable():
    """A prefix packs to a PREFIX of the whole text's first chunk.

    The last speculative chunk is always a prefix of the final chunk it later
    becomes, which is exactly why the stop path matches by source prefix
    instead of by chunk index.
    """
    units = ["One short sentence. ", "Another short one. ", "A third one here. "]
    short = inc.pack_units(units[:2], max_tokens=512)
    whole = inc.pack_units(units, max_tokens=512)
    assert len(short) == 1 and len(whole) == 1
    assert whole[0].startswith(short[0])


# ── observation rules ────────────────────────────────────────────────────────
def test_newest_sentence_is_never_translated():
    engine, fn, _clock = _engine()
    engine.observe("Only one sentence so far.")
    time.sleep(0.05)
    assert fn.calls == []
    engine.cancel()


def test_stable_sentence_is_translated_once():
    engine, fn, clock = _engine(min_chunk_tokens=1)
    units = [("word " * 100).strip() + f" {index}. " for index in range(6)]
    engine.observe("".join(units[:5]), now=clock.now)
    clock.advance(0.1)
    engine.observe("".join(units), now=clock.now)
    _wait_for_calls(fn, 1)
    # Emitted units are locked; the later snapshot cannot re-pack them.
    assert fn.calls and "".join(units).startswith("".join(fn.calls))
    engine.cancel()


def test_stability_timer_resets_on_any_edit():
    clock = FakeClock()
    engine, fn, _ = _engine(clock=clock, stability_s=5.0)
    engine.observe("Alpha sentence. Beta tail", now=clock.now)
    clock.advance(4.0)
    # Same first sentence, still not stable enough.
    engine.observe("Alpha sentence. Beta tail grows", now=clock.now)
    clock.advance(4.0)
    assert fn.calls == []
    # A rewrite of the first sentence restarts its own timer.
    engine.observe("Alpha sentence edited. Beta tail grows", now=clock.now)
    clock.advance(4.0)
    assert fn.calls == []
    clock.advance(1.5)
    engine.observe("Alpha sentence edited. Beta tail grows more", now=clock.now)
    _wait_for_calls(fn, 1)
    assert fn.calls == ["Alpha sentence edited. "]
    engine.cancel()


def test_minimum_chunk_size_suppresses_tiny_requests():
    engine, fn, clock = _engine(min_chunk_tokens=160)
    engine.observe("Short one. Another short. And a third", now=clock.now)
    clock.advance(0.1)
    engine.observe("Short one. Another short. And a third, growing", now=clock.now)
    time.sleep(0.05)
    assert fn.calls == []
    engine.cancel()


def test_oversize_sentence_stays_in_the_tail():
    big = ("word " * 400).strip() + ". "
    engine, fn, clock = _engine(max_chunk_tokens=100)
    engine.observe("Small first. " + big + "tail", now=clock.now)
    clock.advance(0.1)
    engine.observe("Small first. " + big + "tail grows", now=clock.now)
    _wait_for_calls(fn, 1)
    # Only the small leading sentence is speculated; the big one never is.
    assert fn.calls == ["Small first. "]
    result = engine.finalize("Small first. " + big + "tail grows")
    assert result is not None
    assert result.tail_source.startswith(big)
    engine.cancel()


def test_arabic_sentences_are_handled_without_cutting():
    # "This is a sentence. And another. The last one is still changing"
    text = (
        "\u0647\u0630\u0647 \u062c\u0645\u0644\u0629. "
        "\u0648\u0647\u0630\u0647 \u0623\u062e\u0631\u0649. "
        "\u0648\u0627\u0644\u062a\u0627\u0644\u064a\u0629 \u0645\u0627 \u0632\u0627\u0644\u062a"
    )
    engine, fn, clock = _engine()
    engine.observe(text, now=clock.now)
    clock.advance(0.1)
    engine.observe(text + " \u062a\u0643\u0628\u0631", now=clock.now)
    _wait_for_calls(fn, 1)
    assert fn.calls and fn.calls[0].endswith(". ")
    engine.cancel()


# ── cache behaviour ──────────────────────────────────────────────────────────
def test_cache_key_changes_with_target_runtime_and_glossary():
    a = inc._source_key("chunk", target="en", runtime_key="m:gpu", glossary="", spans_digest="x")
    b = inc._source_key("chunk", target="fr", runtime_key="m:gpu", glossary="", spans_digest="x")
    c = inc._source_key("chunk", target="en", runtime_key="m:cpu", glossary="", spans_digest="x")
    d = inc._source_key("chunk", target="en", runtime_key="m:gpu", glossary="term", spans_digest="x")
    assert len({a, b, c, d}) == 4


def test_changed_glossary_invalidates_the_cache():
    """Same source text, different glossary => a different key => no reuse."""
    clock = FakeClock()
    recorder = Recorder()
    engine, _fn, _ = _engine(recorder, clock=clock, glossary="")
    engine.observe("Alpha sentence. Beta tail", now=clock.now)
    clock.advance(0.1)
    engine.observe("Alpha sentence. Beta tail grows", now=clock.now)
    _wait_for_calls(recorder, 1)
    assert engine.finalize("Alpha sentence. Beta tail grows") is not None

    other, _fn2, clock2 = _engine(Recorder(), clock=clock, glossary="brand => Brand")
    other.observe("Alpha sentence. Beta tail", now=clock2.now)
    clock2.advance(0.1)
    other.observe("Alpha sentence. Beta tail grows", now=clock2.now)
    # The per-dictation cache is not shared, so the observable guarantee is
    # that the same source under a different glossary has a different key: a
    # cached translation can never be carried across a configuration change.
    assert engine._key_for("Alpha sentence. ") != other._key_for("Alpha sentence. ")
    engine.cancel()
    other.cancel()


# ── stop reconciliation ──────────────────────────────────────────────────────
def test_finalize_reuses_the_unchanged_prefix_and_returns_the_tail():
    engine, fn, clock = _engine()
    _settle(engine, clock, "First sentence. Second sentence. Tail still", "First sentence. Second sentence. Tail still")
    _settle(engine, clock, "First sentence. Second sentence. Tail still growing")
    _wait_for_calls(fn, 1)
    final = "First sentence. Second sentence. Tail still growing"
    result = engine.finalize(final)
    assert result is not None
    assert result.prefix_source == "First sentence. Second sentence. "
    assert result.tail_source == "Tail still growing"
    assert result.prefix_translation == "T:First sentence.  T:Second sentence. "
    engine.cancel()


def test_finalize_returns_none_when_nothing_matches():
    engine, fn, clock = _engine()
    engine.observe("First sentence. Second sentence. Tail", now=clock.now)
    clock.advance(0.1)
    engine.observe("First sentence. Second sentence. Tail grows", now=clock.now)
    _wait_for_calls(fn, 1)
    assert engine.finalize("Completely different text now") is None
    engine.cancel()


def test_late_edit_of_an_early_sentence_invalidates_from_that_chunk():
    engine, fn, clock = _engine(max_chunk_tokens=12)
    _settle(
        engine,
        clock,
        "One one one. Two two two. Three three three. Tail",
        "One one one. Two two two. Three three three. Tail",
        "One one one. Two two two. Three three three. Tail",
    )
    _wait_for_calls(fn, 2)
    assert len(fn.calls) >= 2
    # Rewrite the FIRST sentence: nothing may be reused.
    result = engine.finalize("Zero one one. Two two two. Three three three. Tail grows")
    assert result is None or result.prefix_source == ""
    engine.cancel()


def test_finalize_keeps_exact_boundary_whitespace():
    engine, fn, clock = _engine()
    _settle(
        engine,
        clock,
        "First sentence.\n\nSecond sentence. Tail",
        "First sentence.\n\nSecond sentence. Tail",
    )
    _settle(engine, clock, "First sentence.\n\nSecond sentence. Tail grows")
    _wait_for_calls(fn, 1)
    final = "First sentence.\n\nSecond sentence. Tail grows"
    result = engine.finalize(final)
    assert result is not None
    assert result.prefix_source + result.tail_source == final
    # The paragraph break sits INSIDE the reused prefix; the join to the tail
    # is the single space the user actually typed.
    assert "\n\n" in result.prefix_source
    sep = engine.tail_join_separator(result.prefix_source, result.tail_source)
    assert sep == " "
    engine.cancel()


def test_in_flight_chunk_is_waited_for_then_reused():
    clock = FakeClock()
    recorder = Recorder(delay=0.05)
    engine, _fn, _ = _engine(
        recorder, clock=clock, inflight_wait_s=2.0, remaining_s_fn=lambda _text: 0.3
    )
    _settle(
        engine,
        clock,
        "First sentence. Second sentence. Tail",
        "First sentence. Second sentence. Tail",
    )
    engine.observe("First sentence. Second sentence. Tail grows", now=clock.now)
    recorder.started.wait(1.0)
    result = engine.finalize("First sentence. Second sentence. Tail grows")
    assert result is not None
    assert result.prefix_translation.startswith("T:")
    engine.cancel()


def test_slow_chunk_is_abandoned_after_the_bounded_wait():
    clock = FakeClock()
    recorder = Recorder(delay=5.0)
    engine, _fn, _ = _engine(recorder, clock=clock, inflight_wait_s=0.1)
    _settle(
        engine,
        clock,
        "First sentence. Second sentence. Tail",
        "First sentence. Second sentence. Tail",
    )
    engine.observe("First sentence. Second sentence. Tail grows", now=clock.now)
    recorder.started.wait(1.0)
    result = engine.finalize("First sentence. Second sentence. Tail grows")
    assert result is None
    engine.cancel()


def test_chunk_failure_makes_finalize_fall_back():
    recorder = Recorder()
    recorder.fail = True
    engine, _fn, clock = _engine(recorder)
    engine.observe("First sentence. Second sentence. Tail", now=clock.now)
    clock.advance(0.1)
    engine.observe("First sentence. Second sentence. Tail grows", now=clock.now)
    _wait_for_calls(recorder, 1)
    assert engine.finalize("First sentence. Second sentence. Tail grows") is None
    engine.cancel()


def _wait_until(predicate, timeout: float = 3.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return predicate()


def test_failed_chunk_is_retried_once_smaller_and_prefix_is_reused():
    # Three ~20-token sentences: the 45-token floor suppresses the first
    # two sightings' packs, so all three stable sentences emit as ONE chunk.
    s1 = "Alpha " + ("word " * 20) + ". "
    s2 = "Beta " + ("word " * 20) + ". "
    s3 = "Gamma " + ("word " * 20) + ". "
    whole = s1 + s2 + s3
    calls: list[str] = []
    lock = threading.Lock()

    def flaky(text: str, cancel_event: threading.Event) -> str:
        with lock:
            calls.append(text)
        if text == whole:
            raise RuntimeError("whole chunk rejected by the model")
        return "T:" + text

    engine, _fn, clock = _engine(flaky, min_chunk_tokens=45, max_chunk_tokens=512)
    final = whole + "Tail still growing"
    _settle(engine, clock, final, final, final, final)
    assert _wait_until(lambda: engine.counters().chunks >= 3)
    result = engine.finalize(final)
    assert result is not None
    assert result.prefix_source == whole
    assert "Gamma" in result.prefix_translation
    # Exactly one smaller retry: whole chunk, then its three pieces, no more.
    assert calls[0] == whole
    assert sorted(calls[1:]) == sorted([s1, s2, s3])
    assert engine.counters().fail_reason == "unknown"
    engine.cancel()


def test_speculation_stops_after_the_first_region_final_failure():
    """Replaces test_later_chunks_continue_after_the_first_region_fails.

    Old behavior kept speculating after a chunk failure and spent requests
    on later chunks whose translations could never be spliced behind the
    failed region. New justified behavior: a region's final failure (here
    an unsplittable single-sentence chunk, so no split retry exists) stops
    ALL further speculation; the failed region stays in the normal tail.
    """
    calls: list[str] = []
    lock = threading.Lock()

    def fail_early(text: str, cancel_event: threading.Event) -> str:
        with lock:
            calls.append(text)
        if text.startswith(("One", "Two", "Three")):
            raise RuntimeError("early region rejected")
        return "T:" + text

    engine, _fn, clock = _engine(fail_early, max_chunk_tokens=12)
    final = "One one one. Two two two. Three three three. Four four four. Five five five. Tail"
    _settle(engine, clock, *([final] * 8))
    assert _wait_until(lambda: engine._failed is True)
    calls_at_stop = list(calls)
    result = engine.finalize(final)
    # The failed region is first, so nothing can be spliced: normal tail.
    assert result is None
    assert engine.counters().fail_reason == "unknown"
    # Zero requests after the final failure was reached.
    assert calls == calls_at_stop
    engine.cancel()


def test_zero_requests_after_final_failure_and_prefix_stays_reusable():
    calls: list[str] = []
    lock = threading.Lock()

    def fail_middle(text: str, cancel_event: threading.Event) -> str:
        with lock:
            calls.append(text)
        if text.startswith("Bad"):
            raise RuntimeError("middle region rejected")
        return "T:" + text

    good = "Good " + ("word " * 20) + ". "
    bad = "Bad " + ("word " * 20) + ". "
    later = "Later " + ("word " * 20) + ". "
    # Exactly one sentence per chunk, so the failure is paced after Good.
    one_each = inc.estimate_tokens(good)
    engine, _fn, clock = _engine(fail_middle, max_chunk_tokens=one_each)
    first_text = good + bad + "Tail still"
    _settle(engine, clock, *([first_text] * 4))
    # Good succeeds, then Bad (unsplittable: one sentence) fails final.
    assert _wait_until(lambda: engine._failed is True)
    calls_at_stop = list(calls)
    assert calls_at_stop == [good, bad]
    final = good + bad + later + "Tail still growing"
    # Further sightings emit nothing once speculation has stopped.
    _settle(engine, clock, *([final] * 4))
    time.sleep(0.05)
    result = engine.finalize(final)
    assert calls == calls_at_stop
    assert not any(call.startswith("Later") for call in calls)
    # The good prefix before the failed region is still reusable; the
    # failed region and everything after it form the normal tail.
    assert result is not None
    assert result.prefix_source == good
    assert result.tail_source.startswith(bad)
    engine.cancel()


def test_cancel_leaves_no_thread_and_blocks_further_work():
    engine, fn, clock = _engine()
    _settle(
        engine,
        clock,
        "First sentence. Second sentence. Tail",
        "First sentence. Second sentence. Tail",
    )
    engine.observe("First sentence. Second sentence. Tail grows", now=clock.now)
    _wait_for_calls(fn, 1)
    engine.cancel()
    threads = [t for t in threading.enumerate() if t.name == "IncrementalTranslation"]
    assert threads == []
    engine.observe("First sentence. Second sentence. Tail grows more", now=clock.now)
    assert engine.finalize("First sentence. Second sentence. Tail grows more") is None


def test_engine_reports_counters_without_text():
    engine, fn, clock = _engine()
    _settle(
        engine,
        clock,
        "First sentence. Second sentence. Tail",
        "First sentence. Second sentence. Tail",
    )
    engine.observe("First sentence. Second sentence. Tail grows", now=clock.now)
    _wait_for_calls(fn, 1)
    engine.finalize("First sentence. Second sentence. Tail grows")
    counters = engine.counters()
    # Each stable sentence is locked once emitted; both are legitimate chunks.
    assert counters.chunks >= 1
    assert counters.reused == counters.chunks
    assert counters.pre_stop_tokens > 0
    engine.cancel()


# ── protected spans ──────────────────────────────────────────────────────────
def test_protected_spans_restore_across_chunks_and_at_the_join():
    from voice_typer.server.translation.preservation import protect_spans, restore_spans

    fn = Recorder()
    source_spans: list[tuple[str, str]] = []

    def service_like(text: str, cancel_event: threading.Event) -> str:
        # Mirror TranslationService.translate_chunk: the chunk goes out with
        # markers and comes back restored with the source's span map.
        fn.calls.append(text)
        return restore_spans("T:" + text, list(source_spans))

    engine, _unused, clock = _engine(service_like, protect=protect_spans, restore=restore_spans)
    source = "Visit https://example.com/a-b for details. Then read the second line. Tail"
    source_spans[:] = protect_spans(source)[1]
    _settle(engine, clock, source, source)
    engine.observe(source + " grows", now=clock.now)
    _wait_for_calls(fn, 1)
    assert "\u27e6VT" in fn.calls[0]  # marker went out, not the URL
    result = engine.finalize(source + " grows")
    assert result is not None
    assert "https://example.com/a-b" in result.prefix_translation
    assert "\u27e6VT" not in result.prefix_translation
    engine.cancel()


def test_marker_digest_is_part_of_the_cache_key():
    """Two chunks that differ only in their markers must not share a key."""
    engine, _fn, _clock = _engine()
    plain = engine._key_for("no markers here")
    marked = engine._key_for("no \u27e6VT0\u27e7 markers here")
    assert plain != marked
    engine.cancel()


# ── inert cases ──────────────────────────────────────────────────────────────
def test_inert_engine_never_requests():
    engine = inc.inert_engine("setting off")
    engine.observe("First sentence. Second sentence.")
    assert engine.finalize("First sentence. Second sentence.") is None
    assert engine.counters().chunks == 0


# ── round 13b: real punctuation shapes ────────────────────────────────────────
def test_arabic_question_mark_and_latin_marks_split_sentences():
    text = (
        "\u0643\u064a\u0641 \u062d\u0627\u0644\u0643\u061f \u0627\u0644\u062c\u0648 \u062c\u0645\u064a\u0644. "
        "Last one! Ready? tail"
    )
    units = inc.split_units(text)
    assert "".join(units) == text
    assert len(units) >= 4
    assert units[0].rstrip().endswith("\u061f")


def test_arabic_comma_and_semicolon_are_not_sentence_boundaries():
    # Clause separators, not terminators: a chunk must never cut there.
    text = (
        "\u0648\u0642\u0641\u062a\u060c \u0648\u0646\u0638\u0631\u062a\u061b "
        "\u062b\u0645 \u0623\u0643\u0645\u0644\u062a. tail"
    )
    units = inc.split_units(text)
    assert "".join(units) == text
    assert units[0].count("\u060c") == 1 and units[0].count("\u061b") == 1


def test_unpunctuated_text_is_one_unit_and_stays_inert():
    text = (
        "\u0647\u0630\u0647 \u062c\u0645\u0644\u0629 \u0628\u0644\u0627 "
        "\u0639\u0644\u0627\u0645\u0629 \u0648\u0642\u0641 \u064a\u062a\u063a\u064a\u0631"
    )
    clock = FakeClock()
    engine, fn, _ = _engine(clock=clock)
    engine.observe(text, now=clock.now)
    clock.advance(10.0)
    engine.observe(text, now=clock.now)
    assert inc.split_units(text) == [text]
    assert fn.calls == []
    assert engine.finalize(text) is None
    assert engine.no_chunk_reason(text) == "single_sentence"


# ── round 13f: growing text must not reprice already-emitted chunks ──────────
def test_emitted_chunks_stay_byte_identical_as_sentences_grow():
    units = [("word " * 100).strip() + f" {index}. " for index in range(16)]
    engine, fn, clock = _engine(min_chunk_tokens=1, max_chunk_tokens=512)
    for count in range(2, len(units) + 1):
        engine.observe("".join(units[:count]), now=clock.now)
        clock.advance(0.1)
    if engine._thread is not None:
        engine._thread.join(timeout=2.0)
    # Every emitted chunk is a byte-identical run of sentence units; growth
    # may add a new locked chunk but never rewrites an earlier one.
    assert fn.calls
    assert len(set(fn.calls)) == len(fn.calls)
    assert "".join(units).startswith("".join(fn.calls))
    engine.cancel()


# ── round 13f: cost-aware stop wait ──────────────────────────────────────────
def test_wait_uses_started_chunk_when_remaining_is_cheap():
    engine, _fn, clock = _engine(inflight_wait_s=5.0, remaining_s_fn=lambda _text: 0.4)
    job = inc._Job("stable chunk", 1, 10)
    job.started = True
    job.started_at = clock.now
    job.remaining_s = 0.4
    engine._jobs[job.source] = job

    def finish() -> None:
        time.sleep(0.02)  # let wait() start before the fake clock advances
        clock.advance(0.25)
        job.done.set()

    worker = threading.Thread(target=finish)
    worker.start()
    waited = engine._wait_for_inflight()
    worker.join(timeout=1.0)

    assert waited == 0.25
    assert not job.dropped


def test_wait_cancels_started_chunk_when_remaining_is_expensive():
    engine, _fn, _clock = _engine(inflight_wait_s=5.0, remaining_s_fn=lambda _text: 9.0)
    job = inc._Job("slow chunk", 1, 10)
    job.started = True
    job.started_at = engine._clock()
    job.remaining_s = 9.0
    engine._jobs[job.source] = job

    waited = engine._wait_for_inflight()

    assert waited == 0.0
    assert job.dropped
    assert engine._cancel.is_set()


def test_wait_drops_queued_chunk_without_waiting():
    engine, _fn, _clock = _engine(inflight_wait_s=5.0)
    job = inc._Job("queued chunk", 1, 10)
    engine._jobs[job.source] = job

    waited = engine._wait_for_inflight()

    assert waited == 0.0
    assert job.dropped
    assert not engine._cancel.is_set()


def test_product_min_is_512_and_default_max_uses_output_budget():
    from voice_typer.server.translation.chunking import (
        SAFE_INPUT_TOKENS,
        output_input_token_budget,
    )

    text = "alpha beta gamma delta " * 200
    expected = max(
        inc.MIN_CHUNK_TOKENS,
        min(SAFE_INPUT_TOKENS, output_input_token_budget(text, "en")),
    )

    assert inc.MIN_CHUNK_TOKENS == 512
    assert inc._effective_max_tokens(text, "en", None) == expected
    assert inc._effective_max_tokens(text, "en", 321) == 321
