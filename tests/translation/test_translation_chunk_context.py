"""Dev-only 13g chunk context stays inside the single request boundary."""

from __future__ import annotations

from typing import Any

import pytest
from voice_typer.server.translation import incremental, service as svc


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
    return instance


def _patch_complete(monkeypatch: pytest.MonkeyPatch, prompts: list[str], answer: str = "answer") -> None:
    def _complete(
        _self: Any,
        prompt: str,
        *,
        cancel_event: Any = None,
        metrics: Any,
        group: str,
    ) -> Any:
        prompts.append(prompt)
        metrics.prompt_tokens = 10
        metrics.generated_tokens = 2
        return answer

    monkeypatch.setattr(svc.TranslationService, "_complete", _complete)


def test_translate_chunk_builds_context_only_at_request_boundary(
    monkeypatch: pytest.MonkeyPatch, service: Any
) -> None:
    prompts: list[str] = []
    _patch_complete(monkeypatch, prompts)

    answer = service.translate_chunk(
        "source sentence",
        "en",
        context_source="previous source",
        context_translation="previous answer",
    )

    assert answer == "answer"
    assert len(prompts) == 1
    assert prompts[0].startswith("Previous segment context (context only, do not translate or repeat):")
    assert "previous source" in prompts[0]
    assert "previous answer" in prompts[0]
    assert "source sentence" in prompts[0]
    assert service.last_chunk_generated_tokens == 2


def test_chunk_retry_count_is_exposed(monkeypatch: pytest.MonkeyPatch, service: Any) -> None:
    calls = 0

    def _complete(
        _self: Any,
        _prompt: str,
        *,
        cancel_event: Any = None,
        metrics: Any,
        group: str,
    ) -> Any:
        nonlocal calls
        calls += 1
        metrics.prompt_tokens = 10
        metrics.generated_tokens = 2
        return "copied epsilon zeta" if calls == 1 else "answer"

    monkeypatch.setattr(svc.TranslationService, "_complete", _complete)

    # Splittable source: the echo on the whole chunk retries as real
    # subgroups (an identical resend would deterministically echo again).
    service.translate_chunk(
        "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu. " * 4,
        "en",
        context_source="alpha beta gamma delta epsilon zeta",
    )

    assert calls == 3  # whole chunk echoes, two subgroups answer cleanly
    assert service.last_chunk_retries == 1


def test_failed_chunk_retry_count_is_exposed(monkeypatch: pytest.MonkeyPatch, service: Any) -> None:
    calls = 0

    def _complete(
        _self: Any,
        _prompt: str,
        *,
        cancel_event: Any = None,
        metrics: Any,
        group: str,
    ) -> Any:
        nonlocal calls
        calls += 1
        metrics.prompt_tokens = 10
        metrics.generated_tokens = 2
        return "copied epsilon zeta"

    monkeypatch.setattr(svc.TranslationService, "_complete", _complete)

    with pytest.raises(svc.TranslationError):
        service.translate_chunk(
            "source sentence",
            "en",
            context_source="alpha beta gamma delta epsilon zeta",
        )

    # One real retry decision, zero identical resends: the tiny chunk
    # cannot split, so it fails instead of echoing three more times.
    assert calls == 1
    assert service.last_chunk_retries == 1


def test_translate_chunk_without_context_keeps_the_existing_prompt(
    monkeypatch: pytest.MonkeyPatch, service: Any
) -> None:
    prompts: list[str] = []
    _patch_complete(monkeypatch, prompts)

    service.translate_chunk("source sentence", "en")

    assert len(prompts) == 1
    assert "Previous segment context" not in prompts[0]


def test_translate_chunk_context_does_not_leak_protected_markers(
    monkeypatch: pytest.MonkeyPatch, service: Any
) -> None:
    prompts: list[str] = []
    _patch_complete(monkeypatch, prompts, answer="answer 0")

    service.translate_chunk(
        "source sentence \u27e6VT0\u27e7",
        "en",
        context_source="previous \u27e6VT0\u27e7 source",
        context_translation="previous \u27e6VT0\u27e7 answer",
    )

    assert "VT0" in prompts[0]  # current chunk marker note is still present
    context_part, _, _task_part = prompts[0].partition("Translate the following text into")
    assert "VT0" not in context_part


def test_same_marker_number_in_different_chunks_restores_different_originals(
    monkeypatch: pytest.MonkeyPatch, service: Any
) -> None:
    prompts: list[str] = []
    _patch_complete(monkeypatch, prompts, answer="\u27e6VT0\u27e7 seconds")

    first = service.translate_chunk("was 14 seconds", "en")
    second = service.translate_chunk("was 7 seconds", "en")

    assert "14 seconds" in first
    assert "7 seconds" in second
    assert "VT0" not in first and "VT0" not in second


def test_chunk_guard_rejects_missing_marker(monkeypatch: pytest.MonkeyPatch, service: Any) -> None:
    prompts: list[str] = []
    _patch_complete(monkeypatch, prompts, answer="fourteen seconds")

    with pytest.raises(svc.TranslationError, match="protected span guard failed") as exc:
        service.translate_chunk("was 14 seconds", "en")

    assert incremental._failure_reason(exc.value) == "protected_span"
    assert "protected_span" in incremental.FAIL_REASONS


def test_chunk_guard_rejects_damaged_marker(monkeypatch: pytest.MonkeyPatch, service: Any) -> None:
    prompts: list[str] = []
    _patch_complete(monkeypatch, prompts, answer="\u25cbVT0\u25cb seconds")

    with pytest.raises(svc.TranslationError, match="protected span guard failed"):
        service.translate_chunk("was 14 seconds", "en")


def test_chunk_guard_rejects_digit_mismatch(monkeypatch: pytest.MonkeyPatch, service: Any) -> None:
    prompts: list[str] = []
    _patch_complete(monkeypatch, prompts, answer="\u27e6VT0\u27e7 7 seconds")

    with pytest.raises(svc.TranslationError, match="digit guard failed"):
        service.translate_chunk("was 14 seconds", "en")
