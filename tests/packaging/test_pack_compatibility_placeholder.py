"""Placeholder gate for the installer's pack-compatibility metadata.

``src-tauri/resources/pack-compatibility.json`` ships in the installer and
declares which published runtime pack the app can use. In the repo it is a DEV
PLACEHOLDER: empty ``manifest_sha256`` and a ``_comment`` saying so. The Windows
build workflow derives the real file from the published ``pack-manifest.json``
before bundling.

Before this gate the placeholder could reach a bundle unnoticed (it validates,
and an empty hash only fails later, on the device). These tests pin that the
placeholder is rejected by BOTH layers — ``check_pack_compatibility.py`` (the
pre-bundle step) and ``verify_windows_bundle.py`` (the post-build gate) — and
that a genuinely derived copy still passes.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from scripts.build.check_pack_compatibility import (
    compare_manifest_to_metadata,
    placeholder_problems,
)
from scripts.build.write_pack_compatibility import build_metadata
from scripts.verify_windows_bundle import (
    BundleVerificationError,
    check_pack_compatibility_bundle,
    check_pack_compatibility_not_placeholder,
    check_staged_pack_compatibility,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
PLACEHOLDER_PATH = REPO_ROOT / "src-tauri" / "resources" / "pack-compatibility.json"

_FAKE_MANIFEST = {
    "version": "3",
    "sha256": "0" * 64,
    "files": [
        {"name": "lausu-worker-x86_64-pc-windows-msvc.exe", "sha256": "1" * 64, "size": 4096},
        {"name": "translation/vulkan/llama-server.exe", "sha256": "2" * 64, "size": 512},
    ],
    "min_proto_version": 1,
    "components": {
        "worker": {"version": "1.0.0", "files": ["lausu-worker-x86_64-pc-windows-msvc.exe"]},
        "translation": {"version": "b12521", "files": ["translation/vulkan/llama-server.exe"]},
    },
    "app_compatibility": {"min_app_version": "1.0.0"},
    "worker_protocol_version": 1,
    "contract_version": 1,
}


@pytest.fixture()
def manifest_bytes() -> bytes:
    return json.dumps(_FAKE_MANIFEST).encode("utf-8")


@pytest.fixture()
def derived_metadata(manifest_bytes: bytes) -> dict:
    return build_metadata(manifest_bytes, "1.0.0")


def _write_pair(tmp_path: Path, metadata: dict, manifest_bytes: bytes) -> tuple[Path, Path]:
    meta_path = tmp_path / "pack-compatibility.json"
    meta_path.write_text(json.dumps(metadata), encoding="utf-8")
    manifest_path = tmp_path / "pack-manifest.json"
    manifest_path.write_bytes(manifest_bytes)
    return manifest_path, meta_path


class TestCommittedPlaceholder:
    """The checked-in file is a placeholder and reads as one."""

    def test_committed_resource_is_still_the_placeholder(self) -> None:
        placeholder = json.loads(PLACEHOLDER_PATH.read_text(encoding="utf-8"))
        problems = placeholder_problems(placeholder)
        assert problems, (
            "src-tauri/resources/pack-compatibility.json no longer reads as the dev "
            "placeholder; the control case for this gate is gone"
        )
        assert any("manifest_sha256" in problem for problem in problems)

    def test_committed_placeholder_fails_the_compare_gate(self, manifest_bytes: bytes) -> None:
        placeholder = json.loads(PLACEHOLDER_PATH.read_text(encoding="utf-8"))
        problems = compare_manifest_to_metadata(manifest_bytes, placeholder)
        assert problems, "the dev placeholder must never compare clean against a real manifest"

    def test_committed_placeholder_fails_the_standalone_gate(self) -> None:
        with pytest.raises(BundleVerificationError) as excinfo:
            check_pack_compatibility_not_placeholder(PLACEHOLDER_PATH)
        assert "placeholder" in str(excinfo.value)


class TestPlaceholderShapes:
    """Every shape of "not derived" is caught."""

    @pytest.mark.parametrize(
        "mutate",
        [
            pytest.param(lambda m: m.update(manifest_sha256=""), id="empty-sha"),
            pytest.param(lambda m: m.update(manifest_sha256="0" * 12), id="short-sha"),
            pytest.param(lambda m: m.update(manifest_sha256="z" * 64), id="non-hex-sha"),
            pytest.param(lambda m: m.pop("manifest_sha256"), id="missing-sha"),
            pytest.param(
                lambda m: m.update(_comment="Dev placeholder only; overwritten by CI"),
                id="placeholder-comment",
            ),
        ],
    )
    def test_shapes_are_rejected(self, derived_metadata: dict, mutate) -> None:
        candidate = json.loads(json.dumps(derived_metadata))
        mutate(candidate)
        assert placeholder_problems(candidate), f"shape was accepted: {candidate}"

    def test_derived_copy_has_no_placeholder_problems(self, derived_metadata: dict) -> None:
        assert placeholder_problems(derived_metadata) == []


class TestGatesAcceptDerivedCopy:
    """A real manifest-derived copy passes both layers."""

    def test_compare_gate_passes(self, manifest_bytes: bytes, derived_metadata: dict) -> None:
        assert compare_manifest_to_metadata(manifest_bytes, derived_metadata) == []

    def test_bundle_gates_pass(self, tmp_path: Path, manifest_bytes: bytes, derived_metadata: dict) -> None:
        manifest_path, meta_path = _write_pair(tmp_path, derived_metadata, manifest_bytes)
        lines = check_pack_compatibility_bundle(manifest_path, meta_path)
        assert any("manifest-derived" in line for line in lines)
        assert check_pack_compatibility_not_placeholder(meta_path)

    def test_placeholder_fails_inside_the_bundle_gate(self, tmp_path: Path, manifest_bytes: bytes) -> None:
        placeholder = json.loads(PLACEHOLDER_PATH.read_text(encoding="utf-8"))
        manifest_path, meta_path = _write_pair(tmp_path, placeholder, manifest_bytes)
        with pytest.raises(BundleVerificationError):
            check_pack_compatibility_bundle(manifest_path, meta_path)


class TestCliContract:
    """The workflow invokes the scripts by path: the CLI must fail closed."""

    def test_check_script_exits_nonzero_on_placeholder(self, tmp_path: Path, manifest_bytes: bytes) -> None:
        placeholder = json.loads(PLACEHOLDER_PATH.read_text(encoding="utf-8"))
        manifest_path, meta_path = _write_pair(tmp_path, placeholder, manifest_bytes)
        result = subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "scripts" / "build" / "check_pack_compatibility.py"),
                "--manifest",
                str(manifest_path),
                "--metadata",
                str(meta_path),
            ],
            capture_output=True,
            text=True,
            cwd=str(REPO_ROOT),
            timeout=120,
        )
        assert result.returncode == 1, result.stdout + result.stderr
        assert "placeholder" in (result.stdout + result.stderr).lower()

    def test_bundle_verifier_self_test_covers_the_placeholder(self) -> None:
        """``--self-test`` is the workflow's cheap contract check."""
        result = subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "verify_windows_bundle.py"), "--self-test"],
            capture_output=True,
            text=True,
            cwd=str(REPO_ROOT),
            timeout=300,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert "self-test: PASS" in result.stdout


class TestStagedBundleResource:
    """The file that actually reaches the installer is gated, not just the source."""

    def test_staged_derived_copy_passes(self, tmp_path: Path, derived_metadata: dict, manifest_bytes: bytes) -> None:
        _, meta_path = _write_pair(tmp_path, derived_metadata, manifest_bytes)
        staged = tmp_path / "release" / "resources" / "pack-compatibility.json"
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(meta_path.read_bytes())
        assert check_staged_pack_compatibility(staged, meta_path)

    def test_staged_placeholder_fails(self, tmp_path: Path, derived_metadata: dict, manifest_bytes: bytes) -> None:
        _, meta_path = _write_pair(tmp_path, derived_metadata, manifest_bytes)
        staged = tmp_path / "release" / "resources" / "pack-compatibility.json"
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(PLACEHOLDER_PATH.read_bytes())
        with pytest.raises(BundleVerificationError) as excinfo:
            check_staged_pack_compatibility(staged, meta_path)
        assert "placeholder" in str(excinfo.value)

    def test_staged_drift_fails(self, tmp_path: Path, derived_metadata: dict, manifest_bytes: bytes) -> None:
        _, meta_path = _write_pair(tmp_path, derived_metadata, manifest_bytes)
        staged = tmp_path / "release" / "resources" / "pack-compatibility.json"
        staged.parent.mkdir(parents=True, exist_ok=True)
        drifted = dict(derived_metadata, pack_version="999")
        staged.write_text(json.dumps(drifted), encoding="utf-8")
        with pytest.raises(BundleVerificationError) as excinfo:
            check_staged_pack_compatibility(staged, meta_path)
        assert "differs" in str(excinfo.value)

    def test_missing_staged_resource_fails(self, tmp_path: Path, derived_metadata: dict, manifest_bytes: bytes) -> None:
        _, meta_path = _write_pair(tmp_path, derived_metadata, manifest_bytes)
        with pytest.raises(BundleVerificationError) as excinfo:
            check_staged_pack_compatibility(tmp_path / "missing.json", meta_path)
        assert "missing" in str(excinfo.value)
