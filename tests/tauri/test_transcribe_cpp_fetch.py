"""Pinned runner manifest + fetch-script tests (no network, no download)."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "scripts" / "transcribe-cpp-win64.json"
FETCH = ROOT / "scripts" / "build" / "fetch_transcribe_cpp_win64.sh"


def _manifest() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def test_manifest_has_real_pinned_asset() -> None:
    data = _manifest()
    assert data["version"] == "0.6.0"
    assert data["asset_name"] == "transcribe-native-0.6.0-windows-x86_64-cpu-vulkan.tar.gz"
    assert data["archive_size_bytes"] == 18044508
    assert re.fullmatch(r"[0-9a-f]{64}", data["sha256"])
    assert data["sha256"] == "d30604227513b5b6545544940806379b5d4e2349efd47265d4db6611cdab453f"
    assert data["download_url"].endswith(data["asset_name"])
    assert data["license"] == "MIT"
    assert data["install_dir"] == "src-tauri/resources/transcribe-cpp"


def test_manifest_matches_worker_contract_pin() -> None:
    """Manifest, worker contract constants and the source offer must agree."""
    from voice_typer.worker.asr_runner.contract import EXPECTED_HEADER_HASH, EXPECTED_VERSION

    data = _manifest()
    assert data["version"] == EXPECTED_VERSION == "0.6.0"
    assert EXPECTED_HEADER_HASH == "bbf5386cbd965136"
    assert data["release_tag"] == f"v{EXPECTED_VERSION}"
    assert data["source_offer_url"].endswith(f"/tree/v{EXPECTED_VERSION}")


def test_manifest_carries_source_offer_fields() -> None:
    data = _manifest()
    for key in ("source_offer_url", "build_scripts_source_url", "upstream_repo_url", "install_names"):
        assert data.get(key), key
    assert "transcribe.dll" in data["install_names"]
    assert "contract.json" not in data["install_names"]  # copied separately by the fetch script


def test_fetch_script_gates_hash_and_size() -> None:
    script = FETCH.read_text(encoding="utf-8")
    assert "sha256" in script
    assert "EXPECTED_SIZE" in script
    assert "ACTUAL_SIZE" in script
    assert "curl -fsSL" in script
    assert "tar -xzf" in script
    # No bypasses, no model downloads, no CI-only assumptions.
    assert "|| true" not in script
    assert "continue-on-error" not in script
    assert not re.search(r"\.gguf", script)
    assert "hf_hub_download" not in script


def test_install_helper_removes_dev_stub_and_stages_every_pinned_file(tmp_path: Path):
    """A real fetch must leave NO do-not-release marker in the bundle dir."""
    from scripts.build.install_transcribe_bundle import install_bundle

    work = tmp_path / "archive"
    work.mkdir()
    install = tmp_path / "resources" / "transcribe-cpp"
    install.mkdir(parents=True)
    stub = install / "STUB.txt"
    stub.write_text("STUB_NOT_FOR_RELEASE\n", encoding="utf-8")
    manifest = _manifest()
    for name in manifest["install_names"]:
        (work / name).write_bytes(b"REAL_" + name.encode())
    (work / "contract.json").write_text('{"version":"0.6.0"}', encoding="utf-8")

    installed = install_bundle(Path(manifest_path()), work, install)

    assert not stub.exists(), "the checked-in dev marker must be removed after a real install"
    assert set(installed) == set(manifest["install_names"]) | {"contract.json"}
    assert (install / "transcribe.dll").read_bytes() == b"REAL_transcribe.dll"


def test_install_helper_rejects_stub_marker_inside_a_staged_dll(tmp_path: Path):
    """A placeholder DLL must fail in the fetch step, not 26 min later."""
    import pytest
    from scripts.build.install_transcribe_bundle import BundleInstallError, install_bundle

    work = tmp_path / "archive"
    work.mkdir()
    install = tmp_path / "install"
    install.mkdir()
    manifest = _manifest()
    for name in manifest["install_names"]:
        (work / name).write_bytes(b"REAL_" + name.encode())
    (work / "contract.json").write_text("{}", encoding="utf-8")
    (work / "transcribe.dll").write_bytes(b"STUB_NOT_FOR_RELEASE")

    with pytest.raises(BundleInstallError, match="STUB_NOT_FOR_RELEASE"):
        install_bundle(Path(manifest_path()), work, install)


def manifest_path() -> str:
    return str(MANIFEST)


def test_fetch_script_offline_stages_real_layout_and_removes_stub(tmp_path: Path) -> None:
    """The fetch step, not the 26-minute gate, must reject a stub bundle."""
    import hashlib
    import json
    import os
    import subprocess  # noqa: F401
    import sys
    import tarfile

    data = _manifest()
    payload_dir = tmp_path / "payload"
    payload_dir.mkdir()
    for name in data["install_names"]:
        (payload_dir / name).write_bytes(b"REAL_" + name.encode())
    (payload_dir / "contract.json").write_text("{}", encoding="utf-8")

    archive = tmp_path / data["asset_name"]
    with tarfile.open(archive, "w:gz") as tar:
        for path in payload_dir.iterdir():
            tar.add(path, arcname=path.name)

    offline_manifest = dict(data)
    offline_manifest["archive_size_bytes"] = archive.stat().st_size
    offline_manifest["sha256"] = hashlib.sha256(archive.read_bytes()).hexdigest()
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(offline_manifest), encoding="utf-8")

    install = tmp_path / "resources" / "transcribe-cpp"
    install.mkdir(parents=True)
    stub = install / "STUB.txt"
    stub.write_text("STUB_NOT_FOR_RELEASE\n", encoding="utf-8")

    env = os.environ.copy()
    env["PATH"] = os.pathsep.join([str(Path(sys.executable).parent), env.get("PATH", "")])
    bash = Path(r"C:\Program Files\Git\bin\bash.exe")
    if not bash.is_file():
        import pytest

        pytest.skip("Git Bash unavailable")
    result = subprocess.run(
        [
            str(bash),
            str(FETCH),
            "--manifest",
            str(manifest_path),
            "--archive",
            str(archive),
            "--install-dir",
            str(install),
        ],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "dev marker removed" in result.stdout
    assert not stub.exists()
    for name in data["install_names"]:
        assert (install / name).is_file(), name
    assert (install / "contract.json").is_file()


def test_fetch_script_offline_rejects_a_stub_only_archive(tmp_path: Path) -> None:
    import hashlib
    import json
    import os
    import subprocess  # noqa: F401
    import sys
    import tarfile

    data = _manifest()
    payload_dir = tmp_path / "payload"
    payload_dir.mkdir()
    for name in data["install_names"]:
        (payload_dir / name).write_bytes(b"STUB_NOT_FOR_RELEASE")
    (payload_dir / "contract.json").write_text("{}", encoding="utf-8")
    archive = tmp_path / data["asset_name"]
    with tarfile.open(archive, "w:gz") as tar:
        for path in payload_dir.iterdir():
            tar.add(path, arcname=path.name)

    offline_manifest = dict(data)
    offline_manifest["archive_size_bytes"] = archive.stat().st_size
    offline_manifest["sha256"] = hashlib.sha256(archive.read_bytes()).hexdigest()
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(offline_manifest), encoding="utf-8")
    install = tmp_path / "install"
    install.mkdir()

    env = os.environ.copy()
    env["PATH"] = os.pathsep.join([str(Path(sys.executable).parent), env.get("PATH", "")])
    bash = Path(r"C:\Program Files\Git\bin\bash.exe")
    if not bash.is_file():
        import pytest

        pytest.skip("Git Bash unavailable")
    result = subprocess.run(
        [
            str(bash),
            str(FETCH),
            "--manifest",
            str(manifest_path),
            "--archive",
            str(archive),
            "--install-dir",
            str(install),
        ],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode != 0
    assert "STUB_NOT_FOR_RELEASE" in result.stdout + result.stderr
