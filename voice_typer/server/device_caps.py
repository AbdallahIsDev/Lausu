"""Compute-device capability probe (CPU vs GPU) + fallback broadcast.

Single-purpose module: answers "can this machine run models on GPU?"
fast enough for startup and every ``get_config`` call. Results are
cached per process; GPUs don't hot-plug, so one probe is enough.

The verdict comes from the shipped speech runtime contract, not from a
Python inference wheel: the worker's runner publishes its supported
backends (``cpu`` / ``vulkan`` / ``cuda``) in ``contract.json`` beside the
native library. An unreadable contract is UNVERIFIED and keeps the app on
CPU rather than persisting a GPU setting the runtime cannot serve.
"""

from __future__ import annotations

import json
import logging
import time

log = logging.getLogger(__name__)

# Total wall-clock budget for one probe. The ctypes DLL check is
# microseconds; the contract read is one small local file.
_PROBE_BUDGET_S = 0.9

_cached_available: bool | None = None
_last_probe_unverified: bool = False

# Owner-kind of the last "device check skipped" line actually logged.
# get_config runs on every renderer hydration, so the non-local skip
# line must fire once per owner-kind change, not once per call.
_last_skip_kind: str | None = None


def reset_cache() -> None:
    """Drop the cached probe result (tests only)."""
    global _cached_available, _last_probe_unverified, _last_skip_kind
    _cached_available = None
    _last_probe_unverified = False
    _last_skip_kind = None


def note_device_check_skipped(config: object | None, message: str) -> None:
    """Log a non-local device-skip line once per owner-kind change.

    The kind comes from the one dictation-provider authority; an
    unresolvable kind collapses to ``"nonlocal"`` so repeats still
    dedupe. Callers reset via :func:`reset_device_check_skipped` when
    a local owner serves dictation again.
    """
    global _last_skip_kind
    kind = "nonlocal"
    try:
        from voice_typer.server.dictation_provider import for_config

        kind = str(for_config(config).kind or "nonlocal")
    except Exception:
        log.debug("[DEVICE] skip-kind probe failed", exc_info=True)
    if kind == _last_skip_kind:
        return
    _last_skip_kind = kind
    log.debug(message)


def reset_device_check_skipped() -> None:
    """Forget the logged skip-kind (a local owner serves dictation again)."""
    global _last_skip_kind
    _last_skip_kind = None


def is_gpu_unverified() -> bool:
    """True when the last probe could not read the runtime backend contract."""
    return _last_probe_unverified


def local_dictation_active(config: object | None) -> bool:
    """True when a local model serves dictation for ``config``.

    The one gate for local-device checks: when a plugin or a cloud
    provider owns dictation, the local GPU/CPU state serves nothing, so
    device probes must not run (and must not warn). Unknown config (or
    a failed provider probe) answers True so the usual local checks
    keep running instead of silently changing behaviour.
    """
    if config is None:
        return True
    try:
        from voice_typer.server.dictation_provider import for_config

        provider = for_config(config)
    except Exception as exc:
        log.debug("[DEVICE] Dictation provider check failed, assuming local: %s", exc)
        return True
    if provider.serves_local_asr:
        return True
    # NONE (no model selected) is not a plugin/cloud owner: keep the
    # usual checks so selecting a local model later starts warm.
    return provider.kind == "none"


def cached_gpu_available() -> bool | None:
    """The cached probe verdict, or None when nobody has probed yet.

    Peek only: never runs the probe (and so never logs its warnings).
    Callers that must not run a local-device check right now (a plugin
    or cloud model owns dictation) read the cached answer instead.
    """
    return _cached_available


def gpu_available(*, refresh: bool = False, quiet: bool = False) -> bool:
    """Return True when a GPU-capable speech runtime is available here.

    ``quiet`` downgrades the one unverified-probe warning to a debug
    line. Callers pass it when the answer is for display only while a
    plugin or cloud model owns dictation (the local device does not
    serve anything then, so its state must not warn).
    """
    global _cached_available
    if _cached_available is not None and not refresh:
        return _cached_available
    try:
        # Configure first (idempotent, cheap after the first call): the
        # DLL scan extends the loader search path, and probing before
        # it would cache a False recorded against the unfixed path.
        from voice_typer.server.nvidia_dll_paths import _configure_nvidia_dll_paths

        _configure_nvidia_dll_paths()
    except Exception as exc:
        log.debug("[DEVICE] NVIDIA DLL setup failed, probing anyway: %s", exc)
    _cached_available = _probe(quiet=quiet)
    return _cached_available


def _runner_backends() -> set[str] | None:
    """Read the backends published by the shipped speech runtime contract."""
    try:
        from voice_typer.worker.asr_runner.runner import library_dir

        directory = library_dir()
        if directory is None:
            return None
        contract = directory / "contract.json" if directory.is_dir() else directory.parent / "contract.json"
        data = json.loads(contract.read_text(encoding="utf-8"))
        backends = data.get("backends")
        if not isinstance(backends, list):
            return None
        return {str(backend).strip().lower() for backend in backends}
    except Exception as exc:
        # Expected on a machine without the shipped speech runtime:
        # one plain debug line, no traceback.
        log.debug("[DEVICE] Speech runtime info could not be read: %s", exc)
        return None


def _note_unverified(*, quiet: bool) -> None:
    """Record + report an unverified probe (one line, plain words)."""
    global _last_probe_unverified
    _last_probe_unverified = True
    if quiet:
        log.debug("[DEVICE] GPU check did not finish. The local model would use the CPU.")
    else:
        log.warning("[DEVICE] GPU check did not finish. The local model will run on the CPU.")


def _probe(*, quiet: bool = False) -> bool:
    """Run the capability checks inside the wall-clock budget."""
    global _last_probe_unverified
    _last_probe_unverified = False
    deadline = time.monotonic() + _PROBE_BUDGET_S
    try:
        from voice_typer.server.platform_utils import is_macos

        if is_macos():
            return False
    except Exception as exc:
        log.debug("[DEVICE] Platform check failed, assuming no GPU: %s", exc)
        return False
    try:
        from voice_typer.server.nvidia_dll_paths import _cuda_runtime_available

        if not _cuda_runtime_available():
            return False
    except Exception as exc:
        log.debug("[DEVICE] GPU library check failed: %s", exc)
        return False
    if time.monotonic() >= deadline:
        _note_unverified(quiet=quiet)
        return False
    backends = _runner_backends()
    if backends is None:
        _note_unverified(quiet=quiet)
        return False
    return bool(backends & {"vulkan", "cuda"})


def publish_device_cpu_fallback(reason: str) -> None:
    """Broadcast a session-scoped GPU->CPU switch to the renderer.

    Emits ``config_changed`` with ``{"device": "cpu", "active_device": "cpu"}``
    so every consumer of the shared config snapshot (sidebar toggle, model
    pages) shifts to CPU without a ``get_config`` round-trip. The
    on-disk config is intentionally untouched: a transient error
    (OOM, missing DLL at first use) must not pin the machine to CPU
    forever; the startup reconciler owns the persisted value.
    """
    try:
        from voice_typer.server import event_bus as _event_bus

        _event_bus.publish({"type": "config_changed", "data": {"device": "cpu", "active_device": "cpu"}})
    except Exception:
        log.debug("[DEVICE] config_changed fallback publish failed", exc_info=True)
    log.info("[DEVICE] GPU transcription failed: %s. This session will use the CPU.", reason)
