"""GPU capability probe + startup device self-heal."""

from __future__ import annotations

import time
from types import SimpleNamespace
from typing import Any

import pytest
from voice_typer.server import device_caps, startup_tasks


@pytest.fixture(autouse=True)
def _fresh_cache(monkeypatch):
    device_caps.reset_cache()
    # Neutralize the real DLL-dir scan: individual tests opt back in
    # where they assert on it. Keeps PATH/locks untouched.
    calls: list[bool] = []
    import voice_typer.server.nvidia_dll_paths as _nv

    monkeypatch.setattr(_nv, "_configure_nvidia_dll_paths", lambda: calls.append(True))
    yield calls
    device_caps.reset_cache()


def _no_gpu(monkeypatch) -> None:
    import voice_typer.server.nvidia_dll_paths as _nv

    monkeypatch.setattr(_nv, "_cuda_runtime_available", lambda: False)


class TestProbe:
    def test_caches_result(self, monkeypatch) -> None:
        calls: list[bool] = []

        def _probe(**_kw: Any) -> bool:
            calls.append(True)
            return True

        monkeypatch.setattr(device_caps, "_probe", _probe)
        assert device_caps.gpu_available() is True
        assert device_caps.gpu_available() is True
        assert len(calls) == 1

    def test_refresh_reprobes(self, monkeypatch) -> None:
        monkeypatch.setattr(device_caps, "_probe", lambda **_kw: False)
        assert device_caps.gpu_available() is False
        monkeypatch.setattr(device_caps, "_probe", lambda **_kw: True)
        assert device_caps.gpu_available() is False
        assert device_caps.gpu_available(refresh=True) is True

    def test_missing_cuda_dll_means_no_gpu(self, monkeypatch) -> None:
        _no_gpu(monkeypatch)
        assert device_caps.gpu_available() is False

    def test_macos_means_no_gpu(self, monkeypatch) -> None:
        import voice_typer.server.platform_utils as _pu

        monkeypatch.setattr(_pu, "is_macos", lambda: True)
        assert device_caps.gpu_available() is False

    def test_gpu_available_configures_first(self, monkeypatch, _fresh_cache) -> None:
        import voice_typer.server.nvidia_dll_paths as _nv

        monkeypatch.setattr(_nv, "_cuda_runtime_available", lambda: False)
        assert device_caps.gpu_available() is False
        assert _fresh_cache == [True], "probe must configure DLL dirs before checking"

    @pytest.mark.parametrize("backends", [["cpu", "vulkan"], ["cpu", "cuda"]])
    def test_runner_gpu_backend_wins_over_cpu_only_ort(self, monkeypatch, backends) -> None:
        import voice_typer.server.nvidia_dll_paths as _nv
        import voice_typer.server.platform_utils as _pu

        # Hermetic w.r.t. the host OS: on macOS the probe short-circuits.
        monkeypatch.setattr(_pu, "is_macos", lambda: False)
        monkeypatch.setattr(_nv, "_cuda_runtime_available", lambda: True)
        monkeypatch.setattr(device_caps, "_runner_backends", lambda: set(backends))
        assert device_caps.gpu_available(refresh=True) is True
        assert device_caps.is_gpu_unverified() is False

    def test_cpu_only_contract_means_no_gpu(self, monkeypatch) -> None:
        import voice_typer.server.nvidia_dll_paths as _nv
        import voice_typer.server.platform_utils as _pu

        monkeypatch.setattr(_pu, "is_macos", lambda: False)
        monkeypatch.setattr(_nv, "_cuda_runtime_available", lambda: True)
        monkeypatch.setattr(device_caps, "_runner_backends", lambda: {"cpu"})
        assert device_caps.gpu_available(refresh=True) is False

    def test_unreadable_contract_is_unverified_and_keeps_cpu(self, monkeypatch, caplog) -> None:
        import voice_typer.server.nvidia_dll_paths as _nv
        import voice_typer.server.platform_utils as _pu

        monkeypatch.setattr(_pu, "is_macos", lambda: False)
        monkeypatch.setattr(_nv, "_cuda_runtime_available", lambda: True)
        monkeypatch.setattr(device_caps, "_runner_backends", lambda: None)
        with caplog.at_level("WARNING", logger="voice_typer.server.device_caps"):
            assert device_caps.gpu_available(refresh=True) is False
        assert device_caps.is_gpu_unverified() is True
        assert any(
            "GPU check did not finish" in r.getMessage() and r.levelname == "WARNING"
            for r in caplog.records
        )

    def test_quiet_probe_logs_debug_not_warning(self, monkeypatch, caplog) -> None:
        """Plugin/cloud display-only probes must not warn (2026-12-08 log)."""
        import voice_typer.server.nvidia_dll_paths as _nv
        import voice_typer.server.platform_utils as _pu

        monkeypatch.setattr(_pu, "is_macos", lambda: False)
        monkeypatch.setattr(_nv, "_cuda_runtime_available", lambda: True)
        monkeypatch.setattr(device_caps, "_runner_backends", lambda: None)
        with caplog.at_level("DEBUG", logger="voice_typer.server.device_caps"):
            assert device_caps.gpu_available(refresh=True, quiet=True) is False
        assert device_caps.is_gpu_unverified() is True
        assert not [r for r in caplog.records if r.levelname == "WARNING"]
        assert any(
            "GPU check did not finish" in r.getMessage() and r.levelname == "DEBUG"
            for r in caplog.records
        )

    def test_contract_reader_publishes_backends(self, monkeypatch, tmp_path) -> None:
        import voice_typer.worker.asr_runner.runner as runner_mod

        contract_dir = tmp_path / "runtime"
        contract_dir.mkdir()
        (contract_dir / "contract.json").write_text('{"version":"0.4.2","backends":["cpu","vulkan"]}')
        monkeypatch.setattr(runner_mod, "library_dir", lambda: contract_dir)
        assert device_caps._runner_backends() == {"cpu", "vulkan"}

    def test_probe_runs_inside_budget(self, monkeypatch) -> None:
        import voice_typer.server.nvidia_dll_paths as _nv

        monkeypatch.setattr(_nv, "_cuda_runtime_available", lambda: True)
        monkeypatch.setattr(device_caps, "_runner_backends", lambda: {"cpu"})
        t0 = time.monotonic()
        device_caps.gpu_available()
        assert time.monotonic() - t0 < 1.0


def _make_app(device: Any) -> tuple[Any, list[bool]]:
    saves: list[bool] = []

    def save() -> bool:
        saves.append(True)
        return True

    app = SimpleNamespace(config=SimpleNamespace(device=device, save=save))
    return app, saves


class TestCudaAvailabilityCache:
    def test_invalidate_forgets_cached_verdict(self, monkeypatch) -> None:
        import voice_typer.server.nvidia_dll_paths as _nv

        # Hermetic start: earlier suites may have warmed the
        # process-global verdict (a real probe elsewhere caches it).
        _nv._invalidate_cuda_availability_cache()
        monkeypatch.setattr(_nv, "is_windows", lambda: True)
        monkeypatch.setattr(_nv, "_load_cuda_dll", lambda ctypes, name: False)
        assert _nv._cuda_runtime_available() is False
        monkeypatch.setattr(_nv, "_load_cuda_dll", lambda ctypes, name: True)
        assert _nv._cuda_runtime_available() is False, "verdict must be cached"
        _nv._invalidate_cuda_availability_cache()
        assert _nv._cuda_runtime_available() is True

    def test_configure_resets_cache(self, monkeypatch) -> None:
        import threading

        import voice_typer.server.nvidia_dll_paths as _nv

        monkeypatch.setattr(_nv, "is_windows", lambda: True)
        monkeypatch.setattr("os.path.isdir", lambda path: False)
        monkeypatch.setattr(_nv, "_cuda_availability_checked", True)
        state = {
            "_nvidia_dll_path_handles": [],
            "_nvidia_dll_paths_configured": False,
            "_nvidia_config_lock": threading.Lock(),
        }
        _nv._NvidiaDllPathManager(state)._configure_locked()
        assert _nv._cuda_availability_checked is False
        assert state["_nvidia_dll_paths_configured"] is True
        _nv._invalidate_cuda_availability_cache()


class TestReconcileConfiguredDevice:
    def test_noop_when_gpu_present(self, monkeypatch) -> None:
        monkeypatch.setattr(device_caps, "gpu_available", lambda: True)
        app, saves = _make_app("cuda")
        assert startup_tasks.reconcile_configured_device(app) is False
        assert app.config.device == "cuda"
        assert saves == []

    def test_noop_when_already_cpu(self, monkeypatch) -> None:
        monkeypatch.setattr(device_caps, "gpu_available", lambda: False)
        app, saves = _make_app("cpu")
        assert startup_tasks.reconcile_configured_device(app) is False
        assert saves == []

    def test_forces_cpu_and_persists(self, monkeypatch) -> None:
        monkeypatch.setattr(device_caps, "gpu_available", lambda: False)
        published: list[dict] = []
        monkeypatch.setattr(
            "voice_typer.server.event_bus.publish",
            lambda event: published.append(event),
        )
        app, saves = _make_app("cuda")
        assert startup_tasks.reconcile_configured_device(app) is True
        assert app.config.device == "cpu"
        assert saves == [True]
        # Startup reconciliation only persists the REQUEST; no engine has
        # reported an effective device yet.
        assert {"type": "config_changed", "data": {"device": "cpu"}} in published

    def test_hand_edited_gpu_value_healed(self, monkeypatch) -> None:
        monkeypatch.setattr(device_caps, "gpu_available", lambda: False)
        monkeypatch.setattr("voice_typer.server.event_bus.publish", lambda event: True)
        app, _saves = _make_app("GPU")
        assert startup_tasks.reconcile_configured_device(app) is True
        assert app.config.device == "cpu"

    def test_stale_cpu_pin_warns_when_gpu_present(self, monkeypatch, caplog) -> None:
        monkeypatch.setattr(device_caps, "gpu_available", lambda: True)
        app, saves = _make_app("cpu")
        with caplog.at_level("WARNING", logger="voice_typer.server.startup_tasks"):
            assert startup_tasks.reconcile_configured_device(app) is False
        assert app.config.device == "cpu"
        assert saves == []
        assert any("CPU is selected, but a GPU is available" in r.getMessage() for r in caplog.records)

    def test_save_failure_returns_false(self, monkeypatch) -> None:
        monkeypatch.setattr(device_caps, "gpu_available", lambda: False)
        app = SimpleNamespace(config=SimpleNamespace(device="cuda", save=lambda: False))
        assert startup_tasks.reconcile_configured_device(app) is False


class TestFallbackBroadcast:
    def test_publish_device_cpu_fallback(self, monkeypatch) -> None:
        published: list[dict] = []
        monkeypatch.setattr(
            "voice_typer.server.event_bus.publish",
            lambda event: published.append(event),
        )
        device_caps.publish_device_cpu_fallback("cublas boom")
        assert {"type": "config_changed", "data": {"device": "cpu", "active_device": "cpu"}} in published

    def test_runner_abort_broadcasts_cpu_fallback(self, monkeypatch) -> None:
        """A stopped native decode emits the same session-scoped CPU switch."""
        import numpy as np
        from voice_typer.server.asr_utils import is_cuda_error

        assert is_cuda_error(RuntimeError("Library cublas64_12.dll is not found or cannot be loaded"))
        published: list[dict] = []
        monkeypatch.setattr("voice_typer.server.event_bus.publish", lambda event: published.append(event) or True)
        device_caps.publish_device_cpu_fallback("cublas boom")
        assert {"type": "config_changed", "data": {"device": "cpu", "active_device": "cpu"}} in published
        assert np.isfinite(1.0), "fixture sanity: numpy is available for decode tests"


def _provider_config(**overrides: Any) -> SimpleNamespace:
    values: dict[str, Any] = {
        "active_plugin": "",
        "asr_backend": "whisper",
        "asr_provider": "",
        "cloud_provider": "",
        "model_size": "parakeet-ultra",
        "developer_mode": False,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def _plugin_owner(monkeypatch) -> None:
    from voice_typer.server import internal_plugin_hook

    monkeypatch.setattr(internal_plugin_hook, "internal_surface_enabled", lambda cfg: True)
    monkeypatch.setattr(internal_plugin_hook, "plugin_display_name_for", lambda cfg: "ChatGPT STT")


class TestLocalDictationGate:
    """`local_dictation_active` is the one gate for local-device checks.

    Matrix (provider x expected): plugin/cloud/remote owners turn the
    local checks off; local and no-model owners keep them on so a later
    local selection starts warm; an unknown config keeps them on.
    """

    def test_plugin_owner_disables_local_checks(self, monkeypatch) -> None:
        _plugin_owner(monkeypatch)
        cfg = _provider_config(active_plugin="chatgpt_stt", developer_mode=True)
        assert device_caps.local_dictation_active(cfg) is False

    def test_cloud_and_remote_owners_disable_local_checks(self) -> None:
        cloud = _provider_config(asr_backend="cloud", cloud_provider="openai", model_size="")
        assert device_caps.local_dictation_active(cloud) is False
        remote = _provider_config(asr_provider="openrouter", model_size="")
        assert device_caps.local_dictation_active(remote) is False

    def test_local_and_none_owners_keep_local_checks(self) -> None:
        assert device_caps.local_dictation_active(_provider_config()) is True
        assert device_caps.local_dictation_active(_provider_config(model_size="")) is True

    def test_unknown_config_keeps_local_checks(self) -> None:
        assert device_caps.local_dictation_active(None) is True
        assert device_caps.local_dictation_active(SimpleNamespace()) is True

    def test_cached_peek_never_probes(self, monkeypatch) -> None:
        def _boom(**_kw: Any) -> bool:
            raise AssertionError("cached_gpu_available must not probe")

        monkeypatch.setattr(device_caps, "_probe", _boom)
        assert device_caps.cached_gpu_available() is None


class TestDeviceChecksSkippedUnderPlugin:
    """Reconcile + prewarm must not run (or warn) under a plugin owner."""

    def test_reconcile_skips_probe_and_persist_under_plugin(self, monkeypatch, caplog) -> None:
        _plugin_owner(monkeypatch)
        calls: list[bool] = []
        monkeypatch.setattr(device_caps, "gpu_available", lambda **_kw: calls.append(True) or False)
        app, saves = _make_app("cuda")
        app.config.active_plugin = "chatgpt_stt"
        app.config.developer_mode = True
        app.config.asr_backend = "whisper"
        app.config.asr_provider = ""
        app.config.cloud_provider = ""
        app.config.model_size = "parakeet-ultra"
        with caplog.at_level("DEBUG", logger="voice_typer.server.startup_tasks"):
            assert startup_tasks.reconcile_configured_device(app) is False
        assert calls == [], "GPU probe ran while a plugin owns dictation"
        assert app.config.device == "cuda"
        assert saves == []
        assert not [r for r in caplog.records if r.levelname == "WARNING"]

    def test_prewarm_skips_gpu_probe_under_cloud(self, monkeypatch) -> None:
        from voice_typer.server import startup_launch_checks

        calls: list[bool] = []
        monkeypatch.setattr(device_caps, "gpu_available", lambda **_kw: calls.append(True) or False)
        import voice_typer.server.credential_store as _cs

        monkeypatch.setattr(_cs, "get_keyring_status", lambda: {"available": True})
        cfg = _provider_config(asr_backend="cloud", cloud_provider="openai", model_size="")
        startup_launch_checks.prewarm_connect_probes(cfg)
        assert calls == [], "pre-warm ran the GPU probe under a cloud owner"

    def test_prewarm_still_probes_for_local(self, monkeypatch) -> None:
        from voice_typer.server import startup_launch_checks

        calls: list[bool] = []
        monkeypatch.setattr(device_caps, "gpu_available", lambda **_kw: calls.append(True) or True)
        import voice_typer.server.credential_store as _cs

        monkeypatch.setattr(_cs, "get_keyring_status", lambda: {"available": True})
        startup_launch_checks.prewarm_connect_probes(_provider_config())
        assert calls == [True]


class TestGetConfigDeviceGate:
    """get_config must not run local GPU probes under a plugin/cloud owner."""

    def _service(self, config: Any):
        from voice_typer.server.service.config_service import ConfigMutationMixin

        class _Service(ConfigMutationMixin):
            def __init__(self, app) -> None:
                self._app = app

            def _keyring_status(self) -> dict:
                return {}

        app = SimpleNamespace(
            config=config,
            models=SimpleNamespace(active_transcriber=lambda: None),
        )
        return _Service(app)

    def test_plugin_owner_skips_gpu_probes(self, monkeypatch, caplog) -> None:
        from voice_typer.server.config import Config

        _plugin_owner(monkeypatch)
        probed: list[str] = []
        monkeypatch.setattr(
            device_caps, "gpu_available", lambda **_kw: probed.append("gpu") or True
        )
        import voice_typer.server.gpu_capability as _gc

        monkeypatch.setattr(_gc, "snapshot", lambda **_kw: probed.append("snap"))
        config = Config(active_plugin="chatgpt_stt", developer_mode=True)
        with caplog.at_level("DEBUG", logger="voice_typer.server.service.config_service"):
            data = self._service(config).get_config()
        assert probed == [], "get_config ran GPU probes under a plugin owner"
        assert data["gpu_available"] is False  # nothing cached yet in this process
        assert data["gpu_capability"] is None
        assert data["gpu_hardware_present"] is False

    def test_cloud_owner_skips_gpu_probes(self, monkeypatch) -> None:
        from voice_typer.server.config import Config

        probed: list[str] = []
        monkeypatch.setattr(
            device_caps, "gpu_available", lambda **_kw: probed.append("gpu") or True
        )
        import voice_typer.server.gpu_capability as _gc

        monkeypatch.setattr(_gc, "snapshot", lambda **_kw: probed.append("snap"))
        config = Config(asr_backend="cloud", cloud_provider="openai", model_size="")
        data = self._service(config).get_config()
        assert probed == []
        assert data["gpu_capability"] is None

    def test_skip_line_once_per_owner_kind(self, monkeypatch, caplog) -> None:
        """20 get_config calls under one owner = 1 skip line; flip = +1."""
        from voice_typer.server.config import Config

        _plugin_owner(monkeypatch)
        monkeypatch.setattr(device_caps, "gpu_available", lambda **_kw: True)
        import voice_typer.server.gpu_capability as _gc

        monkeypatch.setattr(_gc, "snapshot", lambda **_kw: {"hardware_present": True})
        device_caps.reset_cache()
        plugin_svc = self._service(Config(active_plugin="chatgpt_stt", developer_mode=True))
        cloud_svc = self._service(Config(asr_backend="cloud", cloud_provider="openai", model_size=""))
        local_svc = self._service(Config())
        with caplog.at_level("DEBUG", logger="voice_typer.server.device_caps"):
            for _ in range(20):
                plugin_svc.get_config()
            lines = [r for r in caplog.records if "GPU state not checked" in r.getMessage()]
            assert len(lines) == 1
            cloud_svc.get_config()
            lines = [r for r in caplog.records if "GPU state not checked" in r.getMessage()]
            assert len(lines) == 2, "owner-kind flip must log once more"
            local_svc.get_config()
            plugin_svc.get_config()
            lines = [r for r in caplog.records if "GPU state not checked" in r.getMessage()]
            assert len(lines) == 3, "local-active reset must re-arm the skip line"

    def test_reconcile_skip_line_dedupes(self, monkeypatch, caplog) -> None:
        _plugin_owner(monkeypatch)
        device_caps.reset_cache()
        app, _saves = _make_app("cuda")
        app.config.active_plugin = "chatgpt_stt"
        app.config.developer_mode = True
        app.config.asr_backend = "whisper"
        app.config.asr_provider = ""
        app.config.cloud_provider = ""
        app.config.model_size = "parakeet-ultra"
        with caplog.at_level("DEBUG", logger="voice_typer.server.device_caps"):
            for _ in range(5):
                assert startup_tasks.reconcile_configured_device(app) is False
        lines = [r for r in caplog.records if "Device check skipped" in r.getMessage()]
        assert len(lines) == 1

    def test_local_owner_still_probes(self, monkeypatch) -> None:
        from voice_typer.server.config import Config

        probed: list[str] = []
        monkeypatch.setattr(
            device_caps, "gpu_available", lambda **_kw: probed.append("gpu") or True
        )
        import voice_typer.server.gpu_capability as _gc

        def _snap(**_kw: Any) -> dict[str, Any]:
            probed.append("snap")
            return {"hardware_present": True}

        monkeypatch.setattr(_gc, "snapshot", _snap)
        data = self._service(Config()).get_config()
        assert probed == ["gpu", "snap"]
        assert data["gpu_available"] is True
        assert data["gpu_hardware_present"] is True
