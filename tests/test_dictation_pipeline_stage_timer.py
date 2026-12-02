"""``_timed_stage`` context manager contract tests."""

from __future__ import annotations

import logging
import time
from unittest.mock import MagicMock

import pytest


class TestTimedStageContextManager:
    """
    ``_timed_stage`` replaces the 10 duplicated
    These tests pin the contract: writes to the supplied dict,
    """

    def test_records_positive_duration_in_dict(self) -> None:
        import time

        from voice_typer.server.dictation_pipeline import _timed_stage

        timings: dict[str, float] = {}
        with _timed_stage(timings, "transcribe"):
            time.sleep(0.005)
        assert "transcribe" in timings
        # 5 ms sleep, allow generous lower bound (CPU contention)
        assert 1.0 < timings["transcribe"] < 1000.0

    def test_exception_propagates_and_timing_still_recorded(self) -> None:
        from voice_typer.server.dictation_pipeline import _timed_stage

        timings: dict[str, float] = {}
        with pytest.raises(RuntimeError, match="boom"), _timed_stage(timings, "store"):
            raise RuntimeError("boom")
        assert "store" in timings
        assert timings["store"] >= 0.0

    def test_multiple_stages_each_recorded(self) -> None:
        from voice_typer.server.dictation_pipeline import _timed_stage

        timings: dict[str, float] = {}
        with _timed_stage(timings, "clean"):
            pass
        with _timed_stage(timings, "vocab"):
            pass
        with _timed_stage(timings, "templates"):
            pass
        assert set(timings.keys()) == {"clean", "vocab", "templates"}
        # All three recorded with non-negative durations.
        assert all(v >= 0.0 for v in timings.values())

    def test_pipeline_summary_includes_translation_duration(self, monkeypatch, tmp_path, caplog) -> None:
        from voice_typer.server.dictation_pipeline import DictationPipeline

        class _Stage:
            timed = True

            def __init__(self, name: str, *, delay: float = 0.0) -> None:
                self.name = name
                self.delay = delay

            def run(self, text: str, _ctx: object) -> str:
                if self.delay:
                    time.sleep(self.delay)
                return text or "synthetic transcript"

        app = MagicMock()
        app.config.crash_recovery_enabled = False
        app.recorder.recording = False
        app.recorder._last_audio_stats = None
        monkeypatch.setattr("voice_typer.server._paths.config_dir", lambda: tmp_path)

        pipeline = DictationPipeline(app)
        pipeline._check_resources_throttled = lambda: None
        pipeline._stages = [_Stage("transcribe"), _Stage("translate", delay=0.002)]

        with caplog.at_level(logging.INFO, logger="voice_typer.server.dictation_pipeline.orchestrator"):
            pipeline.run(
                audio=None,
                duration=1.0,
                recorded_rms=0.0,
                cycle_id="test-translation-timing",
                target_snapshot=object(),
            )

        summary = next(
            record.getMessage() for record in caplog.records if "[PIPELINE-PERF] total=" in record.getMessage()
        )
        assert "translate=" in summary
