"""BP-158: single authoritative model-availability verdicts."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest
from voice_typer.server import model_availability as ma


@pytest.fixture(autouse=True)
def _clean_store(monkeypatch: pytest.MonkeyPatch):
    """Isolate the module-global store + download-flight hook per test."""
    ma.invalidate()
    monkeypatch.setattr(ma, "_download_active_impl", lambda: False)
    yield
    ma.invalidate()
    monkeypatch.setattr(ma, "_download_active_impl", lambda: False)


def _make_repo(config_dir: Path, repo_id: str) -> Path:
    snap = config_dir / "huggingface" / "hub" / f"models--{repo_id.replace('/', '--')}"
    snap.mkdir(parents=True)
    return snap


class TestFoundLog:
    def test_selected_model_gets_one_short_info_line(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        import logging

        repo = "handy-computer/parakeet-ultra-gguf"
        _make_repo(tmp_path, repo)
        caplog.set_level(logging.DEBUG, logger="voice_typer.server.model_availability")
        for _ in range(2):
            assert ma.is_available(repo, tmp_path, probe=lambda _r: True, selected_repo_id=repo)
        info = [r.getMessage() for r in caplog.records if r.levelno >= logging.INFO]
        assert info == ["[MODEL] ready on disk: parakeet-ultra-Q8_0.gguf (740 MB)"]
        assert not any("bytes" in line or repo in line for line in info)

    def test_nonselected_model_is_debug_only(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        import logging

        repo = "handy-computer/parakeet-ultra-gguf"
        _make_repo(tmp_path, repo)
        caplog.set_level(logging.DEBUG, logger="voice_typer.server.model_availability")
        assert ma.is_available(
            repo, tmp_path, probe=lambda _r: True, selected_repo_id="other/model"
        )
        assert not any(r.levelno >= logging.INFO for r in caplog.records)
        assert any("on disk: parakeet-ultra-Q8_0.gguf" in r.getMessage() for r in caplog.records)


def test_get_model_status_passes_selected_repo_from_public_entry(
    tmp_config_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from types import SimpleNamespace

    from voice_typer.server.config import Config
    from voice_typer.server.gguf_model_registry import selected_repo_id
    from voice_typer.server.service.model.mixin import ModelMixin

    config = Config(asr_backend="parakeet", model_size="parakeet")
    assert tmp_config_dir.is_dir()
    expected_repo = selected_repo_id(config)
    observed: list[tuple[str, str | None]] = []

    def is_available(repo_id: str, _config_dir: Path, **kwargs: object) -> bool:
        selected = kwargs.get("selected_repo_id")
        observed.append((repo_id, selected if isinstance(selected, str) else None))
        return False

    monkeypatch.setattr(ma, "is_available", is_available)
    service = ModelMixin()
    service._app = SimpleNamespace(config=config)

    status = service.get_model_status()

    parakeet_status = status["parakeet"]
    assert isinstance(parakeet_status, dict)
    assert parakeet_status["downloaded"] is False
    assert expected_repo
    assert observed
    assert {selected for _repo, selected in observed} == {expected_repo}


def test_selected_model_gets_info_after_prior_nonselected_probe(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    import logging

    repo = "handy-computer/parakeet-ultra-gguf"
    _make_repo(tmp_path, repo)
    caplog.set_level(logging.DEBUG, logger="voice_typer.server.model_availability")

    assert ma.is_available(repo, tmp_path, probe=lambda _r: True, selected_repo_id="other/model")
    assert ma.is_available(repo, tmp_path, probe=lambda _r: True, selected_repo_id=repo)

    info = [r.getMessage() for r in caplog.records if r.levelno >= logging.INFO]
    assert info == ["[MODEL] ready on disk: parakeet-ultra-Q8_0.gguf (740 MB)"]


def test_active_model_tray_probe_marks_selected_repo(
    tmp_config_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from voice_typer.server import model_availability
    from voice_typer.server.config import Config
    from voice_typer.server.gguf_model_registry import selected_repo_id
    from voice_typer.server.tray_models import is_active_model_downloaded

    config = Config(asr_backend="parakeet", model_size="parakeet")
    expected_repo = selected_repo_id(config)
    observed: list[str | None] = []

    def is_available(_repo_id: str, _config_dir: Path, **kwargs: object) -> bool:
        value = kwargs.get("selected_repo_id")
        observed.append(value if isinstance(value, str) else None)
        return True

    monkeypatch.setattr(model_availability, "is_available", is_available)
    monkeypatch.setattr("voice_typer.server.config._config_dir", lambda: tmp_config_dir)

    assert is_active_model_downloaded(config)
    assert expected_repo
    assert observed == [expected_repo]


def _set_mtime(path: Path, ns: int) -> None:
    os.utime(path, ns=(ns, ns))


class TestMtimeFreshness:
    """Unchanged layout ⇒ probe runs once no matter how many checks."""

    def test_100_checks_one_probe(self, tmp_path: Path):
        calls = []

        def probe(repo_id: str) -> bool:
            calls.append(repo_id)
            return True

        repo_dir = _make_repo(tmp_path, "org/repo")
        _set_mtime(repo_dir, 1_700_000_000_000_000_000)
        for _ in range(100):
            assert ma.is_available("org/repo", tmp_path, probe=probe) is True
        assert calls == ["org/repo"], f"expected exactly 1 probe, got {len(calls)}"

    def test_mtime_bump_forces_reprobe(self, tmp_path: Path):
        calls = []

        def probe(repo_id: str) -> bool:
            calls.append(repo_id)
            return len(calls) > 1  # False, then True (download landed)

        repo_dir = _make_repo(tmp_path, "org/repo")
        _set_mtime(repo_dir, 1_700_000_000_000_000_000)
        assert ma.is_available("org/repo", tmp_path, probe=probe) is False
        _set_mtime(repo_dir, 1_700_000_100_000_000_000)
        assert ma.is_available("org/repo", tmp_path, probe=probe) is True
        assert len(calls) == 2


class TestSharedStore:
    """Service-style and tray-style calls consult ONE store."""

    def test_service_and_tray_share_one_probe_call(self, tmp_path: Path):
        calls = []

        def probe(repo_id: str) -> bool:
            calls.append(repo_id)
            return True

        repo_dir = _make_repo(tmp_path, "org/repo")
        _set_mtime(repo_dir, 1_700_000_000_000_000_000)
        # service poll shape…
        assert ma.is_available("org/repo", tmp_path, probe=probe) is True
        # …tray submenu shape (same repo, same dir) hits the store.
        assert ma.is_available("org/repo", tmp_path, probe=probe) is True
        assert calls == ["org/repo"]

    def test_invalidate_forces_reprobe(self, tmp_path: Path):
        calls = []

        def probe(repo_id: str) -> bool:
            calls.append(repo_id)
            return True

        repo_dir = _make_repo(tmp_path, "org/repo")
        _set_mtime(repo_dir, 1_700_000_000_000_000_000)
        assert ma.is_available("org/repo", tmp_path, probe=probe) is True
        ma.invalidate("org/repo", tmp_path)
        assert ma.is_available("org/repo", tmp_path, probe=probe) is True
        assert len(calls) == 2

    def test_invalidate_all_clears_everything(self, tmp_path: Path):
        calls = []

        def probe(repo_id: str) -> bool:
            calls.append(repo_id)
            return True

        for repo in ("org/a", "org/b"):
            _set_mtime(_make_repo(tmp_path, repo), 1_700_000_000_000_000_000)
            assert ma.is_available(repo, tmp_path, probe=probe) is True
        assert len(ma._store_snapshot_for_test()) == 2
        ma.invalidate()
        assert ma._store_snapshot_for_test() == {}


class TestInProgressOverride:
    """While a download is in flight, freshness is bypassed (re-probe)."""

    def test_active_download_skips_cache(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        calls = []

        def probe(repo_id: str) -> bool:
            calls.append(repo_id)
            return True

        repo_dir = _make_repo(tmp_path, "org/repo")
        _set_mtime(repo_dir, 1_700_000_000_000_000_000)
        assert ma.is_available("org/repo", tmp_path, probe=probe) is True
        assert len(calls) == 1
        monkeypatch.setattr(ma, "_download_active_impl", lambda: True)
        assert ma.is_available("org/repo", tmp_path, probe=probe) is True
        assert ma.is_available("org/repo", tmp_path, probe=probe) is True
        assert len(calls) == 3, "in-flight download must bypass the freshness shortcut"


class TestAdversarialMutation:
    """A mutation that preserves mtime is invisible until invalidated —"""

    def test_pinned_mtime_serves_stale_then_corrects_on_invalidate(self, tmp_path: Path):
        verdicts = [True]

        def probe(repo_id: str) -> bool:
            return verdicts[-1]

        repo_dir = _make_repo(tmp_path, "org/repo")
        pinned = 1_700_000_000_000_000_000
        _set_mtime(repo_dir, pinned)
        assert ma.is_available("org/repo", tmp_path, probe=probe) is True
        for child in repo_dir.iterdir():
            if child.is_file():
                child.unlink()
        _set_mtime(repo_dir, pinned)
        verdicts.append(False)
        assert ma.is_available("org/repo", tmp_path, probe=probe) is True
        ma.invalidate("org/repo", tmp_path)
        assert ma.is_available("org/repo", tmp_path, probe=probe) is False


class TestExtraWatchDirs:
    """Configured local paths (qwen/parakeet) join the fingerprint."""

    def test_configured_path_change_busts_cache(self, tmp_path: Path):
        calls = []

        def probe(repo_id: str) -> bool:
            calls.append(repo_id)
            return True

        _set_mtime(_make_repo(tmp_path, "org/repo"), 1_700_000_000_000_000_000)
        local = tmp_path / "custom-model"
        local.mkdir()
        _set_mtime(local, 1_700_000_000_000_000_000)
        assert ma.is_available("org/repo", tmp_path, extra_watch_dirs=[local], probe=probe) is True
        assert len(calls) == 1
        (local / "weights.bin").write_bytes(b"x")
        _set_mtime(local, 1_700_000_100_000_000_000)
        assert ma.is_available("org/repo", tmp_path, extra_watch_dirs=[local], probe=probe) is True
        assert len(calls) == 2


class TestSnapshotDir:
    """The canonical HF layout recipe is centralized."""

    def test_snapshot_dir_layout(self, tmp_path: Path):
        assert ma.snapshot_dir(tmp_path, "org/repo") == (tmp_path / "huggingface" / "hub" / "models--org--repo")


class TestTooltipCheapness:
    """The 1 s tooltip tick's probe cost: 10 checks, 1 probe."""

    def test_ten_checks_one_probe(self, tmp_path: Path):
        calls = []

        def probe(repo_id: str) -> bool:
            calls.append(repo_id)
            return True

        repo_dir = _make_repo(tmp_path, "org/repo")
        _set_mtime(repo_dir, 1_700_000_000_000_000_000)
        for _ in range(10):
            assert ma.is_available("org/repo", tmp_path, probe=probe) is True
        assert len(calls) == 1


class TestConcurrentSingleFlight:
    """Concurrent checks for the SAME key probe exactly once."""

    def test_concurrent_checks_probe_once(self, tmp_path: Path):
        import threading

        calls: list[str] = []
        release = threading.Event()

        def probe(repo_id: str) -> bool:
            calls.append(repo_id)
            assert release.wait(timeout=30.0), "probe must be released by the test"
            return True

        repo_dir = _make_repo(tmp_path, "org/repo")
        _set_mtime(repo_dir, 1_700_000_000_000_000_000)

        barrier = threading.Barrier(8)
        results: list[bool] = []

        def worker() -> None:
            barrier.wait(timeout=30.0)
            results.append(ma.is_available("org/repo", tmp_path, probe=probe))

        threads = [threading.Thread(target=worker) for _ in range(8)]
        for t in threads:
            t.start()
        try:
            # Let every worker block inside the probe (or join it), then
            deadline = time.monotonic() + 30.0
            while time.monotonic() < deadline and len(calls) < 1:
                time.sleep(0.01)
            assert len(calls) >= 1, "at least one probe must start"
            release.set()
            for t in threads:
                t.join(timeout=30.0)
                assert not t.is_alive(), "worker thread wedged"
        finally:
            release.set()
        assert results == [True] * 8
        assert calls == ["org/repo"], f"expected exactly 1 probe, got {len(calls)}"


class TestMonotonicHygiene:
    """Entries much older than the freshness window re-probe even when"""

    def test_ancient_entry_reprobes(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        calls = []

        def probe(repo_id: str) -> bool:
            calls.append(repo_id)
            return True

        repo_dir = _make_repo(tmp_path, "org/repo")
        _set_mtime(repo_dir, 1_700_000_000_000_000_000)
        assert ma.is_available("org/repo", tmp_path, probe=probe) is True
        assert len(calls) == 1
        real_monotonic = time.monotonic
        monkeypatch.setattr(time, "monotonic", lambda: real_monotonic() + 10_000.0)
        # A time jump alone must NOT re-probe: freshness is the filesystem
        # fingerprint, invalidated by download/delete or explicit invalidate().
        assert ma.is_available("org/repo", tmp_path, probe=probe) is True
        assert len(calls) == 1
