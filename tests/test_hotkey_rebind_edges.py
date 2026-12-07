"""Hotkey rebind edge cases: failed rebind restore, PTT release on rebind,
PTT safety timer cycle binding, and the Caps Lock leftover clear."""

from __future__ import annotations

import ctypes
import threading
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from voice_typer.server import hotkeys as hotkeys_pkg
from voice_typer.server.hotkey_dispatcher import HotkeyDispatcher
from voice_typer.server.hotkeys.windows import caps_lock_suppressor
from voice_typer.server.keyboard_ownership import keyboard_ownership


def _make_mock_app(
    *,
    hotkey: str = "<f2>",
    recording_mode: str = "toggle",
) -> SimpleNamespace:
    app = SimpleNamespace()
    app.config = SimpleNamespace(
        hotkey=hotkey,
        recording_mode=recording_mode,
        esc_cancel_enabled=False,
        repaste_hotkey=None,
        save=MagicMock(return_value=True),
    )
    app.tray = MagicMock()
    app._stop_dictation = MagicMock()
    app.toggle_dictation = MagicMock()
    app._cancel_dictation = MagicMock()
    app.repaste_last = MagicMock()
    app._cycle_id = "#1"
    return app


@pytest.fixture(autouse=True)
def _reset_keyboard_ownership():
    keyboard_ownership().reset()
    yield
    keyboard_ownership().reset()


@pytest.fixture()
def clear_caps(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Fake the Caps Lock toggle itself + a Windows platform + a user32 handle."""
    fake = MagicMock(name="force_caps_lock_off")
    monkeypatch.setattr(caps_lock_suppressor, "force_caps_lock_off", fake)
    monkeypatch.setattr(hotkeys_pkg, "is_windows", lambda: True)
    monkeypatch.setattr(
        ctypes,
        "windll",
        SimpleNamespace(user32=MagicMock(name="user32")),
        raising=False,
    )
    return fake


def _install_new_backend(monkeypatch, dispatcher: HotkeyDispatcher) -> MagicMock:
    new_backend = MagicMock()
    new_backend.is_alive.return_value = True
    monkeypatch.setattr(
        "voice_typer.server.hotkey_dispatcher.create_hotkey_backend",
        MagicMock(return_value=new_backend),
    )
    return new_backend


class TestFailedRebindRestoresPreviousSpecRealPath:
    """set_config -> apply_config -> dictation handler -> restart, with the
    backend factory failing for the new spec: the previous spec must be
    the one restored, live and in the published config."""

    def test_set_config_hotkey_restores_previous_spec_on_backend_failure(
        self, monkeypatch, tmp_config_dir
    ):
        from voice_typer.server.config import Config
        from voice_typer.server.service import LausuService

        from tests.fixtures.ipc_test_helpers import make_ipc_server_with_fakes

        server, fake_app, fake_service = make_ipc_server_with_fakes()
        fake_app.config = Config()
        fake_app.config.hotkey = "<f2>"
        fake_app.config.save = MagicMock(return_value=True)
        fake_app.config.save_strict = MagicMock(return_value=None)
        fake_app._config_mutation_lock = threading.RLock()
        fake_app.recorder = SimpleNamespace(recording=False)

        dispatcher = HotkeyDispatcher(fake_app)
        fake_app.hotkeys = dispatcher
        old_backend = MagicMock()
        old_backend.is_alive.return_value = True
        dispatcher._hotkey_backend = old_backend
        # Production tracks the live backend in the per-spec pool, so the
        # restore fast-path returns it instead of spawning a second one.
        dispatcher._shared_backend_pool["<f2>"] = old_backend

        factory_calls: list[str] = []

        def _factory(spec, role=None):
            factory_calls.append(spec)
            raise RuntimeError("hotkey claimed by another app")

        monkeypatch.setattr(
            "voice_typer.server.hotkey_dispatcher.create_hotkey_backend",
            _factory,
        )

        real_service = LausuService(fake_app)
        fake_service.apply_config.side_effect = real_service.apply_config
        fake_service.get_config.side_effect = real_service.get_config

        resp = server._handle_set_config({"hotkey": "<f9>"}, {})

        assert resp["type"] == "ack"
        # The failing new spec was tried once; the restore brought back
        # the PREVIOUS spec's pooled backend (not a retry of the new spec).
        assert factory_calls == ["<f9>"]
        assert fake_app.config.hotkey == "<f2>"
        assert dispatcher._hotkey_backend is old_backend
        old_backend.stop.assert_not_called()

        published = server._handle_get_config({}, {})
        assert published["data"]["hotkey"] == "<f2>"


class TestRebindWhilePushToTalkRecording:
    def test_restart_fires_ptt_release_stop_before_stopping_old_backend(self, monkeypatch):
        app = _make_mock_app(recording_mode="push_to_talk")
        app.recorder = SimpleNamespace(recording=True)
        dispatcher = HotkeyDispatcher(app)
        dispatcher._PTT_SAFETY_TIMEOUT_SECONDS = 100.0
        dispatcher._start_ptt_safety_timer()
        try:
            order: list[str] = []
            old_backend = MagicMock()
            old_backend._on_release_callback = dispatcher._make_ptt_release_callback()
            old_backend.stop.side_effect = lambda: order.append("old_backend.stop")
            app._stop_dictation.side_effect = lambda: order.append("release_stop")
            dispatcher._hotkey_backend = old_backend
            _install_new_backend(monkeypatch, dispatcher)

            dispatcher.restart("<f3>")

            # The release stop ran (promptly, and its timer cancel with it)
            # before the old backend was torn down.
            assert order == ["release_stop", "old_backend.stop"]
            assert dispatcher._ptt_safety_timer is None
        finally:
            dispatcher._cancel_ptt_safety_timer()

    def test_restart_without_ptt_release_wiring_leaves_recording_alone(self, monkeypatch):
        app = _make_mock_app(recording_mode="toggle")
        app.recorder = SimpleNamespace(recording=True)
        dispatcher = HotkeyDispatcher(app)
        old_backend = MagicMock()
        old_backend._on_release_callback = None
        dispatcher._hotkey_backend = old_backend
        _install_new_backend(monkeypatch, dispatcher)

        dispatcher.restart("<f3>")

        app._stop_dictation.assert_not_called()
        old_backend.stop.assert_called_once()


class TestPttSafetyTimerCycleBinding:
    def test_stale_timer_does_not_stop_a_recording_from_a_later_cycle(self):
        app = _make_mock_app(recording_mode="push_to_talk")
        app.recorder = SimpleNamespace(recording=True)
        app._cycle_id = "#1"
        dispatcher = HotkeyDispatcher(app)
        dispatcher._start_ptt_safety_timer()
        try:
            # A later recording (e.g. started from the bubble) owns the mic now.
            app._cycle_id = "#2"
            dispatcher._on_ptt_safety_timeout()
            app._stop_dictation.assert_not_called()
            assert dispatcher._ptt_safety_timer is None
        finally:
            dispatcher._cancel_ptt_safety_timer()

    def test_timer_still_stops_its_own_cycle(self):
        app = _make_mock_app(recording_mode="push_to_talk")
        app.recorder = SimpleNamespace(recording=True)
        app._cycle_id = "#1"
        dispatcher = HotkeyDispatcher(app)
        dispatcher._start_ptt_safety_timer()
        try:
            dispatcher._on_ptt_safety_timeout()
            app._stop_dictation.assert_called_once()
        finally:
            dispatcher._cancel_ptt_safety_timer()

    def test_dictation_stop_and_cancel_cancel_the_safety_timer(self):
        from voice_typer.server.app_dictation import AppDictation

        class _App(AppDictation):
            pass

        app = _App()
        app._cycle_id = "#1"
        app.recording = MagicMock()
        dispatcher = HotkeyDispatcher(app)
        app.hotkeys = dispatcher
        dispatcher._PTT_SAFETY_TIMEOUT_SECONDS = 100.0
        try:
            dispatcher._start_ptt_safety_timer()
            assert dispatcher._ptt_safety_timer is not None
            app._stop_dictation()
            assert dispatcher._ptt_safety_timer is None
            app.recording.stop.assert_called_once()

            dispatcher._start_ptt_safety_timer()
            assert dispatcher._ptt_safety_timer is not None
            app._cancel_dictation()
            assert dispatcher._ptt_safety_timer is None
            app.recording.cancel.assert_called_once()
        finally:
            dispatcher._cancel_ptt_safety_timer()


class TestCapsLockLeftoverClearOnRebind:
    def test_rebinding_away_from_caps_lock_clears_it_after_old_backend_stops(
        self, monkeypatch, clear_caps
    ):
        app = _make_mock_app(hotkey="<caps_lock>")
        dispatcher = HotkeyDispatcher(app)
        order: list[str] = []
        clear_caps.side_effect = lambda _user32: order.append("caps_clear")
        old_backend = MagicMock()
        old_backend.stop.side_effect = lambda: order.append("old_backend.stop")
        dispatcher._hotkey_backend = old_backend
        _install_new_backend(monkeypatch, dispatcher)

        dispatcher.restart("<f2>")

        assert order == ["old_backend.stop", "caps_clear"]
        clear_caps.assert_called_once()

    def test_rebinding_between_non_caps_specs_leaves_caps_alone(self, monkeypatch, clear_caps):
        app = _make_mock_app(hotkey="<f2>")
        dispatcher = HotkeyDispatcher(app)
        dispatcher._hotkey_backend = MagicMock()
        _install_new_backend(monkeypatch, dispatcher)

        dispatcher.restart("<f3>")

        clear_caps.assert_not_called()
