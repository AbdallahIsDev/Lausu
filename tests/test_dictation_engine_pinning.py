"""Dictation cycle pins the serving engine captured at stop time.

A deferred model switch flips ``config`` first and applies later, so a
decode that re-resolves by live config can run on the wrong engine (or
on none). Fakes live only at the engine boundary; tests enter through
the pipeline transcribe/store steps, the stop snapshot helper, the
recording start path and the model manager pending-apply path.
"""

from __future__ import annotations

import contextlib
import threading
from types import SimpleNamespace
from unittest.mock import MagicMock

import numpy as np
import pytest


class _GenericEngine:
    """Generic-branch backend shape (never worker/cloud instance)."""

    is_loaded = True
    device_info = "fake generic"

    def __init__(self, text: str = "hello world") -> None:
        self.text = text
        self.calls: list[dict] = []

    def transcribe_with_fallback(self, audio, *args, **kwargs):
        self.calls.append(kwargs)
        return self.text


class _Models:
    def __init__(self, current=None, wait_result=None) -> None:
        self.current = current
        self.wait_result = wait_result
        self.wait_calls = 0
        self.registry = SimpleNamespace(
            active_name="whisper",
            busy_context=lambda _name: contextlib.nullcontext(),
            available_backends=["whisper", "qwen"],
            get=lambda name: self._by_name.get(name),
        )
        self._by_name = {}

    def active_transcriber(self):
        return self.current

    def wait_for_active_engine_loaded(self, timeout: float = 60.0):
        self.wait_calls += 1
        return self.wait_result

    def touch_active_model(self) -> None:
        return None


def _config(**overrides):
    base = dict(
        asr_backend="whisper",
        model_size="tiny.en",
        device="cpu",
        language="",
        sample_rate=16000,
        history_enabled=True,
        crash_recovery_enabled=False,
        log_transcriptions=False,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def _app(config, models, engines: dict):
    models._by_name = dict(engines)
    models.registry.get = lambda name: models._by_name.get(name)
    history = MagicMock()
    history.add_transcription.return_value = 1
    recording = SimpleNamespace(pop_streaming_session=lambda: None)
    return SimpleNamespace(
        config=config,
        models=models,
        recording=recording,
        tray=SimpleNamespace(set_state=lambda *_a, **_k: None, notify=lambda *_a, **_k: None),
        _cycle_id="#1",
        _waveform_bubble=SimpleNamespace(set_state=lambda *_a, **_k: None),
        _schedule_timer=lambda *_a, **_k: None,
        history_db=history,
        _crash_recovery=MagicMock(),
        correction_usage=SimpleNamespace(record_dictation=lambda: None),
        _last_transcription=None,
    )


def _pipeline(app):
    from voice_typer.server.dictation_pipeline import DictationPipeline

    pipeline = DictationPipeline.__new__(DictationPipeline)
    pipeline._app = app
    pipeline._cycle_id = "#1"
    pipeline._audio = np.zeros(1600, dtype=np.float32)
    pipeline._audio_stats = (0.01, 0.5, 10.0)
    pipeline._duration = 1.0
    pipeline._recorded_rms = 0.01
    pipeline._device_info = ""
    return pipeline


def _flip_to_new(app, models, new_engine) -> None:
    """Deferred switch: config flips first, nothing loads yet."""
    app.config.asr_backend = "qwen"
    app.config.model_size = "qwen3-1.7b"
    app.config.device = "cuda"
    models.current = new_engine
    models.registry.active_name = "qwen"


@pytest.fixture()
def local_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    from voice_typer.server import model_providers

    monkeypatch.setattr(
        model_providers,
        "resolve_asr",
        lambda _config: SimpleNamespace(provider=SimpleNamespace(id="local")),
    )


def test_deferred_switch_during_recording_decodes_on_captured_engine(local_provider):
    old = _GenericEngine("old words")
    new = _GenericEngine("new words")
    new.is_loaded = False
    models = _Models(current=old)
    app = _app(_config(), models, {"whisper": old, "qwen": new})
    pipeline = _pipeline(app)

    pipeline._capture_serving_engine()
    _flip_to_new(app, models, new)

    assert pipeline._transcribe() == "old words"
    assert len(old.calls) == 1
    assert new.calls == []

    pipeline._store_result("old words")
    _, kwargs = app.history_db.add_transcription.call_args
    assert kwargs["model"] == "tiny.en"
    assert kwargs["device"] == "cpu"


def test_switch_before_transcribe_resolves_uses_stop_snapshot(local_provider):
    from voice_typer.server.dictation_pipeline.transcribe_step import capture_engine_snapshot

    old = _GenericEngine("stop words")
    new = _GenericEngine("new words")
    new.is_loaded = False
    models = _Models(current=old)
    app = _app(_config(), models, {"whisper": old, "qwen": new})

    snapshot = capture_engine_snapshot(app, old)
    pipeline = _pipeline(app)
    pipeline._apply_engine_snapshot(snapshot)
    pipeline._pinned_at_stop = True

    _flip_to_new(app, models, new)
    models.wait_result = None

    assert pipeline._transcribe() == "stop words"
    assert len(old.calls) == 1
    assert new.calls == []
    assert models.wait_calls == 0


def test_no_model_at_capture_waits_like_before(local_provider):
    resolved = _GenericEngine("waited words")
    models = _Models(current=None, wait_result=resolved)
    app = _app(_config(), models, {"whisper": resolved})
    pipeline = _pipeline(app)

    pipeline._capture_serving_engine()

    assert pipeline._transcribe() == "waited words"
    assert len(resolved.calls) == 1
    assert models.wait_calls == 1


def test_no_model_at_capture_and_no_wait_raises_not_loaded(local_provider):
    from voice_typer.server.dictation_pipeline import BackendNotLoadedError

    models = _Models(current=None, wait_result=None)
    app = _app(_config(), models, {})
    pipeline = _pipeline(app)

    pipeline._capture_serving_engine()

    with pytest.raises(BackendNotLoadedError) as exc_info:
        pipeline._transcribe()
    assert exc_info.value.engine_name == "<none>"


def test_registry_name_for_engine_round_trips() -> None:
    from voice_typer.server.asr_registry import AsrBackendRegistry

    config = SimpleNamespace(
        asr_backend="whisper",
        model_size="tiny.en",
        device="cpu",
        language="en",
        beam_size=1,
        best_of=1,
        condition_on_previous_text=False,
        disabled_backends=[],
    )
    registry = AsrBackendRegistry(config)
    whisper_engine = object()
    qwen_engine = object()
    registry.register("whisper", whisper_engine)
    registry.register("qwen", qwen_engine)

    assert registry.name_for_engine(whisper_engine) == "whisper"
    assert registry.name_for_engine(qwen_engine) == "qwen"
    assert registry.name_for_engine(object()) is None
    assert registry.name_for_engine(None) is None


def test_start_impl_returns_while_pending_apply_is_slow(monkeypatch: pytest.MonkeyPatch):
    from voice_typer.server import model_language_gate, permissions
    from voice_typer.server.recording_lifecycle import RecordingLifecycle
    from voice_typer.server.translation import incremental_session as sess

    monkeypatch.setattr(sess, "start_for_dictation", lambda app: None)
    monkeypatch.setattr(model_language_gate, "gate_dictation_language", lambda _app: True)
    monkeypatch.setattr(permissions, "verify_microphone_accessible", lambda: None)
    monkeypatch.setattr(RecordingLifecycle, "_spawn_dictation_start_worker", lambda *_a: None)

    started = threading.Event()
    release = threading.Event()
    done = threading.Event()

    def slow_apply() -> bool:
        started.set()
        release.wait(timeout=10.0)
        done.set()
        return True

    app = MagicMock(name="app")
    app.recorder = MagicMock(name="recorder")
    app.recorder.recording = False
    app.config = MagicMock(name="config")
    app.config.voice_biometric_consent = True
    app.config.esc_cancel_enabled = False
    # A models double exposing only the legacy blocking apply: the start
    # path must still not block on it.
    app.models = SimpleNamespace(apply_pending_model_change=slow_apply)
    controller = MagicMock(name="controller")
    controller._app = app

    try:
        RecordingLifecycle()._start_impl(controller)
        # _start_impl returned and the recorder opened while the apply
        # is still blocked.
        assert app.recorder.start.called
        assert not done.is_set()
        assert started.wait(timeout=5.0)
        assert not done.is_set()
    finally:
        release.set()
    assert done.wait(timeout=5.0)


def _make_manager():
    from voice_typer.server.model_manager import ModelManager

    config = SimpleNamespace(
        asr_backend="whisper",
        model_size="tiny.en",
        device="cpu",
        language="en",
        beam_size=1,
        best_of=1,
        condition_on_previous_text=False,
        disabled_backends=[],
        save=lambda: True,
    )
    app = MagicMock(name="app")
    app.config = config
    app.recorder.recording = False
    busy = threading.Event()
    busy.set()
    app._busy_event = busy
    app._config_mutation_lock = threading.RLock()

    mm = ModelManager.__new__(ModelManager)
    mm._app = app
    mm._registry = MagicMock(name="registry")
    mm._model_change_lock = threading.RLock()
    mm._lazy_init_lock = threading.Lock()
    mm._model_lru_lock = threading.Lock()
    mm._model_access_times = {}
    mm._pending_model_change = "medium.en"
    mm._pending_backend_change = None
    mm._pending_dictation = False
    mm._model_load_attempted = False
    mm._model_load_thread = None
    mm._idle_unload_lock = threading.Lock()
    return mm


def test_pending_apply_async_kick_is_single_flight_and_nonblocking():
    mm = _make_manager()
    started = threading.Event()
    release = threading.Event()
    done = threading.Event()
    calls: list[str] = []

    def slow_change(model_size: str) -> None:
        calls.append(model_size)
        started.set()
        release.wait(timeout=10.0)
        done.set()

    mm._change_model_blocking = slow_change

    try:
        assert mm.apply_pending_model_change_async() is True
        assert started.wait(timeout=5.0)
        assert not done.is_set()
        # Second kick while running: already in flight, no double apply.
        assert mm.apply_pending_model_change_async() is True
    finally:
        release.set()
    assert done.wait(timeout=5.0)
    thread = mm.__dict__.get("_pending_apply_thread")
    assert thread is not None
    thread.join(timeout=5.0)
    assert not thread.is_alive()
    assert calls == ["medium.en"]


def test_pending_apply_async_noop_when_nothing_pending():
    mm = _make_manager()
    mm._pending_model_change = None
    assert mm.apply_pending_model_change_async() is False


def test_wait_for_engine_joins_pending_apply_thread():
    mm = _make_manager()
    mm._pending_model_change = None
    engine = _GenericEngine()
    started = threading.Event()
    release = threading.Event()

    def pending_worker() -> None:
        started.set()
        release.wait(timeout=10.0)
        mm._registry.get_active.return_value = engine

    mm._registry.get_active.side_effect = lambda: engine if started.is_set() and release.is_set() else None
    worker = threading.Thread(target=pending_worker, name="pending-apply-test", daemon=True)
    mm._pending_apply_thread = worker
    worker.start()

    def releaser() -> None:
        started.wait(timeout=5.0)
        release.set()

    threading.Thread(target=releaser, name="pending-releaser", daemon=True).start()

    assert mm.wait_for_active_engine_loaded(timeout=5.0) is engine
    worker.join(timeout=5.0)
    assert not worker.is_alive()
