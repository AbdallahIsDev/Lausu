"""``get_status`` exposes the authoritative recording start (epoch s).

The renderer timer derives elapsed from this value so a remount
(navigate away/back, renderer reload) shows the true elapsed instead of
restarting at 00:00. The tray monotonic anchor is the primary source
(it backs the tray tooltip); the recorder perf-counter start is the
fallback. Garbage anchors (bool, non-numeric, NaN, future) yield
``None``, never a fabricated start.
"""

from __future__ import annotations

import math
import time
from types import SimpleNamespace

from voice_typer.server.service.status import StatusMixin


def _service(*, state: str, tray_anchor, recorder_start):
    service = object.__new__(StatusMixin)
    service._app = SimpleNamespace(
        _audio_processor=None,
        config=SimpleNamespace(
            noise_suppression_method="none",
            noise_filter_enabled=False,
            use_silero_vad=False,
            sample_rate=16_000,
            config_dir="",
        ),
        tray=SimpleNamespace(
            state=SimpleNamespace(value=state),
            _message="",
            _recording_started_at=tray_anchor,
        ),
        recorder=SimpleNamespace(
            _xruns=0,
            _recording_start_time=recorder_start,
            _capturing_microphone_id=None,
            _capturing_microphone_label=None,
        ),
        models=None,
    )
    service._get_offline_pack_status = lambda: {}  # type: ignore[method-assign]
    return service


def test_tray_anchor_converts_to_wall_start() -> None:
    service = _service(
        state="recording",
        tray_anchor=time.monotonic() - 125.0,
        recorder_start=0.0,
    )
    before = time.time()
    started = service.get_status()["recording_started_at"]
    assert started is not None
    assert before - 127.0 <= started <= time.time() - 123.0


def test_recorder_start_is_the_fallback_anchor() -> None:
    service = _service(
        state="recording",
        tray_anchor=None,
        recorder_start=time.perf_counter() - 65.0,
    )
    started = service.get_status()["recording_started_at"]
    assert started is not None
    assert time.time() - 67.0 <= started <= time.time() - 63.0


def test_idle_never_reports_a_start() -> None:
    service = _service(
        state="idle",
        tray_anchor=time.monotonic() - 125.0,
        recorder_start=time.perf_counter() - 125.0,
    )
    assert service.get_status()["recording_started_at"] is None


def test_garbage_anchors_yield_none() -> None:
    for bad in (True, "125", float("nan"), float("inf"), -5.0):
        service = _service(state="recording", tray_anchor=bad, recorder_start=bad)
        assert service.get_status()["recording_started_at"] is None, bad
    assert math.isnan(float("nan"))  # sentinel sanity for the cases above
    future = _service(
        state="recording",
        tray_anchor=time.monotonic() + 60.0,
        recorder_start=0.0,
    )
    assert future.get_status()["recording_started_at"] is None
