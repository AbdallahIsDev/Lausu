"""Contract tests for the ctypes wrapper (fake shared-library layer, no DLL)."""

from __future__ import annotations

import threading
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from voice_typer.server.media_ingest import ffmpeg_binaries
from voice_typer.worker.asr_runner import GgufRunner, RunnerError
from voice_typer.worker.asr_runner.contract import check_contract
from voice_typer.worker.asr_runner.runner import library_dir

from tests.fixtures.fake_native_engine import FIXED_TEXT, FakeLibrary, loader_for


@pytest.fixture(autouse=True)
def _contract_ok(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    (tmp_path / "contract.json").write_text('{"version":"0.6.0","backends":["cpu","vulkan"]}')
    monkeypatch.setattr("voice_typer.worker.asr_runner.runner.check_contract", lambda *_a, **_k: None)


def test_real_c_api_shape_is_mapped() -> None:
    """t0_ms/t1_ms/text come from upstream include/transcribe.h."""
    fake = FakeLibrary()
    result = GgufRunner("model.gguf", loader=loader_for(fake)).transcribe(np.zeros(1600, dtype=np.float32))
    assert result.text == FIXED_TEXT
    assert [s.start for s in result.segments] == [0.0, 0.64]
    assert [s.end for s in result.segments] == [0.64, 1.21]
    assert result.language == "en"
    assert fake.freed


def test_confidence_fields_are_not_fabricated() -> None:
    from voice_typer.worker.asr_runner.engine import _DecodedSegment

    seg = _DecodedSegment(0.0, 1.0, "text")
    assert seg.avg_logprob is None
    assert seg.no_speech_prob is None


def test_abort_and_load_failures_map_to_clear_errors() -> None:
    fake = FakeLibrary(fail_open=True)
    with pytest.raises(RunnerError, match="could not be loaded"):
        GgufRunner("model.gguf", loader=loader_for(fake)).transcribe(np.zeros(100, dtype=np.float32))
    abort = threading.Event()
    abort.set()
    fake = FakeLibrary()
    with pytest.raises(RunnerError):
        GgufRunner("model.gguf", loader=loader_for(fake)).transcribe(np.zeros(100, dtype=np.float32), abort_event=abort)


def test_native_crash_does_not_hang_or_silently_pass() -> None:
    fake = FakeLibrary(crash=True)
    with pytest.raises(RunnerError):
        GgufRunner("model.gguf", loader=loader_for(fake)).transcribe(np.zeros(100, dtype=np.float32))


def test_v060_abi_layout_parity() -> None:
    """ctypes layouts mirror upstream v0.6.0 include/transcribe.h.

    Run params append transcript_style last (offset 104, size 112);
    load params append metadata_only inside the old tail padding
    (offset 25, size stays 32). The native ABI-size check in the
    loader compares these against transcribe_abi_struct_size.
    """
    import ctypes

    from voice_typer.worker.asr_runner.runner import _LoadParams, _RunParams, _Segment

    assert [name for name, _ in _RunParams._fields_] == [
        "struct_size",
        "task",
        "timestamps",
        "pnc",
        "itn",
        "diarize",
        "language",
        "target_language",
        "keep_special_tags",
        "family",
        "spec_k_drafts",
        "vocabulary",
        "n_vocabulary",
        "prompt",
        "prefix",
        "transcript_style",
    ]
    assert ctypes.sizeof(_RunParams) == 112
    assert _RunParams.transcript_style.offset == 104
    assert [name for name, _ in _LoadParams._fields_] == [
        "struct_size",
        "backend",
        "device",
        "no_mmap",
        "metadata_only",
    ]
    assert ctypes.sizeof(_LoadParams) == 32
    assert _LoadParams.metadata_only.offset == 25
    assert ctypes.sizeof(_Segment) == 56


def test_v060_defaults_reproduce_v042_behaviour() -> None:
    """Zero-init values are the v0.6.0 DEFAULTs the init functions write:
    transcript_style 0 (family default = pre-0.6 behaviour) and
    metadata_only False (full load). The wrapper never overrides either.
    """
    from voice_typer.worker.asr_runner.runner import _LoadParams, _RunParams

    assert _RunParams().transcript_style == 0
    assert _LoadParams().metadata_only is False


def test_contract_version_and_abi_hash_are_checked(tmp_path: Path) -> None:
    (tmp_path / "contract.json").write_text('{"version":"0.0.1"}')
    with pytest.raises(RuntimeError, match="wrong version"):
        check_contract(tmp_path)
    (tmp_path / "contract.json").write_text('{"version":"0.6.0","header_hash":"deadbeef"}')
    with pytest.raises(RuntimeError, match="incompatible API"):
        check_contract(tmp_path)


def test_empty_audio_is_refused_before_loading_native_library() -> None:
    fake = FakeLibrary()
    with pytest.raises(RunnerError, match="empty or too long"):
        GgufRunner("model.gguf", loader=loader_for(fake)).transcribe(np.zeros(0, dtype=np.float32))


def test_frozen_library_resolution_ignores_path_and_sys_executable(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    original = tmp_path / "install"
    extraction = tmp_path / "onefile-tmp"
    on_path = tmp_path / "path"
    original.mkdir()
    extraction.mkdir()
    on_path.mkdir()
    name = "transcribe.dll" if (__import__("os").name == "nt") else "libtranscribe.so"
    shipped = original / name
    shipped.write_bytes(b"real")
    decoy = on_path / name
    decoy.write_bytes(b"decoy")
    monkeypatch.setattr(
        ffmpeg_binaries,
        "__compiled__",
        SimpleNamespace(containing_dir=str(original)),
        raising=False,
    )
    monkeypatch.setattr(__import__("sys"), "executable", str(extraction / "python-sidecar.exe"))
    monkeypatch.setenv("PATH", str(on_path))
    monkeypatch.delenv("TRANSCRIBE_LIBRARY", raising=False)
    assert library_dir() == original


def test_dev_override_is_honoured(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    lib = tmp_path / "custom.dll"
    lib.write_bytes(b"")
    monkeypatch.setenv("TRANSCRIBE_LIBRARY", str(lib))
    assert library_dir() == tmp_path


def test_invalid_language_is_refused_before_the_native_call(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeLibrary()
    runner = GgufRunner("model.gguf", loader=loader_for(fake))
    with pytest.raises(RunnerError, match="language is not supported"):
        runner.transcribe(np.zeros(100, dtype=np.float32), language="123")
    assert fake.run_count == 0


def test_native_language_rejection_is_not_reported_as_bad_audio() -> None:
    fake = FakeLibrary(status=1)
    with pytest.raises(RunnerError, match="with that language"):
        GgufRunner("model.gguf", loader=loader_for(fake)).transcribe(np.zeros(100, dtype=np.float32), language="xx")


def test_wrong_native_library_maps_to_a_clear_error(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from voice_typer.worker.asr_runner import runner as runner_mod

    lib = tmp_path / "transcribe.dll"
    lib.write_bytes(b"not a DLL")
    monkeypatch.setenv("TRANSCRIBE_LIBRARY", str(lib))

    def _broken_cdll(_path: str) -> object:
        raise OSError("not a valid Win32 application")

    monkeypatch.setattr(runner_mod.ctypes, "CDLL", _broken_cdll)
    with pytest.raises(RunnerError, match="runtime could not be loaded"):
        GgufRunner("model.gguf").transcribe(np.zeros(100, dtype=np.float32))


def test_leaked_sessions_are_retained_and_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    from voice_typer.worker.asr_runner import runner as runner_mod

    leaked: list[object] = []
    monkeypatch.setattr(runner_mod, "_LEAKED_SESSIONS", leaked)
    entered = threading.Event()
    release = threading.Event()

    def _blocking_run() -> int:
        entered.set()
        release.wait(10.0)
        return 0

    for _ in range(2):
        fake = FakeLibrary(on_run=_blocking_run)
        entered.clear()
        try:
            with pytest.raises(RunnerError, match="took too long"):
                GgufRunner("model.gguf", loader=loader_for(fake), timeout=0.1).transcribe(
                    np.zeros(100, dtype=np.float32)
                )
            assert entered.is_set()
        finally:
            release.set()
        release.clear()
    assert len(leaked) == 2
    with pytest.raises(RunnerError, match="unhealthy"):
        GgufRunner("model.gguf", loader=loader_for(FakeLibrary())).transcribe(np.zeros(100, dtype=np.float32))
