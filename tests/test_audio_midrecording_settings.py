"""Mid-recording audio-setting changes must not corrupt the live take."""

from __future__ import annotations

import sys
import threading
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import numpy as np
import pytest


class FakeInputStream:
    """Minimal fake PortAudio input stream for recorder start/stop."""

    def __init__(self, samplerate, channels, dtype, device=None, callback=None, **kwargs):
        self.samplerate = samplerate
        self.channels = channels
        self.dtype = dtype
        self.device = device
        self.callback = callback
        self.blocksize = kwargs.get("blocksize")
        self.started = False

    def start(self):
        self.started = True

    def stop(self):
        self.started = False

    def close(self):
        self.started = False


@pytest.fixture(autouse=True)
def _mock_sounddevice(monkeypatch):
    mock_sd = MagicMock()
    mock_sd.query_devices.return_value = []
    monkeypatch.setitem(sys.modules, "sounddevice", mock_sd)
    import voice_typer.server.recording.device_manager as dm_mod

    monkeypatch.setattr(dm_mod, "sd", mock_sd)
    return mock_sd


def _capture_stream(streams):
    for s in streams:
        if s.callback is not None:
            return s
    raise AssertionError("no InputStream with a callback was opened by start()")


def _minimal_config():
    from voice_typer.server.config import Config

    config = Config()
    config.sample_rate = 16000
    config.noise_filter_enabled = True
    config.noise_filter_highpass = True
    config.noise_filter_gate = False
    config.noise_filter_rnnoise = False
    config.noise_filter_post_capture = False
    config.noise_filter_eq = False
    config.noise_filter_compressor = False
    config.noise_filter_limiter = False
    config.noise_filter_notch = False
    config.noise_suppression_method = "none"
    config.use_silero_vad = False
    return config


def _make_recorder_with_processor(config):
    from voice_typer.server.audio_processor import AudioProcessor
    from voice_typer.server.recording import Recorder

    proc = AudioProcessor(config, sample_rate=16000)
    with patch("voice_typer.server.vad.is_available", return_value=False):
        recorder = Recorder(config, audio_processor=proc)
    return recorder, proc


def test_filter_chain_change_deferred_until_next_recording(monkeypatch):
    """A chain change mid-take applies at the next start, not mid-take."""
    from voice_typer.server import recording as rec_pkg
    from voice_typer.server.config_applier_handlers import _FilterChainHandler

    config = _minimal_config()
    recorder, proc = _make_recorder_with_processor(config)

    captured: list[FakeInputStream] = []

    def fake_input_stream(*args, **kwargs):
        stream = FakeInputStream(*args, **kwargs)
        captured.append(stream)
        return stream

    monkeypatch.setattr(rec_pkg.sd, "InputStream", fake_input_stream)
    level_spy = MagicMock()
    monkeypatch.setattr("voice_typer.server.level_monitor.update_level_processor", level_spy)
    monkeypatch.setattr("voice_typer.server.level_monitor.update_test_filters", MagicMock())

    recorder.start()
    try:
        assert recorder.recording
        names_before = proc.filter_names
        assert any("HighPass" in n for n in names_before), names_before
        session_preset = recorder._session_audio_preset
        session_method = recorder._session_noise_suppression_method

        config.noise_filter_highpass = False
        rebuild_spy = MagicMock(side_effect=lambda: proc.rebuild_from_config(config))
        fake_app = SimpleNamespace(recorder=recorder, _rebuild_audio_processor=rebuild_spy)
        ctx = SimpleNamespace(app=fake_app, config=config, updates={"noise_filter_highpass": False})
        _FilterChainHandler().apply(ctx)

        rebuild_spy.assert_not_called()
        assert proc.filter_names == names_before
        assert recorder._pending_filter_chain_rebuild is True
        level_spy.assert_called()
    finally:
        recorder.stop()

    assert recorder._session_audio_preset == session_preset
    assert recorder._session_noise_suppression_method == session_method

    recorder.start()
    try:
        assert not any("HighPass" in n for n in proc.filter_names), proc.filter_names
        assert recorder._pending_filter_chain_rebuild is False
    finally:
        recorder.stop()


def _setup_restart(monkeypatch, r, candidate_sr):
    import voice_typer.server.recording.disconnect_handler as dh_mod

    monkeypatch.setattr(r, "_current_callback", lambda *a, **k: None, raising=False)
    monkeypatch.setattr(r._devices, "_resolve_device", lambda: None)
    monkeypatch.setattr(r._devices, "_resolve_effective_sample_rate", lambda _d: (candidate_sr, None))
    monkeypatch.setattr(dh_mod, "refresh_vad_caches", lambda rec: None)
    monkeypatch.setattr(
        dh_mod.sd,
        "query_devices",
        lambda *a, **k: {"max_input_channels": 1, "name": "fake"},
    )
    fake_stream = MagicMock()
    monkeypatch.setattr(dh_mod.sd, "InputStream", lambda **kw: fake_stream)


def test_hot_plug_restart_retunes_processor_to_new_rate(monkeypatch):
    """Restart onto a different-rate device retunes the filter chain."""
    from voice_typer.server.audio_processor import AudioProcessor
    from voice_typer.server.recording.disconnect_handler import DisconnectHandler

    from tests.fixtures.ipc_test_helpers import make_fake_recorder

    r = make_fake_recorder()
    r._audio_processor = AudioProcessor(_minimal_config(), sample_rate=16000)
    r._effective_sr = 16000
    _setup_restart(monkeypatch, r, candidate_sr=48000)

    DisconnectHandler(r).restart_stream(_captured_generation=0)

    assert r._audio_processor._sample_rate == 48000


def test_same_rate_restart_preserves_buffered_audio(monkeypatch):
    """Same-rate hot-plug keeps already-captured audio in the take."""
    from voice_typer.server.recording.disconnect_handler import DisconnectHandler

    from tests.fixtures.ipc_test_helpers import make_fake_recorder

    r = make_fake_recorder()
    r._effective_sr = 48000
    r._audio_pipeline._buffer_sr = 48000
    original_buffer = r._audio_pipeline._buffer
    original_buffer.append(np.full(100, 0.5, dtype=np.float32))
    ring_chunk = (np.full(512, 0.5, dtype=np.float32), 512, None, None, 0.0)
    r._ring_buffer.append(ring_chunk)
    _setup_restart(monkeypatch, r, candidate_sr=48000)

    DisconnectHandler(r).restart_stream(_captured_generation=0)

    assert r._audio_pipeline._buffer is original_buffer
    assert len(r._audio_pipeline._buffer) == 1
    assert len(r._ring_buffer) == 1


def test_different_rate_restart_discards_and_notifies(monkeypatch):
    """A rate-changing restart cannot keep mixed-rate audio; it must say so."""
    import voice_typer.server.event_bus as event_bus
    from voice_typer.server.recording.disconnect_handler import DisconnectHandler

    from tests.fixtures.ipc_test_helpers import make_fake_recorder

    published: list[dict] = []
    monkeypatch.setattr(event_bus, "publish", lambda ev: published.append(ev))

    r = make_fake_recorder()
    r._effective_sr = 16000
    r._audio_pipeline._buffer.append(np.full(100, 0.5, dtype=np.float32))
    _setup_restart(monkeypatch, r, candidate_sr=48000)

    DisconnectHandler(r).restart_stream(_captured_generation=0)

    assert len(r._audio_pipeline._buffer) == 0
    messages = [str(ev.get("data", {}).get("message", "")) for ev in published if ev.get("type") == "notification"]
    assert any("lost" in m.lower() for m in messages), published


def test_restart_refreshes_capturing_identity(monkeypatch):
    """A restart onto a new device must not keep naming the dead one."""
    from voice_typer.server.recording.disconnect_handler import DisconnectHandler

    from tests.fixtures.ipc_test_helpers import make_fake_recorder

    r = make_fake_recorder()
    r._effective_sr = 48000
    r._capturing_microphone_id = "stale-id"
    r._capturing_microphone_label = "Stale Mic"
    _setup_restart(monkeypatch, r, candidate_sr=48000)
    monkeypatch.setattr(
        "voice_typer.server.recording.recording_start._capturing_microphone_identity",
        lambda rec, dev: ("restart-id", "Restart Mic"),
    )

    DisconnectHandler(r).restart_stream(_captured_generation=0)

    assert r._capturing_microphone_id == "restart-id"
    assert r._capturing_microphone_label == "Restart Mic"


def test_vad_settings_refresh_at_next_start():
    """Silero/grey/auto-calibrate settings apply at the next start reset."""
    from voice_typer.server.vad_processor import VadProcessor

    config = SimpleNamespace(
        use_silero_vad=True,
        vad_speech_threshold=0.5,
        vad_silence_threshold=0.3,
        vad_grey_zone_hold_limit=30,
        vad_auto_calibrate=False,
    )
    proc = VadProcessor(config, vad_check_available_fn=lambda: True)
    assert proc.use_silero_vad is True
    assert proc.silero_available is True

    config.use_silero_vad = False
    config.vad_grey_zone_hold_limit = 7
    config.vad_auto_calibrate = True
    config.vad_speech_threshold = 0.9
    proc.reset()

    assert proc.use_silero_vad is False
    assert proc.silero_available is False
    assert proc._grey_zone_hold_limit == 7
    assert proc.vad_auto_calibrate is True
    assert proc.speech_threshold == 0.9


def test_vad_cached_flag_refreshes_on_start_reset():
    """The recorder's per-chunk cached silero flag follows the new setting."""
    from voice_typer.server.recording.vad_helpers import refresh_vad_caches

    from tests.fixtures.ipc_test_helpers import make_fake_recorder

    r = make_fake_recorder(use_silero_vad=True)
    r.config.use_silero_vad = False

    r._session_state.reset_session_state(r)
    refresh_vad_caches(r)

    assert r._cached_use_silero_vad is False


def _make_device_manager():
    from voice_typer.server.recording.device_manager import DeviceManager

    recorder = MagicMock()
    recorder.config = MagicMock(sample_rate=16000, microphone=None)
    recorder.config.microphone = None
    return DeviceManager(recorder), recorder


def test_health_probe_uses_capturing_device_while_recording(monkeypatch):
    """While recording, the probe target is the capturing device."""
    dm, recorder = _make_device_manager()
    recorder._recording_event = threading.Event()
    recorder._recording_event.set()
    recorder._effective_device = 7
    resolve_spy = MagicMock(return_value=99)
    monkeypatch.setattr(dm, "_resolve_device", resolve_spy)

    assert dm._health_probe_target() == 7
    resolve_spy.assert_not_called()


def test_health_probe_uses_config_device_when_idle(monkeypatch):
    """When idle, the probe target falls back to the config device."""
    dm, recorder = _make_device_manager()
    recorder._recording_event = threading.Event()
    recorder._effective_device = 7
    monkeypatch.setattr(dm, "_resolve_device", lambda: 99)

    assert dm._health_probe_target() == 99


def test_health_probe_capturing_default_uses_default_branch(monkeypatch):
    """Capturing the OS default probes the default, not the config device."""
    dm, recorder = _make_device_manager()
    recorder._recording_event = threading.Event()
    recorder._recording_event.set()
    recorder._effective_device = None
    recorder._capturing_device_set = True
    resolve_spy = MagicMock(return_value=99)
    monkeypatch.setattr(dm, "_resolve_device", resolve_spy)

    assert dm._health_probe_target() is None
    resolve_spy.assert_not_called()


def test_health_loop_does_not_manufacture_disconnect_from_stale_config(monkeypatch):
    """A stale config device must not fake a disconnect on a healthy stream."""
    import voice_typer.server.recording.device_manager as dm_mod

    dm, recorder = _make_device_manager()
    recorder._recording_event = threading.Event()
    recorder._recording_event.set()
    recorder._effective_device = 7
    recorder._effective_sr = 48000
    recorder._stop_generation = 0
    monkeypatch.setattr(dm, "_resolve_device", lambda: 99)
    monkeypatch.setattr(dm, "_effective_device_check_interval_s", lambda: 0.01)
    dm._permission_check_interval = 10**9

    probed_capturing = threading.Event()

    def fake_query(device=None):
        if device == 7:
            probed_capturing.set()
            return {"index": 7, "name": "Capturing Mic", "default_samplerate": 48000}
        raise RuntimeError(f"device {device!r} unavailable")

    monkeypatch.setattr(dm_mod, "sd", SimpleNamespace(query_devices=fake_query))

    thread = threading.Thread(target=dm._device_health_checker_loop, daemon=True)
    thread.start()
    try:
        assert probed_capturing.wait(timeout=5.0), "health loop never probed the capturing device"
        assert dm._device_disconnected is False
        recorder._spawn_device_thread.assert_not_called()
    finally:
        dm._device_health_stop_event.set()
        thread.join(timeout=2.0)


def test_vad_filter_snapshot_at_stop_pins_decode_kwargs():
    """Post-stop toggles must not change this take's decode VAD setting."""
    from voice_typer.server.recording import Recorder
    from voice_typer.server.transcription_result import transcribe_unlocked

    config = MagicMock()
    config.sample_rate = 16000
    config.microphone = None
    config.silence_warning_seconds = 20.0
    config.stop_on_silence_seconds = 120.0
    config.max_recording_time_seconds = 900
    config.device = "cpu"
    config.use_silero_vad = False
    config.vad_speech_threshold = 0.5
    config.vad_silence_threshold = 0.3
    config.vad_filter_enabled = False

    with patch("voice_typer.server.vad.is_available", return_value=False):
        recorder = Recorder(config)
    recorder._audio_pipeline._buffer.append(np.full(1600, 0.1, dtype=np.float32))
    recorder._recording_event.set()
    recorder._stream_lifecycle._stream = MagicMock()

    with patch(
        "voice_typer.server.recording.recording_lifecycle.prepare_audio",
        return_value=np.array([], dtype=np.float32),
    ):
        recorder.stop()

    assert recorder._session_vad_filter_enabled is False

    config.vad_filter_enabled = True

    sr = 16000
    t = np.linspace(0, 5.0, 5 * sr, endpoint=False)
    speech = (0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    silence = np.zeros(int(0.3 * sr), dtype=np.float32)
    audio = np.concatenate([silence, speech, silence])

    calls: dict = {}

    def fake_transcribe(audio_arg, **kwargs):
        calls["audio"] = audio_arg
        calls["kwargs"] = kwargs

        class _Seg:
            text = "hello"
            start = 0.0
            end = 5.0
            avg_logprob = -0.2
            no_speech_prob = 0.1

        return ([_Seg()], SimpleNamespace(language="en", language_probability=0.99))

    model = SimpleNamespace(transcribe=fake_transcribe)
    engine = SimpleNamespace(
        _model=model,
        beam_size=1,
        language="en",
        condition_on_previous_text=False,
        config=SimpleNamespace(vad_filter_enabled=True),
        _abort_event=threading.Event(),
        last_quality_summary=None,
    )
    result = transcribe_unlocked(
        engine,
        audio,
        vad_filter_enabled=recorder._session_vad_filter_enabled,
    )

    assert result == "hello"
    assert calls["kwargs"]["vad_filter"] is False
    assert len(calls["audio"]) == len(audio)
