"""Model switch/change helpers."""

from __future__ import annotations

import logging
import threading
from contextlib import suppress
from typing import TYPE_CHECKING, cast

from voice_typer.server import i18n
from voice_typer.server.asr_errors import ModelIntegrityError, ModelNotDownloadedError
from voice_typer.server.asr_registry import AsrBackendRegistry
from voice_typer.server.branding import APP_NAME
from voice_typer.server.model_manager._backend_names import (
    ASR_BACKEND_NAMES,
    AsrBackendName,
    _backend_for_model_size,
)
from voice_typer.server.model_manager._change_events import ChangeEventsMixin
from voice_typer.server.model_registry import NO_MODEL_SIZE
from voice_typer.server.tray_types import AppState

if TYPE_CHECKING:
    # Type-only import to avoid the import cycle (app.py constructs the
    from voice_typer.server.app import LausuApp

log = logging.getLogger("voice_typer.server.model_manager")


def _quoted_backend_names() -> str:
    """Render the legal backend names for the ``set_active_backend`` error."""
    return ", ".join(f"'{name}'" for name in ASR_BACKEND_NAMES)


def _friendly_model_label(model_size: str, backend: str) -> str:
    """User-facing model name for switch logs (never the raw id alone)."""
    if not model_size or model_size == NO_MODEL_SIZE:
        return "no model"
    try:
        from voice_typer.server.model_registry import get_model_metadata

        meta = get_model_metadata(model_size)
        if meta is not None:
            if meta.display_name:
                return meta.display_name
            if meta.backend in ("whisper", "distil-whisper"):
                return f"Whisper {' '.join(part[:1].upper() + part[1:] for part in model_size.split('-') if part)}"
            return meta.name
    except Exception:
        pass
    if backend in ("whisper", "distil-whisper"):
        return f"Whisper {' '.join(part[:1].upper() + part[1:] for part in model_size.split('-') if part)}"
    return model_size


class ChangeMixin(ChangeEventsMixin):
    # Members provided by the composed ``ModelManager`` (manager.py):
    _app: LausuApp
    _registry: AsrBackendRegistry
    _model_change_lock: threading.RLock
    _pending_model_change: str | None
    _pending_backend_change: str | None
    _model_change_thread: threading.Thread | None
    _backend_change_thread: threading.Thread | None
    _pending_apply_thread: threading.Thread | None
    _pending_apply_lock: threading.Lock
    _applying_pending_change: bool

    if TYPE_CHECKING:
        # Methods provided by the sibling mixins at runtime
        def _notify_model_load_refused(self, exc: Exception, backend: str | None = None) -> str: ...

        def _mark_deliberately_unloaded(self, backend_name: str | None) -> None: ...

        def _clear_deliberately_unloaded(self, backend_name: str | None) -> None: ...

        def _on_load_success(self, backend_name: str) -> None: ...

        def _ensure_engine(self, backend_name: str) -> None: ...

        def touch_model(self, backend_name: str) -> None: ...

        def _evict_lru_model(self) -> None: ...

        def cancel_idle_unload_timer(self) -> None: ...

    def change_model(self, model_size: str) -> dict:
        """Apply a model change for future dictation sessions (non-blocking).

        Returns
        """
        from voice_typer.server.gguf_model_registry import normalize_model_key

        model_size = normalize_model_key(model_size)
        # cancel any pending idle-unload timer before starting
        self.cancel_idle_unload_timer()
        old_backend = self._app.config.asr_backend
        old_model_size = self._app.config.model_size
        # Determine new backend (mirrors _change_model_setattr_phase
        new_backend = _backend_for_model_size(model_size)
        # No-op guard: re-selecting the already-LOADED model (tray menu
        if model_size and model_size == old_model_size and self._is_model_loaded(model_size):
            log.info(
                "[MODEL] change_model(%s): already the loaded model, skipping reload",
                model_size,
            )
            return {
                "status": "ready",
                "previous": {"backend": old_backend, "model_size": old_model_size},
                "pending": {"backend": new_backend, "model_size": model_size},
            }
        # spawn background daemon thread for the full cycle.
        self._change_model_background(model_size, old_backend=old_backend, old_model_size=old_model_size)
        return {
            "status": "loading",
            "previous": {"backend": old_backend, "model_size": old_model_size},
            "pending": {"backend": new_backend, "model_size": model_size},
        }

    def _is_model_loaded(self, model_size: str) -> bool:
        """True when the engine for ``model_size`` is registered AND loaded."""
        try:
            engine = self._registry.get(_backend_for_model_size(model_size))
        except Exception:
            return False
        return engine is not None and bool(getattr(engine, "is_loaded", False))

    def _change_model_background(
        self,
        model_size: str,
        *,
        old_backend: str | None = None,
        old_model_size: str | None = None,
    ) -> None:
        """Spawn a daemon thread to run ``_change_model_blocking``."""
        thread = threading.Thread(
            target=self._change_model_blocking,
            args=(model_size, old_backend, old_model_size),
            name="ModelChange",
            daemon=True,
        )
        # Track the thread BEFORE start so callers joining
        self._model_change_thread = thread
        thread.start()
        # track the thread centrally so shutdown_all() can
        try:
            self._app._thread_registry.register(
                name="ModelChange",
                thread=thread,
                stop_event=None,
                join_timeout=3.0,
            )
        except Exception:
            log.debug(
                "[MODEL] Failed to register ModelChange thread with thread_registry",
                exc_info=True,
            )

    def _change_model_blocking(
        self,
        model_size: str,
        old_backend: str | None = None,
        old_model_size: str | None = None,
    ) -> None:
        """Synchronous model change (for test compat and direct callers)."""
        # cancel any pending idle-unload timer before starting
        self.cancel_idle_unload_timer()
        # outer = _config_mutation_lock (app-level, governs config
        with self._model_change_lock:
            # A running media job owns the engine it started with. Wait for
            # those leases BEFORE anything is unloaded or persisted; a
            # refused wait leaves both the old engine and config untouched.
            if not self._defer_switch_to_running_media_jobs():
                return
            # Step 1: setattr + save + unload-old under config lock.
            with self._app._config_mutation_lock:
                new_backend, old_backend, deferred = self._change_model_setattr_phase(
                    model_size,
                    old_backend=old_backend,
                    old_model_size=old_model_size,
                )
                if deferred:
                    # Recording in progress, config saved, deferred
                    return
                # Unload + unregister + clear legacy fields.
                self._change_model_unload_phase(new_backend, old_backend)
            # _config_mutation_lock released here. _model_change_lock
            if model_size == NO_MODEL_SIZE:
                failure_reason = None
            else:
                failure_reason = self._change_model_load_phase(new_backend, model_size)
        # Publish asr_backend_ready ONLY on success. On failure, publish
        if failure_reason is None:
            self._publish_backend_ready_event(new_backend, model_size)
        else:
            self._publish_backend_load_failed_event(
                new_backend,
                model_size,
                failure_reason=failure_reason,
            )

    def _change_model_setattr_phase(
        self,
        model_size: str,
        *,
        old_backend: str | None = None,
        old_model_size: str | None = None,
    ) -> tuple[str, str, bool]:
        """Step 1a: determine backend, setattr + save config.

        Returns ``(new_backend, old_backend, deferred)``. ``deferred`` is True when
        """
        new_backend: AsrBackendName = _backend_for_model_size(model_size)

        # Captured synchronously in change_model() before the config can
        # be overwritten by a racing set_config apply; fall back to the
        # live config for direct (synchronous) callers.
        if old_backend is None:
            old_backend = self._app.config.asr_backend
        if old_model_size is None:
            old_model_size = getattr(self._app.config, "model_size", "")
        log.info(
            "[MODEL] Changing model: %s (%s) -> %s (%s)",
            _friendly_model_label(old_model_size, old_backend),
            old_backend,
            _friendly_model_label(model_size, new_backend),
            new_backend,
        )

        self._app.config.asr_backend = new_backend
        self._app.config.model_size = model_size
        if not self._app.config.save():
            log.warning("[MODEL] config.save() returned False, model change may not persist")

        # A pending-apply worker is the sanctioned end-of-cycle applier:
        # it must not re-defer onto itself when the next recording has
        # already opened the mic (decode pinning + ready-wait cover it).
        if not getattr(self, "_applying_pending_change", False) and (
            self._app.recorder.recording or not self._app._busy_event.is_set()
        ):
            log.info(
                "[CONFIG] Model changed to %s (%s); applying after active work",
                _friendly_model_label(model_size, new_backend),
                new_backend,
            )
            # capture the request so the next _start_dictation
            self._pending_model_change = model_size
            self._app.tray.notify(
                APP_NAME,
                i18n.t("notify.model_manager.change_deferred", model=model_size),
            )
            return new_backend, old_backend, True
        return new_backend, old_backend, False

    def _change_model_unload_phase(self, new_backend: str, old_backend: str) -> None:
        """Step 1b: unload + unregister + clear legacy fields for the OLD backend."""
        # Deliberate unload, the old backend is being swapped out for a
        self._mark_deliberately_unloaded(old_backend)
        # Unload old backend via registry
        self._registry.unload(old_backend)
        # #2 UNREGISTER the old backend so _ensure_engine
        self._registry.unregister(old_backend)
        self._model_load_attempted = False

        # Clear old engine fields. The old ``whisper`` case
        if old_backend == "parakeet":
            self._parakeet_engine = None
        elif old_backend == "qwen":
            self._qwen_engine = None

    def _defer_switch_to_running_media_jobs(self) -> bool:
        """Wait for media leases; cancel and re-wait before unloading.

        Returns False when the switch must be refused outright (a job still
        holds the engine after being cancelled), so the caller can leave the
        old engine loaded instead of tearing it down mid-flight.
        """
        from voice_typer.server.media_ingest.lease import (
            MODEL_SWITCH_LEASE_CANCEL_GRACE_S,
            MODEL_SWITCH_LEASE_TIMEOUT_S,
            get_lease_gate,
        )

        lease = get_lease_gate()
        running = lease.active()
        if running == 0:
            return True
        log.info(
            "[MEDIA] model switch waiting for %d running media job(s) (%s)",
            running,
            ", ".join(sorted(lease.engines())),
        )
        if lease.wait_for_idle(MODEL_SWITCH_LEASE_TIMEOUT_S):
            log.info("[MEDIA] model switch: media jobs finished, continuing")
            return True

        cancelled = self._cancel_media_jobs_for_model_change()
        log.warning(
            "[MEDIA] model switch: %d job(s) still running after %.0fs; cancelled %d and waiting %.0fs",
            lease.active(),
            MODEL_SWITCH_LEASE_TIMEOUT_S,
            cancelled,
            MODEL_SWITCH_LEASE_CANCEL_GRACE_S,
        )
        if lease.wait_for_idle(MODEL_SWITCH_LEASE_CANCEL_GRACE_S):
            return True

        stuck = lease.active()
        log.error(
            "[MEDIA] refusing the model switch: %d media job(s) still hold the engine (%s) "
            "after cancellation; keeping the current model loaded",
            stuck,
            ", ".join(sorted(lease.engines())),
        )
        # The ack already said "loading", so the refusal has to reach the
        # renderer or the switch spinner never resolves.
        self._publish_model_switch_refused_event(stuck)
        with suppress(Exception):
            self._app.tray.notify(APP_NAME, i18n.t("notify.model_manager.switch_refused_media"))
        return False

    def _cancel_media_jobs_for_model_change(self) -> int:
        """Cancel every running media job with an explained reason."""
        from voice_typer.server.media_ingest.errors import MODEL_CHANGED
        from voice_typer.server.media_ingest.jobs import get_job_manager

        cancelled = get_job_manager().cancel(reason=MODEL_CHANGED)
        if not cancelled:
            return 0
        log.warning(
            "[MEDIA] cancelled %d job(s) because the active model is changing: %s",
            len(cancelled),
            ", ".join(cancelled),
        )
        try:
            from voice_typer.server import event_bus

            event_bus.publish(
                {
                    "type": "media_jobs_cancelled_for_model_change",
                    "data": {"count": len(cancelled)},
                }
            )
        except Exception:  # noqa: BLE001, best-effort push
            log.debug("[MEDIA] cancellation event publish failed", exc_info=True)
        return len(cancelled)

    def unload_backend_for_delete(self, backend: str) -> None:
        """Unload + unregister ``backend`` ahead of deleting its files."""
        with self._model_change_lock:
            self._mark_deliberately_unloaded(backend)
            self._registry.unload(backend)
            self._registry.unregister(backend)
            self._model_load_attempted = False
            if backend == "parakeet":
                self._parakeet_engine = None
            elif backend == "qwen":
                self._qwen_engine = None

    def _change_model_load_phase(self, new_backend: str, model_size: str) -> str | None:
        """Step 2: construct + load the new engine.

        Returns
        """
        # Create new engine object via registry.create()
        self._ensure_engine(new_backend)

        def on_progress(msg: str):
            self._app.tray.set_state(AppState.LOADING, msg)

        try:
            success = self._registry.load_active(progress_callback=on_progress)
            if success:
                self._on_load_success(new_backend)
                self._app.tray.invalidate_menu_cache()
                return None
            log.warning(
                "[MODEL] %s model failed to load (model_size=%s)",
                new_backend.title(),
                model_size,
            )
            self._app.tray.set_state(
                AppState.ERROR,
                i18n.t(
                    "state.model_manager.backend_failed",
                    backend=new_backend.title(),
                ),
            )
            return f"{new_backend.title()} model failed to load"
        except (ModelNotDownloadedError, ModelIntegrityError) as exc:
            return self._notify_model_load_refused(exc, backend=new_backend)
        except Exception as exc:
            log.exception("[MODEL] Model load failed: %s", exc)
            self._app.tray.set_state(
                AppState.ERROR,
                i18n.t(
                    "state.model_manager.model_failed",
                    error=i18n.t("errors.unknownBackend"),
                ),
            )
            return f"load_active raised: {exc}"

    # set_active_backend, switch ASR backend WITHOUT changing
    def set_active_backend(self, backend: str) -> dict:
        """Switch the active ASR backend WITHOUT changing ``model_size`` (non-blocking).

        Returns
        """
        if backend not in ASR_BACKEND_NAMES:
            raise ValueError(
                f"set_active_backend: unknown backend {backend!r}. Expected one of: {_quoted_backend_names()}."
            )
        # ``backend`` passed the allowlist above; rebind to the Literal
        backend = cast(AsrBackendName, backend)
        # cancel any pending idle-unload timer before starting
        self.cancel_idle_unload_timer()
        old_backend = self._app.config.asr_backend
        old_model_size = self._app.config.model_size
        # Fast-path no-op: if the backend is already active, don't
        if old_backend == backend:
            return {
                "status": "ready",
                "previous": {"backend": old_backend, "model_size": old_model_size},
                "pending": {"backend": backend, "model_size": old_model_size},
            }
        # busy/recording guard, mirroring ``change_model``'s
        # Background thread re-checks recorder.recording under the lock in _blocking.
        try:
            is_recording = bool(self._app.recorder.recording)
            is_busy = not self._app._busy_event.is_set()
        except Exception:
            log.debug(
                "[MODEL] busy/recording check in set_active_backend failed (non-fatal)",
                exc_info=True,
            )
            is_recording = False
            is_busy = False
        if is_recording or is_busy:
            log.info(
                "[CONFIG] Backend change to %s; applying after active work",
                backend,
            )
            # Persist the new backend so a crash mid-recording doesn't
            self._app.config.asr_backend = backend
            if not self._app.config.save():
                log.warning("[MODEL] config.save() returned False during set_active_backend (deferred)")
            # Capture the request, ``apply_pending_model_change`` will
            self._pending_backend_change = backend
            self._app.tray.notify(
                APP_NAME,
                i18n.t("notify.model_manager.backend_change_deferred", backend=backend),
            )
            return {
                "status": "deferred",
                "previous": {"backend": old_backend, "model_size": old_model_size},
                "pending": {"backend": backend, "model_size": old_model_size},
            }
        # spawn background daemon thread for the full cycle.
        self._set_active_backend_background(backend)
        return {
            "status": "loading",
            "previous": {"backend": old_backend, "model_size": old_model_size},
            "pending": {"backend": backend, "model_size": old_model_size},
        }

    def _set_active_backend_background(self, backend: str) -> None:
        """Spawn a daemon thread to run ``_set_active_backend_blocking``."""
        thread = threading.Thread(
            target=self._set_active_backend_blocking,
            args=(backend,),
            name="BackendChange",
            daemon=True,
        )
        # Track the thread BEFORE start (see ``_change_model_background``).
        self._backend_change_thread = thread
        thread.start()
        try:
            self._app._thread_registry.register(
                name="BackendChange",
                thread=thread,
                stop_event=None,
                join_timeout=3.0,
            )
        except Exception:
            log.debug(
                "[MODEL] Failed to register BackendChange thread with thread_registry",
                exc_info=True,
            )

    def _set_active_backend_blocking(self, backend: str) -> None:
        """Synchronous backend switch (for test compat and direct callers)."""
        if backend not in ASR_BACKEND_NAMES:
            raise ValueError(
                f"set_active_backend: unknown backend {backend!r}. Expected one of: {_quoted_backend_names()}."
            )
        # ``backend`` passed the allowlist above; rebind to the Literal
        backend = cast(AsrBackendName, backend)
        # cancel any pending idle-unload timer before starting
        self.cancel_idle_unload_timer()
        # Outer = _model_change_lock (held throughout the
        load_outcome: bool | None = None
        with self._model_change_lock:
            if not self._defer_switch_to_running_media_jobs():
                return
            with self._app._config_mutation_lock:
                old_backend = self._app.config.asr_backend
                if old_backend == backend:
                    # No-op, backend already active.
                    return
                # Re-check ``recorder.recording`` and ``_busy_event``
                try:
                    rec_now = bool(self._app.recorder.recording)
                    busy_now = not self._app._busy_event.is_set()
                except Exception:
                    log.debug(
                        "[MODEL] busy/recording re-check in _set_active_backend_blocking failed (non-fatal)",
                        exc_info=True,
                    )
                    rec_now = False
                    busy_now = False
                if (rec_now or busy_now) and not getattr(self, "_applying_pending_change", False):
                    log.info(
                        "[CONFIG] Backend change to %s deferred (recording=%s, "
                        "busy=%s at lock-acquire time); applying after active work",
                        backend,
                        rec_now,
                        busy_now,
                    )
                    # Persist the new backend so a crash mid-recording
                    self._app.config.asr_backend = backend
                    if not self._app.config.save():
                        log.warning(
                            "[MODEL] config.save() returned False during _set_active_backend_blocking (deferred)"
                        )
                    # Capture the request, ``apply_pending_model_change``
                    self._pending_backend_change = backend
                    self._app.tray.notify(
                        APP_NAME,
                        i18n.t("notify.model_manager.backend_change_deferred", backend=backend),
                    )
                    return
                log.info(
                    "[MODEL] Switching active backend: %s -> %s (model_size=%s unchanged)",
                    old_backend,
                    backend,
                    self._app.config.model_size,
                )
                # Unload old backend via the shared helper. Pass
                self._change_model_unload_phase(backend, old_backend)
                # Set config + persist
                self._app.config.asr_backend = backend
                if not self._app.config.save():
                    log.warning("[MODEL] config.save() returned False during set_active_backend")
                # Pre-construct new backend (no load yet).
                self._ensure_engine(backend)
            # _config_mutation_lock released. _model_change_lock still held.

            def on_progress(msg: str):
                self._app.tray.set_state(AppState.LOADING, msg)

            try:
                success = self._registry.load_active(progress_callback=on_progress)
                if success:
                    self._on_load_success(backend)
                    self._app.tray.invalidate_menu_cache()
                    load_outcome = True
                else:
                    log.warning(
                        "[MODEL] %s backend failed to load during set_active_backend",
                        backend.title(),
                    )
                    self._app.tray.set_state(
                        AppState.ERROR,
                        f"{backend.title()} backend failed to load",
                    )
                    load_outcome = False
            except (ModelNotDownloadedError, ModelIntegrityError) as exc:
                self._notify_model_load_refused(exc, backend=backend)
                load_outcome = False
            except Exception as exc:
                log.exception("[MODEL] set_active_backend load failed: %s", exc)
                self._app.tray.set_state(AppState.ERROR, f"Backend failed: {exc}")
                load_outcome = False
        # Publish asr_backend_ready ONLY on success. On failure, publish
        if load_outcome is True:
            self._publish_backend_ready_event(backend, self._app.config.model_size)
        elif load_outcome is False:
            self._publish_backend_load_failed_event(
                backend,
                self._app.config.model_size,
                failure_reason="load_active returned falsy or raised",
            )

    # apply a deferred model change captured during an active
    def apply_pending_model_change(self) -> bool:
        """If a model change was deferred during a previous recording,"""
        # ``getattr`` defensive: some test fixtures (and the legacy
        pending = self._pending_model_change
        pending_backend = getattr(self, "_pending_backend_change", None)
        if pending is None and pending_backend is None:
            return False
        # Clear both BEFORE applying to avoid re-entry on a crash.
        self._pending_model_change = None
        self._pending_backend_change = None
        applied = False
        if pending is not None:
            log.info("[MODEL] Applying deferred model change to %s", pending)
            # use the BLOCKING variant (not the non-blocking
            self._change_model_blocking(pending)
            applied = True
        if pending_backend is not None:
            log.info("[MODEL] Applying deferred backend change to %s", pending_backend)
            #  + : use the BLOCKING variant for the same
            self._set_active_backend_blocking(pending_backend)
            applied = True
        return applied

    def apply_pending_model_change_async(self) -> bool:
        """Kick the deferred apply on a daemon worker; never blocks the caller.

        Single-flight: a second kick while the worker runs is a no-op.
        Returns False when nothing is pending.
        """
        lock = getattr(self, "_pending_apply_lock", None)
        if lock is None:
            lock = threading.Lock()
            self._pending_apply_lock = lock
        with lock:
            thread = getattr(self, "_pending_apply_thread", None)
            if thread is not None and thread.is_alive():
                # The worker clears the pending fields when it starts,
                # so liveness is checked before the pending peek.
                return True
            pending = getattr(self, "_pending_model_change", None)
            pending_backend = getattr(self, "_pending_backend_change", None)
            if pending is None and pending_backend is None:
                return False
            thread = threading.Thread(
                target=self._apply_pending_model_change_worker,
                name="PendingModelChange",
                daemon=True,
            )
            self._pending_apply_thread = thread
            thread.start()
        try:
            self._app._thread_registry.register(
                name="PendingModelChange",
                thread=thread,
                stop_event=None,
                join_timeout=3.0,
            )
        except Exception:
            log.debug("[MODEL] Failed to register PendingModelChange thread", exc_info=True)
        return True

    def _apply_pending_model_change_worker(self) -> None:
        # The defer re-checks in the blocking variants must not bounce
        # this apply back to pending when the next recording is already
        # open; cycle pinning + the decode ready-wait cover that window.
        self._applying_pending_change = True
        try:
            self.apply_pending_model_change()
        except Exception:
            log.exception("[MODEL] Failed to apply pending model change; continuing")
        finally:
            self._applying_pending_change = False
