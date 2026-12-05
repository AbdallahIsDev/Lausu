"""Dev-only 13g chunk context stays inside the single request boundary."""

from __future__ import annotations

from typing import Any

import pytest
from voice_typer.server.translation import service as svc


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
    _patch_complete(monkeypatch, prompts)

    service.translate_chunk(
        "source sentence \u27e6VT0\u27e7",
        "en",
        context_source="previous \u27e6VT0\u27e7 source",
        context_translation="previous \u27e6VT0\u27e7 answer",
    )

    assert "VT0" in prompts[0]  # current chunk marker note is still present
    context_part, _, _task_part = prompts[0].partition("Translate the following text into")
    assert "VT0" not in context_part
