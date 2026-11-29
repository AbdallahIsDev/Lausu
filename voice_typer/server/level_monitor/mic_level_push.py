"""Mic-level push-event coalescing + the push worker thread.

``_push_mic_level`` coalesces RMS/peak payloads into a queue and the dedicated
worker thread drains it (latest-only) into ``mic_level`` push events. State
lives in :mod:`._state`.

Extracted from ``monitoring.py``.
"""

from __future__ import annotations

import contextlib
import logging
import threading
import time

from ._state import _state

log = logging.getLogger("voice_typer.server.level_monitor")

# Bumped on every stop/spawn so a worker that outlives its stop signal exits
# even if a late restart resets the shared stop flag.
_mic_level_worker_generation: int = 0
# Slot + registry mutations are atomic with spawn so a worker that outlives
# its stop signal cannot erase the replacement worker's ownership.
_mic_level_worker_lock = threading.Lock()


def _push_mic_level(rms: float, peak: float, active: bool) -> None:
    """Coalesce + enqueue a mic_level push-event payload."""
    now = time.monotonic()
    if now - _state._mic_level_last_push_ts < _state._MIC_LEVEL_COALESCE_SEC:
        return
    _state._mic_level_last_push_ts = now
    payload = {"level": float(rms), "peak": float(peak), "active": bool(active)}
    with _state._mic_level_queue_lock:
        # deque(maxlen=16) auto-evicts oldest on overflow, so we don't
        _state._mic_level_queue.append(payload)
    _state._mic_level_worker_wake_event.set()


def _release_mic_worker_slot(worker: threading.Thread, generation: int) -> bool:
    """Release the mic_level slot only if *worker* still owns it."""
    from .worker import MIC_LEVEL_WORKER_NAME, _unregister_from_thread_registry

    with _mic_level_worker_lock:
        if generation != _mic_level_worker_generation:
            return False
        if _state._mic_level_worker_thread is not worker:
            return False
        # Unregister before clearing the slot: a restart cannot observe a
        # free slot and then have its fresh registry entry erased here.
        _unregister_from_thread_registry(MIC_LEVEL_WORKER_NAME)
        _state._mic_level_worker_thread = None
        return True


def _mic_level_worker_loop(generation: int | None = None) -> None:
    """Drains the coalesce queue (keeping the latest payload only, PERF-3"""
    if generation is None:
        generation = _mic_level_worker_generation
    _consecutive_idle_ticks = 0
    while True:
        _state._mic_level_worker_wake_event.wait(
            timeout=_state._LEVEL_WORKER_BACKSTOP_TIMEOUT_SEC,
        )
        _state._mic_level_worker_wake_event.clear()
        if _state._mic_level_worker_stop or generation != _mic_level_worker_generation:
            return
        # PERF-3 latest-only: drain all pending payloads, keep the last.
        latest = None
        with _state._mic_level_queue_lock:
            while _state._mic_level_queue:
                latest = _state._mic_level_queue.popleft()
        if latest is not None:
            _consecutive_idle_ticks = 0
            try:
                from voice_typer.server import event_bus

                event_bus.publish(
                    {
                        "type": "mic_level",
                        "data": {
                            "level": latest["level"],
                            "peak": latest["peak"],
                            "active": latest["active"],
                        },
                    },
                )
            except Exception:
                log.debug("[LEVEL-MON] Failed to publish mic_level event", exc_info=True)
            continue
        # Queue was empty. If the monitor stream is no longer active
        if not _state._monitor_active:
            _consecutive_idle_ticks += 1
            if _consecutive_idle_ticks >= 2:
                # An old worker that passed the generation check above must
                # not clear a replacement worker's slot or registry entry.
                _release_mic_worker_slot(threading.current_thread(), generation)
                return
        else:
            _consecutive_idle_ticks = 0


def _ensure_mic_level_worker_running() -> None:
    """Start the mic_level push-event worker thread if not already running."""
    global _mic_level_worker_generation
    from .worker import (
        MIC_LEVEL_WORKER_NAME,
        _register_with_thread_registry,
    )

    with _mic_level_worker_lock:
        if _state._mic_level_worker_thread is not None and _state._mic_level_worker_thread.is_alive():
            return
        _state._mic_level_worker_stop = False
        _mic_level_worker_generation += 1
        worker = threading.Thread(
            target=_mic_level_worker_loop,
            args=(_mic_level_worker_generation,),
            name=MIC_LEVEL_WORKER_NAME,
            daemon=True,
        )
        _state._mic_level_worker_thread = worker
        worker.start()
        # Best-effort registration with the central ThreadRegistry so
        _register_with_thread_registry(
            MIC_LEVEL_WORKER_NAME,
            worker,
            # The mic_level worker has no dedicated Event stop flag; the
            _state._mic_level_worker_wake_event,
        )


def _stop_mic_level_worker() -> None:
    """Signal the mic_level worker thread to stop and join it (best-effort)."""
    global _mic_level_worker_generation
    with _mic_level_worker_lock:
        _mic_level_worker_generation += 1
        stop_generation = _mic_level_worker_generation
        _state._mic_level_worker_stop = True
        _state._mic_level_worker_wake_event.set()
        t = _state._mic_level_worker_thread
    if t is not None and t is not threading.current_thread():
        with contextlib.suppress(Exception):
            t.join(timeout=1.0)
        if t.is_alive():
            # Keep the slot occupied so no second consumer can be spawned;
            # the stuck daemon exits on its own once publish returns.
            log.error(
                "[LEVEL-MON] mic_level worker did not exit within the 1s "
                "join timeout, leaving the thread slot occupied to prevent "
                "duplicate workers",
            )
            return
    if t is not None:
        _release_mic_worker_slot(t, stop_generation)
