"""Real-entry tests for the incremental-translation integration.

Only the process/network boundary is faked: the clock and the chunk translate
function are injected, the service entry points are patched, and the step is
driven through ``_TranslationStepMixin._translate`` exactly as the dictation
pipeline drives it.
"""

from __future__ import annotations

import logging
import threading
from types import SimpleNamespace

import pytest
from voice_typer.server.dictation_pipeline.translation_steps import _TranslationStepMixin
from voice_typer.server.translation import incremental_session as sess


class Step(_TranslationStepMixin):
    def __init__(self, app) -> None:
        self._app = app


def _config(**overrides):
    base = dict(
        translation_enabled=True,
        translation_target_language="en",
        language="ar",
        translation_gpu_enabled=True,
        translation_glossary="",
        incremental_translation_enabled=True,
        translation_model="index-translate-2b-q4-k-m",
    )
    base.update(overrides)
    return SimpleNamespace(**base)


@pytest.fixture(autouse=True)
def _instant_stability(monkeypatch):
    """Zero stability window: two sightings are enough (no sleeping in tests)."""
    monkeypatch.setattr(sess, "STABILITY_S_PLUGIN", 0.0)
    monkeypatch.setattr(sess, "STABILITY_S_LOCAL_ASR", 0.0)


@pytest.fixture
def fake_lifecycle(monkeypatch):
    from voice_typer.server.translation import lifecycle

    monkeypatch.setattr(lifecycle, "is_applicable", lambda _config: True)
    monkeypatch.setattr(lifecycle, "ensure_translation_loaded", lambda *_a, **_k: True)
    monkeypatch.setattr(lifecycle, "kick_translation_load", lambda _config: True)
    return lifecycle


@pytest.fixture
def fake_service(monkeypatch):
    """Patch the service entry points the step and the engine use."""
    from voice_typer.server.translation import service as service_mod

    calls: list[str] = []
    chunk_calls: list[str] = []

    def translate_chunk(_self, text, target, *, cancel_event=None):
        chunk_calls.append(text)
        # A real model does not echo the trailing whitespace, so neither does
        # the fake: the join has to supply the separator itself.
        return "C:" + text.strip()

    def translate_text(text, config, target, spoken="", app=None, **_kw):
        calls.append(text)
        return "T:" + text.strip()

    state = SimpleNamespace(
        calls=calls,
        chunk_calls=chunk_calls,
        detailed=[],
        notified=[],
        outcome="translated",
    )

    def translate_text_outcome(text, config, target, spoken="", app=None, **_kw):
        # The fakes never infer success from the returned text: the service
        # boundary now carries an explicit outcome.
        state.detailed.append(text)
        if state.outcome == "fallback":
            return text, "fallback"
        if state.outcome == "runtime_down":
            return text, "runtime_down"
        if state.outcome == "identical":
            # A legitimate identical translation (digits, URL, OK, a proper
            # noun) must be reported as SUCCESS by the explicit signal.
            return text, "translated"
        return "T:" + text.strip(), "translated"

    monkeypatch.setattr(
        service_mod, "notify_translation_failure", lambda app=None: state.notified.append(app)
    )

    class FakeService:
        def translate_chunk(self, text, target, *, cancel_event=None):
            return translate_chunk(self, text, target, cancel_event=cancel_event)

    monkeypatch.setattr(service_mod, "translate_text", translate_text)
    monkeypatch.setattr(service_mod, "translate_text_outcome", translate_text_outcome)
    # The session module imports get_service lazily; hand it the fake.
    monkeypatch.setattr(service_mod, "get_service", lambda _config: FakeService())
    return state


# A first sentence long enough to clear MIN_CHUNK_TOKENS (512 estimated
# tokens), so the real threshold is exercised instead of patched away.
LONG = ("alpha beta gamma delta " * 150).strip() + ". "


def _app(config, **extra):
    app = SimpleNamespace(config=config, _cycle_id="#1")
    for key, value in extra.items():
        setattr(app, key, value)
    return app


# ── inert cases ──────────────────────────────────────────────────────────────
def test_setting_off_builds_no_engine_and_makes_no_requests(fake_lifecycle, fake_service):
    app = _app(_config(incremental_translation_enabled=False))
    assert sess.start_for_dictation(app) is None
    assert getattr(app, sess.ENGINE_ATTR, None) is None
    sess.note_snapshot(app, "First sentence. Second sentence.")
    assert fake_service.chunk_calls == []


def test_translation_off_is_inert(fake_lifecycle, fake_service):
    app = _app(_config(translation_enabled=False))
    assert sess.start_for_dictation(app) is None


def test_same_language_is_inert(fake_lifecycle, fake_service):
    app = _app(_config(language="en", translation_target_language="en"))
    assert sess.start_for_dictation(app) is None


def test_cpu_translation_with_plugin_dictation_is_allowed(fake_lifecycle, fake_service, monkeypatch):
    monkeypatch.setattr(sess, "_provider_kind", lambda _app: "plugin")
    app = _app(_config(translation_gpu_enabled=False))
    engine = sess.start_for_dictation(app)
    assert engine is not None
    sess.cancel_for_dictation(app)


# ── stop-path reconciliation through the real step ───────────────────────────
def test_step_reuses_the_prefix_and_translates_only_the_tail(fake_lifecycle, fake_service, monkeypatch):
    monkeypatch.setattr(sess, "_provider_kind", lambda _app: "plugin")
    app = _app(_config())
    engine = sess.start_for_dictation(app)
    assert engine is not None
    # Two sightings make the first sentence stable; the newest one never is.
    engine.observe(LONG + "Second sentence. Tail")
    engine.observe(LONG + "Second sentence. Tail")
    if engine._thread is not None:
        engine._thread.join(timeout=2.0)

    out = Step(app)._translate(LONG + "Second sentence. Tail")

    assert fake_service.chunk_calls == [LONG]
    assert fake_service.detailed == ["Second sentence. Tail"]
    assert fake_service.calls == []
    assert out == "C:" + LONG.strip() + " T:Second sentence. Tail"


def test_step_falls_back_when_the_tail_request_really_fails(
    fake_lifecycle, fake_service, monkeypatch
):
    monkeypatch.setattr(sess, "_provider_kind", lambda _app: "plugin")
    app = _app(_config())
    engine = sess.start_for_dictation(app)
    assert engine is not None
    engine.observe(LONG + "Second sentence. Tail")
    engine.observe(LONG + "Second sentence. Tail")
    if engine._thread is not None:
        engine._thread.join(timeout=2.0)

    fake_service.outcome = "fallback"
    final = LONG + "Second sentence. Tail"
    out = Step(app)._translate(final)

    # The WHOLE text goes through the normal path; the cached prefix is not
    # spliced onto an untranslated tail.
    assert out == "T:" + final.strip()
    assert fake_service.calls == [final]


def test_the_last_sentence_always_goes_through_the_normal_path(
    fake_lifecycle, fake_service, monkeypatch
):
    """The newest sentence is never speculated, so it is always the tail."""
    monkeypatch.setattr(sess, "_provider_kind", lambda _app: "plugin")
    app = _app(_config())
    engine = sess.start_for_dictation(app)
    assert engine is not None
    engine.observe(LONG + "Second sentence. ")
    engine.observe(LONG + "Second sentence. ")
    if engine._thread is not None:
        engine._thread.join(timeout=2.0)

    out = Step(app)._translate(LONG + "Second sentence. ")

    assert out == "C:" + LONG.strip() + " T:Second sentence."
    assert fake_service.detailed == ["Second sentence. "]
    assert fake_service.calls == []


def test_step_uses_the_normal_path_when_the_engine_has_nothing(fake_lifecycle, fake_service):
    app = _app(_config())
    out = Step(app)._translate("Anything at all.")
    assert out == "T:Anything at all."
    assert fake_service.chunk_calls == []


def test_engine_is_cleared_after_the_stop_path(fake_lifecycle, fake_service):
    app = _app(_config())
    sess.start_for_dictation(app)
    assert getattr(app, sess.ENGINE_ATTR, None) is not None
    Step(app)._translate("Anything at all.")
    assert getattr(app, sess.ENGINE_ATTR, None) is None


def test_cancel_clears_the_engine_and_stops_the_worker(fake_lifecycle, fake_service):
    app = _app(_config())
    engine = sess.start_for_dictation(app)
    assert engine is not None
    sess.note_snapshot(app, "First sentence. Second sentence.")
    sess.cancel_for_dictation(app)
    assert getattr(app, sess.ENGINE_ATTR, None) is None
    assert [t for t in threading.enumerate() if t.name == "IncrementalTranslation"] == []


def test_stop_cancels_the_worker_exactly_once(fake_lifecycle, fake_service, monkeypatch):
    monkeypatch.setattr(sess, "_provider_kind", lambda _app: "plugin")
    app = _app(_config())
    engine = sess.start_for_dictation(app)
    assert engine is not None
    cancels: list[int] = []
    original_cancel = engine.cancel

    def count_cancel() -> None:
        cancels.append(1)
        original_cancel()

    monkeypatch.setattr(engine, "cancel", count_cancel)
    engine.observe(LONG + "Second sentence. ")
    engine.observe(LONG + "Second sentence. ")
    Step(app)._translate(LONG + "Second sentence. ")

    assert cancels == [1]
    assert getattr(app, sess.ENGINE_ATTR, None) is None


# ── privacy ──────────────────────────────────────────────────────────────────
def test_no_source_or_translated_text_reaches_the_log(fake_lifecycle, fake_service, monkeypatch, caplog):
    monkeypatch.setattr(sess, "_provider_kind", lambda _app: "plugin")
    app = _app(_config())
    with caplog.at_level(logging.DEBUG):
        engine = sess.start_for_dictation(app)
        assert engine is not None
        secret = "PRIVATE_SOURCE_SENTINEL " * 200
        engine.observe(secret + "tail sentence")
        engine.observe(secret + "tail sentence")
        if engine._thread is not None:
            engine._thread.join(timeout=2.0)
        Step(app)._translate(secret + "tail sentence")
    assert "PRIVATE_SOURCE_SENTINEL" not in caplog.text


def test_metrics_line_has_short_field_names(fake_lifecycle, fake_service, monkeypatch, caplog):
    monkeypatch.setattr(sess, "_provider_kind", lambda _app: "plugin")
    app = _app(_config())
    with caplog.at_level(logging.INFO):
        engine = sess.start_for_dictation(app)
        assert engine is not None
        engine.observe("First sentence. Second sentence. Tail")
        engine.observe("First sentence. Second sentence. Tail")
        if engine._thread is not None:
            engine._thread.join(timeout=2.0)
        Step(app)._translate("First sentence. Second sentence. Tail")
    line = [r.message for r in caplog.records if "incremental done" in r.message]
    assert line
    assert "***" not in line[0]
    for field in (
        "chunks=",
        "reused=",
        "translated_at_stop=",
        "pre_stop_tokens=",
        "stop_wait_s=",
        "fallback=",
        "fail_reason=",
        "fail_chunk=",
    ):
        assert field in line[0]


def test_contract_failure_gets_a_fixed_reason(caplog) -> None:
    """The 13d replay bug was a caller contract error, not a model failure."""
    from voice_typer.server.translation.incremental import IncrementalTranslationEngine

    def boom(_text: str, _cancel: threading.Event) -> str:
        # Exact shape of the real AttributeError: an Event passed where a
        # language code belonged, so ``str.strip`` was missing.
        raise AttributeError("'Event' object has no attribute 'strip'")

    engine = IncrementalTranslationEngine(
        translate_fn=boom,
        target="en",
        runtime_key="test:gpu",
        stability_s=0.0,
        clock=lambda: 0.0,
    )
    with caplog.at_level(logging.INFO):
        engine.observe(LONG + "Tail")
        engine.observe(LONG + "Tail")
        if engine._thread is not None:
            engine._thread.join(timeout=2.0)
        assert engine.finalize(LONG + "Tail") is None
        engine.log_summary()
        engine.cancel()
    line = [r.message for r in caplog.records if "incremental done" in r.message]
    assert line
    assert "fallback=failed" in line[0]
    assert "fail_reason=contract" in line[0]
    assert "fail_chunk=1" in line[0]
    assert engine.counters().fail_reason == "contract"


# ── round 13b: explicit outcome, never text equality ──────────────────────────
@pytest.mark.parametrize("tail", ["42", "https://example.com/x/y", "OK", "hello world"])
def test_legitimate_identical_tail_keeps_the_translated_prefix(
    fake_lifecycle, fake_service, monkeypatch, tail
):
    """Numbers, URLs, 'OK' and in-target phrases may translate to themselves."""
    monkeypatch.setattr(sess, "_provider_kind", lambda _app: "plugin")
    app = _app(_config())
    engine = sess.start_for_dictation(app)
    assert engine is not None
    engine.observe(LONG + tail)
    engine.observe(LONG + tail)
    if engine._thread is not None:
        engine._thread.join(timeout=2.0)

    fake_service.outcome = "identical"
    out = Step(app)._translate(LONG + tail)

    assert out == "C:" + LONG.strip() + " " + tail
    # The normal path was NOT re-run: an identical translation is a success.
    assert fake_service.calls == []


def test_runtime_failure_retranslates_the_whole_text(fake_lifecycle, fake_service, monkeypatch):
    monkeypatch.setattr(sess, "_provider_kind", lambda _app: "plugin")
    app = _app(_config())
    engine = sess.start_for_dictation(app)
    engine.observe(LONG + "Tail")
    engine.observe(LONG + "Tail")
    if engine._thread is not None:
        engine._thread.join(timeout=2.0)

    fake_service.outcome = "fallback"
    final = LONG + "Tail"
    out = Step(app)._translate(final)

    assert out == "T:" + final.strip()
    assert fake_service.calls == [final]


def test_empty_tail_whitespace_matches_the_normal_path(
    fake_lifecycle, fake_service, monkeypatch
):
    """A fully reused prefix must deliver the same whitespace as one call."""
    from voice_typer.server.translation import service as service_mod

    monkeypatch.setattr(sess, "_provider_kind", lambda _app: "plugin")

    class Bare:
        def translate_chunk(self, text, target, *, cancel_event=None):
            return text.strip()

    monkeypatch.setattr(service_mod, "get_service", lambda _config: Bare())
    monkeypatch.setattr(service_mod, "translate_text", lambda text, *_a, **_k: text.strip())
    monkeypatch.setattr(
        service_mod,
        "translate_text_outcome",
        lambda text, *_a, **_k: (text.strip(), "translated"),
    )

    final = LONG + "\n\n"
    app = _app(_config())
    engine = sess.start_for_dictation(app)
    engine.observe(final)
    engine.observe(final)
    if engine._thread is not None:
        engine._thread.join(timeout=2.0)

    out = Step(app)._translate(final)
    normal = service_mod.translate_text(final, _config(), "en", "ar")

    assert out == normal
    assert out == out.rstrip()


def test_changed_early_sentence_discards_the_prefix(fake_lifecycle, fake_service, monkeypatch):
    monkeypatch.setattr(sess, "_provider_kind", lambda _app: "plugin")
    app = _app(_config())
    engine = sess.start_for_dictation(app)
    engine.observe(LONG + "Second sentence.")
    engine.observe(LONG + "Second sentence.")
    if engine._thread is not None:
        engine._thread.join(timeout=2.0)

    changed = LONG.replace("alpha", "omega", 1) + "Second sentence."
    out = Step(app)._translate(changed)

    assert out == "T:" + changed.strip()
    assert fake_service.calls == [changed]


# ── round 13b: one fixed-vocabulary inert reason at stop ─────────────────────
def _inert_lines(caplog):
    return [r.message for r in caplog.records if "[TRANSLATE] incremental inert:" in r.message]


@pytest.mark.parametrize(
    "kind,config_kw,provider",
    [
        ("setting_off", dict(incremental_translation_enabled=False), "plugin"),
        ("translation_off", dict(translation_enabled=False), "plugin"),
        ("same_language", dict(language="en", translation_target_language="en"), "plugin"),
        ("cloud_one_shot", {}, "cloud"),
        ("model_unavailable", {}, "plugin"),
    ],
)
def test_inert_reason_at_stop_for_early_decisions(
    kind, config_kw, provider, fake_lifecycle, fake_service, monkeypatch, caplog
):
    from voice_typer.server.translation import lifecycle

    monkeypatch.setattr(sess, "_provider_kind", lambda _app: provider)
    if kind == "model_unavailable":
        monkeypatch.setattr(lifecycle, "is_applicable", lambda _config: False)
    app = _app(_config(**config_kw))
    with caplog.at_level(logging.DEBUG):
        sess.start_for_dictation(app)
        Step(app)._translate("Anything at all.")
    lines = _inert_lines(caplog)
    expected = f"[TRANSLATE] incremental inert: reason={kind}"
    assert lines == [expected], lines
    if kind == "setting_off":
        assert all(r.levelno == logging.DEBUG for r in caplog.records if "incremental" in r.message)
    else:
        assert any(
            r.levelno == logging.INFO and r.message == expected for r in caplog.records
        )


def test_inert_reason_single_sentence(fake_lifecycle, fake_service, monkeypatch, caplog):
    from voice_typer.server.translation.incremental import IncrementalTranslationEngine

    monkeypatch.setattr(sess, "_provider_kind", lambda _app: "plugin")
    app = _app(_config())
    engine = IncrementalTranslationEngine(
        translate_fn=lambda *_a: "x",
        target="en",
        runtime_key="k",
        stability_s=0.0,
        path="plugin",
    )
    setattr(app, sess.ENGINE_ATTR, engine)
    engine.observe("Only one sentence. ")
    with caplog.at_level(logging.INFO):
        sess.finish_for_dictation(app, "Only one sentence. ")
    assert _inert_lines(caplog) == ["[TRANSLATE] incremental inert: reason=single_sentence"]


def test_inert_reason_no_stable_sentences(fake_lifecycle, fake_service, monkeypatch, caplog):
    from voice_typer.server.translation.incremental import IncrementalTranslationEngine

    monkeypatch.setattr(sess, "_provider_kind", lambda _app: "plugin")
    app = _app(_config())
    engine = IncrementalTranslationEngine(
        translate_fn=lambda *_a: "x",
        target="en",
        runtime_key="k",
        stability_s=60.0,
        clock=lambda: 0.0,
        path="plugin",
    )
    setattr(app, sess.ENGINE_ATTR, engine)
    engine.observe("First sentence. Second sentence. Tail")
    with caplog.at_level(logging.INFO):
        sess.finish_for_dictation(app, "First sentence. Second sentence. Tail")
    assert _inert_lines(caplog) == ["[TRANSLATE] incremental inert: reason=no_stable_sentences"]


def test_inert_reason_failed(fake_lifecycle, fake_service, monkeypatch, caplog):
    from voice_typer.server.translation.incremental import IncrementalTranslationEngine

    monkeypatch.setattr(sess, "_provider_kind", lambda _app: "plugin")

    def boom(_text, _cancel):
        raise RuntimeError("model failed")

    app = _app(_config())
    engine = IncrementalTranslationEngine(
        translate_fn=boom,
        target="en",
        runtime_key="k",
        stability_s=0.0,
        path="plugin",
    )
    setattr(app, sess.ENGINE_ATTR, engine)
    engine.observe(LONG + "Tail")
    engine.observe(LONG + "Tail")
    if engine._thread is not None:
        engine._thread.join(timeout=2.0)
    with caplog.at_level(logging.INFO):
        sess.finish_for_dictation(app, LONG + "Tail")
    assert _inert_lines(caplog) == ["[TRANSLATE] incremental inert: reason=failed"]


def test_inert_reason_cancelled(fake_lifecycle, fake_service, monkeypatch, caplog):
    monkeypatch.setattr(sess, "_provider_kind", lambda _app: "plugin")
    app = _app(_config())
    sess.start_for_dictation(app)
    with caplog.at_level(logging.INFO):
        sess.cancel_for_dictation(app)
    assert _inert_lines(caplog) == ["[TRANSLATE] incremental inert: reason=cancelled"]




# ── round 13c: notice ownership and the runtime-down fast path ───────────────
def _armed_engine(app, monkeypatch, fake_service):
    monkeypatch.setattr(sess, "_provider_kind", lambda _app: "plugin")
    engine = sess.start_for_dictation(app)
    assert engine is not None
    engine.observe(LONG + "Tail")
    engine.observe(LONG + "Tail")
    if engine._thread is not None:
        engine._thread.join(timeout=2.0)


def test_tail_failure_then_successful_whole_run_shows_no_false_notice(
    fake_lifecycle, fake_service, monkeypatch
):
    app = _app(_config())
    _armed_engine(app, monkeypatch, fake_service)
    fake_service.outcome = "fallback"

    out = Step(app)._translate(LONG + "Tail")

    assert out == "T:" + (LONG + "Tail").strip()
    assert fake_service.calls == [LONG + "Tail"]
    assert fake_service.notified == []


def test_both_tail_and_whole_run_fail_show_exactly_one_notice(
    fake_lifecycle, fake_service, monkeypatch
):
    from voice_typer.server.translation import service as service_mod

    app = _app(_config())
    _armed_engine(app, monkeypatch, fake_service)
    fake_service.outcome = "fallback"
    def whole_fails(text, *_a, **_k):
        service_mod.notify_translation_failure(None)
        return text

    monkeypatch.setattr(service_mod, "translate_text", whole_fails)

    out = Step(app)._translate(LONG + "Tail")

    assert out == LONG + "Tail"
    assert len(fake_service.notified) == 1


def test_runtime_down_skips_the_second_wait_and_notices_once(
    fake_lifecycle, fake_service, monkeypatch
):
    app = _app(_config())
    _armed_engine(app, monkeypatch, fake_service)
    fake_service.outcome = "runtime_down"

    out = Step(app)._translate(LONG + "Tail")

    assert out == LONG + "Tail"
    assert fake_service.calls == [], "no whole-text re-run after runtime_down"
    assert len(fake_service.notified) == 1


def test_target_switch_mid_cycle_drops_the_prefix(fake_lifecycle, fake_service, monkeypatch):
    """Prefix translated to EN must not splice onto a FR tail after a switch."""
    app = _app(_config())
    _armed_engine(app, monkeypatch, fake_service)
    app.config.translation_target_language = "fr"

    out = Step(app)._translate(LONG + "Tail")

    assert fake_service.detailed == []
    assert fake_service.calls == [LONG + "Tail"]
    assert out == "T:" + (LONG + "Tail").strip()
    assert not out.startswith("C:")


def test_glossary_switch_mid_cycle_drops_the_prefix(fake_lifecycle, fake_service, monkeypatch):
    app = _app(_config())
    _armed_engine(app, monkeypatch, fake_service)
    app.config.translation_glossary = "new glossary"

    out = Step(app)._translate(LONG + "Tail")

    assert fake_service.detailed == []
    assert fake_service.calls == [LONG + "Tail"]
    assert out == "T:" + (LONG + "Tail").strip()


def test_incremental_off_mid_cycle_drops_the_prefix(fake_lifecycle, fake_service, monkeypatch):
    app = _app(_config())
    _armed_engine(app, monkeypatch, fake_service)
    app.config.incremental_translation_enabled = False

    out = Step(app)._translate(LONG + "Tail")

    assert fake_service.detailed == []
    assert fake_service.calls == [LONG + "Tail"]
    assert out == "T:" + (LONG + "Tail").strip()


def test_tail_and_whole_rerun_share_one_captured_service(fake_lifecycle, fake_service, monkeypatch):
    from voice_typer.server.translation import service as service_mod

    app = _app(_config())
    _armed_engine(app, monkeypatch, fake_service)
    sentinel = SimpleNamespace()
    seen: list[tuple[str, object]] = []

    def outcome(text, config, target, spoken="", app=None, **kw):
        seen.append(("outcome", kw.get("service")))
        return text, "fallback"

    def whole(text, config, target, spoken="", app=None, **kw):
        seen.append(("text", kw.get("service")))
        return "T:" + text.strip()

    monkeypatch.setattr(service_mod, "get_service", lambda _config: sentinel)
    monkeypatch.setattr(service_mod, "translate_text_outcome", outcome)
    monkeypatch.setattr(service_mod, "translate_text", whole)

    out = Step(app)._translate(LONG + "Tail")

    assert out == "T:" + (LONG + "Tail").strip()
    assert seen == [("outcome", sentinel), ("text", sentinel)]


def _wait_engine_idle(engine, timeout: float = 3.0) -> bool:
    import time as _time

    deadline = _time.monotonic() + timeout
    while _time.monotonic() < deadline:
        if engine._jobs and all(job.done.is_set() for job in engine._jobs.values()):
            return True
        _time.sleep(0.01)
    return False


def test_load_wait_failure_after_engine_failure_logs_failed_not_runtime(
    fake_lifecycle, fake_service, monkeypatch, caplog
):
    """2026-12-08 18:49: one accurate stop line — the engine failure wins
    over the stop-time runtime_not_ready drop reason."""
    from voice_typer.server.translation import lifecycle as lifecycle_mod

    monkeypatch.setattr(sess, "_provider_kind", lambda _app: "plugin")
    monkeypatch.setattr(lifecycle_mod, "ensure_translation_loaded", lambda *_a, **_k: False)
    class BoomService:
        def translate_chunk(self, text, target, *, cancel_event=None):
            raise RuntimeError("protected span guard failed")

    from voice_typer.server.translation import service as service_mod

    monkeypatch.setattr(service_mod, "get_service", lambda _config: BoomService())
    app = _app(_config())
    engine = sess.start_for_dictation(app)
    assert engine is not None
    engine.observe(LONG + "Tail")
    engine.observe(LONG + "Tail")
    assert _wait_engine_idle(engine)
    final = LONG + "Tail"
    with caplog.at_level(logging.INFO):
        out = Step(app)._translate(final)
    assert out == final
    assert [r.message for r in caplog.records if "incremental inert:" in r.message] == [
        "[TRANSLATE] incremental inert: reason=failed"
    ]
    assert len(fake_service.notified) == 1


def test_stop_after_engine_failure_loads_once_and_translates_normally(
    fake_lifecycle, fake_service, monkeypatch, caplog
):
    monkeypatch.setattr(sess, "_provider_kind", lambda _app: "plugin")

    class BoomService:
        def translate_chunk(self, text, target, *, cancel_event=None):
            raise RuntimeError("protected span guard failed")

    from voice_typer.server.translation import service as service_mod

    monkeypatch.setattr(service_mod, "get_service", lambda _config: BoomService())
    app = _app(_config())
    engine = sess.start_for_dictation(app)
    assert engine is not None
    engine.observe(LONG + "Tail")
    engine.observe(LONG + "Tail")
    assert _wait_engine_idle(engine)
    final = LONG + "Tail"
    with caplog.at_level(logging.INFO):
        out = Step(app)._translate(final)
    # Runtime ensured at stop, engine failure falls back to the normal
    # whole-text path (fake), never to the untranslated original.
    assert out == "T:" + final.strip()
    assert fake_service.calls == [final]


def test_non_incremental_path_keeps_its_single_notice(
    fake_lifecycle, fake_service, monkeypatch
):
    from voice_typer.server.translation import service as service_mod

    def failing(text, *_a, **_k):
        service_mod.notify_translation_failure(None)
        return text

    monkeypatch.setattr(service_mod, "translate_text", failing)
    out = Step(_app(_config()))._translate("Anything at all.")
    assert out == "Anything at all."
    assert len(fake_service.notified) == 1
