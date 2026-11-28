"""Local dry runs for the CI-only runtime-pack pipeline (no network, no GitHub writes).

Every script the workflows call is exercised against fake inputs here: the
llama.cpp pin/digest gate and staging, pack assembly with real-vs-stub worker
detection, manifest compatibility fields, compatibility drift detection and
the app's own published-asset verification path.
"""

from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.build import (  # noqa: E402
    check_pack_compatibility as compat,
    fetch_llama_vulkan_win64 as fetch,
    write_pack_compatibility as write_compat,
)
from scripts.build.assemble_runtime_pack import (  # noqa: E402
    AssemblyError,
    collect_members,
    is_stub_worker,
    write_pack,
)
from scripts.release import build_pack_manifest as bpm  # noqa: E402
from scripts.release.verify_published_pack import VerificationError, verify  # noqa: E402

TARGET = "x86_64-pc-windows-msvc"


def _fake_worker(path: Path) -> Path:
    path.write_bytes(b"MZ" + b"\0" * (1024 * 1024))
    return path


def _fake_llama_zip(path: Path, pin: dict, *, traversal: bool = False) -> Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in pin["install_names"]:
            zf.writestr(name, f"fake-{name}".encode())
        if traversal:
            zf.writestr("../evil.dll", b"escape")
    return path


def _stage_all_runtimes(tmp_path: Path) -> Path:
    staged = tmp_path / "llama-runtime"
    for pin_path in (fetch.DEFAULT_PIN, ROOT / "scripts" / "llama-cpu-win64.json"):
        pin = fetch.load_pin(pin_path)
        archive = _fake_llama_zip(tmp_path / f"upstream-{pin['variant']}.zip", pin)
        fetch.stage_runtime(pin, archive, staged)
    return staged


def _build_pack(tmp_path: Path, *, stub: bool = False, with_llama: bool = True) -> Path:
    worker = tmp_path / f"lausu-worker-{TARGET}.exe"
    if stub:
        worker.write_bytes(b"STUB: not a real sidecar (worker)")
    else:
        _fake_worker(worker)
    llama_dir = _stage_all_runtimes(tmp_path) if with_llama else None
    notices = tmp_path / "THIRD_PARTY_NOTICES.md"
    notices.write_text("# notices\n", encoding="utf-8")
    members = collect_members(worker, TARGET, llama_dir, notices)
    return Path(write_pack(members, tmp_path / "runtime-pack.zip")["path"])


def test_pin_is_shape_valid_and_api_digest_fail_closed() -> None:
    pin = fetch.load_pin()
    assert pin["version"] == "b12521"
    assert pin["archive_size_bytes"] > 0
    digest = fetch.check_api_digest(pin, f"sha256:{pin['sha256']}")
    assert digest == pin["sha256"]
    with pytest.raises(fetch.PinError, match="digest mismatch"):
        fetch.check_api_digest(pin, "sha256:" + "0" * 64)


def test_pin_rejects_https_only_and_traversal(tmp_path: Path) -> None:
    pin = json.loads(json.dumps(fetch.load_pin()))
    pin["download_url"] = "http://github.com/ggml-org/llama.cpp/releases/download/x/y.zip"
    bad_pin = tmp_path / "pin.json"
    bad_pin.write_text(json.dumps(pin), encoding="utf-8")
    with pytest.raises(fetch.PinError, match="allowlisted HTTPS"):
        fetch.load_pin(bad_pin)
    assert not fetch._safe_member_name("../evil.dll")
    assert not fetch._safe_member_name("C:/Windows/evil.dll")
    assert fetch._safe_member_name("ggml-vulkan.dll")


def test_staging_uses_only_allowlisted_flat_names(tmp_path: Path) -> None:
    pin = fetch.load_pin()
    archive = _fake_llama_zip(tmp_path / "upstream.zip", pin)
    out = tmp_path / "staged"
    staged = fetch.stage_runtime(pin, archive, out)
    assert set(staged) == set(pin["install_names"])
    assert (out / pin["install_dir"] / "llama-server.exe").is_file()
    evil = _fake_llama_zip(tmp_path / "traversal.zip", pin, traversal=True)
    with pytest.raises(fetch.PinError, match="unsafe archive member"):
        fetch.stage_runtime(pin, evil, tmp_path / "should-not-exist")


def test_assembler_refuses_stub_worker(tmp_path: Path) -> None:
    with pytest.raises(AssemblyError, match="stub worker"):
        _build_pack(tmp_path, stub=True)
    assert is_stub_worker(tmp_path / f"lausu-worker-{TARGET}.exe")


def test_pack_has_worker_runtime_and_notices(tmp_path: Path) -> None:
    pack = _build_pack(tmp_path)
    with zipfile.ZipFile(pack) as zf:
        names = set(zf.namelist())
    assert f"lausu-worker-{TARGET}.exe" in names
    assert "THIRD_PARTY_NOTICES.md" in names
    assert "translation/vulkan/llama-server.exe" in names
    assert "translation/vulkan/ggml-vulkan.dll" in names
    assert "translation/cpu/llama-server.exe" in names
    assert "translation/cpu/ggml-cpu-x64.dll" in names
    assert "STUB.txt" not in names


def test_manifest_v2_schema_and_app_validator(tmp_path: Path) -> None:
    pack = _build_pack(tmp_path)
    manifest = bpm.build_pack_manifest(pack, version="1", app_version="1.0.0")
    assert manifest["app_compatibility"] == {"min_app_version": "1.0.0"}
    assert manifest["components"]["translation"]["version"] == "b12521"
    assert manifest["worker_protocol_version"] == 1
    from voice_typer.server.service.offline_pack import check_pack_compatibility, validate_offline_pack_manifest_dict

    assert validate_offline_pack_manifest_dict(dict(manifest)) is not None
    assert check_pack_compatibility(
        manifest, "1.0.0", host_min_proto_version=1, host_proto_version=1
    )["compatible"]
    with pytest.raises(ValueError, match="translation version tag invalid"):
        bpm.build_pack_manifest(pack, version="1", app_version="1.0.0", translation_version="")


def test_compatibility_metadata_matches_then_fails_on_drift(tmp_path: Path) -> None:
    pack = _build_pack(tmp_path)
    manifest = bpm.build_pack_manifest(pack, version="1", app_version="1.0.0")
    path = tmp_path / "pack-manifest.json"
    bpm.write_pack_manifest(manifest, path)
    metadata_path = tmp_path / "pack-compatibility.json"
    assert (
        write_compat.main(
            ["--manifest", str(path), "--app-version", "1.0.0", "--output", str(metadata_path)]
        )
        == 0
    )
    raw = path.read_bytes()
    assert compat.compare_manifest_to_metadata(raw, json.loads(metadata_path.read_text())) == []
    metadata = json.loads(metadata_path.read_text())
    metadata["pack_version"] = "2"
    assert compat.compare_manifest_to_metadata(raw, metadata)


def test_published_pack_verifies_through_app_install_path(tmp_path: Path) -> None:
    pack = _build_pack(tmp_path)
    manifest = bpm.build_pack_manifest(pack, version="1", app_version="1.0.0")
    manifest_path = tmp_path / "pack-manifest.json"
    bpm.write_pack_manifest(manifest, manifest_path)
    lines = verify(manifest_path, pack, "1.0.0", root=tmp_path / "installed")
    assert any("install + per-file verification OK" in line for line in lines)
    with pytest.raises(VerificationError, match="app_too_old"):
        verify(manifest_path, pack, "0.9.0", root=tmp_path / "installed2")


def test_notices_cover_llama_runtime() -> None:
    text = (ROOT / "docs" / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    block = text.split("<!-- BEGIN GENERATED THIRD-PARTY NOTICES -->", 1)[1].split(
        "<!-- END GENERATED THIRD-PARTY NOTICES -->", 1
    )[0]
    for name in ("llama.cpp Vulkan runtime (translation)", "ggml (llama.cpp runtime)", "LLVM OpenMP"):
        assert name in block
    assert "## llama.cpp Vulkan runtime (text translation, runtime pack)" in text


def test_workflow_calls_pinned_scripts() -> None:
    pack_workflow = (ROOT / ".github" / "workflows" / "runtime-pack-publish.yml").read_text(encoding="utf-8")
    for script in (
        "fetch_llama_vulkan_win64.py",
        "assemble_runtime_pack.py",
        "write_pack_checksums.py",
        "verify_published_pack.py",
    ):
        assert script in pack_workflow
    windows_workflow = (ROOT / ".github" / "workflows" / "tauri-windows-build.yml").read_text(encoding="utf-8")
    assert "check_pack_compatibility.py" in windows_workflow
    assert "--pack-manifest pack-compat/pack-manifest.json" in windows_workflow
