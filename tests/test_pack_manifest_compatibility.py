"""Pack v2 manifest: component metadata + app/protocol compatibility.

Real entry points: the same validator the downloader uses, the update check
that decides whether to download, and the translation runtime resolver.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

from voice_typer.server.service import offline_pack, update_check
from voice_typer.server.service.offline_pack import local_dev
from voice_typer.server.translation import paths as translation_paths

from tests.offline_pack_e2e.fixtures import RecordingBus


def _digest(value: bytes = b"x") -> str:
    return hashlib.sha256(value).hexdigest()


def _manifest(*, version: str = "21", with_v2: bool = True) -> dict:
    data: dict = {
        "version": version,
        "sha256": _digest(),
        "files": [
            {"name": "lausu-worker.exe", "sha256": _digest(b"w"), "size": 12},
            {"name": "translation/vulkan/llama-server.exe", "sha256": _digest(b"l"), "size": 34},
        ],
        "min_proto_version": 1,
    }
    if with_v2:
        data.update(
            {
                "components": {
                    "worker": {
                        "version": "1.0.0",
                        "files": ["lausu-worker.exe"],
                        "sha256": _digest(b"w"),
                        "size": 12,
                    },
                    "translation": {
                        "version": "b12521",
                        "files": ["translation/vulkan/llama-server.exe"],
                        "sha256": _digest(b"l"),
                        "size": 34,
                    },
                },
                "app_compatibility": {"min_app_version": "1.0.0", "max_app_version": "1.9.9"},
                "worker_protocol_version": 1,
                "contract_version": 1,
            }
        )
    return data


def test_v2_manifest_validated(tmp_path: Path) -> None:
    path = tmp_path / "pack-manifest.json"
    path.write_text(json.dumps(_manifest()), encoding="utf-8")
    loaded = offline_pack.load_offline_pack_manifest(path)
    assert loaded is not None
    assert loaded["components"]["translation"]["version"] == "b12521"
    assert loaded["app_compatibility"]["max_app_version"] == "1.9.9"


def test_legacy_manifest_still_valid(tmp_path: Path) -> None:
    path = tmp_path / "pack-manifest.json"
    path.write_text(json.dumps(_manifest(with_v2=False)), encoding="utf-8")
    assert offline_pack.load_offline_pack_manifest(path) is not None


def test_component_file_must_be_declared(tmp_path: Path) -> None:
    data = _manifest()
    data["components"]["worker"]["files"] = ["not-in-files.exe"]
    path = tmp_path / "pack-manifest.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert offline_pack.load_offline_pack_manifest(path) is None


def test_component_traversal_name_rejected(tmp_path: Path) -> None:
    data = _manifest()
    data["components"]["worker"]["files"] = ["../outside.exe"]
    path = tmp_path / "pack-manifest.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert offline_pack.load_offline_pack_manifest(path) is None


def test_compatibility_matrix() -> None:
    manifest = offline_pack.validate_offline_pack_manifest_dict(_manifest())
    assert manifest is not None
    check = offline_pack.check_pack_compatibility

    def result(app: str) -> str:
        return check(
            manifest,
            app,
            host_min_proto_version=1,
            host_proto_version=1,
        )["reason"]

    assert result("1.5.0") == ""
    assert result("2.0.0") == "app_too_new"
    assert result("0.9.0") == "app_too_old"
    assert manifest is not None
    bad_proto = dict(manifest)
    bad_proto["worker_protocol_version"] = 2
    assert check(bad_proto, "1.5.0", host_min_proto_version=1, host_proto_version=1)["reason"] == "protocol_mismatch"
    legacy = offline_pack.validate_offline_pack_manifest_dict(_manifest(with_v2=False))
    assert legacy is not None
    assert check(legacy, "9.9.9", host_min_proto_version=1, host_proto_version=1)["compatible"]


def _http_get_manifest(manifest: dict):
    """Fake only the HTTP boundary: return the remote manifest body."""
    body = json.dumps(manifest)

    def get(_url: str, *, max_bytes: int = 0) -> str:
        return body

    return get


def test_update_check_refuses_incompatible_remote_manifest(tmp_path: Path, monkeypatch) -> None:
    """Real entry point: a wrong-app pack is refused, never downloaded."""
    monkeypatch.setenv(local_dev.ENV_LOCAL_PACK_DEV_SERVER, "1")
    data = _manifest()
    data["app_compatibility"]["max_app_version"] = "0.0.1"
    bus = RecordingBus()
    result = update_check.check_offline_pack_update(
        None,
        bus,
        manifest_url="http://127.0.0.1/pack-manifest.json",
        local_version="21",
        root=tmp_path / "root",
        http_get=_http_get_manifest(data),
        trigger_download=True,
    )
    assert result["reason"] == "incompatible_version"
    assert result["download_triggered"] is False
    failure = bus.of_type("offline_pack_download_failed")
    assert failure and failure[0]["data"]["reason"] == "incompatible_version"
    assert not bus.of_type("offline_pack_download_started")


def test_local_scan_ignores_pack_built_for_older_app(tmp_path: Path, monkeypatch) -> None:
    """An app update past the pack's max version re-triggers the download."""
    root = tmp_path / "root"
    pack_dir = root / "21"
    pack_dir.mkdir(parents=True)
    worker = pack_dir / "lausu-worker.exe"
    worker.write_bytes(b"worker")
    data = _manifest()
    data["files"][0]["sha256"] = _digest(b"worker")
    data["files"][0]["size"] = len(b"worker")
    data["files"] = data["files"][:1]
    del data["components"]["translation"]
    data["components"]["worker"]["sha256"] = _digest(b"worker")
    (pack_dir / "pack-manifest.json").write_text(json.dumps(data), encoding="utf-8")

    monkeypatch.setattr(offline_pack, "current_app_version", lambda: "2.0.0")
    assert update_check._local_offline_pack_version(root=root) is None

    monkeypatch.setattr(offline_pack, "current_app_version", lambda: "1.5.0")
    assert update_check._local_offline_pack_version(root=root) == "21"


def _touch(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"runtime")


def test_runtime_resolver_prefers_pack_vulkan_then_cpu(tmp_path: Path, monkeypatch) -> None:
    pack = tmp_path / "pack" / "translation"
    appdata = tmp_path / "appdata" / "translation"
    _touch(pack / "vulkan" / translation_paths.RUNTIME_BASENAME)
    _touch(pack / "cpu" / translation_paths.RUNTIME_BASENAME)
    _touch(appdata / translation_paths.RUNTIME_BASENAME)
    # This test asserts the resolver's own ordering; the global hermetic
    # runtime seam must not inject its own `auto` candidate here.
    monkeypatch.delenv(translation_paths.RUNTIME_ENV, raising=False)
    monkeypatch.setattr(translation_paths, "runtime_search_dirs", lambda: [pack, appdata])

    candidates = translation_paths.resolve_runtime_candidates(object())
    assert [c.variant for c in candidates] == ["vulkan", "cpu", "auto"]
    assert candidates[0].path == pack / "vulkan" / translation_paths.RUNTIME_BASENAME
    assert translation_paths.resolve_runtime_path(object()) == candidates[0].path

    pack_vulkan = pack / "vulkan" / translation_paths.RUNTIME_BASENAME
    pack_vulkan.unlink()
    candidates = translation_paths.resolve_runtime_candidates(object())
    assert candidates[0].path == pack / "cpu" / translation_paths.RUNTIME_BASENAME
    assert candidates[0].variant == "cpu"


def test_cpu_variant_never_requests_gpu_flags(tmp_path: Path, monkeypatch) -> None:
    """Selecting the CPU build turns GPU mode off - the real serving state."""
    from voice_typer.server.translation import service as translation_service

    cpu_exe = tmp_path / "cpu" / translation_paths.RUNTIME_BASENAME
    _touch(cpu_exe)
    monkeypatch.setattr(
        translation_paths,
        "resolve_runtime_candidates",
        lambda _config: [translation_paths.RuntimeCandidate(cpu_exe, "cpu")],
    )
    monkeypatch.setattr(translation_service, "resolve_model_path", lambda _config: object())
    monkeypatch.setattr(
        translation_service, "resolve_spec", lambda _name: SimpleNamespace(label="test", filename="m.gguf")
    )
    config = SimpleNamespace(translation_gpu_enabled=True, translation_model="", translation_glossary="")
    svc = translation_service.TranslationService(config)
    assert svc.runtime_variant == "cpu"
    assert svc.gpu_enabled is False
    assert "-ngl" in svc._spec().argv
    assert "99" not in svc._spec().argv
