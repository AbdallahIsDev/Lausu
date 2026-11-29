"""RH-23: every startup daemon is cancellable and bounded-joined at shutdown."""

from __future__ import annotations

import threading
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

_AUTOSTART = "voice_typer.server.server_platform.autostart"
_MIC_LIST = "voice_typer.server.server_platform.microphone_list"

_LATE_DAEMONS = {
    "startup-autostart-sync",
    "startup-pack-check",
    "startup-extractor-refresh",
    "startup-probe-prewarm",
    "startup-desktop-shortcut",
    "startup-mic-guard",
}
_EARLY_DAEMONS = {
    "vad-preload-startup",
    "gtcrn-preload-startup",
    "history-retention-apply",
}


@pytest.fixture
def startup_app(tmp_config_dir, monkeypatch):
    """Real app + real registry; every startup worker parks on the app stop event."""
    monkeypatch.setattr(f"{_AUTOSTART}.is_autostart_enabled", lambda: False, raising=False)
    monkeypatch.setattr(f"{_AUTOSTART}.enable_autostart", lambda: True, raising=False)
    monkeypatch.setattr(f"{_AUTOSTART}.disable_autostart", lambda: True, raising=False)
    monkeypatch.setattr(f"{_MIC_LIST}.list_microphones", lambda: [], raising=False)

    from voice_typer.server import startup_tasks
    from voice_typer.server.app import LausuApp

    app = LausuApp()
    app.config.esc_cancel_enabled = False
    app.config.voice_biometric_consent = True
    app.config.bubble_behavior = "hidden"
    app.config.bubble_show_on_startup = False
    app.config.crash_recovery_enabled = False
    app.hotkeys = MagicMock()
    app.models = MagicMock()
    app.tray.set_autostart_enabled = MagicMock()

    stop = app._shutting_down_event
    entered = {name: threading.Event() for name in _LATE_DAEMONS | _EARLY_DAEMONS}

    def _park(name):
        def _fn(*args, **kwargs):
            entered[name].set()
            stop.wait(timeout=5.0)
            return {"actual_post_sync": False}

        return _fn

    monkeypatch.setattr(startup_tasks, "sync_autostart", _park("startup-autostart-sync"))
    monkeypatch.setattr(startup_tasks, "check_offline_pack_on_launch", _park("startup-pack-check"))
    monkeypatch.setattr(startup_tasks, "check_media_extractor_refresh", _park("startup-extractor-refresh"))
    monkeypatch.setattr(startup_tasks, "prewarm_connect_probes", _park("startup-probe-prewarm"))
    monkeypatch.setattr(startup_tasks, "ensure_desktop_shortcut", _park("startup-desktop-shortcut"))
    monkeypatch.setattr(startup_tasks, "load_microphones", lambda app, evt=None: None)

    def _guard_initialize():
        entered["startup-mic-guard"].set()
        stop.wait(timeout=5.0)
        return True

    app._mic_guard = SimpleNamespace(initialize=_guard_initialize, start=lambda: None)

    from voice_typer.server import vad
    from voice_typer.server.audio_filters import gtcrn_backend
    from voice_typer.server.vad_processor import VadProcessor

    monkeypatch.setattr(vad, "preload", _park("vad-preload-startup"))
    monkeypatch.setattr(gtcrn_backend, "preload", _park("gtcrn-preload-startup"))
    monkeypatch.setattr(VadProcessor, "compute_vad_enabled", lambda self, config: True)

    def _retention(**kwargs):
        entered["history-retention-apply"].set()
        stop.wait(timeout=5.0)

    history_db = MagicMock()
    history_db.apply_retention.side_effect = _retention
    app.history_db = history_db

    monkeypatch.setattr(
        "voice_typer.server.startup_sequence._phases_early.configure_corrections",
        lambda config_dir: None,
    )

    return app, entered, stop


def _assert_registered(app, names, entered):
    registry = app._thread_registry
    registered = set(registry.list_all())
    missing = names - registered
    assert not missing, f"startup daemons not registered: {sorted(missing)}; got {sorted(registered)}"
    entries = {name: entry for name, entry in registry._entries.items()}
    for name in names:
        assert entered[name].wait(timeout=5.0), f"{name} never started"
        entry = entries[name]
        assert entry.stop_event is app._shutting_down_event, (
            f"{name} is not registered with the app shutdown event (got {entry.stop_event!r})"
        )
        assert entry.thread.daemon is True, f"{name} lost daemon semantics"
        assert 0 < entry.join_timeout <= 2.0, f"{name} has no bounded join budget (got {entry.join_timeout})"
    return entries


def test_late_startup_daemons_registered_signalled_and_joined(startup_app):
    app, entered, stop = startup_app
    from voice_typer.server.startup_sequence import StartupSequence

    assert StartupSequence(app)._phase_6_autostart_prewarm_mics().success is True
    entries = _assert_registered(app, _LATE_DAEMONS, entered)

    # No manual stop.set(): shutdown_all() itself must signal the shared event
    # the workers park on, then bounded-join them.
    app._thread_registry.shutdown_all()
    assert stop.is_set(), "shutdown_all() did not signal the shared shutdown event"
    for name in _LATE_DAEMONS:
        assert not entries[name].thread.is_alive(), f"{name} survived the bounded join"


def test_early_startup_daemons_registered_signalled_and_joined(startup_app):
    app, entered, stop = startup_app
    from voice_typer.server.startup_sequence import StartupSequence

    seq = StartupSequence(app)
    assert seq._phase_1_init_and_vad_preload().success is True
    assert seq._phase_4_corrections_and_recovery().success is True
    entries = _assert_registered(app, _EARLY_DAEMONS, entered)

    app._thread_registry.shutdown_all()
    assert stop.is_set(), "shutdown_all() did not signal the shared shutdown event"
    for name in _EARLY_DAEMONS:
        assert not entries[name].thread.is_alive(), f"{name} survived the bounded join"


def test_workers_skip_first_io_when_stop_already_signalled(startup_app):
    app, entered, stop = startup_app
    stop.set()
    from voice_typer.server.startup_sequence import StartupSequence

    seq = StartupSequence(app)
    assert seq._phase_1_init_and_vad_preload().success is True
    assert seq._phase_4_corrections_and_recovery().success is True
    assert seq._phase_6_autostart_prewarm_mics().success is True
    # shutdown_all() bounded-joins every worker, so "never entered" is proven
    # by exited threads, not by an elapsed-time guess.
    app._thread_registry.shutdown_all()

    guarded = {
        "vad-preload-startup",
        "gtcrn-preload-startup",
        "history-retention-apply",
        "startup-autostart-sync",
        "startup-probe-prewarm",
        "startup-desktop-shortcut",
        "startup-mic-guard",
    }
    for name in guarded:
        assert not entered[name].is_set(), f"{name} did I/O after shutdown was already signalled"
