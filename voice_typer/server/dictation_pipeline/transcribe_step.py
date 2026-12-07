"""Transcription stage for the dictation pipeline."""

from __future__ import annotations

import contextlib
import logging
from typing import TYPE_CHECKING, Any  # noqa: F401  # re-exported for tests (transcribe_step.Any)

from voice_typer.server import i18n
from voice_typer.server._audio_constants import WHISPER_SAMPLE_RATE
from voice_typer.server.asr_utils import asr_language_param
from voice_typer.server.branding import APP_NAME
from voice_typer.server.cloud_engines import CloudEngine
from voice_typer.server.dictation_pipeline.helpers import (
    BackendNotLoadedError,
    _lookup_local_whisper,
)
from voice_typer.server.i18n import t as _i18n_t
from voice_typer.server.tray_types import AppState

if TYPE_CHECKING:
    # Type-only import to avoid the import cycle (the orchestrator is
    from voice_typer.server.app import LausuApp

    # Real class (helpers.py), imported for annotation only. The
    from voice_typer.server.dictation_pipeline.helpers import _AbortWatcher

# NOTE: ``_AbortWatcher`` is intentionally NOT imported at module level

log = logging.getLogger(__name__)


def _backend_name_for(app: Any, engine: Any, *, config_fallback: bool = True) -> str | None:
    """Registered backend name for ``engine`` (reverse lookup, config fallback)."""
    if engine is None:
        return None
    registry = getattr(getattr(app, "models", None), "registry", None)
    if registry is not None:
        name_for = getattr(registry, "name_for_engine", None)
        if callable(name_for):
            try:
                name = name_for(engine)
            except Exception:
                log.debug("[TRANSCRIBE] registry name_for_engine failed", exc_info=True)
            else:
                if isinstance(name, str) and name:
                    return name
        names = getattr(registry, "available_backends", None)
        get = getattr(registry, "get", None)
        if isinstance(names, (list, tuple)) and callable(get):
            for candidate in names:
                if not isinstance(candidate, str):
                    continue
                try:
                    if get(candidate) is engine:
                        return candidate
                except Exception:
                    log.debug("[TRANSCRIBE] registry backend scan failed", exc_info=True)
                    break
    if not config_fallback:
        return None
    backend = getattr(getattr(app, "config", None), "asr_backend", None)
    return backend if isinstance(backend, str) and backend else None


_UNSET: Any = object()


def capture_engine_snapshot(app: Any, engine: Any = _UNSET) -> dict[str, Any]:
    """Snapshot the serving engine + history labels for one dictation cycle."""
    if engine is _UNSET and app is not None:
        engine = app.models.active_transcriber()
    config = getattr(app, "config", None)
    return {
        "engine": engine,
        "backend_name": _backend_name_for(app, engine),
        "model": getattr(config, "model_size", None),
        "device": getattr(config, "device", None),
    }


def _snapshot_field(snapshot: Any, key: str) -> Any:
    if isinstance(snapshot, dict):
        return snapshot.get(key)
    return getattr(snapshot, key, None)


class _TranscribeStepMixin:
    """* :meth:`_check_resources_throttled`: throttled wrapper around
    * :meth:`_check_resources`: direct (unthrottled) probe; called
    """

    # Declared here so the standalone mixin type-checks (mypy cannot
    _app: LausuApp
    _cycle_id: str
    _audio: Any
    _audio_stats: tuple[float, float, float] | None
    _duration: float
    _recorded_rms: float
    _last_resources_check_ts: float
    _resources_check_interval: float
    # Hallucination-rejection reason from the last transcription, read by
    # ``_handle_empty_transcription``. ``None`` means "genuine silence".
    _rejection_reason: str | None
    # Engine pinned for this cycle at stop time (see _capture_serving_engine).
    _captured_engine: Any | None
    _captured_backend_name: str | None
    _captured_model: str | None
    _captured_device: str | None
    _engine_captured: bool
    _pinned_at_stop: bool

    def _reset_captured_engine(self) -> None:
        self._captured_engine = None
        self._captured_backend_name = None
        self._captured_model = None
        self._captured_device = None
        self._engine_captured = False

    def _capture_serving_engine(self) -> Any | None:
        """Pin the serving engine + labels for this cycle (stop/finalize time).

        A runtime already captured at stop wins; otherwise resolve once
        here. A resolve failure propagates (the decode path preserves its
        old error) and leaves the cycle uncaptured for a retry.
        """
        if getattr(self, "_engine_captured", False):
            return getattr(self, "_captured_engine", None)
        engine = self._app.models.active_transcriber()
        self._apply_engine_snapshot(capture_engine_snapshot(self._app, engine))
        return engine

    def _apply_engine_snapshot(self, snapshot: Any) -> None:
        engine = _snapshot_field(snapshot, "engine")
        backend_name = _snapshot_field(snapshot, "backend_name")
        if not (isinstance(backend_name, str) and backend_name):
            backend_name = _backend_name_for(self._app, engine)
        self._captured_engine = engine
        self._captured_backend_name = backend_name
        self._captured_model = _snapshot_field(snapshot, "model")
        self._captured_device = _snapshot_field(snapshot, "device")
        self._engine_captured = True

    def _pin_resolved_engine(self, engine: Any) -> None:
        """Re-pin after a no-model capture waited for a load to finish."""
        if engine is None:
            return
        self._apply_engine_snapshot(capture_engine_snapshot(self._app, engine))

    def _busy_context_for(self, engine: Any):
        """Busy flag keyed by the pinned backend, never the live config."""
        registry = self._app.models.registry
        name: str | None = None
        if engine is not None and engine is getattr(self, "_captured_engine", None):
            captured = getattr(self, "_captured_backend_name", None)
            name = captured if isinstance(captured, str) and captured else None
            if name is None:
                name = _backend_name_for(self._app, engine, config_fallback=False)
        elif engine is not None:
            name = _backend_name_for(self._app, engine)
        return registry.busy_context(name)

    def _hide_or_idle_bubble(self, log_label: str = "bubble hide/set idle") -> None:
        """Route teardown through the single bubble visibility policy."""
        try:
            self._app._waveform_bubble.apply_visibility("idle", reason=log_label)
        except Exception:
            log.debug("[PIPELINE] %s failed", log_label, exc_info=True)

    def _check_resources_throttled(self) -> None:
        """Throttled wrapper around _check_resources.
        Delegates to ``resource_probe.check_resources_throttled`` (extracted
        """
        from voice_typer.server.resource_probe import check_resources_throttled

        interval = getattr(self, "_resources_check_interval", 60.0)
        if not isinstance(interval, (int, float)):
            interval = 60.0
        instance_ts = getattr(self, "_last_resources_check_ts", 0.0)
        if not isinstance(instance_ts, (int, float)):
            instance_ts = 0.0
        app = getattr(self, "_app", None)
        shared_ts = getattr(app, "_shared_resources_check_ts", None) if app is not None else None
        last = float(shared_ts) if isinstance(shared_ts, (int, float)) else float(instance_ts)

        new_ts = check_resources_throttled(
            last,
            float(interval),
            logger=log,
        )
        self._last_resources_check_ts = new_ts
        try:
            if app is not None:
                app._shared_resources_check_ts = new_ts
        except Exception:
            log.debug("[PIPELINE] failed to persist shared resources-check timestamp", exc_info=True)

    def _check_resources(self) -> None:
        """Delegates to ``resource_probe.check_resources`` (DEFERRED extraction target).

        Probe failures are logged at DEBUG level by the delegated ``check_resources``.
        """
        from voice_typer.server.resource_probe import check_resources

        check_resources(logger=log)

    def _await_model_ready(self) -> Any | None:
        """Block until an in-flight model load finishes, then return the engine.

        Returns None when no load is running (the model is genuinely absent, so
        the caller raises ``BackendNotLoadedError``) or the wait times out. The
        recording stays buffered in memory for the duration, which is why this
        is safe: the hotkey thread and the UI are never blocked, only this
        transcription worker.
        """
        log.info(
            "[TRANSCRIBE] No engine loaded yet; holding the recording while the model finishes loading (cycle=%s)",
            self._cycle_id,
        )
        with contextlib.suppress(Exception):
            self._app.tray.set_state(
                AppState.LOADING,
                _i18n_t("state.recording_controller.awaiting_model"),
            )
        engine = self._app.models.wait_for_active_engine_loaded()
        if engine is None:
            return None

        # The stop pushed "loading" when the engine was cold; flip to
        # transcribing now that it is ready (harmless otherwise).
        try:
            self._app._waveform_bubble.set_state("transcribing")
        except Exception:
            log.debug("[PIPELINE] bubble set_state('transcribing') on model-ready failed", exc_info=True)

        # The wait can consume most of the watchdog window; reset it so the
        # transcription itself is judged on its own time, not the load time.
        with contextlib.suppress(Exception):
            self._app.recording._reset_watchdog()
        with contextlib.suppress(Exception):
            self._app.tray.set_state(
                AppState.TRANSCRIBING,
                _i18n_t("state.recording_controller.transcribing"),
            )
        return engine

    def _decode_language(self) -> str | None:
        """Live spoken-language pin for this decode, clamped to Auto.

        The start gate checks the pin once, but the user can change it (or
        the model) while recording. Re-checking here: a pin the active
        model cannot decode would decode to junk or an empty transcript,
        so clamp to ``None`` (auto-detect) and surface the same notice the
        start gate uses — non-blocking, because the audio already exists.
        A selected plugin owns its language support, exactly as at start.
        """
        config = getattr(self._app, "config", None)
        live = asr_language_param(getattr(config, "language", None))
        try:
            from voice_typer.server import model_language_gate
            from voice_typer.server.internal_plugin_hook import plugin_display_name

            if plugin_display_name(self._app):
                return live
            finding = model_language_gate.unsupported_language(config)
            if finding is None:
                return live
            model_language_gate.notify_unsupported(self._app, finding)
            return None
        except Exception:
            log.debug("[TRANSCRIBE] decode-language re-check failed; using live pin", exc_info=True)
            return live

    def _transcribe_with_provider(self) -> str | None:
        """Transcribe through an explicitly selected remote ASR provider.

        ``local`` and ``cloud_direct`` keep the pre-existing engine paths. A
        typed consent/auth/runtime error propagates: silently falling back to
        the local engine would hide a misconfigured provider.
        """
        from voice_typer.server.model_providers import resolve_asr

        resolved = resolve_asr(self._app.config)
        if resolved.provider.id in ("local", "cloud_direct"):
            return None
        client = resolved.client()
        log.info(
            "[TRANSCRIBE] provider=%s model=%s",
            resolved.provider.id,
            resolved.model_id or "default",
        )
        self._quality_summary = None
        self._device_info = f"{resolved.provider.id} ASR"
        return str(client.transcribe(self._audio))

    def _transcribe(self) -> str:
        """Step 1: Get transcription via streaming finalize or direct.

        Returns the transcript from the active streaming session (if one
        """
        provider_text = self._transcribe_with_provider()
        if provider_text is not None:
            return provider_text

        #  capture the active transcriber ONCE, the
        active = self._capture_serving_engine()
        if active is None:
            # The engine may still be loading: the app is warming up at
            # startup, or this hotkey press kicked off an idle-unload reload.
            # Wait for it instead of discarding the audio, which the pipeline
            # zeroes in its finally block. No-ops when nothing is loading.
            active = self._await_model_ready()
            self._pin_resolved_engine(active)
        backend_was_loaded = bool(getattr(active, "is_loaded", False))

        # Clear any stale abort from a previous cycle before starting
        from voice_typer.server import dictation_pipeline as _dp_pkg

        _abort_watcher_cls = _dp_pkg._AbortWatcher
        abort_watcher: _AbortWatcher | None = None
        if active is not None and hasattr(active, "clear_abort"):
            with contextlib.suppress(Exception):
                active.clear_abort()
            if hasattr(active, "request_abort"):
                abort_watcher = _abort_watcher_cls(self._app, self._cycle_id, active)
                abort_watcher.start()

        # Per-take decode VAD flag pinned at stop; forward only where the
        # callee accepts it (cloud/worker hops ignore unknown kwargs).
        _vad_kwargs: dict[str, Any] = {}
        _vad_snapshot = getattr(getattr(self._app, "recorder", None), "_session_vad_filter_enabled", None)
        if isinstance(_vad_snapshot, bool) and active is not None:
            from voice_typer.server.clipboard_target_safety.target_snapshot import accepts_kwarg

            if accepts_kwarg(active.transcribe_with_fallback, "vad_filter_enabled"):
                _vad_kwargs = {"vad_filter_enabled": _vad_snapshot}

        # WHY: the worker device description is produced in the batch branch but consumed below.
        _worker_device_info: str | None = None
        try:
            #  sibling: pop_streaming_session() atomically owns the
            session = self._app.recording.pop_streaming_session()
            if session is not None:
                log.info("[STREAMING] Finalizing streaming transcript (cycle=%s)", self._cycle_id)
                # Annotated so the batch-branch Any return (from the
                try:
                    import numpy as _np

                    _audio_backup = self._audio.copy() if isinstance(self._audio, _np.ndarray) else self._audio
                except Exception:
                    log.debug("[STREAMING] audio backup before finalize failed", exc_info=True)
                    _audio_backup = None
                text: str = session.finalize(self._audio)
                if not text and active is not None and backend_was_loaded and _audio_backup is not None:
                    try:
                        _audio_len = len(_audio_backup)
                    except Exception:
                        log.debug("[STREAMING] len(audio backup) failed", exc_info=True)
                        _audio_len = 0
                    _audio_captured = self._recorded_rms >= 0.005
                    if _audio_len > 0 and _audio_captured:
                        log.info(
                            "[STREAMING] Empty streaming result on high-energy audio "
                            "(rms=%.4f) | retrying batch transcription (cycle=%s)",
                            self._recorded_rms,
                            self._cycle_id,
                        )
                        try:
                            _retry_local = None
                            if isinstance(active, CloudEngine):
                                _retry_local = _lookup_local_whisper(self._app)
                            with self._busy_context_for(active):
                                text = active.transcribe_with_fallback(
                                    _audio_backup,
                                    audio_stats=self._audio_stats,
                                    local_engine=_retry_local,
                                    **_vad_kwargs,
                                )
                            self._quality_summary = getattr(active, "last_quality_summary", None)
                        except Exception:
                            log.debug(
                                "[STREAMING] Batch retry after empty streaming result failed",
                                exc_info=True,
                            )
                            text = ""
            else:
                # When ``active_transcriber()`` returned None AND
                if active is None:
                    raise BackendNotLoadedError(
                        "No ASR backend is registered, wait for the model "
                        "to finish loading, or open Settings to verify a "
                        "backend is available.",
                        engine_name="<none>",
                    )
                # pass the pre-computed audio stats so the

                # a-review Finding 8: previously this call was wrapped in a
                from voice_typer.server.worker_backed_asr import WorkerBackedAsr as _WorkerBackedAsr

                if isinstance(active, CloudEngine):
                    # When the active backend is a CloudEngine, look
                    local_engine = _lookup_local_whisper(self._app)
                    # Route through the registry's busy-flag wrapper so
                    with self._busy_context_for(active):
                        text = active.transcribe_with_fallback(
                            self._audio,
                            audio_stats=self._audio_stats,
                            local_engine=local_engine,
                            **_vad_kwargs,
                        )
                        # Capture the engine's compact quality summary (mean /
                        self._quality_summary = getattr(active, "last_quality_summary", None)
                elif isinstance(active, _WorkerBackedAsr):
                    # C7: whisper runs in the pack worker; there is no
                    # in-process engine left to fall back to. A worker
                    # failure degrades the cycle (never silently empty).
                    # isinstance (not a worker_backed flag read): a plain
                    # MagicMock auto-creates any attribute, so a flag read
                    # would misroute mocked in-process engines here.
                    from voice_typer.server import worker_client as _worker_client_mod
                    from voice_typer.server.worker_backed_asr import WorkerTranscriptionError

                    # Route through the registry's busy-flag wrapper so
                    with self._busy_context_for(active):
                        try:
                            _rate = int(
                                getattr(self._app.config, "sample_rate", WHISPER_SAMPLE_RATE) or WHISPER_SAMPLE_RATE
                            )
                            _lang = self._decode_language()
                            text = active.transcribe_with_fallback(
                                self._audio,
                                audio_stats=self._audio_stats,
                                local_engine=None,
                                sample_rate=_rate,
                                language=_lang,
                                **_vad_kwargs,
                            )
                            _worker_device_info = active.device_info
                            self._quality_summary = getattr(active, "last_quality_summary", None)
                        except _worker_client_mod.WorkerAbortedError:
                            # WHY: the cancelled-cycle path below owns ESC UX, no misleading message.
                            return ""
                        except WorkerTranscriptionError as _wexc:
                            raise BackendNotLoadedError(
                                "Offline transcription is unavailable (worker hop failed and no "
                                f"in-process engine remains): {_wexc}",
                                engine_name=type(active).__name__,
                            ) from _wexc
                else:
                    # Pass the (possibly clamped) pin like the worker-backed
                    # branch: the proxy backends froze their language at load
                    # time, so without this a mid-cycle pin change never
                    # reaches the decode. Forward only where the engine
                    # accepts it: a strict-signature backend (protocol
                    # shape in transcription_load) would raise TypeError
                    # on the kwarg and lose the whole dictation.
                    _lang_kwargs: dict[str, Any] = {}
                    if active is not None:
                        from voice_typer.server.clipboard_target_safety.target_snapshot import accepts_kwarg

                        if accepts_kwarg(active.transcribe_with_fallback, "language"):
                            _lang_kwargs = {"language": self._decode_language()}
                    # Route through the registry's busy-flag wrapper so
                    with self._busy_context_for(active):
                        text = active.transcribe_with_fallback(
                            self._audio,
                            audio_stats=self._audio_stats,
                            local_engine=None,
                            **_lang_kwargs,
                            **_vad_kwargs,
                        )
                        # Capture the engine's compact quality summary (mean /
                        self._quality_summary = getattr(active, "last_quality_summary", None)
        finally:
            if abort_watcher is not None:
                with contextlib.suppress(Exception):
                    abort_watcher.stop()

        # PERF-015: refresh the LRU timestamp for the active backend
        with contextlib.suppress(Exception):
            self._app.models.touch_active_model()

        # reuse the captured ``active`` local for device_info
        # WHY: a worker result carries its own device description, prefer it over the local one.
        self._device_info = _worker_device_info or (
            active.device_info if active is not None and hasattr(active, "device_info") else "Parakeet ASR"
        )

        # Empty-transcription diagnostic: when the engine returns an
        if not text:
            backend_name = type(active).__name__ if active is not None else "<none>"
            # Capture the engine's hallucination-rejection reason while
            # ``active`` is in scope; ``_handle_empty_transcription`` runs
            # in a later stage with no engine reference.
            # WHY isinstance: a MagicMock engine auto-creates the attribute,
            # so require a real non-empty string before trusting it.
            _reason = getattr(active, "last_rejection_reason", None)
            self._rejection_reason = _reason if isinstance(_reason, str) and _reason else None
            stats_repr = (
                "rms={:.4f} peak={:.4f} silence_pct={:.1f}".format(*self._audio_stats)
                if self._audio_stats is not None
                else "<unavailable>"
            )
            log.warning(
                "[TRANSCRIBE] Empty transcription result (cycle=%s | "
                "duration=%.2fs, recorded_rms=%.4f, audio_stats=[%s] | "
                "backend=%s, backend_is_loaded=%s, path=%s), check empty transcription handler guidance",
                self._cycle_id,
                self._duration,
                self._recorded_rms,
                stats_repr,
                backend_name,
                backend_was_loaded,
                "streaming" if session is not None else "batch",
            )
            # if the backend was not loaded when we entered
            if not backend_was_loaded:
                raise BackendNotLoadedError(
                    "Active ASR backend is not loaded, "
                    "transcribe_with_fallback returned empty output. "
                    "Check that the model finished loading and that no "
                    "set_active_backend call unloaded it mid-cycle.",
                    engine_name=backend_name,
                )
        return text

    def _handle_empty_transcription(self) -> None:
        """Step 2: Handle case where no speech was detected."""
        # ESC-during-transcribe marks the cycle cancelled
        _recording = getattr(self._app, "recording", None)
        _cancelled_set = getattr(_recording, "_cancelled_cycle_ids", None)
        if _cancelled_set is not None:
            _cancelled_lock = getattr(_recording, "_cancelled_cycle_ids_lock", None)
            if _cancelled_lock is not None:
                with _cancelled_lock:
                    _is_cancelled = self._cycle_id in _cancelled_set
            else:
                _is_cancelled = self._cycle_id in _cancelled_set
            if _is_cancelled:
                log.info(
                    "[TRANSCRIBE] Cycle %s was ESC-cancelled, skipping "
                    "empty-transcription handling (no misleading "
                    "'no speech detected' message)",
                    self._cycle_id,
                )
                self._hide_or_idle_bubble("bubble hide/set idle on cancelled empty")
                return

        # WHY: captured during transcription (see the empty-result branch in
        # ``_transcribe``). Reporting "no speech detected" for a discarded
        # hallucination is misleading -- the model DID produce output, we
        # chose to drop it -- so the user gets the real reason instead.
        _rejected_reason = getattr(self, "_rejection_reason", None)

        log.info("[TRANSCRIBE] No speech detected (cycle=%s)", self._cycle_id)
        # Hide the bubble since there's nothing to
        self._hide_or_idle_bubble("bubble hide/set idle on empty")

        # UX-SILENCE-GRACE: Suppress the notification for short recordings (< 15s).
        _grace_period = 15.0
        # Same near-silence threshold used by the long-recording branch
        _silence_rms_threshold = 0.005
        _audio_was_captured = self._recorded_rms >= _silence_rms_threshold

        if _rejected_reason is not None:
            # A rejected hallucination on a short near-silent clip is the
            # overwhelmingly common case (hotkey tapped, nothing said), so
            # it keeps the grace-period behaviour of staying quiet -- only
            # the wording changes. Longer / louder clips still notify.
            if self._duration < _grace_period and not _audio_was_captured:
                log.info(
                    "[TRANSCRIBE] Short clip discarded as %s, suppressing notification (cycle=%s)",
                    _rejected_reason,
                    self._cycle_id,
                )
                self._app.tray.set_state(
                    AppState.IDLE,
                    _i18n_t("state.dictation_pipeline.rejected_hallucination"),
                )
                with contextlib.suppress(Exception):
                    from voice_typer.server import event_bus

                    event_bus.publish(
                        {
                            "type": "dictation_suppressed",
                            "data": {
                                "duration": self._duration,
                                "recorded_rms": self._recorded_rms,
                                "reason": "hallucination",
                            },
                        }
                    )
            else:
                log.info(
                    "[TRANSCRIBE] Discarded transcription as %s (duration=%.1fs, rms=%.4f, cycle=%s)",
                    _rejected_reason,
                    self._duration,
                    self._recorded_rms,
                    self._cycle_id,
                )
                self._app.tray.set_state(
                    AppState.IDLE,
                    _i18n_t("state.dictation_pipeline.rejected_hallucination"),
                )
        elif self._duration < _grace_period and not _audio_was_captured:
            # Short recording AND near-silence: the user almost certainly
            log.info(
                "[TRANSCRIBE] No speech detected but recording was only %.1fs "
                "(< %.0fs grace period) and near-silent (rms=%.4f), suppressing notification",
                self._duration,
                _grace_period,
                self._recorded_rms,
            )
            self._app.tray.set_state(AppState.IDLE, _i18n_t("state.dictation_pipeline.no_speech_detected"))
            #  (observability): publish a ``dictation_suppressed``
            with contextlib.suppress(Exception):
                from voice_typer.server import event_bus

                event_bus.publish(
                    {
                        "type": "dictation_suppressed",
                        "data": {
                            "duration": self._duration,
                            "recorded_rms": self._recorded_rms,
                            "reason": "short_silence",
                        },
                    }
                )
        elif self._duration < _grace_period and _audio_was_captured:
            # Short recording BUT real audio was captured: the engine
            # returned nothing for audible speech (both streaming and
            # batch came back empty, or the engine errored silently).
            # Staying quiet here strands the user: they spoke, waited,
            # and nothing happened. Notify like the long-recording case.
            log.warning(
                "[TRANSCRIBE] Short recording (%.1fs) with audio "
                "(rms=%.4f >= %.4f) produced empty transcription, "
                "engine returned no text (cycle=%s)",
                self._duration,
                self._recorded_rms,
                _silence_rms_threshold,
                self._cycle_id,
            )
            self._app.tray.set_state(
                AppState.IDLE,
                _i18n_t("state.dictation_pipeline.transcription_empty"),
            )
            self._app.tray.notify(APP_NAME, i18n.t("notify.dictation_pipeline.no_transcription_produced"))
        elif self._recorded_rms < _silence_rms_threshold:
            self._app.tray.set_state(
                AppState.IDLE,
                _i18n_t("state.dictation_pipeline.no_speech_check_mic"),
            )
            self._app.tray.notify(APP_NAME, i18n.t("notify.dictation_pipeline.no_speech_detected"))
        else:
            # Long recording with real audio but the engine returned
            log.warning(
                "[TRANSCRIBE] Long recording (%.1fs) with audio "
                "(rms=%.4f) produced empty transcription, engine "
                "returned no text (cycle=%s)",
                self._duration,
                self._recorded_rms,
                self._cycle_id,
            )
            self._app.tray.set_state(
                AppState.IDLE,
                _i18n_t("state.dictation_pipeline.transcription_empty"),
            )
            self._app.tray.notify(APP_NAME, i18n.t("notify.dictation_pipeline.no_transcription_produced"))
        # busy = False) instead of the raw inverted _busy_event.
        self._app._busyness.set_idle()
        self._app._schedule_timer(2.0, lambda: self._app.tray.set_state(AppState.IDLE))
