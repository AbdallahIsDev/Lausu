"""
PVT-G5-027 regression tests: HotkeyDispatcher.restart() ordering.
These tests use a minimal mock app, they do NOT construct a real
"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from voice_typer.server.hotkey_dispatcher import HotkeyDispatcher


def _make_mock_app(
    *,
    hotkey: str = "<f2>",
    recording_mode: str = "toggle",
    esc_cancel_enabled: bool = False,
    repaste_hotkey: str | None = None,
) -> SimpleNamespace:
    """Build a minimal mock app satisfying the HotkeyDispatcher contract."""
    app = SimpleNamespace()
    app.config = SimpleNamespace(
        hotkey=hotkey,
        recording_mode=recording_mode,
        esc_cancel_enabled=esc_cancel_enabled,
        repaste_hotkey=repaste_hotkey,
        # An owning engine, so dictation callbacks actually dispatch.
        model_size="parakeet",
        asr_backend="",
        active_plugin="",
        save=MagicMock(return_value=True),
    )
    app._shutting_down = False
    app.tray = MagicMock()
    app._stop_dictation = MagicMock()
    app.toggle_dictation = MagicMock()
    app._cancel_dictation = MagicMock()
    app.repaste_last = MagicMock()
    return app


@pytest.fixture
def dispatcher() -> HotkeyDispatcher:
    """Build a HotkeyDispatcher backed by a minimal mock app."""
    app = _make_mock_app()
    return HotkeyDispatcher(app)


def test_restart_success_installs_new_backend_and_stops_old(dispatcher: HotkeyDispatcher, monkeypatch):
    """Success path: new backend created+started; OLD backend stopped"""
    old_backend = MagicMock()
    old_backend.is_alive.return_value = True
    dispatcher._hotkey_backend = old_backend

    new_backend = MagicMock()
    new_backend.is_alive.return_value = True
    factory = MagicMock(return_value=new_backend)
    monkeypatch.setattr("voice_typer.server.hotkey_dispatcher.create_hotkey_backend", factory)

    # Record the order of stop() vs start() calls to assert no overlap.
    call_order: list[str] = []
    old_backend.stop.side_effect = lambda: call_order.append("old_backend.stop")
    new_backend.start.side_effect = lambda cb: call_order.append("new_backend.start")

    dispatcher.restart("<f3>")

    # Config was updated and saved
    assert dispatcher._app.config.hotkey == "<f3>"
    dispatcher._app.config.save.assert_called_once()

    # Factory was called with the new hotkey spec (and the role
    factory.assert_called_once_with("<f3>", role="dictation")

    # NEW backend was started and assigned
    new_backend.start.assert_called_once()
    assert dispatcher._hotkey_backend is new_backend

    # OLD backend was stopped
    old_backend.stop.assert_called_once()

    # Spawn-then-swap: the NEW backend starts FIRST (its callback drops
    # events until the generation swap), the OLD backend stops LAST.
    # The old stop-first order left a window where neither binding was
    # installed and presses reached the foreground app.
    assert call_order == ["new_backend.start", "old_backend.stop"], (
        f"Expected new_backend.start BEFORE old_backend.stop; got {call_order}"
    )

    # Tray was notified about the new hotkey
    dispatcher._app.tray.set_hotkey.assert_called_once_with("<f3>")


def test_restart_success_with_no_old_backend_does_not_crash(dispatcher: HotkeyDispatcher, monkeypatch):
    """First-time restart (no old backend), new backend installed, no"""
    assert dispatcher._hotkey_backend is None

    new_backend = MagicMock()
    new_backend.is_alive.return_value = True
    monkeypatch.setattr(
        "voice_typer.server.hotkey_dispatcher.create_hotkey_backend",
        MagicMock(return_value=new_backend),
    )

    # Must not raise even though there's no old backend to stop.
    dispatcher.restart("<f4>")

    assert dispatcher._hotkey_backend is new_backend
    new_backend.start.assert_called_once()
    dispatcher._app.tray.set_hotkey.assert_called_once_with("<f4>")


def test_restart_failure_in_factory_restores_old_hotkey_spec(dispatcher: HotkeyDispatcher, monkeypatch):
    """factory is called a SECOND time to restore a backend with the OLD"""
    old_backend = MagicMock()
    old_backend.is_alive.return_value = True
    dispatcher._hotkey_backend = old_backend

    restored_backend = MagicMock()
    restored_backend.is_alive.return_value = True
    factory = MagicMock(
        side_effect=[RuntimeError("invalid hotkey spec"), restored_backend],
    )
    monkeypatch.setattr("voice_typer.server.hotkey_dispatcher.create_hotkey_backend", factory)

    dispatcher.restart("<f9>")

    # Spawn-first: the new backend failed to spawn, so NO swap happened
    # and the OLD backend was never stopped.
    old_backend.stop.assert_not_called()

    # Factory was called twice: once for the new (failing) hotkey,
    assert factory.call_count == 2
    factory.assert_any_call("<f9>", role="dictation")
    factory.assert_any_call("<f2>", role="dictation")  # old hotkey spec

    # Restored backend is installed (a NEW instance, NOT old_backend,
    assert dispatcher._hotkey_backend is restored_backend
    restored_backend.start.assert_called_once()

    assert dispatcher._app.config.hotkey == "<f2>"

    dispatcher._app.tray.set_hotkey.assert_called_once_with("<f2>")

    notify_calls = dispatcher._app.tray.notify.call_args_list
    assert any("<f9>" in str(call) for call in notify_calls), (
        f"Expected tray notification naming the rejected hotkey '<f9>', got: {notify_calls}"
    )


def test_restart_failure_in_factory_with_failed_restore_leaves_no_backend(dispatcher: HotkeyDispatcher, monkeypatch):
    """PVT-G5-027 Failure path A (restore also fails): if the factory"""
    old_backend = MagicMock()
    old_backend.is_alive.return_value = True
    dispatcher._hotkey_backend = old_backend

    factory = MagicMock(side_effect=RuntimeError("display gone"))
    monkeypatch.setattr("voice_typer.server.hotkey_dispatcher.create_hotkey_backend", factory)

    dispatcher.restart("<f9>")

    # Spawn-first: no swap happened, so the OLD backend was never
    # stopped and is still the installed backend.
    old_backend.stop.assert_not_called()

    # Factory was called twice (once for "<f9>", once for "<f2>")
    assert factory.call_count == 2

    # The still-live old backend remains installed.
    assert dispatcher._hotkey_backend is old_backend

    assert dispatcher._app.config.hotkey == "<f2>"

    dispatcher._app.tray.set_hotkey.assert_called_once_with("<f2>")

    # A tray notification was shown naming the rejected hotkey
    notify_calls = dispatcher._app.tray.notify.call_args_list
    assert any("<f9>" in str(call) for call in notify_calls), (
        f"Expected tray notification naming the rejected hotkey '<f9>', got: {notify_calls}"
    )


def test_restart_failure_in_start_restores_old_hotkey_spec(dispatcher: HotkeyDispatcher, monkeypatch):
    """new backend whose ``start()`` raises on the FIRST call. The OLD"""
    old_backend = MagicMock()
    old_backend.is_alive.return_value = True
    dispatcher._hotkey_backend = old_backend

    new_backend = MagicMock()
    new_backend.is_alive.return_value = True
    new_backend.start.side_effect = OSError("hotkey already claimed by another app")
    restored_backend = MagicMock()
    restored_backend.is_alive.return_value = True
    factory = MagicMock(side_effect=[new_backend, restored_backend])
    monkeypatch.setattr("voice_typer.server.hotkey_dispatcher.create_hotkey_backend", factory)

    dispatcher.restart("<f5>")

    # Spawn-first: start() failed, so no swap happened and the OLD
    # backend was never stopped.
    old_backend.stop.assert_not_called()

    # Factory was called twice: once for "<f5>" (returned the broken
    assert factory.call_count == 2
    factory.assert_any_call("<f5>", role="dictation")
    factory.assert_any_call("<f2>", role="dictation")

    # The broken new backend's start() was attempted (and raised)
    new_backend.start.assert_called_once()

    # Restored backend IS installed and its start() was called.
    assert dispatcher._hotkey_backend is restored_backend
    restored_backend.start.assert_called_once()

    assert dispatcher._app.config.hotkey == "<f2>"

    dispatcher._app.tray.set_hotkey.assert_called_once_with("<f2>")

    # Tray notification was shown naming the rejected hotkey
    notify_calls = dispatcher._app.tray.notify.call_args_list
    assert any("<f5>" in str(call) for call in notify_calls), (
        f"Expected tray notification naming the rejected hotkey '<f5>', got: {notify_calls}"
    )


def test_restart_with_failed_config_save_still_attempts_registration(dispatcher: HotkeyDispatcher, monkeypatch):
    """If ``config.save()`` returns False (e.g. disk full), restart"""
    old_backend = MagicMock()
    old_backend.is_alive.return_value = True
    dispatcher._hotkey_backend = old_backend

    dispatcher._app.config.save.return_value = False

    new_backend = MagicMock()
    new_backend.is_alive.return_value = True
    factory = MagicMock(return_value=new_backend)
    monkeypatch.setattr("voice_typer.server.hotkey_dispatcher.create_hotkey_backend", factory)

    dispatcher.restart("<f6>")

    # Save-failure notification shown
    notify_calls = dispatcher._app.tray.notify.call_args_list
    assert any("save" in str(call).lower() or "disk" in str(call).lower() for call in notify_calls), (
        f"Expected save-failure tray notification, got: {notify_calls}"
    )

    # Registration still attempted, new backend installed, old stopped
    assert dispatcher._hotkey_backend is new_backend
    new_backend.start.assert_called_once()
    old_backend.stop.assert_called_once()


def test_restart_swallows_old_backend_stop_failure(dispatcher: HotkeyDispatcher, monkeypatch):
    """If OLD backend's stop() raises (e.g. listener thread already"""
    old_backend = MagicMock()
    old_backend.is_alive.return_value = True
    old_backend.stop.side_effect = RuntimeError("listener thread already dead")
    dispatcher._hotkey_backend = old_backend

    new_backend = MagicMock()
    new_backend.is_alive.return_value = True
    factory = MagicMock(return_value=new_backend)
    monkeypatch.setattr("voice_typer.server.hotkey_dispatcher.create_hotkey_backend", factory)

    # Must not raise, old-backend stop failure is logged, not propagated.
    dispatcher.restart("<f7>")

    # NEW backend still installed (the swap succeeded before stop was called)
    assert dispatcher._hotkey_backend is new_backend
    new_backend.start.assert_called_once()
    # OLD backend's stop WAS attempted (and raised, but was caught)
    old_backend.stop.assert_called_once()


def test_register_failure_does_not_overwrite_existing_backend(dispatcher: HotkeyDispatcher, monkeypatch):
    """building block: register() must NOT overwrite"""
    old_backend = MagicMock()
    old_backend.is_alive.return_value = True
    dispatcher._hotkey_backend = old_backend

    # New backend's start() raises
    new_backend = MagicMock()
    new_backend.start.side_effect = OSError("hotkey already claimed")
    monkeypatch.setattr(
        "voice_typer.server.hotkey_dispatcher.create_hotkey_backend",
        MagicMock(return_value=new_backend),
    )

    result = dispatcher.register()

    assert result is False

    # OLD backend still in place, NOT overwritten with the broken new one
    assert dispatcher._hotkey_backend is old_backend

    # New backend WAS constructed and start was attempted
    new_backend.start.assert_called_once()
    # OLD backend was NOT touched
    old_backend.stop.assert_not_called()


def test_register_success_returns_true_and_installs_new_backend(dispatcher: HotkeyDispatcher, monkeypatch):
    """building block: register() returns True on success and"""
    new_backend = MagicMock()
    new_backend.is_alive.return_value = True
    monkeypatch.setattr(
        "voice_typer.server.hotkey_dispatcher.create_hotkey_backend",
        MagicMock(return_value=new_backend),
    )

    result = dispatcher.register()

    assert result is True
    assert dispatcher._hotkey_backend is new_backend
    new_backend.start.assert_called_once()


def test_register_failure_with_no_existing_backend_leaves_field_none(dispatcher: HotkeyDispatcher, monkeypatch):
    """First-time register() failure leaves _hotkey_backend as None"""
    assert dispatcher._hotkey_backend is None

    monkeypatch.setattr(
        "voice_typer.server.hotkey_dispatcher.create_hotkey_backend",
        MagicMock(side_effect=RuntimeError("no display")),
    )

    result = dispatcher.register()

    assert result is False
    assert dispatcher._hotkey_backend is None


# negative: restart() must NOT restore on success path ──────


def test_restart_does_not_restore_hotkey_on_success(dispatcher: HotkeyDispatcher, monkeypatch):
    """G4-H-17 (negative test): when ``register()`` SUCCEEDS, the new"""
    assert dispatcher._app.config.hotkey == "<f2>"
    old_backend = MagicMock()
    old_backend.is_alive.return_value = True
    dispatcher._hotkey_backend = old_backend

    dispatcher._app.config.save.reset_mock()
    dispatcher._app.config.save.return_value = True

    new_backend = MagicMock()
    new_backend.is_alive.return_value = True
    factory = MagicMock(return_value=new_backend)
    monkeypatch.setattr("voice_typer.server.hotkey_dispatcher.create_hotkey_backend", factory)

    dispatcher.restart("<f8>")

    # New hotkey is kept (not restored to <f2>).
    assert dispatcher._app.config.hotkey == "<f8>"

    # Only ONE save (the pre-register save), no restoration save.
    assert dispatcher._app.config.save.call_count == 1

    # New backend installed, OLD stopped.
    assert dispatcher._hotkey_backend is new_backend
    old_backend.stop.assert_called_once()

    # Tray label shows the new hotkey.
    dispatcher._app.tray.set_hotkey.assert_called_once_with("<f8>")


# ── platform-gated push-to-talk guard (register / restart) ─────────


class TestPushToTalkRegistrationGuard:
    """A direct register()/restart() call must not install a PTT spec the
    listeners cannot deliver, whatever the caller passes."""

    @pytest.mark.parametrize("entry_point", ["register", "restart"])
    def test_macos_caps_push_to_talk_falls_back_to_f2(self, entry_point: str, monkeypatch) -> None:
        from voice_typer.server.config_validators import hotkey as hotkey_validators

        monkeypatch.setattr(hotkey_validators, "_platform_key", lambda: "darwin")
        app = _make_mock_app(hotkey="<caps_lock>", recording_mode="push_to_talk")
        dispatcher = HotkeyDispatcher(app)
        backend = MagicMock()
        backend.is_alive.return_value = True
        factory = MagicMock(return_value=backend)
        monkeypatch.setattr("voice_typer.server.hotkey_dispatcher.create_hotkey_backend", factory)

        if entry_point == "register":
            dispatcher.register()
        else:
            dispatcher.restart("<caps_lock>")

        factory.assert_any_call("<f2>", role="dictation")
        assert app.config.hotkey == "<f2>"

    @pytest.mark.parametrize("entry_point", ["register", "restart"])
    def test_windows_caps_push_to_talk_registers_untouched(self, entry_point: str, monkeypatch) -> None:
        from voice_typer.server.config_validators import hotkey as hotkey_validators

        monkeypatch.setattr(hotkey_validators, "_platform_key", lambda: "win32")
        app = _make_mock_app(hotkey="<caps_lock>", recording_mode="push_to_talk")
        dispatcher = HotkeyDispatcher(app)
        backend = MagicMock()
        backend.is_alive.return_value = True
        monkeypatch.setattr(
            "voice_typer.server.hotkey_dispatcher.create_hotkey_backend",
            MagicMock(return_value=backend),
        )

        if entry_point == "register":
            dispatcher.register()
        else:
            dispatcher.restart("<caps_lock>")

        assert app.config.hotkey == "<caps_lock>"


def test_dispatcher_test_spec_is_valid_on_every_platform(monkeypatch) -> None:
    """The spec these dispatcher tests standardise on must be bindable
    everywhere, or macOS CI silently exercises a rejected hotkey."""
    from voice_typer.server.config_validators import hotkey as hotkey_validators

    for platform in ("win32", "darwin", "linux"):
        # Bind ``platform`` as a default arg so each iteration checks its own
        # platform (a bare ``lambda: platform`` would late-bind the loop var).
        monkeypatch.setattr(hotkey_validators, "_platform_key", lambda p=platform: p)
        code, message = hotkey_validators._validate_hotkey_code("<f9>")
        assert code is None, f"<f9> is invalid on {platform}: {code} ({message})"


def test_dispatcher_test_specs_are_valid_on_every_platform():
    """The specs these dispatcher tests bind must validate on win32, darwin and linux.

    Regression guard: a platform-only spec (e.g. ``<f13>`` on darwin, or a
    media key off the Linux listener) turns a suite green on one OS and red
    on CI.
    """
    from voice_typer.server.config_validators.hotkey import _KEY_VOCABULARY, _validate_hotkey_code
    from voice_typer.server.hotkey_spec import parse_hotkey

    for spec in ("<f2>", "<f3>", "<f4>", "<f5>", "<f6>", "<f7>", "<f8>", "<f9>"):
        parsed = parse_hotkey(spec)
        assert parsed.keys, f"{spec} has no keys"
        for key in parsed.keys:
            meta = _KEY_VOCABULARY.get(key)
            assert meta is not None, f"{spec}: unknown key {key!r}"
            for platform in ("win32", "darwin", "linux"):
                assert platform in meta["platforms"], f"{spec}: {key!r} is not delivered on {platform}"
        assert _validate_hotkey_code(spec)[0] is None, f"{spec} is invalid on the running platform"


# ── spawn-then-swap: no dead window, exactly one live generation ─────


def _capturing_backend(callbacks: dict, name: str) -> MagicMock:
    backend = MagicMock(name=name)
    backend.is_alive.return_value = True
    backend.start.side_effect = lambda cb: callbacks.__setitem__(name, cb)
    return backend


def _register_old(dispatcher: HotkeyDispatcher, monkeypatch, old_backend: MagicMock) -> None:
    monkeypatch.setattr(
        "voice_typer.server.hotkey_dispatcher.create_hotkey_backend",
        MagicMock(return_value=old_backend),
    )
    assert dispatcher.register() is True
    assert dispatcher._hotkey_backend is old_backend


def test_press_during_spawn_dispatches_once_via_old_never_new(dispatcher: HotkeyDispatcher, monkeypatch):
    """A press while the new backend is spawning dispatches exactly
    once via the OLD generation; the new backend's events drop until
    the generation swap. After the swap the new generation owns the
    key and the old callback is stale."""
    from voice_typer.server.keyboard_ownership import keyboard_ownership

    keyboard_ownership().set_owner("normal", reason="test")
    callbacks: dict[str, object] = {}
    old_backend = _capturing_backend(callbacks, "old")
    _register_old(dispatcher, monkeypatch, old_backend)
    old_callback = callbacks["old"]

    new_backend = MagicMock(name="new")
    new_backend.is_alive.return_value = True

    def start_new(callback) -> None:
        callbacks["new"] = callback
        # Spawn window: the old backend must still be running (not yet
        # stopped) and still be the live generation.
        old_backend.stop.assert_not_called()
        old_callback()  # press on the old binding: dispatches
        callback()  # same press seen by the new backend: drops (not yet armed)

    new_backend.start.side_effect = start_new
    monkeypatch.setattr(
        "voice_typer.server.hotkey_dispatcher.create_hotkey_backend",
        MagicMock(return_value=new_backend),
    )

    dispatcher.restart("<f3>")

    # Exactly one dispatch during the spawn window (via old).
    assert dispatcher._app.toggle_dictation.call_count == 1
    # Swap happened exactly once; old stopped last.
    assert dispatcher._callback_generation == 1
    old_backend.stop.assert_called_once()
    assert dispatcher._hotkey_backend is new_backend

    # After the swap: old-generation events drop, new ones dispatch.
    old_callback()
    assert dispatcher._app.toggle_dictation.call_count == 1
    callbacks["new"]()
    assert dispatcher._app.toggle_dictation.call_count == 2


def test_old_generation_queued_callback_after_swap_is_dropped(dispatcher: HotkeyDispatcher, monkeypatch):
    """A late line arriving on the old backend after the swap invokes
    the old-generation callback, which must no-op."""
    from voice_typer.server.keyboard_ownership import keyboard_ownership

    keyboard_ownership().set_owner("normal", reason="test")
    callbacks: dict[str, object] = {}
    old_backend = _capturing_backend(callbacks, "old")
    _register_old(dispatcher, monkeypatch, old_backend)
    old_callback = callbacks["old"]

    new_backend = _capturing_backend(callbacks, "new")
    monkeypatch.setattr(
        "voice_typer.server.hotkey_dispatcher.create_hotkey_backend",
        MagicMock(return_value=new_backend),
    )

    dispatcher.restart("<f3>")

    dispatcher._app.toggle_dictation.reset_mock()
    old_callback()
    old_callback()
    dispatcher._app.toggle_dictation.assert_not_called()
    # The aux matchers were pulled off the old shared native at swap.
    old_backend._native.remove_extra_matcher.assert_any_call("esc")
    old_backend._native.remove_extra_matcher.assert_any_call("repaste")


def test_spawn_failure_leaves_old_backend_dispatching(dispatcher: HotkeyDispatcher, monkeypatch):
    """If the new backend cannot spawn, no swap happens: the old
    backend is untouched (never stopped) and keeps dispatching."""
    from voice_typer.server.keyboard_ownership import keyboard_ownership

    keyboard_ownership().set_owner("normal", reason="test")
    callbacks: dict[str, object] = {}
    old_backend = _capturing_backend(callbacks, "old")
    _register_old(dispatcher, monkeypatch, old_backend)
    old_callback = callbacks["old"]

    factory = MagicMock(side_effect=RuntimeError("binary missing"))
    monkeypatch.setattr("voice_typer.server.hotkey_dispatcher.create_hotkey_backend", factory)

    dispatcher.restart("<f9>")

    old_backend.stop.assert_not_called()
    assert dispatcher._hotkey_backend is old_backend
    assert dispatcher._callback_generation == 0
    assert dispatcher._app.config.hotkey == "<f2>"
    old_callback()
    dispatcher._app.toggle_dictation.assert_called_once()


def test_restart_same_spec_reuses_pooled_backend_without_bump(dispatcher: HotkeyDispatcher, monkeypatch):
    """Restarting to the SAME spec hits the pool fast-path and returns
    the old backend itself: no stop, no generation bump, and its
    existing callback keeps dispatching."""
    from voice_typer.server.keyboard_ownership import keyboard_ownership

    keyboard_ownership().set_owner("normal", reason="test")
    callbacks: dict[str, object] = {}
    old_backend = _capturing_backend(callbacks, "old")
    _register_old(dispatcher, monkeypatch, old_backend)
    old_callback = callbacks["old"]

    dispatcher.restart("<f2>")

    old_backend.stop.assert_not_called()
    assert dispatcher._hotkey_backend is old_backend
    assert dispatcher._callback_generation == 0
    old_callback()
    dispatcher._app.toggle_dictation.assert_called_once()
