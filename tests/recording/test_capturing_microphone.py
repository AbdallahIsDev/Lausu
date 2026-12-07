"""The dictation stream's ACTUAL capturing device is exposed (C-UI-15).

Changing ``config.microphone`` mid-recording only changes the NEXT
recording's device: the open stream keeps capturing the device it
started on. The status payload must name that device so no surface can
print the stored selection as if it were capturing right now.
"""

from __future__ import annotations

import threading
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from voice_typer.server.recording.stream_lifecycle import StreamLifecycle
from voice_typer.server.service.status import StatusMixin


class _OkStream:
    """No-op InputStream mock for tests that don't touch real audio."""

    def __init__(self, *args, **kwargs):
        pass

    def start(self):
        pass

    def stop(self):
        pass

    def close(self):
        pass


def _patch_ok_stream(monkeypatch, recording_mod):
    """Patch sounddevice with a no-op InputStream + permissive device query."""
    monkeypatch.setattr(recording_mod.sd, "InputStream", _OkStream)

    def _query_devices(*args, **kwargs):
        device_dict = {
            "max_input_channels": 1,
            "default_samplerate": 16000,
            "hostapi": 0,
            "index": 0,
            "name": "Mock Input",
        }
        if not args and not kwargs:
            return [device_dict]
        return device_dict

    monkeypatch.setattr(recording_mod.sd, "query_devices", _query_devices)
    monkeypatch.setattr(recording_mod.sd, "query_hostapis", lambda idx=None: {"name": "MME"})


def _service(recorder) -> StatusMixin:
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
        tray=SimpleNamespace(state=SimpleNamespace(value="recording"), _message=""),
        recorder=recorder,
        models=None,
    )
    service._get_offline_pack_status = lambda: {}  # type: ignore[method-assign]
    return service


def test_get_status_carries_the_capturing_device() -> None:
    recorder = SimpleNamespace(
        _xruns=0,
        _capturing_microphone_id="MME|Mock Input",
        _capturing_microphone_label="Mock Input",
    )
    payload = _service(recorder).get_status()
    assert payload["capturing_microphone_id"] == "MME|Mock Input"
    assert payload["capturing_microphone_label"] == "Mock Input"


def test_get_status_reports_null_capturing_device_when_idle() -> None:
    payload = _service(SimpleNamespace(_xruns=0)).get_status()
    assert payload["capturing_microphone_id"] is None
    assert payload["capturing_microphone_label"] is None


def test_recording_start_records_capturing_device_and_stop_clears_it(monkeypatch) -> None:
    import voice_typer.server.recording as recording_mod
    from voice_typer.server.recording import Recorder

    _patch_ok_stream(monkeypatch, recording_mod)
    monkeypatch.setattr(
        "voice_typer.server.server_platform.microphone_list.list_microphones",
        lambda: [
            {
                "id": "MME|Mock Input",
                "index": 0,
                "name": "Mock Input",
                "host_api": "MME",
                "default": True,
            }
        ],
    )

    config = MagicMock(sample_rate=16000, microphone="MME|Mock Input")
    recorder = Recorder(config)
    recorder.start()
    try:
        assert recorder._capturing_microphone_id == "MME|Mock Input"
        assert recorder._capturing_microphone_label == "Mock Input"
    finally:
        recorder.stop()
    assert recorder._capturing_microphone_id is None
    assert recorder._capturing_microphone_label is None


@pytest.mark.parametrize("force", [False, True])
def test_stream_teardown_clears_capturing_device(force: bool) -> None:
    recorder = SimpleNamespace(
        _is_in_audio_callback=threading.Event(),
        _capturing_microphone_id="MME|Mock Input",
        _capturing_microphone_label="Mock Input",
    )
    lifecycle = StreamLifecycle(recorder)
    lifecycle._stream = MagicMock()

    lifecycle.teardown_stream_body(recorder, force=force)

    assert lifecycle._stream is None
    assert recorder._capturing_microphone_id is None
    assert recorder._capturing_microphone_label is None
