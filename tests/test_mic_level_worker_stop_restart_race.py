"""RH-21: stop/restart race on the mic_level push worker.

A stop that times out on ``join(timeout=1.0)`` must not leave an untracked
worker alive, and a restart must not resurrect a stopped worker generation.
"""

from __future__ import annotations

import threading
import time

import pytest


@pytest.fixture(autouse=True)
def _reset_level_monitor():
    from tests.fixtures.level_monitor_state import reset_level_monitor_state

    reset_level_monitor_state()
    yield
    reset_level_monitor_state()


def _live_mic_level_workers():
    import voice_typer.server.level_monitor as lm

    name = lm.MIC_LEVEL_WORKER_NAME
    return [t for t in threading.enumerate() if t.name == name and t.is_alive()]


def test_stop_then_restart_while_publish_blocked_keeps_one_worker(monkeypatch):
    import voice_typer.server.event_bus as eb
    import voice_typer.server.level_monitor as lm

    entered = threading.Event()
    release = threading.Event()

    def _slow_publish(event: dict) -> bool:
        entered.set()
        release.wait(timeout=5.0)
        return True

    monkeypatch.setattr(eb, "publish", _slow_publish)

    lm._monitor_active = True
    lm._ensure_mic_level_worker_running()
    worker_a = lm._mic_level_worker_thread
    assert worker_a is not None and worker_a.is_alive()

    # Drive worker A into the deliberately slow publish.
    lm._state._mic_level_last_push_ts = 0.0
    lm._push_mic_level(0.5, 0.5, True)
    assert entered.wait(timeout=2.0), "worker A never entered publish"

    try:
        # Stop from a helper thread: join(timeout=1.0) blocks while A publishes.
        stop_error: list[BaseException] = []
        stop_done = threading.Event()

        def _do_stop() -> None:
            try:
                lm._stop_mic_level_worker()
            except BaseException as exc:
                stop_error.append(exc)
            finally:
                stop_done.set()

        threading.Thread(target=_do_stop, daemon=True).start()
        assert stop_done.wait(timeout=3.0), "stop did not return"
        assert not stop_error, stop_error

        # A is still alive: the slot must stay occupied, so a restart is a no-op.
        assert lm._mic_level_worker_thread is worker_a
        lm._ensure_mic_level_worker_running()
        assert lm._mic_level_worker_thread is worker_a
        assert _live_mic_level_workers() == [worker_a]

        # Emulate the late-restart flag reset: even with stop=False, worker A
        # must still exit because its generation was invalidated by the stop.
        lm._state._mic_level_worker_stop = False
    finally:
        release.set()

    worker_a.join(timeout=3.0)
    assert not worker_a.is_alive(), "stopped worker must exit even after a late restart reset the stop flag"
    assert _live_mic_level_workers() == []

    # Once the old worker is gone, a real restart spawns exactly one new worker.
    lm._ensure_mic_level_worker_running()
    worker_b = lm._mic_level_worker_thread
    assert worker_b is not None and worker_b is not worker_a and worker_b.is_alive()
    assert _live_mic_level_workers() == [worker_b]

    lm._monitor_active = False
    lm._stop_mic_level_worker()
    deadline = time.perf_counter() + 3.0
    while worker_b.is_alive() and time.perf_counter() < deadline:
        time.sleep(0.01)
    assert not worker_b.is_alive()


def test_late_idle_cleanup_cannot_evict_replacement_worker():
    """An old worker's late cleanup must not clear the new worker's ownership."""
    import voice_typer.server.level_monitor as lm
    from voice_typer.server.level_monitor import mic_level_push as mp
    from voice_typer.server.level_monitor.worker import set_thread_registry
    from voice_typer.server.thread_registry import ThreadRegistry

    registry = ThreadRegistry()
    set_thread_registry(registry)
    try:
        lm._monitor_active = True
        lm._ensure_mic_level_worker_running()
        old_worker = lm._mic_level_worker_thread
        old_generation = mp._mic_level_worker_generation
        assert old_worker is not None

        lm._stop_mic_level_worker()
        old_worker.join(timeout=3.0)
        lm._ensure_mic_level_worker_running()
        new_worker = lm._mic_level_worker_thread
        assert new_worker is not None and new_worker is not old_worker
        name = lm.MIC_LEVEL_WORKER_NAME
        assert registry.list_active() == [name]

        # The old worker is about to exit on its idle path after the restart.
        assert mp._release_mic_worker_slot(old_worker, old_generation) is False
        assert lm._mic_level_worker_thread is new_worker
        assert registry.list_active() == [name]
    finally:
        lm._monitor_active = False
        lm._stop_mic_level_worker()
        set_thread_registry(None)
