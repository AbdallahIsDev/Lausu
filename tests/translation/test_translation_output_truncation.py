"""Long dictations: a model output cap must never silently truncate text."""

from __future__ import annotations

import hashlib
import json
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from voice_typer.server import event_bus
from voice_typer.server.translation import chunking, service as svc
from voice_typer.server.translation.preservation import protect_spans


class _Response:
    def __init__(self, payload: dict[str, Any]) -> None:
        self._payload = payload

    def __enter__(self) -> _Response:
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def read(self) -> bytes:
        return json.dumps(self._payload, ensure_ascii=False).encode("utf-8")


class _Runtime:
    base_url = "http://127.0.0.1:54321"

    @property
    def running(self) -> bool:
        return True

    def stop(self) -> None:
        return None


@pytest.fixture(autouse=True)
def _isolate_service() -> Any:
    svc.shutdown()
    yield
    svc.shutdown()


def _config() -> SimpleNamespace:
    return SimpleNamespace(
        translation_enabled=True,
        translation_model="index-translate-2b-q4-k-m",
        translation_model_path="",
        translation_runtime_path="",
        translation_gpu_enabled=False,
        translation_glossary="",
        language="ar",
    )


def _bare_service() -> Any:
    """A service shell for tests that replace the whole request boundary."""
    service = object.__new__(svc.TranslationService)
    service.glossary = ""
    service.runtime_variant = "cpu"
    service.gpu_enabled = False
    service._runtime = None
    service._lock = svc.threading.RLock()
    service._inflight_cv = svc.threading.Condition()
    service._inflight = 0
    service._stopping = False
    service._metrics_lock = svc.threading.Lock()
    return service


def _patch(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    responses: list[dict[str, Any]],
) -> tuple[list[int], list[dict[str, Any]]]:
    calls: list[int] = []
    payloads: list[dict[str, Any]] = []

    def _start(*_args: object, **_kwargs: object) -> _Runtime:
        return _Runtime()

    def _urlopen(request: Any, timeout: float) -> _Response:
        index = len(calls)
        calls.append(1)
        payloads.append(json.loads(request.data.decode("utf-8")))
        return _Response(responses[min(index, len(responses) - 1)])

    monkeypatch.setattr(svc, "work_dir", lambda: tmp_path)
    monkeypatch.setattr(svc, "resolve_runtime_path", lambda _cfg: tmp_path / "llama-server.exe")
    monkeypatch.setattr(svc, "resolve_model_path", lambda _cfg: tmp_path / "model.gguf")
    monkeypatch.setattr(svc.RuntimeServer, "start", _start)
    monkeypatch.setattr(svc, "urlopen", _urlopen)
    return calls, payloads


def _answer(
    content: str,
    *,
    truncated: bool = False,
    usage: dict[str, int] | None = None,
    timings: dict[str, float] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "choices": [{"message": {"content": content}, "finish_reason": "length" if truncated else "stop"}]
    }
    if truncated:
        payload["usage"] = {"output_tokens": chunking.MAX_OUTPUT_TOKENS}
    if usage is not None:
        payload["usage"] = usage
    if timings is not None:
        payload["timings"] = timings
    return payload


def test_output_budget_splits_complete_sentences_before_the_first_request(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    source = "This is a complete sentence with enough words for safe translation. " * 110
    protected, _spans = protect_spans(source)
    budget = chunking.output_input_token_budget(protected, "ar")
    groups = chunking.sentence_chunks_for_output_budget(protected, budget)
    assert len(groups) > 1
    assert "".join(groups) == protected

    responses = [_answer(f"PART{index}") for index in range(len(groups))]
    calls, _payloads = _patch(monkeypatch, tmp_path, responses)
    caplog.set_level("DEBUG", logger=svc.log.name)

    svc.translate_text(source, _config(), "ar", "en")

    assert len(calls) == len(groups)
    assert "output cap hit" not in caplog.text


@pytest.mark.parametrize(
    ("source", "target", "spoken"),
    [
        ("Audio capture stores words in a ring buffer and drains it every half second.", "ar", "en"),
        ("يخزن تسجيل الصوت الكلمات في مخزن دائري ويفرغه كل نصف ثانية.", "en", "ar"),
    ],
)
def test_target_density_preflight_avoids_discarded_output_cap_attempts(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    source: str,
    target: str,
    spoken: str,
) -> None:
    source = f"{source} " * 360
    protected, _spans = protect_spans(source)
    budget = chunking.output_input_token_budget(protected, target)
    groups = chunking.sentence_chunks_for_output_budget(protected, budget)
    assert len(groups) > 1

    output_bounds = [chunking.estimate_output_token_upper_bound(group, target) for group in groups]
    assert max(output_bounds) < chunking.MAX_OUTPUT_TOKENS
    responses = [
        _answer(f"PART{index + 1}", usage={"prompt_tokens": 24, "completion_tokens": output_tokens})
        for index, output_tokens in enumerate(output_bounds)
    ]
    calls, _payloads = _patch(monkeypatch, tmp_path, responses)
    caplog.set_level("DEBUG", logger=svc.log.name)

    result = svc.translate_text(source, _config(), target, spoken)

    assert result.startswith("PART1")
    assert len(calls) == len(groups)
    assert "output cap hit" not in caplog.text
    assert "retries=0" in caplog.text


def test_translation_metrics_log_counts_only_and_http_token_usage(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    source = "PRIVATE_SOURCE_SENTINEL."
    translated = "PRIVATE_TRANSLATION_SENTINEL."
    calls, _payloads = _patch(
        monkeypatch,
        tmp_path,
        [_answer(translated, usage={"prompt_tokens": 23, "completion_tokens": 4})],
    )
    caplog.set_level("DEBUG", logger=svc.log.name)

    result = svc.translate_text(source, _config(), "en", "ar")

    assert result == translated
    assert len(calls) == 1
    assert "[TRANSLATE] done: in=" in caplog.text
    assert "groups=1 retries=0" in caplog.text
    assert "[TRANSLATE] group=1/1" in caplog.text
    assert "prompt_tokens=23 generated_tokens=4" in caplog.text
    assert "configured_backend=" in caplog.text
    # GPU is automatic now: the fake non-CPU runtime path reports 99.
    assert "gpu_layers_cfg=99" in caplog.text
    # The redactor must never eat a field name on this line.
    assert "***" not in caplog.text
    assert " backend=" not in caplog.text
    assert " gpu_layers=" not in caplog.text
    assert "PRIVATE_SOURCE_SENTINEL" not in caplog.text
    assert "PRIVATE_TRANSLATION_SENTINEL" not in caplog.text


def test_boolean_http_usage_is_not_a_token_count(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    calls, _payloads = _patch(
        monkeypatch,
        tmp_path,
        [_answer("DONE", usage={"prompt_tokens": True, "completion_tokens": False})],
    )
    caplog.set_level("DEBUG", logger=svc.log.name)

    assert svc.translate_text("نص قصير.", _config(), "en", "ar") == "DONE"
    assert len(calls) == 1
    assert "token_source=estimate" in caplog.text


def test_single_call_hitting_output_cap_retries_in_smaller_groups(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The 832-word case: one input group, output cap hit, retry must translate all of it.

    The fake answers from REQUEST content, never call order: a long segment
    is truncated, a short one answers with a label hashed from its exact
    segment. The result must then be exactly those labels, once each, in
    source order — a missing, duplicated or reordered part fails here.
    """
    # Distinct alphabetic tokens per sentence, so every segment is unique
    # and its place in the source is recoverable from its content alone.
    def _token(index: int) -> str:
        chars = ""
        value = index
        while True:
            chars = chr(ord("a") + value % 26) + chars
            value //= 26
            if not value:
                return "tok" + chars

    tokens = [_token(i) for i in range(80)]
    source = " ".join(f"هذه جملة عربية طويلة {token} مع تفاصيل كثيرة." for token in tokens)

    lock = threading.Lock()
    segments: list[str] = []

    def _segment_of(payload: dict[str, Any]) -> str:
        content = payload["messages"][1]["content"]
        text = content.split(":\n\n", 1)[-1]
        return text.split("\n\nPreserve these exact tokens in the output: ")[0].strip()

    def _label(segment: str) -> str:
        return "PART-" + hashlib.sha256(segment.encode("utf-8")).hexdigest()[:10]

    def _urlopen(request: Any, timeout: float) -> _Response:
        payload = json.loads(request.data.decode("utf-8"))
        segment = _segment_of(payload)
        with lock:
            segments.append(segment)
        if len(segment) > 1000:
            return _Response(_answer("PARTIAL AND CUT OFF HERE", truncated=True))
        return _Response(_answer(_label(segment)))

    monkeypatch.setattr(svc, "work_dir", lambda: tmp_path)
    monkeypatch.setattr(svc, "resolve_runtime_path", lambda _cfg: tmp_path / "llama-server.exe")
    monkeypatch.setattr(svc, "resolve_model_path", lambda _cfg: tmp_path / "model.gguf")
    monkeypatch.setattr(svc.RuntimeServer, "start", lambda *_a, **_k: _Runtime())
    monkeypatch.setattr(svc, "urlopen", _urlopen)

    result = svc.translate_text(source, _config(), "en", "ar")

    assert "PARTIAL" not in result, "truncated output must not be delivered"
    answered = [segment for segment in segments if len(segment) <= 1000]
    assert answered, "the retry must actually answer smaller groups"
    assert len(set(segments)) == len(segments), "no identical prompt may be resent"

    def _start_index(segment: str) -> int:
        token_set = set(tokens)
        first = next(word for word in segment.split() if word in token_set)
        return tokens.index(first)

    expected = [_label(segment) for segment in sorted(answered, key=_start_index)]
    # Exact set AND order: every answered segment contributes its label
    # once, in source order, and nothing else is delivered.
    assert result.split() == expected
    assert len(result.split()) == len(set(result.split()))


def test_truncated_group_retries_its_own_subgroups(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Group chunking does not escape the output cap; each group must be retried."""
    monkeypatch.setattr(svc, "SAFE_INPUT_TOKENS", 120)
    source = " ".join(["هذه جملة عربية طويلة مع تفاصيل كثيرة جدا." for _ in range(20)])
    top_groups = chunking.group_chunks(source, svc.SAFE_INPUT_TOKENS)
    assert len(top_groups) > 1

    responses = [_answer("CUT", truncated=True)]
    for group in top_groups:
        subgroup_count = len(chunking.group_chunks(group, max(64, svc.SAFE_INPUT_TOKENS // 2)))
        responses.append(_answer("CUT", truncated=True))
        responses.extend(_answer("OK") for _ in range(subgroup_count))
    _patch(monkeypatch, tmp_path, responses)

    result = svc.translate_text(source, _config(), "en", "ar")

    assert result and "CUT" not in result
    assert "OK" in result


def test_persistent_truncation_returns_original_and_notifies(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Fail closed: never deliver a truncated translation, even after retries."""
    published: list[dict[str, Any]] = []
    monkeypatch.setattr(event_bus, "publish", lambda event: published.append(event) or True)
    source = "هذه جملة عربية طويلة مع تفاصيل كثيرة جدا. " * 12
    monkeypatch.setattr(svc, "SAFE_INPUT_TOKENS", 120)
    calls, _payloads = _patch(monkeypatch, tmp_path, [_answer("CUT", truncated=True)])

    result = svc.translate_text(source, _config(), "en", "ar")

    assert result == source
    assert len(calls) > 1, "bounded retries must be attempted before failing closed"
    assert published, "a persistent failure must notify the user"


def test_finish_reason_stop_with_full_output_tokens_is_not_truncated(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """usage.output_tokens alone must not create a false truncation."""
    source = "هذه جملة قصيرة."
    responses = [_answer("DONE")]
    responses[0]["usage"] = {"output_tokens": chunking.MAX_OUTPUT_TOKENS}
    calls, _payloads = _patch(monkeypatch, tmp_path, responses)

    assert svc.translate_text(source, _config(), "en", "ar") == "DONE"
    assert len(calls) == 1


DEGENERATE = (
    "Here are the elements with bracketed markers preserved exactly as written:\n\n⟦VT0⟧ ⟦VT1⟧ ⟦VT2⟧ ⟦VT3⟧ ⟦VT4⟧ ⟦VT5⟧"
)


def test_prompt_puts_translation_instruction_before_marker_list() -> None:
    from voice_typer.server.translation.prompt import build_user_prompt

    prompt = build_user_prompt("نص تجريبي", "en", "", ("⟦VT0⟧", "⟦VT1⟧"))
    assert prompt.startswith("Translate the following text into English")
    assert prompt.index("Translate the following text") < prompt.index("⟦VT0⟧")
    assert "نص تجريبي" in prompt


def test_marker_only_model_output_is_retried_and_not_delivered(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The 13m24s case: model echoed the marker list instead of translating."""
    source = "هذه جملة عربية طويلة فيها 12 و0.0 وتفاصيل كثيرة جدا. " * 20
    responses = [_answer(DEGENERATE)]
    protected, _spans = protect_spans(source)
    groups = chunking.group_chunks(protected, svc.SAFE_INPUT_TOKENS // 2)
    responses.extend(_answer(f"TRANSLATED_{i + 1}") for i in range(len(groups)))
    calls, _payloads = _patch(monkeypatch, tmp_path, responses)

    result = svc.translate_text(source, _config(), "en", "ar")

    assert len(calls) > 1
    assert "bracketed markers" not in result
    assert result.startswith("TRANSLATED_")


def test_persistent_marker_only_output_fails_closed(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Never deliver a nonsense 17-word 'translation' of a long dictation."""
    published: list[dict[str, Any]] = []
    monkeypatch.setattr(event_bus, "publish", lambda event: published.append(event) or True)
    source = "هذه جملة عربية طويلة فيها 12 و0.0 وتفاصيل كثيرة جدا. " * 20
    _calls, _payloads = _patch(monkeypatch, tmp_path, [_answer(DEGENERATE)])

    assert svc.translate_text(source, _config(), "en", "ar") == source
    assert published


def test_short_legitimate_translation_is_not_rejected(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    calls, _payloads = _patch(monkeypatch, tmp_path, [_answer("OK")])
    assert svc.translate_text("نص قصير.", _config(), "en", "ar") == "OK"
    assert len(calls) == 1


def test_server_timings_split_generation_from_prompt_speed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """``timings.predicted_per_second`` reaches BOTH the per-group and summary lines.

    Round 12p: our blended ``tok/s`` divides by total request time, so a fast
    prompt pass flatters the generation number. The server's own split is the
    honest source, and it must be visible without DEBUG.
    """
    translated = "TRANSLATED_OK."
    _patch(
        monkeypatch,
        tmp_path,
        [
            _answer(
                translated,
                usage={"prompt_tokens": 1063, "completion_tokens": 774},
                timings={"prompt_per_second": 5187.74, "predicted_per_second": 198.55},
            )
        ],
    )
    caplog.set_level("DEBUG", logger=svc.log.name)

    assert svc.translate_text("PRIVATE_SOURCE_SENTINEL.", _config(), "en", "ar") == translated

    debug_lines = [line for line in caplog.text.splitlines() if "[TRANSLATE] group=" in line]
    assert debug_lines
    assert "gen_tok_s=198.6" in debug_lines[0] or "gen_tok_s=198.5" in debug_lines[0]
    assert "prompt_tok_s=5187.7" in debug_lines[0]

    info_lines = [line for line in caplog.text.splitlines() if "[TRANSLATE] done:" in line]
    assert info_lines
    assert "gen_tok_s=198.5" in info_lines[0] or "gen_tok_s=198.6" in info_lines[0]
    assert "prompt_tok_s=5187.7" in info_lines[0]
    assert "***" not in caplog.text
    assert "PRIVATE_SOURCE_SENTINEL" not in caplog.text


def test_absent_server_timings_log_none_not_a_guess(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    _patch(monkeypatch, tmp_path, [_answer("TRANSLATED_OK.", usage={"prompt_tokens": 10, "completion_tokens": 3})])
    caplog.set_level("DEBUG", logger=svc.log.name)

    svc.translate_text("PRIVATE_SOURCE_SENTINEL.", _config(), "en", "ar")

    assert "gen_tok_s=none" in caplog.text
    assert "prompt_tok_s=none" in caplog.text


def test_bogus_server_timings_are_ignored(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A boolean or negative rate must never be printed as a number."""
    _patch(
        monkeypatch,
        tmp_path,
        [
            _answer(
                "TRANSLATED_OK.",
                usage={"prompt_tokens": 10, "completion_tokens": 3},
                timings={"prompt_per_second": True, "predicted_per_second": -5.0},
            )
        ],
    )
    caplog.set_level("DEBUG", logger=svc.log.name)

    svc.translate_text("PRIVATE_SOURCE_SENTINEL.", _config(), "en", "ar")

    assert "gen_tok_s=none" in caplog.text
    assert "prompt_tok_s=none" in caplog.text


def test_explicit_outcome_survives_an_identical_translation(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A model echoing the source is SUCCESS, never a fallback (round 13b)."""
    # No constructor: it would demand a real GGUF on disk.
    service = _bare_service()
    monkeypatch.setattr(service, "_translate_group", lambda *_a, **_k: "OK.")
    monkeypatch.setattr(service, "_log_translation_summary", lambda *_a, **_k: None)

    assert service.translate_with_outcome("OK.", "en") == ("OK.", "translated")


def test_explicit_outcome_marks_a_runtime_failure(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    service = _bare_service()

    def boom(*_a: object, **_k: object) -> str:
        raise svc.TranslationError("runtime boom")

    monkeypatch.setattr(service, "_translate_group", boom)
    monkeypatch.setattr(service, "_log_translation_summary", lambda *_a, **_k: None)
    notices: list[object] = []
    monkeypatch.setattr(svc, "notify_translation_failure", lambda app=None: notices.append(app))

    assert service.translate_with_outcome("OK.", "en") == ("OK.", "fallback")
    assert len(notices) == 1


def test_runtime_down_is_an_explicit_outcome_and_notice_can_be_deferred(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A dead runtime must not be mistaken for a bad answer (round 13c)."""
    service = _bare_service()

    def down(*_a: object, **_k: object) -> str:
        raise svc.TranslationRuntimeUnavailableError("runtime did not start")

    monkeypatch.setattr(service, "_translate_group", down)
    monkeypatch.setattr(service, "_log_translation_summary", lambda *_a, **_k: None)
    notices: list[object] = []
    monkeypatch.setattr(svc, "notify_translation_failure", lambda app=None: notices.append(app))

    assert service.translate_with_outcome("OK.", "en", notify=False) == ("OK.", "runtime_down")
    assert notices == []
    assert service.translate_with_outcome("OK.", "en", notify=True) == ("OK.", "runtime_down")
    assert len(notices) == 1


def test_cancel_during_runtime_start_propagates_without_notice(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A cancel inside the startup wait is not a broken runtime (round 13d)."""
    service = _bare_service()
    service.glossary = ""
    service._lock = svc.threading.RLock()

    def cancel(*_a: object, **_k: object) -> str:
        raise svc.TranslationCancelledError("cancelled during startup")

    monkeypatch.setattr(service, "_ensure_runtime", cancel)
    monkeypatch.setattr(service, "_log_translation_summary", lambda *_a, **_k: None)
    notices: list[object] = []
    monkeypatch.setattr(svc, "notify_translation_failure", lambda app=None: notices.append(app))

    with pytest.raises(svc.TranslationCancelledError):
        service.translate_with_outcome("OK.", "es", notify=True)
    assert notices == []


def test_runtime_down_uses_one_startup_attempt_for_multi_group_stop(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Group splitting must never pay a second startup wait (round 13d)."""
    service = _bare_service()
    service.glossary = ""
    service.runtime_variant = "cpu"
    service.gpu_enabled = False
    service._lock = svc.threading.RLock()
    attempts: list[int] = []

    def down(*_a: object, **_k: object) -> str:
        attempts.append(1)
        raise svc.TranslationRuntimeUnavailableError("runtime did not start")

    monkeypatch.setattr(service, "_ensure_runtime", down)
    monkeypatch.setattr(service, "_log_translation_summary", lambda *_a, **_k: None)
    monkeypatch.setattr(svc, "sentence_chunks_for_output_budget", lambda *_a, **_k: ["first", "second"])
    notices: list[object] = []
    monkeypatch.setattr(svc, "notify_translation_failure", lambda app=None: notices.append(app))

    assert service.translate_with_outcome("first second", "es", notify=True) == (
        "first second",
        "runtime_down",
    )
    assert len(attempts) == 1
    assert len(notices) == 1


def test_split_retry_never_resends_identical_prompt_and_guard_is_per_group(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """2026-12-08: identical 643-token resends, then a whole-chunk guard
    killing a correctly-split subgroup. Both must stay gone."""
    service = _bare_service()
    prompts: list[str] = []

    def fake_complete(prompt: str, cancel_event: object = None, metrics: object = None, group: str = "1") -> str:
        prompts.append(prompt)
        markers = prompt.split("Preserve these exact tokens in the output: ")[-1].split()
        if len(markers) >= 20:
            return DEGENERATE  # implausible: echoes the marker instruction
        return "Translated " + " ".join(markers) + " done."

    monkeypatch.setattr(service, "_complete", fake_complete)
    source = " ".join(f"جملة عربية طويلة فيها الرقم {i} وتفاصيل كثيرة جدا." for i in range(30))

    result = service.translate_chunk(source, "en")

    assert len(set(prompts)) == len(prompts), "identical prompts must never be resent"
    assert svc._normal_digits(result) == svc._normal_digits(source)
    assert "⟦VT" not in result
    assert result.count("Translated") >= 2


def test_unsplittable_implausible_group_fails_without_resending(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = _bare_service()
    prompts: list[str] = []

    def fake_complete(prompt: str, cancel_event: object = None, metrics: object = None, group: str = "1") -> str:
        prompts.append(prompt)
        return "Here are the elements with bracketed markers preserved exactly as written."

    monkeypatch.setattr(service, "_complete", fake_complete)

    with pytest.raises(svc.TranslationError, match="implausible"):
        service.translate_chunk("جملة عربية قصيرة فيها الرقم 7 هنا.", "en")
    assert prompts and len(prompts) == 1


def test_implausibility_kind_names_each_branch() -> None:
    """Fixed vocabulary, no answer text: empty / markers / phrase."""
    assert svc._implausibility_kind("") == "empty"
    assert svc._implausibility_kind("   ") == "empty"
    assert svc._implausibility_kind("⟦VT0⟧ 12 0.0 ⟦VT1⟧") == "markers"
    assert svc._implausibility_kind(DEGENERATE) == "phrase"
    assert svc._implausibility_kind("Here are the elements with bracketed markers preserved.") == "phrase"
    assert svc._plausible_translation(DEGENERATE) is False
    assert svc._plausible_translation("A short correct translation.") is True


_LONG_PROSE = (
    "The recorder keeps audio in a ring buffer and drains it steadily while the speaker talks. "
    "Each sentence is checked before it is handed to the next stage of the pipeline. "
    "Numbers and links stay exactly as spoken so the meaning never drifts in transit. "
    "When the speaker pauses, the finished part is already prepared and waiting. "
    "The design favors plain sentences that a listener can follow without effort. "
) * 8


def test_long_answer_with_incidental_phrase_is_accepted() -> None:
    """A phrase in a later sentence is content; a phrase opening the first
    sentence is a preamble echo even when real prose follows it.

    The mid-prose case mirrors the legitimate long answers: the phrase sits
    past the lead, inside an ordinary later sentence. The opening case is
    the preamble shape (phrase sentence, then full translation), which the
    retry ladder re-asks at a smaller size instead of delivering.
    """
    mid = _LONG_PROSE[:400] + "Here are the elements of the design that matter most. " + _LONG_PROSE[400:]
    assert svc._implausibility_kind(mid) is None
    assert svc._plausible_translation(mid) is True
    opening = "Here are the elements of the design that matter most. " + _LONG_PROSE
    assert svc._implausibility_kind(opening) == "phrase"
    assert svc._plausible_translation(opening) is False


def test_phrase_after_question_sentence_is_accepted() -> None:
    """First-sentence end is the MINIMUM terminator index, not the first
    mark kind that exists anywhere: '?' ends sentence one before the phrase
    sentence, even though '.' appears later than '?'."""
    answer = "A short opening question here? Here are the elements of the design that matter. " + _LONG_PROSE
    assert svc._implausibility_kind(answer) is None
    assert svc._plausible_translation(answer) is True


def test_long_answer_through_translate_chunk_is_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    """Arabic source, long English answer with markers intact: delivered."""
    service = _bare_service()
    served: list[str] = []

    def fake_complete(prompt: str, cancel_event: object = None, metrics: object = None, group: str = "1") -> str:
        markers = prompt.split("Preserve these exact tokens in the output: ")[-1].split()
        answer = (
            _LONG_PROSE[:400]
            + "Here are the elements of the design that matter most for steady operation. "
            + _LONG_PROSE[400:]
            + " ".join(markers)
        )
        served.append(answer)
        return answer

    monkeypatch.setattr(service, "_complete", fake_complete)
    source = " ".join(f"جملة عربية طويلة فيها الرقم {i} وتفاصيل كثيرة جدا." for i in range(30))

    result = service.translate_chunk(source, "en")

    assert len(served) == 1
    assert "Here are the elements of the design" in result
    assert "⟦VT" not in result
    assert svc._normal_digits(result) == svc._normal_digits(source)


def test_implausible_warning_kind_survives_redaction(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """kind=phrase must reach lausu.log through the real SEC-003 redactor."""
    from voice_typer.server.security.secret_redaction import redact_secret

    source = "هذه جملة عربية طويلة فيها 12 و0.0 وتفاصيل كثيرة جدا. " * 20
    responses = [_answer(DEGENERATE)]
    protected, _spans = protect_spans(source)
    groups = chunking.group_chunks(protected, svc.SAFE_INPUT_TOKENS // 2)
    responses.extend(_answer(f"TRANSLATED_{i + 1}.") for i in range(len(groups)))
    _patch(monkeypatch, tmp_path, responses)
    caplog.set_level("WARNING", logger=svc.log.name)

    svc.translate_text(source, _config(), "en", "ar")

    line = next(line for line in caplog.text.splitlines() if "implausible model output" in line)
    assert "kind=phrase" in line
    assert "kind=phrase" in redact_secret(line)


def test_stop_refuses_requests_started_during_the_stop_window(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """stop() wait alone is not enough; a new POST could slip in before kill."""
    service = _bare_service()
    entered = threading.Event()
    release = threading.Event()

    def blocked(*_a: object, **_k: object) -> str:
        entered.set()
        release.wait(2.0)
        return "ok"

    monkeypatch.setattr(service, "_complete_locked", blocked)
    monkeypatch.setattr(service, "_record_request", lambda *_a, **_k: None)

    first = threading.Thread(
        target=lambda: service._complete("x", metrics=svc._TranslationMetrics(), group="1")
    )
    first.start()
    assert entered.wait(1.0)
    stopper = threading.Thread(target=service.stop)
    stopper.start()
    deadline = time.monotonic() + 1.0
    while not service._stopping and time.monotonic() < deadline:
        time.sleep(0.005)
    assert service._stopping

    with pytest.raises(svc.TranslationRuntimeUnavailableError):
        service._complete("y", metrics=svc._TranslationMetrics(), group="2")

    release.set()
    first.join(timeout=2.0)
    stopper.join(timeout=2.0)
    assert not first.is_alive() and not stopper.is_alive()
