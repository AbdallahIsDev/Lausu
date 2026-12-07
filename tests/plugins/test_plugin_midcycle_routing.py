"""Mid-cycle plugin routing: a stop press always stops the current owner.

Real entry points (``hook.install`` wrapper + ``hook.sync_selection`` + the
real ``DictationGate``); fakes stop at the plugin-module / local-recorder
boundary. A selection flip mid-recording must neither start a second
recording on top of the first nor silently discard the in-flight one: the
flip is deferred to the next idle press (the same boundary the local
model pending-change uses) and the stop press commits the owner that
actually recorded.
"""

from __future__ import annotations

import sys
from types import ModuleType, SimpleNamespace

import pytest
from voice_typer.server import dictation_gate, dictation_origin, internal_plugin_hook as hook


class _FakeSession:
    def __init__(self, name: str, events: list[str], now: list[float]) -> None:
        self.name = name
        self.events = events
        self._now = now
        self.app: SimpleNamespace | None = None
        self._active = False
        self._starting = False
        self._stopping = False

    @property
    def active(self) -> bool:
        return self._active

    @property
    def owns_cycle(self) -> bool:
        return self._active or self._starting

    def _set_tray(self, state: str) -> None:
        assert self.app is not None
        self.app.tray._state = SimpleNamespace(value=state)
        self.app.tray._recording_started_at = self._now[0] - 1.0 if state == "recording" else None

    def toggle(self) -> None:
        self.events.append(f"{self.name}:toggle")
        if self._active:
            self.stop()
            return
        self._active = True
        self._set_tray("recording")

    def stop(self) -> None:
        self.events.append(f"{self.name}:stop")
        self._active = False
        self._set_tray("idle")

    def cancel(self) -> bool:
        self.events.append(f"{self.name}:cancel")
        was_active = self._active
        self._active = False
        self._set_tray("idle")
        return was_active


def _install(monkeypatch: pytest.MonkeyPatch, *, plugin_id: str, events: list[str], now: list[float]):
    sessions: dict[str, _FakeSession] = {}

    def _stub(name: str) -> _FakeSession:
        module = ModuleType(f"midcycle_{name}")
        session = _FakeSession(name, events, now)
        sessions[name] = session

        def attach(app: SimpleNamespace) -> _FakeSession:
            session.app = app
            return session

        def deactivate() -> None:
            # Mirrors the real plugin detach(): an active session is cancelled.
            events.append(f"{name}:deactivate")
            if session.active:
                session.cancel()

        module.activate = lambda app: events.append(f"{name}:activate") or True  # type: ignore[attr-defined]
        module.deactivate = deactivate  # type: ignore[attr-defined]
        module.attach = attach  # type: ignore[attr-defined]
        module.plugins_enabled = lambda: True  # type: ignore[attr-defined]
        module.DISPLAY_NAME = name  # type: ignore[attr-defined]
        module.shutdown_daemon = lambda: events.append(f"{name}:shutdown")  # type: ignore[attr-defined]
        monkeypatch.setitem(sys.modules, module.__name__, module)
        monkeypatch.setitem(hook.PLUGIN_MODULES, name, module.__name__)
        return session

    _stub("alpha_stt")
    _stub("beta_stt")
    app = SimpleNamespace(
        config=SimpleNamespace(
            active_plugin=plugin_id,
            developer_mode=True,
            model_size="tiny",
            asr_backend="whisper",
        ),
        _internal_plugin_wrapped=False,
        _internal_plugin_selected_id="",
        _internal_plugin_active_session=None,
        _internal_plugin_active_id="",
        _dictation_gate=dictation_gate.DictationGate(clock=SimpleNamespace(monotonic=lambda: now[0])),
        tray=SimpleNamespace(
            _state=SimpleNamespace(value="idle"),
            _recording_started_at=None,
            notify=lambda title, msg: events.append(f"notify:{msg}"),
        ),
        recorder=SimpleNamespace(recording=False),
        toggle_dictation=lambda: events.append("local:toggle"),
        _stop_dictation=lambda: events.append("local:stop"),
        _cancel_dictation=lambda: events.append("local:cancel"),
    )
    monkeypatch.setenv("VOICE_TYPER_INTERNAL_PLUGINS", "1")
    monkeypatch.setattr(hook, "internal_surface_enabled", lambda _config: True)
    monkeypatch.setattr(hook.threading, "Thread", lambda *a, **k: SimpleNamespace(start=lambda: None))
    # The lifecycle warm hook is downstream of the gate decision under test.
    monkeypatch.setattr("voice_typer.server.model_lifecycle.on_dictation_start", lambda _app: None)
    assert hook.install(app) is True
    return app, sessions


def _press(app: SimpleNamespace, now: list[float]) -> None:
    now[0] += 1.0
    with dictation_origin.user_action("hotkey"):
        app.toggle_dictation()


def test_activate_plugin_during_local_recording_stop_press_stops_local(monkeypatch):
    events: list[str] = []
    now = [1000.0]
    app, sessions = _install(monkeypatch, plugin_id="", events=events, now=now)
    hook.sync_selection(app)
    events.clear()

    # Local recording in flight.
    app.tray._state = SimpleNamespace(value="recording")
    app.tray._recording_started_at = now[0] - 5.0
    app.recorder.recording = True

    # User activates a plugin mid-recording: the flip must defer, not apply.
    app.config.active_plugin = "alpha_stt"
    hook.sync_selection(app)
    assert "alpha_stt:activate" not in events
    assert app._internal_plugin_pending_selection == ("alpha_stt", False)
    assert any(e.startswith("notify:") and "recording" in e for e in events), events
    assert app._internal_plugin_selected_id == ""

    # The next press is the local recording's STOP: local stops, the plugin
    # must not start on top of it.
    _press(app, now)
    assert "local:stop" in events
    assert "alpha_stt:toggle" not in events
    assert sessions["alpha_stt"].active is False

    # Local cycle ended; the following press applies the deferred flip and
    # starts the plugin.
    app.tray._state = SimpleNamespace(value="idle")
    app.tray._recording_started_at = None
    app.recorder.recording = False
    _press(app, now)
    assert "alpha_stt:activate" in events
    assert "alpha_stt:toggle" in events
    assert app._internal_plugin_selected_id == "alpha_stt"


def test_deactivate_plugin_during_plugin_recording_defers_and_stop_delivers(monkeypatch):
    events: list[str] = []
    now = [1000.0]
    app, sessions = _install(monkeypatch, plugin_id="alpha_stt", events=events, now=now)
    hook.sync_selection(app)
    assert app._internal_plugin_selected_id == "alpha_stt"
    events.clear()

    _press(app, now)
    assert "alpha_stt:toggle" in events
    assert sessions["alpha_stt"].active is True
    events.clear()

    # Deactivate mid-recording: no cancel, no discard — the flip defers.
    app.config.active_plugin = ""
    hook.sync_selection(app, shutdown_empty=True)
    assert "alpha_stt:cancel" not in events
    assert "alpha_stt:deactivate" not in events
    assert app._internal_plugin_pending_selection == ("", True)
    assert any(e.startswith("notify:") and "recording" in e for e in events), events
    assert app._internal_plugin_active_session is sessions["alpha_stt"]
    assert sessions["alpha_stt"].active is True

    # The stop press commits the plugin owner that actually recorded.
    _press(app, now)
    assert "alpha_stt:stop" in events
    assert "alpha_stt:cancel" not in events
    assert "local:toggle" not in events

    # The next idle press applies the deferred deactivation and starts local.
    _press(app, now)
    assert "alpha_stt:deactivate" in events
    assert "local:toggle" in events
    assert app._internal_plugin_active_session is None
    assert app._internal_plugin_active_id == ""
    assert getattr(app, "_internal_plugin_pending_selection", None) is None
