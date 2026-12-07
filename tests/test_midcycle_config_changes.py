"""Mid-cycle config changes: decode-language clamp (B2/B3) and engine build placement (B5).

Fakes live only at the engine/provider boundary; every test enters through
the production entry points ``_TranscribeStepMixin._transcribe``,
``RecordingLifecycleStartMixin._toggle_impl`` and
``RecordingLifecycle._start_impl``.
"""

from __future__ import annotations

import contextlib
from types import SimpleNamespace
from unittest.mock import MagicMock

import numpy as np
import pytest
from voice_typer.server import event_bus
from voice_typer.server.dictation_pipeline.transcribe_step import _TranscribeStepMixin


class _GenericEngine:
    """Generic-branch backend shape: **kwargs accepted, never a worker/cloud instance."""

    is_loaded = True
    device_info = "fake generic"

    def __init__(self) -> None:
        self.calls: list[dict] = []

    def transcribe_with_fallback(self, audio, *args, **kwargs):
        self.calls.append(kwargs)
        return "hello world"


def _config(**overrides):
    base = dict(asr_backend="whisper", model_size="large-v3", language="ar", sample_rate=16000)
    base.update(overrides)
    return SimpleNamespace(**base)


def _transcribe_step(app) -> _TranscribeStepMixin:
    step = _TranscribeStepMixin()
    step._app = app
    step._cycle_id = "#9"
    step._audio = np.zeros(1600, dtype=np.float32)
    step._audio_stats = (0.01, 0.5, 10.0)
    step._duration = 1.0
    step._recorded_rms = 0.01
    return step


def _app_for(config, engine):
    registry = SimpleNamespace(active_name="whisper", busy_context=lambda _name: contextlib.nullcontext())
    models = SimpleNamespace(
        active_transcriber=lambda: engine,
        registry=registry,
        touch_active_model=lambda: None,
    )
    recording = SimpleNamespace(pop_streaming_session=lambda: None)
    tray = SimpleNamespace(set_state=lambda *_a, **_k: None, notify=lambda *_a, **_k: None)
    return SimpleNamespace(
        config=config,
        models=models,
        recording=recording,
        tray=tray,
        _schedule_timer=lambda *_a, **_k: None,
    )


@pytest.fixture()
def local_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    from voice_typer.server import model_providers

    monkeypatch.setattr(
        model_providers,
        "resolve_asr",
        lambda _config: SimpleNamespace(provider=SimpleNamespace(id="local")),
    )


@pytest.fixture()
def published(monkeypatch: pytest.MonkeyPatch) -> list[dict]:
    events: list[dict] = []

    def _publish(event: dict) -> bool:
        events.append(event)
        return True

    monkeypatch.setattr(event_bus, "publish", _publish)
    monkeypatch.setattr(event_bus, "has_live_transport", lambda: True)
    from voice_typer.server.permissions import refusal_notify

    monkeypatch.setattr(refusal_notify, "_last_notified", None)
    return events


# ── B2: the generic branch must pass the live language ───────────────────────
def test_generic_branch_backend_receives_language(local_provider, published):
    engine = _GenericEngine()
    app = _app_for(_config(), engine)

    assert _transcribe_step(app)._transcribe() == "hello world"

    assert engine.calls and engine.calls[0].get("language") == "ar"
    assert [e for e in published if e.get("type") == "model_language_unsupported"] == []


# ── B3: a pin the active model cannot decode is clamped + surfaced ───────────
def test_unsupported_pin_set_mid_cycle_clamps_language_and_notices(local_provider, published):
    engine = _GenericEngine()
    app = _app_for(_config(asr_backend="parakeet", model_size="parakeet", language="ar"), engine)

    assert _transcribe_step(app)._transcribe() == "hello world"

    assert engine.calls and engine.calls[0].get("language") is None
    toast = [e for e in published if e.get("type") == "model_language_unsupported"]
    assert toast == [{"type": "model_language_unsupported", "data": {"model": "Parakeet Ultra", "language": "ar"}}]
    notes = [e for e in published if e.get("type") == "notification"]
    assert len(notes) == 1
    assert notes[0]["data"]["click_path"] == "/models"


# ── B5: the incremental engine is built on start only, after the gates ───────
def test_stop_toggle_does_not_rebuild_incremental_engine(monkeypatch: pytest.MonkeyPatch):
    from voice_typer.server import dictation_provider, hotkey_dispatch, local_asr_readiness
    from voice_typer.server.recording_lifecycle_start import RecordingLifecycleStartMixin
    from voice_typer.server.translation import incremental_session as sess

    builds: list[object] = []
    monkeypatch.setattr(sess, "start_for_dictation", lambda app: builds.append(app))
    monkeypatch.setattr(hotkey_dispatch, "no_active_engine", lambda _app: False)
    monkeypatch.setattr(
        dictation_provider,
        "for_app",
        lambda _app: SimpleNamespace(kind="local", label="Local", serves_local_asr=True),
    )
    monkeypatch.setattr(local_asr_readiness, "readiness_probe", lambda _cfg: None)

    sentinel = object()
    stopped: list[bool] = []
    app = SimpleNamespace(
        models=SimpleNamespace(
            active_transcriber=lambda: SimpleNamespace(is_loaded=True),
            _model_load_thread=None,
        ),
        _busy_event=SimpleNamespace(is_set=lambda: True),
        recorder=SimpleNamespace(recording=True),
        _cycle_counter=0,
        _cycle_id="#1",
        config=SimpleNamespace(),
        _stop_dictation=lambda: stopped.append(True),
    )
    setattr(app, sess.ENGINE_ATTR, sentinel)

    RecordingLifecycleStartMixin()._toggle_impl(SimpleNamespace(_app=app))

    assert builds == [], "a stop press must not rebuild (and discard) the running engine"
    assert getattr(app, sess.ENGINE_ATTR) is sentinel
    assert stopped == [True]


def _start_impl_harness(monkeypatch: pytest.MonkeyPatch, *, gate_ok: bool):
    from voice_typer.server import model_language_gate, permissions
    from voice_typer.server.recording_lifecycle import RecordingLifecycle
    from voice_typer.server.translation import incremental_session as sess

    builds: list[object] = []
    monkeypatch.setattr(sess, "start_for_dictation", lambda app: builds.append(app) or None)
    monkeypatch.setattr(model_language_gate, "gate_dictation_language", lambda _app: gate_ok)
    monkeypatch.setattr(permissions, "verify_microphone_accessible", lambda: None)
    monkeypatch.setattr(RecordingLifecycle, "_spawn_dictation_start_worker", lambda *_a: None)

    app = MagicMock(name="app")
    app.recorder = MagicMock(name="recorder")
    app.recorder.recording = False
    app.config = MagicMock(name="config")
    app.config.voice_biometric_consent = True
    app.config.esc_cancel_enabled = False
    controller = MagicMock(name="controller")
    controller._app = app
    return RecordingLifecycle(), controller, app, builds


def test_start_impl_builds_incremental_engine_after_gates(monkeypatch: pytest.MonkeyPatch):
    lifecycle, controller, app, builds = _start_impl_harness(monkeypatch, gate_ok=True)

    lifecycle._start_impl(controller)

    assert builds == [app]
    app.recorder.start.assert_called_once()


def test_start_impl_gate_refusal_builds_no_engine(monkeypatch: pytest.MonkeyPatch):
    lifecycle, controller, app, builds = _start_impl_harness(monkeypatch, gate_ok=False)

    lifecycle._start_impl(controller)

    assert builds == []
    app.recorder.start.assert_not_called()
