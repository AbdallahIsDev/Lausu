"""Digit guard: numeric mentions must survive, word<->digit renderings may."""

from __future__ import annotations

import threading
import time
from typing import Any

import pytest
from voice_typer.server.translation import incremental as inc, service as svc
from voice_typer.server.translation.chunking import estimate_tokens


@pytest.fixture
def service() -> Any:
    instance = object.__new__(svc.TranslationService)
    instance.glossary = ""
    instance._runtime = None
    instance._lock = svc.threading.RLock()
    instance._inflight_cv = svc.threading.Condition()
    instance._inflight = 0
    instance._stopping = False
    instance._metrics_lock = svc.threading.Lock()
    instance.last_chunk_prompt_tokens = 0
    instance.last_chunk_generated_tokens = 0
    instance.last_chunk_retries = 0
    instance.last_gen_tok_s = None
    return instance


def _patch_complete(monkeypatch: pytest.MonkeyPatch, answer: str) -> None:
    def _complete(
        _self: Any,
        _prompt: str,
        *,
        cancel_event: Any = None,
        metrics: Any,
        group: str,
    ) -> Any:
        metrics.prompt_tokens = 10
        metrics.generated_tokens = 2
        return answer

    monkeypatch.setattr(svc.TranslationService, "_complete", _complete)


@pytest.mark.parametrize(
    ("source", "answer"),
    [
        ("model V14 runs", "model V7 runs"),
        ("was 14 seconds", "was 7 seconds"),
        ("model V14 runs", "model runs"),
        ("model V14 runs", "model V15 runs"),
        ("plain text here", "plain 5 text here"),
        ("two models", "two 3 models"),
        ("version fourteen runs", "version 7 runs"),
        ("release v2.5 now", "release v2.7 now"),
        ("release v2.5 now", "release two point five now"),
        ("at 02:20 daily", "at 02:30 daily"),
        ("at 02:20 daily", "at two twenty daily"),
        ("call 1234567 now", "call 1234568 now"),
        ("call 1234567 now", "call one two three four five six seven now"),
    ],
)
def test_digits_match_rejects_changed_dropped_or_invented(source: str, answer: str) -> None:
    assert svc._digits_match(source, answer) is False


@pytest.mark.parametrize(
    ("source", "answer"),
    [
        ("I have 2 books", "I have two books"),
        ("I have two books", "I have 2 books"),
        ("عندي اتنين كتب", "I have 2 books"),
        ("عندي 2 كتب", "I have two books"),
        ("a two-minute dictation", "dictation مدته دقيقتين"),
        ("dictation مدته دقيقتين", "a 2-minute dictation"),
        ("mix بين اللغتين", "mix of both languages"),
        ("the first model", "the 1st model"),
        ("model 2nd edition", "الطبعة الثانية"),
        ("الأول", "first"),
        ("he has 14 books", "عنده ١٤ كتاب"),
        ("عنده ١٤ كتاب", "he has 14 books"),
        ("عنده 14 كتاب", "he has ١٤ books"),
        ("release v2.5 now", "release v2.5 now"),
        ("value 2.5 units", "value 2.5 units"),
        ("at 02:20 daily", "at 02:20 daily"),
        ("growth 50% yearly", "growth fifty percent yearly"),
        ("نمو خمسة بالمئة", "growth 5%"),
        ("call 1234567 now", "call 1234567 now"),
        ("about 1,000 users", "about 1000 users"),
        ("about 1000 users", "about one thousand users"),
        ("about twenty three users", "about 23 users"),
        ("حوالي ثلاثة وعشرون مستخدم", "about 23 users"),
        ("حجم ستاشر bit", "16-bit size"),
        ("model V14 runs", "model fourteen runs"),
    ],
)
def test_digits_match_accepts_faithful_conversions(source: str, answer: str) -> None:
    assert svc._digits_match(source, answer) is True


def test_translate_chunk_accepts_word_to_digit_conversion(monkeypatch: pytest.MonkeyPatch, service: Any) -> None:
    _patch_complete(monkeypatch, "I have 2 books")

    answer = service.translate_chunk("عندي اتنين كتب", "en")

    assert answer == "I have 2 books"


def test_translate_chunk_rejects_changed_unprotected_digit(
    monkeypatch: pytest.MonkeyPatch, service: Any
) -> None:
    _patch_complete(monkeypatch, "model V7 runs fast today okay")

    with pytest.raises(svc.TranslationError, match="digit guard failed"):
        service.translate_chunk("model V14 runs fast today ok", "en")


def test_translate_chunk_rejects_dropped_unprotected_digit(
    monkeypatch: pytest.MonkeyPatch, service: Any
) -> None:
    _patch_complete(monkeypatch, "model runs fast today okay")

    with pytest.raises(svc.TranslationError, match="digit guard failed"):
        service.translate_chunk("model V14 runs fast today ok", "en")


def test_translate_chunk_accepts_arabic_indic_digits_via_marker(
    monkeypatch: pytest.MonkeyPatch, service: Any
) -> None:
    _patch_complete(monkeypatch, "he has \u27e6VT0\u27e7 books")

    answer = service.translate_chunk("عنده ١٤ كتاب", "en")

    assert "١٤" in answer


def test_translate_chunk_plausibility_rejection_unchanged(monkeypatch: pytest.MonkeyPatch, service: Any) -> None:
    _patch_complete(monkeypatch, "bracketed markers ⟦VT0⟧ ⟦VT1⟧")

    with pytest.raises(svc.TranslationError, match="implausible model output kind=phrase"):
        service.translate_chunk("source sentence", "en")


class _Clock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def _settle(engine: Any, clock: _Clock, *snapshots: str) -> None:
    for snapshot in snapshots:
        engine.observe(snapshot, now=clock.now)
        clock.advance(0.1)


def _wait_until(predicate: Any, timeout: float = 5.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return predicate()


def test_true_digit_rejection_stops_speculation_and_keeps_prefix(
    monkeypatch: pytest.MonkeyPatch, service: Any
) -> None:
    good = "Good " + ("word " * 20) + ". "
    bad = "Bad V14 " + ("word " * 20) + ". "
    later = "Later " + ("word " * 20) + ". "
    calls: list[str] = []
    lock = threading.Lock()

    def _complete(
        _self: Any,
        prompt: str,
        *,
        cancel_event: Any = None,
        metrics: Any,
        group: str,
    ) -> Any:
        metrics.prompt_tokens = 10
        metrics.generated_tokens = 2
        if "V14" in prompt:
            return "Bad V7 " + ("word " * 20) + "."
        return "T:" + good.strip()

    monkeypatch.setattr(svc.TranslationService, "_complete", _complete)

    def translate_fn(text: str, cancel_event: threading.Event) -> str:
        with lock:
            calls.append(text)
        return service.translate_chunk(text, "en", cancel_event=cancel_event)

    clock = _Clock()
    engine = inc.IncrementalTranslationEngine(
        translate_fn=translate_fn,
        target="en",
        runtime_key="model:gpu",
        stability_s=0.0,
        clock=clock,
        min_chunk_tokens=1,
        max_chunk_tokens=estimate_tokens(bad),
        inflight_wait_s=0.2,
    )
    try:
        first_text = good + bad + "Tail still"
        _settle(engine, clock, *([first_text] * 4))
        assert _wait_until(lambda: engine._failed is True)
        calls_at_stop = list(calls)
        assert calls_at_stop == [good, bad]

        final = good + bad + later + "Tail still growing"
        _settle(engine, clock, *([final] * 4))
        time.sleep(0.05)
        result = engine.finalize(final)

        assert calls == calls_at_stop
        assert engine.counters().fail_reason == "protected_span"
        assert result is not None
        assert result.prefix_source == good
        assert result.tail_source.startswith(bad)
    finally:
        engine.cancel()


# --- 13o hardening: ambiguous/value-1 words need a number-context cue ---

def test_invented_digit_not_covered_by_time_noun_second() -> None:
    # Source "ثانية" is the time noun ("a second"), not the number 2: an
    # invented digit 2 in the answer must still reject.
    assert svc._digits_match("استنى ثانية واحدة", "wait 2 seconds") is False


def test_dropped_digit_not_covered_by_pronoun_one() -> None:
    assert svc._digits_match("عندي 1 كتاب", "I have one of the books") is False


def test_unit_cue_covers_digit_conversion() -> None:
    assert svc._digits_match("14 ثانية", "14 seconds") is True
    assert svc._digits_match("14 seconds", "7 seconds") is False


def test_dual_and_dialect_two_cover_digit() -> None:
    assert svc._digits_match("دقيقتين", "2 minutes") is True
    assert svc._digits_match("عندي اتنين كتب", "I have 2 books") is True


def test_ordinal_without_any_digit_passes() -> None:
    assert svc._digits_match("أول حاجة", "first thing") is True
