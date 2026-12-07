"""ASR engine registry helpers."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from typing import TYPE_CHECKING, Protocol, cast, runtime_checkable

if TYPE_CHECKING:
    import numpy as np

    from voice_typer.server.asr_registry import AsrBackendRegistry

from voice_typer.server._timeout_utils import TIMEOUT, _run_with_timeout
from voice_typer.server.asr.busy_flag import BusyFlag
from voice_typer.server.asr.circuit_breaker import CircuitBreaker
from voice_typer.server.asr_errors import ModelIntegrityError, ModelNotDownloadedError, OfflinePackMissingError

log = logging.getLogger(__name__)

# Typed contracts for the registry.
ProgressCallback = Callable[[str], None]

# Hard ceiling for a single model-load call. The documented window is
MODEL_LOAD_TIMEOUT_SECONDS = 120
# Extra wait for an in-flight load past the ceiling. A Python thread
# cannot be killed, so abandoning it only orphans a 3GB load while a
# retry starts a duplicate; slow machines (cold disk, low RAM) finish
# just past the ceiling instead. Poll ``is_loaded`` up to this long,
# then fail exactly like a plain timeout.
MODEL_SLOW_LOAD_GRACE_SECONDS = 120.0

#: Unload lock-wait bound; refusing an unload beats freeing a model in use.
MODEL_UNLOAD_LOCK_TIMEOUT_S = 30.0


@runtime_checkable
class AsrBackend(Protocol):
    """layer rely on, and makes pyrefly flag a backend that forgets one."""

    is_loaded: bool

    @property
    def device_info(self) -> str:
        """Human-readable device description for tray status lines."""
        ...

    @property
    def loaded_via(self) -> str:
        """How the model was loaded (device/compute-type combo)."""
        ...

    def load(self, *, progress_callback: ProgressCallback | None = ...) -> None:
        """Load the model into memory. Idempotent if already loaded."""
        ...

    def unload(self) -> None:
        """Release the model and any partially-allocated resources."""
        ...

    def request_abort(self) -> None:
        """Signal an in-flight transcription to abort as soon as possible."""
        ...

    def clear_abort(self) -> None:
        """Clear a stale abort token at the start of a fresh transcription cycle."""
        ...

    def transcribe_with_fallback(self, audio: np.ndarray, *args: object, **kwargs: object) -> str:
        """Transcribe ``audio`` (float PCM samples) to text (possibly empty)."""
        ...


@runtime_checkable
class ConfigProtocol(Protocol):
    """Structural contract for the Config object passed to the registry."""

    asr_backend: str
    model_size: str
    device: str
    language: str
    beam_size: int
    best_of: int
    condition_on_previous_text: bool
    disabled_backends: list[str]


class RegistryCore:
    """Core ASR backend registry, backend CRUD + load/fallback orchestration."""

    def __init__(self, config: ConfigProtocol) -> None:
        self._config: ConfigProtocol = config
        self._backends: dict[str, AsrBackend] = {}
        self._lock = threading.RLock()
        # Compose the circuit breaker + busy flag with the shared lock
        self._breaker = CircuitBreaker(config, self._lock)
        self._busy = BusyFlag(self._lock, lambda: self.active_name)

    def register(self, name: str, backend: AsrBackend) -> None:
        """Register a backend by name (e.g. 'whisper', 'qwen', 'parakeet')."""
        with self._lock:
            self._backends[name] = backend
        log.debug("[ASR_REGISTRY] registered backend: %s (loaded=%s)", name, getattr(backend, "is_loaded", True))

    def get(self, name: str | None) -> AsrBackend | None:
        """Get a specific backend by name."""
        with self._lock:
            # ``None`` (or "") never names a backend; normalize so the
            # lookup stays total without a KeyError risk.
            return self._backends.get(name or "")

    def name_for_engine(self, engine: AsrBackend | None) -> str | None:
        """Registered name for an engine object, or None when unregistered."""
        if engine is None:
            return None
        with self._lock:
            return next((name for name, backend in self._backends.items() if backend is engine), None)

    @property
    def active_name(self) -> str:
        """Return the name of the active backend."""
        return getattr(self._config, "asr_backend", "whisper")

    @property
    def available_backends(self) -> list[str]:
        """Return names of all registered backends."""
        with self._lock:
            return list(self._backends.keys())

    def _is_ready(self, backend: AsrBackend) -> bool:
        """Check if a backend is ready for transcription."""
        return getattr(backend, "is_loaded", True)

    def get_active(self) -> AsrBackend | None:
        """Configured backend if ready, else whisper if ready, else None.

        Only those two names are examined, in that order, so an unconfigured engine never surprises the caller.
        """
        name = getattr(self._config, "asr_backend", "whisper")
        notify_last_resort = False
        # Gate answer reused by the fan-out below so the gate is consulted once.
        last_resort_gate_result: bool | None = None
        try:
            with self._lock:
                backend = self._backends.get(name)
                if backend is not None and self._is_ready(backend):
                    self._breaker.clear_last_resort_notified()
                    return backend

                whisper = self._backends.get("whisper")
                if whisper is not None and self._is_ready(whisper):
                    if name != "whisper":
                        log.debug(
                            "[ASR_REGISTRY] %s not loaded yet; whisper still loaded (probe during load)",
                            name,
                        )
                    self._breaker.clear_last_resort_notified()
                    return whisper

                # First registration only, by contract.
                for b in list(self._backends.values()):
                    if b is not None:
                        if not self._is_ready(b):
                            # Fail-loud: None so callers take not-ready
                            first = self._breaker.should_notify_last_resort()
                            if first:
                                if self._breaker.last_resort_expected(name):
                                    # Expected state (deliberate idle-unload,
                                    # background load, shutdown). Logging it at
                                    # WARN made every launch and every idle-unload
                                    # look like a failure.
                                    log.debug(
                                        "[ASR_REGISTRY] no loaded backend (%s); "
                                        "expected (deliberate unload, load in "
                                        "progress, or shutdown)",
                                        name,
                                    )
                                else:
                                    log.warning(
                                        "[ASR_REGISTRY] no loaded backend available "
                                        "(last-resort %s is_loaded=False), returning "
                                        "None; callers must handle a not-ready backend",
                                        name,
                                    )
                                    notify_last_resort = True
                                    last_resort_gate_result = False
                            # Subsequent polls stay silent (first record covers it).
                            return None
                        return b
            return None
        finally:
            # Fire subscribers OUTSIDE the lock so a subscriber callback
            if notify_last_resort:
                self._breaker.fire_last_resort_subscribers(name, gate_suppressed=last_resort_gate_result)

    # ``load_active`` lives on the facade (patched via

    def _load_with_timeout(
        self,
        backend: AsrBackend,
        label: str,
        progress_callback: ProgressCallback,
    ) -> AsrBackend | None:
        """Run ``backend.load`` under the ``MODEL_LOAD_TIMEOUT_SECONDS``"""
        result = _run_with_timeout(
            f"{label}.load",
            lambda: backend.load(progress_callback=progress_callback),
            timeout=MODEL_LOAD_TIMEOUT_SECONDS,
        )
        if result is not TIMEOUT:
            return backend
        log.warning(
            "[ASR_REGISTRY] %s load exceeded %ds, waiting up to %ds more for the in-flight load (slow-machine grace)",
            label,
            MODEL_LOAD_TIMEOUT_SECONDS,
            MODEL_SLOW_LOAD_GRACE_SECONDS,
        )
        if self._wait_for_slow_load(backend):
            log.info("[ASR_REGISTRY] %s load finished during grace, using it", label)
            return backend
        log.warning(
            "[ASR_REGISTRY] %s load timed out after %ds (incl. grace), trying fallback",
            label,
            MODEL_LOAD_TIMEOUT_SECONDS,
        )
        try:
            backend.unload()
            log.info("[ASR_REGISTRY] unloaded timed-out backend: %s", label)
        except Exception:
            log.exception("[ASR_REGISTRY] failed to unload %s after load timeout", label)
        return None

    @staticmethod
    def _wait_for_slow_load(backend: AsrBackend) -> bool:
        """Poll ``is_loaded`` until the grace expires (module const, patchable)."""
        deadline = time.monotonic() + MODEL_SLOW_LOAD_GRACE_SECONDS
        while True:
            try:
                if getattr(backend, "is_loaded", False):
                    return True
            except Exception:
                log.debug("[ASR_REGISTRY] slow-load readiness probe failed", exc_info=True)
                return False
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return False
            time.sleep(min(2.0, remaining))

    def _try_system_whisper_fallback(self) -> AsrBackend | None:
        """Serve whisper from the pack worker when the local pack is absent.

        In-process system-library decoding was removed with the legacy ASR
        stack; a worker that cannot serve propagates ``None``.
        """
        engine: AsrBackend | None
        try:
            from voice_typer.server.system_whisper import try_load_worker_whisper

            engine = try_load_worker_whisper(self._config)
            source = "worker"
        except Exception:
            log.debug("[ASR_REGISTRY] worker whisper attempt failed", exc_info=True)
            return None
        if engine is None:
            return None
        self.register("whisper", engine)
        self._record_success("whisper")
        log.info("[ASR_REGISTRY] serving whisper from %s (offline pack absent)", source)
        return engine

    def _attempt_load(self, backend: AsrBackend, label: str, _cb: ProgressCallback, *, record_breaker: bool) -> bool:
        """One load attempt. True = loaded; False = failed/expired (fall through).
        Refusals propagate (primary re-raises, fallback absorbs); ``record_breaker`` gates breaker writes.
        """
        try:
            # Grace-expired None falls through.
            return self._load_with_timeout(backend, label, _cb) is not None
        except (ModelNotDownloadedError, ModelIntegrityError):
            if record_breaker:
                raise
            log.exception("[ASR_REGISTRY] whisper fallback also failed")
        except Exception as exc:
            log.warning(
                "[ASR_REGISTRY] failed to load %s: %s, trying fallback",
                label,
                exc,
                exc_info=True,
            )
            if record_breaker:
                self._record_failure(label)
        try:
            backend.unload()
            log.info("[ASR_REGISTRY] unloaded failed backend: %s", label)
        except Exception:
            log.exception(
                "[ASR_REGISTRY] failed to unload %s after load failure",
                label,
            )
        return False

    def load_with_fallback(self, progress_callback: ProgressCallback | None = None) -> AsrBackend | None:
        """Load the configured backend; on failure, fall back to whisper."""
        _cb = progress_callback or (lambda msg: None)
        name = self.active_name

        # Skip disabled backends, go straight to whisper fallback.
        if self._is_disabled(name):
            log.info(
                "[ASR_REGISTRY] backend %s is disabled (circuit breaker), skipping to whisper fallback",
                name,
            )
        else:
            with self._lock:
                backend = self._backends.get(name)
            if backend is not None:
                worker_engine = cast("AsrBackendRegistry", self)._try_worker_backend_fallback(name)
                if worker_engine is not None:
                    return worker_engine
                try:
                    if self._attempt_load(backend, name, _cb, record_breaker=True):
                        log.info("[ASR_REGISTRY] loaded backend: %s", name)
                        self._record_success(name)
                        return backend
                    # Grace expired too, helper already unloaded; fall through.
                except (ModelNotDownloadedError, ModelIntegrityError) as exc:
                    # Pack-missing whisper gets one more chance: a dev
                    # checkout may serve system libraries instead (the
                    # frozen app has none, so this is a silent no-op
                    # there and the original refusal propagates).
                    if isinstance(exc, OfflinePackMissingError):
                        fallback = self._try_system_whisper_fallback()
                        if fallback is not None:
                            return fallback
                    # Not a transient failure, the user hasn't downloaded
                    suffix = "no further fallback." if name == "whisper" else "no whisper fallback."
                    log.warning(
                        "[ASR_REGISTRY] %s backend refused to load: %s, "
                        "model not downloaded / integrity check failed. "
                        "No circuit-breaker record, " + suffix,
                        name,
                        exc,
                    )
                    raise

        # If the primary IS whisper and it failed, no separate fallback.
        if name == "whisper":
            return None

        # Fallback to whisper.
        with self._lock:
            whisper = self._backends.get("whisper")
        if whisper is None:
            # Cold boot with a non-whisper primary, construct whisper
            fallback_size = getattr(self._config, "model_size", "")
            log.info(
                "[ASR_REGISTRY] whisper backend not registered, constructing with "
                "configured model_size=%r for fallback",
                fallback_size,
            )
            whisper = cast("AsrBackendRegistry", self).create(
                "whisper",
                whisper_kwargs={
                    "model_size": fallback_size,
                    "device": self._config.device,
                    "language": self._config.language,
                    "beam_size": self._config.beam_size,
                    "best_of": self._config.best_of,
                    "condition_on_previous_text": self._config.condition_on_previous_text,
                    "config": self._config,
                },
            )
        if whisper is not None and self._attempt_load(whisper, "whisper fallback", _cb, record_breaker=False):
            log.info("[ASR_REGISTRY] loaded fallback backend: whisper")
            # Do NOT call _record_success("whisper"), whisper is
            self._breaker.clear_last_resort_notified()
            return whisper

        return None

    def transcribe_with_fallback(
        self,
        audio: np.ndarray,
        *args: object,
        name: str | None = None,
        **kwargs: object,
    ) -> str:
        """Wrap the backend's ``transcribe_with_fallback`` with the busy flag."""
        target = name if name is not None else self.active_name
        with self._lock:
            backend = self._backends.get(target) if target else None
        if backend is None:
            log.warning(
                "[ASR_REGISTRY] transcribe_with_fallback: no backend registered for name=%r, returning empty string",
                target,
            )
            return ""
        with self.busy_context(target):
            return backend.transcribe_with_fallback(audio, *args, **kwargs)
