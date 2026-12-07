"""Model load path helpers."""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

from voice_typer.server import i18n
from voice_typer.server.asr.registry import MODEL_LOAD_TIMEOUT_SECONDS, MODEL_SLOW_LOAD_GRACE_SECONDS
from voice_typer.server.asr_errors import ModelIntegrityError, ModelNotDownloadedError
from voice_typer.server.asr_registry import AsrBackendRegistry
from voice_typer.server.branding import APP_NAME
from voice_typer.server.model_manager._change import AsrBackendName
from voice_typer.server.model_registry import NO_MODEL_SIZE
from voice_typer.server.tray_hotkey import notification_hotkey_label
from voice_typer.server.tray_types import AppState

if TYPE_CHECKING:
    # Type-only import to avoid the import cycle (app.py constructs the
    from voice_typer.server.app import LausuApp

log = logging.getLogger("voice_typer.server.model_manager")

# Bounded wait used by the transcribe path when no background load is
# running. Must stay well under the 90s transcription watchdog window
# so the wait can never be mistaken for a stuck transcription and trip
# force-recovery. When a background load IS running, the waiter joins
# it instead (bounded by its own worst case below), the transcribe
# worker stays alive so watchdog ticks stay benign until its ~270s
# hard-kill, and the post-wait reset re-arms it.
MODEL_WAIT_FOR_READY_SECONDS = 60.0
# Worst case for one background load: ceiling plus slow grace. Both
# join sites below use it so a join always outlives the load it waits
# on (a load cannot run longer than this per backend attempt).
MODEL_BACKGROUND_LOAD_JOIN_SECONDS = MODEL_LOAD_TIMEOUT_SECONDS + MODEL_SLOW_LOAD_GRACE_SECONDS

#: How long a media job waits for an in-flight model load before it reports
#: MODEL_LOADING (retryable) instead of holding a queue slot indefinitely.
MEDIA_MODEL_LOAD_WAIT_S = 60.0


@dataclass(frozen=True)
class MediaLoadResult:
    """Outcome of resolving an engine for one media job.

    ``state`` is one of ``ready`` / ``loading`` / ``no_model`` / ``failed``.
    ``label`` is the engine identity recorded on the job (and therefore in
    History), captured from the engine itself rather than from config at
    finish time.
    """

    state: str
    engine: Any | None = None
    reason: str = ""
    label: str = ""


def engine_is_ready(engine: Any | None) -> bool:
    return engine is not None and bool(getattr(engine, "is_loaded", False))


def engine_label(backend_name: str, engine: Any) -> str:
    """``<backend>/<model>`` read from the engine, never from config.

    A switch writes ``config.model_size`` BEFORE it waits for running jobs,
    so finishing a job by reading config would label its transcript with a
    model that never produced it. Each backend exposes its identity on a
    different attribute; this is the one place that knows the chain.
    """
    provider = getattr(engine, "provider", None)
    if isinstance(provider, str) and provider:
        model_name = getattr(engine, "model_name", None)
        return f"cloud/{provider}/{model_name or 'default'}"
    candidates: list[Any] = [
        getattr(engine, "_model_size", None),
        getattr(engine, "model_size", None),
        getattr(engine, "_kwargs", {}).get("model_size")
        if isinstance(getattr(engine, "_kwargs", None), dict)
        else None,
    ]
    for attribute in ("model_path", "_onnx_model_dir"):
        value = getattr(engine, attribute, None)
        if isinstance(value, str) and value:
            candidates.append(Path(value).name)
    size = next((str(item) for item in candidates if isinstance(item, str) and item), "unknown")
    return f"{backend_name or 'unknown'}/{size}"


class LoadingMixin:
    # Members provided by the composed ``ModelManager`` (manager.py):
    _app: LausuApp
    _registry: AsrBackendRegistry
    _deliberately_unloaded: set[str]
    _model_load_thread: threading.Thread | None
    _model_load_spawn_lock: threading.Lock
    _lazy_init_lock: threading.Lock
    _sync_load_in_progress: bool
    _pending_dictation: bool

    if TYPE_CHECKING:
        # Methods provided by the sibling mixins at runtime
        def _model_downloaded_precheck(self) -> bool: ...

        def _notify_model_load_refused(self, exc: Exception, backend: str | None = None) -> str: ...

        def _ensure_engine(self, backend_name: str) -> None: ...

        def touch_model(self, backend_name: str) -> None: ...

        def _evict_lru_model(self) -> None: ...

        def _clear_deliberately_unloaded(self, backend_name: str | None) -> None: ...

        def cancel_idle_unload_timer(self) -> None: ...

        def active_transcriber(self) -> Any | None: ...

    def _on_load_success(self, backend_name: str) -> None:
        """1. touch the freshly-loaded backend so PERF-015 LRU tracking
        ``set_tray_locale`` (see ``client/.../i18n/push.ts``), so the
        """
        from voice_typer.server.model_manager._notify import clear_load_refusal_notice

        clear_load_refusal_notice()
        try:
            self.touch_model(backend_name)
            self._evict_lru_model()
        except Exception:
            log.warning("[PERF] LRU tracking failed (non-fatal)", exc_info=True)
        self._clear_deliberately_unloaded(backend_name)
        active = self._registry.get_active()
        if active is not None:
            # The engine that just loaded may run somewhere other than the
            # requested device (CPU-only ORT build, forced-CPU load): push
            # the effective value so the sidebar switch never claims a GPU
            # that is not serving (C-UI-15).
            try:
                from voice_typer.server.active_device import (
                    engine_active_device,
                    publish_active_device,
                )

                publish_active_device(engine_active_device(active))
            except Exception:
                log.debug("[MODEL] active device publish failed", exc_info=True)
            try:
                device_info = getattr(active, "device_info", "") or ""
            except Exception:
                device_info = ""
            if device_info:
                self._app.tray.set_state(
                    AppState.IDLE,
                    i18n.t(
                        "state.model_manager.ready_whisper",
                        device_info=device_info,
                    ),
                )
                return
        self._app.tray.set_state(
            AppState.IDLE,
            i18n.t("state.ready"),
        )

    def load_background(self) -> None:
        """Background worker: create + load the transcription engine."""
        # bail out early if shutdown was signalled while this
        if self._app._shutting_down:
            log.debug("[MODEL] load_background skipped, shutdown already in progress")
            return
        from voice_typer.server.dictation_provider import for_app

        provider = for_app(self._app)
        if provider.kind not in ("local", "none"):
            log.info("[MODEL] local model load skipped: %s serves dictation", provider.label)
            return
        # can log them without re-reading ``self._app.config`` (which
        backend_name = getattr(self._app.config, "asr_backend", "unknown")
        model_size = getattr(self._app.config, "model_size", "unknown")
        try:
            # Fast existence pre-check: if the configured model is
            if not self._model_downloaded_precheck():
                if model_size == NO_MODEL_SIZE:
                    # Genuine "no model selected" state, nothing to
                    log.debug(
                        "[MODEL] no model selected, refusing load before heavy import",
                    )
                    self._notify_model_load_refused(
                        ModelNotDownloadedError(
                            "No model selected. Open the Models page to pick a model.",
                            model_size=NO_MODEL_SIZE,
                            backend=backend_name,
                        ),
                        backend=backend_name,
                    )
                else:
                    # DEBUG: ``_notify_model_load_refused`` below logs the
                    log.debug(
                        "[MODEL] %s model '%s' not downloaded, refusing load before heavy import",
                        backend_name,
                        model_size,
                    )
                    self._notify_model_load_refused(
                        ModelNotDownloadedError(
                            f"The configured {backend_name} model '{model_size}' "
                            "is not downloaded. Open the Models page to download it.",
                            model_size=model_size,
                            backend=backend_name,
                        ),
                        backend=backend_name,
                    )
                self._pending_dictation = False
                return
            self._ensure_engine(backend_name)

            # Set tray state before heavy import so user sees progress
            self._app.tray.set_state(AppState.LOADING, i18n.t("state.model_manager.loading"))

            def on_progress(msg: str):
                self._app.tray.set_state(AppState.LOADING, msg)

            success = self._registry.load_with_fallback(progress_callback=on_progress)

            if success:
                self._on_load_success(self._registry.active_name)
            else:
                if self._app._shutting_down:
                    return
                # List which backends were attempted
                _backends = self._registry.available_backends
                if callable(_backends):
                    _backends = _backends()
                # Narrow ``_backends`` to a list before joining.
                if isinstance(_backends, list):
                    _attempted = ", ".join(str(_b) for _b in _backends) or "(none registered)"
                else:
                    _attempted = "(none registered)"
                _primary = getattr(self._app.config, "asr_backend", "unknown")
                log.warning(
                    "[STARTUP] All backends failed to load "
                    "(primary=%s, attempted=[%s]). "
                    "Recovery: press your hotkey to retry, or change the backend "
                    "in Settings -> Models.",
                    _primary,
                    _attempted,
                )
                self._app.tray.set_state(AppState.ERROR, i18n.t("state.model_manager.load_failed_retry"))
                # Loading failure must surface twice: the in-app toast
                # (asr_backend_load_failed event) and an OS notification.
                self._publish_backend_load_failed_event(
                    backend_name,
                    model_size,
                    failure_reason=f"all backends failed to load (primary={_primary})",
                )
                self._app.tray.notify(
                    APP_NAME,
                    i18n.t(
                        "notify.model_manager.load_failed_critical",
                        hotkey=notification_hotkey_label(self._app.config.hotkey),
                    ),
                )
                # Clear the pending-dictation flag so the ``finally``
                self._pending_dictation = False

        except (ModelNotDownloadedError, ModelIntegrityError) as exc:
            # The selected model isn't on disk (or failed integrity
            self._notify_model_load_refused(exc, backend=backend_name)
            self._pending_dictation = False
        except Exception:
            log.exception(
                "[STARTUP] Background model load crashed (backend=%s, model=%s)",
                backend_name,
                model_size,
            )
            self._app.tray.set_state(AppState.ERROR, i18n.t("state.model_manager.load_failed_retry"))
            # Same failure-path guard as above: a crash must NOT trigger
            self._pending_dictation = False
        finally:
            self._model_load_thread = None
            # If the user pressed F2 during load, honour it now, but
            if self._pending_dictation and not self._app._shutting_down:
                log.info("[STARTUP] Pending dictation -- auto-starting now")
                self._pending_dictation = False
                # Schedule off this loader thread to avoid nesting
                self._app._schedule_timer(0, self._app._start_dictation)

    def start_background_load(self) -> None:
        """Spawn the background model-load thread (idempotent)."""
        # A plugin transcribes in the browser and never records locally, so
        # warming an engine here would hold RAM (and a worker process) for a
        # hotkey it does not serve. On-demand loads stay available.
        from voice_typer.server.dictation_provider import for_app

        provider = for_app(self._app)
        if provider.kind not in ("local", "none"):
            log.info("[MODEL] background load skipped: %s serves dictation", provider.label)
            return
        if self._model_load_thread is not None and self._model_load_thread.is_alive():
            return
        with self._model_load_spawn_lock:
            # Re-check under the lock, a concurrent caller may have
            if self._model_load_thread is not None and self._model_load_thread.is_alive():
                return
            self._model_load_thread = threading.Thread(
                target=self.load_background,
                name="ModelLoad",
                daemon=True,
            )
            self._model_load_thread.start()
        # track the loader centrally so shutdown_all() can
        try:
            self._app._thread_registry.register(
                name="ModelLoad",
                thread=self._model_load_thread,
                stop_event=None,
                join_timeout=3.0,
            )
        except Exception:
            log.debug(
                "[MODEL] Failed to register ModelLoad thread with thread_registry",
                exc_info=True,
            )

    def _find_installed_model(self) -> tuple[AsrBackendName, str] | None:
        """Return the first installed (downloaded) model as ``(backend, model_size)``."""
        from voice_typer.server import config as _cfg
        from voice_typer.server.model_registry import MODEL_REGISTRY
        from voice_typer.server.tray_models import (
            _check_hf_model_downloaded,
            _check_parakeet_model_downloaded,
            _check_qwen_model_downloaded,
        )

        config_dir = _cfg._config_dir()
        current = getattr(self._app.config, "model_size", "")
        for name, meta in MODEL_REGISTRY.items():
            if name == current:
                continue
            if meta.backend == "qwen":
                if _check_qwen_model_downloaded(
                    config_dir,
                    getattr(self._app.config, "qwen_model_path", None),
                    name,
                ):
                    return ("qwen", name)
            elif meta.backend == "parakeet":
                if _check_parakeet_model_downloaded(
                    config_dir,
                    getattr(self._app.config, "parakeet_model_path", None),
                ):
                    return ("parakeet", name)
            else:
                if _check_hf_model_downloaded(meta.repo_id, config_dir):
                    # ``ModelMetadata.backend`` is typed ``str``, but the
                    return (cast(AsrBackendName, meta.backend), name)
        return None

    def fallback_to_whisper(self, notify_on_failure: bool = False) -> None:
        """Fall back to an INSTALLED model after the configured one failed."""
        fallback = self._find_installed_model()
        if fallback is None:
            # Nothing installed, surface the actionable message rather
            missing_backend = self._app.config.asr_backend
            self._notify_model_load_refused(
                ModelNotDownloadedError(
                    "No speech model is installed. Open the Models page to download one.",
                    model_size=NO_MODEL_SIZE,
                    backend=missing_backend,
                ),
                backend=missing_backend,
            )
            return
        new_backend, new_model = fallback
        log.info("[MODEL] falling back to installed model %s/%s", new_backend, new_model)
        self._app.config.model_size = new_model
        self._app.config.asr_backend = new_backend
        # persist the fallback so the next boot
        try:
            self._app.config.save()
        except Exception:
            # Previously missing the ``[MODEL]``
            log.warning("[MODEL] failed to persist fallback config", exc_info=True)
        self._ensure_engine(new_backend)

        def on_progress(msg: str):
            self._app.tray.set_state(AppState.LOADING, msg)

        try:
            success = self._registry.load_with_fallback(progress_callback=on_progress)
        except (ModelNotDownloadedError, ModelIntegrityError) as exc:
            # The fallback model isn't downloaded either, surface the
            self._notify_model_load_refused(exc, backend=new_backend)
            return
        if success:
            self._on_load_success(self._registry.active_name)
        else:
            self._app.tray.set_state(AppState.ERROR, i18n.t("state.model_manager.load_failed_retry"))
            if notify_on_failure:
                # critical, bypass toggle (model load failed).
                self._app.tray.notify_safety(
                    APP_NAME,
                    i18n.t(
                        "notify.model_manager.load_failed_critical",
                        hotkey=notification_hotkey_label(self._app.config.hotkey),
                    ),
                )

    def try_load(self, notify_on_failure: bool = False) -> None:
        """Attempt to load the transcription model."""
        self._model_load_attempted = True
        try:
            log.info(
                "[MODEL] Loading model (backend=%s, size=%s, device=%s)...",
                self._app.config.asr_backend,
                self._app.config.model_size,
                self._app.config.device,
            )

            def on_progress(message: str):
                self._app.tray.set_state(AppState.LOADING, message)

            success = self._registry.load_with_fallback(progress_callback=on_progress)
            if success:
                self._on_load_success(self._registry.active_name)
                log.info("[MODEL] Loaded successfully")
            else:
                raise RuntimeError("All backends failed to load")
        except (ModelNotDownloadedError, ModelIntegrityError) as exc:
            _failed_backend = getattr(self._app.config, "asr_backend", "unknown")
            self._notify_model_load_refused(exc, backend=_failed_backend)
        except Exception:
            # Include the model name and backend
            _failed_backend = getattr(self._app.config, "asr_backend", "unknown")
            _failed_model = getattr(self._app.config, "model_size", "unknown")
            log.exception(
                "[MODEL] Load FAILED (backend=%s, model=%s)",
                _failed_backend,
                _failed_model,
            )
            self._app.tray.set_state(AppState.ERROR, i18n.t("state.model_manager.load_failed_retry"))
            if notify_on_failure:
                self._app.tray.notify(
                    APP_NAME,
                    i18n.t(
                        "notify.model_manager.load_failed",
                        error=i18n.t("errors.unknownBackend"),
                        hotkey=notification_hotkey_label(self._app.config.hotkey),
                    ),
                )

    def wait_for_active_engine_loaded(self, timeout: float = MODEL_WAIT_FOR_READY_SECONDS) -> Any | None:
        """Wait for an in-flight engine load to finish; return the ready engine.

        Used by the transcribe path when ``active_transcriber()`` is None: the
        app may still be warming up at startup, or the hotkey press may have
        kicked off an idle-unload reload. Waiting keeps the user's audio
        instead of discarding it.

        Two tiers: a live background load thread is joined directly
        (bounded by its own worst case, it cannot run longer); otherwise
        ``_lazy_init_lock`` is the serialization point for a synchronous
        ensure-path load, so acquiring it blocks exactly until that load
        releases it. When neither is loading the lock is free, so this
        returns None immediately rather than starting a load of its own —
        the transcribe path must never become a second loader.
        """
        engine = self.active_transcriber()
        if engine is not None and getattr(engine, "is_loaded", False):
            return engine

        bg_loader = getattr(self, "_model_load_thread", None)
        if bg_loader is not None and bg_loader.is_alive():
            log.info("[MODEL] background load in flight, transcribe path joining it")
            bg_loader.join(timeout=MODEL_BACKGROUND_LOAD_JOIN_SECONDS)
            engine = self.active_transcriber()
            if engine is not None and getattr(engine, "is_loaded", False):
                log.info("[MODEL] model became ready while waiting; transcription resumes")
                return engine
            return None

        pending_apply = getattr(self, "_pending_apply_thread", None)
        if pending_apply is not None and pending_apply.is_alive() and pending_apply is not threading.current_thread():
            log.info("[MODEL] pending model apply in flight, transcribe path joining it")
            pending_apply.join(timeout=MODEL_BACKGROUND_LOAD_JOIN_SECONDS)
            engine = self.active_transcriber()
            if engine is not None and getattr(engine, "is_loaded", False):
                log.info("[MODEL] model became ready while waiting; transcription resumes")
                return engine
            return None

        if not self._lazy_init_lock.acquire(timeout=timeout):
            log.warning(
                "[MODEL] gave up after %.0fs waiting for the model to finish loading",
                timeout,
            )
            return None
        try:
            engine = self.active_transcriber()
            if engine is not None and getattr(engine, "is_loaded", False):
                log.info("[MODEL] model became ready while waiting; transcription resumes")
                return engine
            return None
        finally:
            self._lazy_init_lock.release()

    def ensure_active_engine_loaded(self, *, queue_pending_dictation: bool = True) -> Any | None:
        """Called from LausuApp._start_dictation to handle the case"""
        # busy-flag rejection. The transcribe thread sets the
        try:
            active_name = self._app.config.asr_backend
            if self._registry.is_busy(active_name) is True:
                log.warning(
                    "[MODEL] Active backend %s is busy (stuck transcription?), "
                    "rejecting ensure_active_engine_loaded and queuing the "
                    "dictation. The watchdog will force-recover and clear "
                    "the busy flag via force_unload_active().",
                    active_name,
                )
                # Queue the dictation so the user's F2 press is honoured —
                # but ONLY for dictation. A media job passes False: pinning
                # `_pending_dictation` from the media path would start a
                # phantom dictation when the load finishes.
                if queue_pending_dictation:
                    self._pending_dictation = True
                return None
        except Exception:
            log.debug(
                "[MODEL] busy-check in ensure_active_engine_loaded failed (non-fatal)",
                exc_info=True,
            )
        bg_loader = getattr(self, "_model_load_thread", None)
        if bg_loader is not None and bg_loader.is_alive():
            # A background load is already running (hotkey kick or
            # startup): join it instead of starting a duplicate
            # synchronous load next to it.
            log.info("[MODEL] background load in flight, joining it instead of duplicate sync load")
            self.cancel_idle_unload_timer()
            bg_loader.join(timeout=MODEL_BACKGROUND_LOAD_JOIN_SECONDS)
            return self.active_transcriber()
        pending_apply = getattr(self, "_pending_apply_thread", None)
        if pending_apply is not None and pending_apply.is_alive() and pending_apply is not threading.current_thread():
            # A deferred switch is applying on its own worker: join it
            # instead of racing a second load of the same backend.
            log.info("[MODEL] pending model apply in flight, joining it instead of duplicate sync load")
            self.cancel_idle_unload_timer()
            pending_apply.join(timeout=MODEL_BACKGROUND_LOAD_JOIN_SECONDS)
        # cancel any pending idle-unload timer, the user is
        self.cancel_idle_unload_timer()
        # race-safe lazy init. The ``backend = config.asr_backend`` read
        with self._lazy_init_lock:
            backend = self._app.config.asr_backend
            engine = self._registry.get(backend)
            if engine is None:
                self._ensure_engine(backend)
                engine = self._registry.get(backend)
                # re-validate ``config.asr_backend`` after
                current_backend = self._app.config.asr_backend
                if current_backend != backend:
                    log.info(
                        "[MODEL] config.asr_backend changed during engine "
                        "init (%s -> %s); re-routing to current backend",
                        backend,
                        current_backend,
                    )
                    backend = current_backend
                    engine = self._registry.get(backend)
                    if engine is None:
                        self._ensure_engine(backend)
                        engine = self._registry.get(backend)
            # reload-after-idle-unload. If the engine exists but
            if engine is not None and hasattr(engine, "is_loaded") and not engine.is_loaded:
                self._app.tray.set_state(AppState.LOADING, i18n.t("state.model_loading"))

                def on_progress(msg: str) -> None:
                    self._app.tray.set_state(AppState.LOADING, msg)

                # Set the synchronous-load flag so the last-resort
                self._sync_load_in_progress = True
                try:
                    self._registry.load_active(progress_callback=on_progress)
                    # Successful reload → backend healthy; clear any
                    self._clear_deliberately_unloaded(backend)
                except (ModelNotDownloadedError, ModelIntegrityError) as exc:
                    # Expected when the offline pack / model is not installed.
                    log.warning("[MODEL] reload after idle-unload refused: %s", exc)
                except Exception:
                    log.warning(
                        "[MODEL] reload after idle-unload failed (non-fatal)",
                        exc_info=True,
                    )
                finally:
                    self._sync_load_in_progress = False
                # Shared success ritual: re-arm the idle-unload timer
                try:
                    self._on_load_success(backend)
                except Exception:
                    log.debug("[MODEL] success ritual after reload failed", exc_info=True)
        return self.active_transcriber()

    def active_backend_name(self) -> str:
        """Name of the backend whose engine is currently registered."""
        try:
            return str(self._registry.active_name or "")
        except Exception:
            return str(getattr(self._app.config, "asr_backend", "") or "")

    def _media_model_configured(self) -> bool:
        """True when a model is SELECTED (it may still need a load)."""
        size = str(getattr(self._app.config, "model_size", "") or "").strip()
        return bool(size) and size != NO_MODEL_SIZE

    def _load_in_flight(self) -> bool:
        thread = getattr(self, "_model_load_thread", None)
        if thread is not None and thread.is_alive():
            return True
        return bool(getattr(self, "_sync_load_in_progress", False))

    def ensure_engine_loaded_for_media(self) -> MediaLoadResult:
        """Resolve the engine for one media job.

        The media path must never behave like a dictation start: it cannot
        queue a phantom dictation, and "still loading" is reported as
        loading (retryable) instead of "no model". States are explicit so
        the handler can pick the right user action.
        """
        from voice_typer.server.asr_errors import ModelIntegrityError, ModelNotDownloadedError
        from voice_typer.server.media_ingest.errors import (
            MODEL_LOADING,
            MediaIngestError,
        )

        engine = self.active_transcriber()
        if engine_is_ready(engine):
            return MediaLoadResult(state="ready", engine=engine, label=engine_label(self.active_backend_name(), engine))

        backend = self.active_backend_name()
        try:
            busy = self._registry.is_busy(backend) is True
        except Exception:
            log.debug("[MEDIA] ownership busy probe failed", exc_info=True)
            busy = False
        if busy:
            # A stuck/finished-but-flagged backend is not a load: report it
            # as retryable so the user retries instead of being told to
            # pick a model.
            log.warning("[MEDIA] refusing media start while %s is busy", backend)
            raise MediaIngestError(MODEL_LOADING, "the speech model is still busy")

        if not self._media_model_configured():
            return MediaLoadResult(state="no_model", reason="no speech model is selected")

        if self._load_in_flight():
            log.info(
                "[MEDIA] a model load is in flight; waiting up to %.0fs for it",
                MEDIA_MODEL_LOAD_WAIT_S,
            )
            engine = self._wait_for_media_engine(MEDIA_MODEL_LOAD_WAIT_S)
            if engine_is_ready(engine):
                return MediaLoadResult(
                    state="ready",
                    engine=engine,
                    label=engine_label(self.active_backend_name(), engine),
                )
            if self._load_in_flight():
                raise MediaIngestError(MODEL_LOADING, "the speech model is still loading")
            return MediaLoadResult(state="failed", reason="the model load did not finish")

        try:
            engine = self.ensure_active_engine_loaded(queue_pending_dictation=False)
        except (ModelNotDownloadedError, ModelIntegrityError) as exc:
            log.warning("[MEDIA] model load refused: %s", exc)
            return MediaLoadResult(state="failed", reason=str(exc))
        if engine_is_ready(engine):
            return MediaLoadResult(state="ready", engine=engine, label=engine_label(self.active_backend_name(), engine))
        return MediaLoadResult(state="failed", reason=f"the {backend or 'speech'} engine could not be loaded")

    def _wait_for_media_engine(self, timeout: float) -> Any | None:
        """Bounded wait for an in-flight load; never starts a second one."""
        deadline = time.monotonic() + max(0.0, timeout)
        while time.monotonic() < deadline:
            engine = self.active_transcriber()
            if engine_is_ready(engine):
                return engine
            if not self._load_in_flight():
                return engine
            time.sleep(0.1)
        return self.active_transcriber()
