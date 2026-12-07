"""Hotkey backend restart and shutdown for the hotkey dispatcher.

Split out of ``voice_typer.server.hotkey_dispatcher`` (one concern per
file). The facade keeps the class, the public names and every
monkeypatch seam; this module owns the moved bodies only.
"""

from __future__ import annotations

import concurrent.futures
import contextlib
import logging
from typing import TYPE_CHECKING, Any

from voice_typer.server.branding import APP_NAME
from voice_typer.server.hotkeys import HotkeyBackend
from voice_typer.server.i18n import t as i18n_t

log = logging.getLogger("voice_typer.server.hotkey_dispatcher")


class HotkeyLifecycleMixin:
    """Backend restart and shutdown.

    Host-state contract: the declarations below are attributes
    the facade ``__init__`` (or a sibling mixin) owns.

    The TYPE_CHECKING stubs name sibling-mixin methods this
    class calls through the composed ``HotkeyDispatcher``.
    """

    _app: Any
    _callback_generation: int
    _callback_generation_lock: Any
    _pending_callback_generation: int | None
    _esc_callback: Any
    _esc_spec: str | None
    _hotkey_backend: HotkeyBackend | None
    _repaste_callback: Any
    _repaste_spec: str | None
    _shared_backend: HotkeyBackend | None
    _shared_backend_pool: dict[str, HotkeyBackend]

    if TYPE_CHECKING:

        def _cancel_ptt_safety_timer(self) -> None: ...
        def _create_and_start_main_backend(self, hotkey_str: str) -> HotkeyBackend: ...
        def _force_caps_lock_off_for_spec(self, hotkey_spec: str) -> None: ...
        def _untrack_pooled_backend(self, backend: HotkeyBackend | None) -> None: ...

    def restart(self, hotkey: str, previous_hotkey: str | None = None) -> None:
        """Re-register the global hotkey after settings change.

        validate hotkey before mutating config.

        spawn-then-swap: the NEW backend is created and started FIRST,
        the OLD backend stops LAST. The new backend's dictation
        callback captures the reserved next generation, so its events
        drop until the swap publishes that generation; the old callback
        (live generation) keeps dispatching through the spawn window.
        The swap is one generation bump under
        ``_callback_generation_lock`` (see ``_make_dictation_callback``),
        so at most one generation can dispatch at any instant — no
        double-toggle while both hooks are installed, and no dead
        window where neither binding is installed (presses reached the
        foreground app; an old Caps press toggled OS Caps Lock ON).
        ESC/repaste matchers are repooled onto the new backend inside
        ``_create_and_start_main_backend`` and pulled off the old
        shared native at the swap point, so they follow the same swap.

        Fallback restore on failure: if ``register()`` fails (e.g. the
        new hotkey spec is invalid or the OS rejects it because
        another app claimed it), the OLD backend's hotkey spec is
        restored to ``app.config.hotkey`` and a fresh backend is
        created with the OLD spec so the user is never left without a
        working dictation hotkey. This preserves the  user-facing
        contract ("restart failure keeps the previous hotkey working")
        while eliminating the double-backend window.

        on failure, ``register()`` already shows the tray
        notification naming the rejected hotkey; we don't duplicate
        it here. If fallback restore ALSO fails, the user is left
        without a hotkey and a separate ERROR-level log line is
        emitted so operators can diagnose.
        """
        app = self._app
        from voice_typer.server.config_validators import _validate_hotkey
        from voice_typer.server.config_validators.hotkey import _ptt_fallback_hotkey

        validation_error = _validate_hotkey(hotkey)
        if validation_error is not None:
            log.warning("[HOTKEY] restart(%r) rejected: %s", hotkey, validation_error)
            with contextlib.suppress(Exception):
                app.tray.notify(
                    APP_NAME,
                    i18n_t(
                        "notify.hotkey_dispatcher.invalid_hotkey",
                        hotkey=hotkey,
                        validation_error=validation_error,
                    ),
                )
            return
        # Same platform-gated push-to-talk guard as register(): a direct
        # restart() call may not install an undeliverable combination.
        ptt_fallback = _ptt_fallback_hotkey(hotkey, getattr(app.config, "recording_mode", None))
        if ptt_fallback is not None:
            log.warning(
                "[HOTKEY] restart(%r) cannot drive push-to-talk, using %r instead",
                hotkey,
                ptt_fallback,
            )
            hotkey = ptt_fallback
        # The OLD hotkey spec: the caller captured it before Config was
        # mutated (the set_config path setattr's the new spec before side
        # effects run, so ``app.config.hotkey`` here may already be new).
        # Direct callers pass nothing and get the still-current spec.
        old_hotkey_str = previous_hotkey if previous_hotkey is not None else app.config.hotkey
        old_backend = self._hotkey_backend

        app.config.hotkey = hotkey
        if not app.config.save():
            log.warning("[HOTKEY] config.save() returned False, hotkey change may not persist")
            app.tray.notify(
                APP_NAME,
                i18n_t("notify.hotkey_dispatcher.save_failed"),
            )

        # Spawn the NEW backend FIRST (not yet armed: its callback
        # captures the reserved next generation and drops events until
        # the swap publishes it), swap generations, stop the OLD
        # backend LAST. If the spawn fails, no swap happened and the
        # old backend remains running untouched.
        next_generation = getattr(self, "_callback_generation", 0) + 1
        self._pending_callback_generation = next_generation
        new_backend: HotkeyBackend | None = None
        try:
            new_backend = self._create_and_start_main_backend(hotkey)
            register_ok = True
        except Exception as exc:
            register_ok = False
            log.warning(
                "[HOTKEY] restart register failed for %r: %s",
                hotkey,
                exc,
            )
            # mirror ``register()``'s tray notification on failure so
            with contextlib.suppress(Exception):
                app.tray.notify(
                    APP_NAME,
                    i18n_t("notify.hotkey_dispatcher.register_failed", hotkey=hotkey),
                )
        finally:
            self._pending_callback_generation = None

        if register_ok:
            # ``register_ok`` implies a backend was returned.
            if new_backend is not None and new_backend is not old_backend:
                # Aux matchers follow the same swap: they were repooled
                # onto the new shared backend inside
                # ``_create_and_start_main_backend``; pull them off the
                # old shared native before the swap point.
                if old_backend is not None:
                    old_native = getattr(old_backend, "_native", None)
                    if old_native is not None and hasattr(old_native, "remove_extra_matcher"):
                        for role in ("esc", "repaste"):
                            with contextlib.suppress(Exception):
                                old_native.remove_extra_matcher(role)
                # Atomic swap: one generation bump under the dispatch
                # lock (callbacks check+dispatch under the same lock).
                generation_lock = getattr(self, "_callback_generation_lock", None) or contextlib.nullcontext()
                with generation_lock:
                    self._callback_generation = next_generation
                self._hotkey_backend = new_backend
                # Stop the OLD backend LAST.
                if old_backend is not None:
                    # A push-to-talk recording in flight stops NOW via the
                    # old backend's release wiring; stopping the backend
                    # alone would strand it until the 60s safety timer.
                    release_callback = getattr(old_backend, "_on_release_callback", None)
                    recorder = getattr(app, "recorder", None)
                    if recorder is not None and getattr(recorder, "recording", False) and callable(release_callback):
                        try:
                            release_callback()
                        except Exception:
                            log.exception("[HOTKEY] PTT release stop on rebind raised")
                    # Untrack from the per-spec pool BEFORE stopping.
                    self._untrack_pooled_backend(old_backend)
                    try:
                        old_backend.stop()
                    except Exception:
                        log.exception("[HOTKEY] Failed to stop previous backend after restart")
                # Rebinding away from Caps Lock: the old listener is gone,
                # so clear any leftover OS Caps Lock ON state now.
                if "caps_lock" in (old_hotkey_str or "").lower():
                    self._force_caps_lock_off_for_spec(old_hotkey_str)
            elif new_backend is not None:
                # Pool fast-path returned the OLD backend itself (same
                # spec): same live backend, same callback generation,
                # nothing to swap or stop.
                self._hotkey_backend = new_backend
        else:
            # registration failed; no swap happened, the OLD backend
            # was never stopped and keeps dispatching.
            if old_backend is not None:
                log.warning(
                    "[HOTKEY] restart failed; restoring previous hotkey %r",
                    old_hotkey_str,
                )
                app.config.hotkey = old_hotkey_str
                with contextlib.suppress(Exception):
                    app.config.save()
                try:
                    self._hotkey_backend = self._create_and_start_main_backend(old_hotkey_str)
                except Exception:
                    log.exception(
                        "[HOTKEY] Failed to restore previous backend (hotkey=%r), "
                        "user is left without a dictation hotkey",
                        old_hotkey_str,
                    )
                    with contextlib.suppress(Exception):
                        app.tray.notify(
                            APP_NAME,
                            i18n_t(
                                "notify.hotkey_dispatcher.restore_failed",
                                hotkey=old_hotkey_str,
                            ),
                        )
            else:
                # No OLD backend to restore, register() failure leaves
                log.warning("[HOTKEY] restart did not install a new backend, no previous backend to restore")

        app.tray.set_hotkey(app.config.hotkey)

    def stop_all(self) -> None:
        """Stop all hotkey backends (called during app shutdown).

        each backend's ``stop()`` runs in a worker thread under
        a hard 3s budget shared across all three backends. Previously
        ``stop_all`` called ``backend.stop()`` sequentially with no
        timeout, a single hung native backend (Win32
        ``UnregisterHotKey`` + listener-thread join, Wayland
        ``wl_display`` teardown, pynput listener join) could block the
        shutdown sequence for up to ~15s (3 backends × 5s join each).
        Backends that miss the 3s budget are leaked (their worker
        thread keeps running) and a warning is logged; every native
        listener thread is a daemon, so process exit still terminates
        it. ``stop()`` failures inside the budget are swallowed (logged
        at debug) so a poisoned backend doesn't abort the rest of
        shutdown, same contract as before.

        Implementation note: we do NOT use the ``with`` block on the
        ``ThreadPoolExecutor`` because ``__exit__`` calls
        ``shutdown(wait=True)`` which would block until every submitted
        future completes, defeating the 3s budget. Instead we call
        ``shutdown(wait=False, cancel_futures=True)`` so already-running
        workers are left to finish (or hang) in the background and the
        method returns as soon as ``concurrent.futures.wait`` does.
        """
        backend_attrs = ("_hotkey_backend", "_esc_backend", "_repaste_backend")
        live_attrs = [a for a in backend_attrs if getattr(self, a) is not None]
        if live_attrs:
            # NOT using ``with``: see docstring: ``__exit__`` would
            pool = concurrent.futures.ThreadPoolExecutor(max_workers=len(live_attrs))
            try:
                futures = {pool.submit(self._stop_one_backend, a): a for a in live_attrs}
                done, not_done = concurrent.futures.wait(futures, timeout=3.0)
                for fut in not_done:
                    log.warning(
                        "[HOTKEY] %s did not stop within 3s budget, proceeding anyway",
                        futures[fut],
                    )
                # Surface any exception raised by a completed stop so
                for fut in done:
                    exc = fut.exception()
                    if exc is not None:
                        log.debug(
                            "[HOTKEY] %s stop() raised: %r",
                            futures[fut],
                            exc,
                            exc_info=True,
                        )
            finally:
                # drops any not-yet-started submissions (defensive —
                pool.shutdown(wait=False, cancel_futures=True)
        # clear the spec trackers so a post-shutdown register()
        self._esc_spec = None
        self._repaste_spec = None
        # Clear the stashed ESC / repaste callbacks and the shared
        self._esc_callback = None
        self._repaste_callback = None
        self._shared_backend = None
        # of the three role attributes, defensive).
        self._shared_backend_pool.clear()
        # cancel any armed PTT safety timer so a hot-restart
        self._cancel_ptt_safety_timer()

    def _stop_one_backend(self, backend_attr: str) -> None:
        """stop a single backend and clear its attribute.

        Runs inside a ``concurrent.futures.ThreadPoolExecutor`` worker
        so a hung ``stop()`` cannot block the 3s budget in
        :meth:`stop_all`. ``stop()`` failures are swallowed (logged at
        debug) so a poisoned backend doesn't abort the rest of shutdown.
        The attribute is cleared UNCONDITIONALLY after ``stop()`` returns
        or raises, the post-stop code paths (and the test suite) treat
        ``None`` as "no backend", so leaving a partially-stopped backend
        in place would be worse than a clean None.
        """
        backend = getattr(self, backend_attr)
        if backend is None:
            return
        # Untrack from the per-spec pool BEFORE stopping so the count
        self._untrack_pooled_backend(backend)
        try:
            backend.stop()
        except Exception:
            log.debug("[HOTKEY] Failed to stop %s", backend_attr, exc_info=True)
        setattr(self, backend_attr, None)
