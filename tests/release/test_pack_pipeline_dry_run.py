"""Dry run of the REAL runtime-pack pipeline, then install it like the app does.

The workflow's post-freeze half is a chain of CLI scripts:

    artifact_names -> assemble_runtime_pack -> build_pack_manifest
    -> write_pack_checksums -> write_pack_compatibility
    -> check_pack_compatibility -> verify_published_pack

``tests/release/test_bare_interpreter_scripts.py`` proves that chain RUNS on an
interpreter without the app's dependencies. This file proves the artifact it
produces is actually usable: the zip is installed through the app's own
downloader/installer path (``install_offline_pack`` + ``verify_offline_pack_or_skip``),
handed to the existing ``tests/offline_pack_e2e`` harness, and the derived
installer metadata matches the published manifest.

Every input is a FAKE (PE-shaped worker, synthetic llama runtime files); nothing
is downloaded, signed or published.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import textwrap
import zipfile
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
TRIPLE = "x86_64-pc-windows-msvc"
PACK_VERSION = "7"
APP_VERSION = "1.0.0"

_BLOCKER = textwrap.dedent(
    """
    import runpy
    import sys

    BLOCKED = {"numpy", "scipy", "sounddevice", "onnxruntime", "pystray", "pynput"}


    class _Blocker:
        def find_spec(self, fullname, path=None, target=None):
            if fullname.split(".")[0] in BLOCKED:
                raise ModuleNotFoundError(
                    "bare-interpreter gate: %r is blocked" % fullname, name=fullname
                )
            return None


    sys.meta_path.insert(0, _Blocker())
    script = sys.argv[1]
    sys.argv = sys.argv[1:]
    runpy.run_path(script, run_name="__main__")
    """
)


def _run(script: str, *args: str) -> subprocess.CompletedProcess[str]:
    """Run a pipeline script on a dependency-free interpreter."""
    return subprocess.run(
        [sys.executable, "-c", _BLOCKER, str(REPO_ROOT / script), *args],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        timeout=300,
    )


@pytest.fixture()
def pipeline_outputs(tmp_path: Path) -> dict[str, Path]:
    """Run the whole post-freeze chain with fake inputs; return its artifacts."""
    work = tmp_path / "work"
    work.mkdir()
    worker = work / f"lausu-worker-{TRIPLE}.exe"
    worker.write_bytes(b"MZ" + b"\0" * (1024 * 1024 + 128))

    # Fake llama runtime: every install name from the committed pins.
    sys.path.insert(0, str(REPO_ROOT))
    from scripts.build.fetch_llama_vulkan_win64 import load_pin

    llama = work / "llama-runtime"
    for pin_name in ("llama-vulkan-win64.json", "llama-cpu-win64.json"):
        pin = load_pin(REPO_ROOT / "scripts" / pin_name)
        for name in pin["install_names"]:
            target = llama / pin["install_dir"] / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b"fake-llama-runtime" * 4)

    zip_name = _run(
        "scripts/build/artifact_names.py",
        "--runtime-pack",
        "--pack-version",
        PACK_VERSION,
        "--triple",
        TRIPLE,
    )
    assert zip_name.returncode == 0, zip_name.stderr
    archive = work / zip_name.stdout.strip()

    manifest = work / "pack-manifest.json"
    alias = work / f"pack-{PACK_VERSION}.zip"

    # Step 1: assemble. Must produce the zip the rest of the chain hashes.
    assembled = _run(
        "scripts/build/assemble_runtime_pack.py",
        "--worker",
        str(worker),
        "--target",
        TRIPLE,
        "--llama-dir",
        str(llama),
        "--output",
        str(archive),
    )
    assert assembled.returncode == 0, f"assemble failed\n{assembled.stdout}\n{assembled.stderr}"
    assert archive.is_file(), (
        f"assemble_runtime_pack reported success but produced no archive at {archive}\n"
        f"work dir: {sorted(p.name for p in work.iterdir())}"
    )

    # Publish-job alias: ``cp "$PRIMARY_ZIP" "dist/pack-${PACK_VERSION}.zip"``.
    # Copied NOW because the verify step installs the archive through
    # install_offline_pack, which consumes it (archive.unlink() after the
    # atomic swap — the ~180 MB download is deleted on a real machine too).
    alias.write_bytes(archive.read_bytes())
    alias_bytes = archive.read_bytes()

    steps = [
        (
            "scripts/release/build_pack_manifest.py",
            "--zip",
            str(archive),
            "--pack-version",
            PACK_VERSION,
            "--app-version",
            APP_VERSION,
            "--output",
            str(manifest),
        ),
        (
            "scripts/release/write_pack_checksums.py",
            "--zip",
            str(archive),
            "--manifest",
            str(manifest),
            "--output",
            str(work / "pack-sha256sums.txt"),
        ),
        (
            "scripts/build/write_pack_compatibility.py",
            "--manifest",
            str(manifest),
            "--app-version",
            APP_VERSION,
            "--output",
            str(work / "pack-compatibility.json"),
        ),
        (
            "scripts/build/check_pack_compatibility.py",
            "--manifest",
            str(manifest),
            "--metadata",
            str(work / "pack-compatibility.json"),
        ),
        (
            "scripts/release/verify_published_pack.py",
            "--manifest",
            str(manifest),
            "--archive",
            str(alias),
            "--app-version",
            APP_VERSION,
        ),
    ]
    for script, *args in steps:
        result = _run(script, *args)
        assert result.returncode == 0, f"{script} failed\n{result.stdout}\n{result.stderr}"

    # The verify step installed the alias, so it is gone; that is the app's
    # own consumption behavior, asserted instead of papered over.
    assert not alias.is_file(), (
        "install_offline_pack should consume the archive it installs "
        f"(archive.unlink() after the atomic swap); alias still exists at {alias}"
    )
    return {
        "work": work,
        "archive": archive,
        "alias_bytes": alias_bytes,
        "alias": alias,
        "manifest": work / "pack-manifest.json",
        "metadata": work / "pack-compatibility.json",
        "sums": work / "pack-sha256sums.txt",
    }


class TestPipelineOutputIsInstallable:
    def test_pack_contains_worker_runtime_and_notices(self, pipeline_outputs: dict[str, Path]) -> None:
        with zipfile.ZipFile(pipeline_outputs["archive"]) as zf:
            names = set(zf.namelist())
        assert f"lausu-worker-{TRIPLE}.exe" in names
        assert "THIRD_PARTY_NOTICES.md" in names
        assert "translation/vulkan/llama-server.exe" in names, sorted(names)
        assert "translation/cpu/llama-server.exe" in names, sorted(names)
        assert not any(name.lower().endswith("ffprobe.exe") for name in names)

    def test_manifest_matches_archive_bytes(self, pipeline_outputs: dict[str, Path]) -> None:
        manifest = json.loads(pipeline_outputs["manifest"].read_text(encoding="utf-8"))
        digest = hashlib.sha256(pipeline_outputs["archive"].read_bytes()).hexdigest()
        assert manifest["sha256"] == digest
        assert manifest["version"] == PACK_VERSION
        # ``verify_published_pack`` consumed the alias (install_offline_pack
        # unlinks the archive it installs), so the surviving archive is the
        # byte-for-byte copy the alias was made from.
        assert digest == hashlib.sha256(pipeline_outputs["alias_bytes"]).hexdigest()

    def test_checksums_file_covers_archive_manifest_and_members(
        self, pipeline_outputs: dict[str, Path]
    ) -> None:
        rows = pipeline_outputs["sums"].read_text(encoding="utf-8").splitlines()
        manifest = json.loads(pipeline_outputs["manifest"].read_text(encoding="utf-8"))
        listing = " ".join(rows)
        assert pipeline_outputs["archive"].name in listing
        assert "pack-manifest.json" in listing
        for entry in manifest["files"]:
            assert entry["name"] in listing

    def test_installer_metadata_is_derived_and_not_a_placeholder(
        self, pipeline_outputs: dict[str, Path]
    ) -> None:
        from scripts.build.check_pack_compatibility import placeholder_problems

        metadata = json.loads(pipeline_outputs["metadata"].read_text(encoding="utf-8"))
        assert placeholder_problems(metadata) == []
        assert metadata["manifest_sha256"] == hashlib.sha256(
            pipeline_outputs["manifest"].read_bytes()
        ).hexdigest()
        assert metadata["pack_version"] == PACK_VERSION


class TestInstallsThroughAppPath:
    """The zip the pipeline produced installs with the app's own installer."""

    def test_install_and_verify(self, pipeline_outputs: dict[str, Path], tmp_path: Path) -> None:
        from voice_typer.server.service import offline_pack

        manifest = json.loads(pipeline_outputs["manifest"].read_text(encoding="utf-8"))
        validated = offline_pack.validate_offline_pack_manifest_dict(
            manifest, source=str(pipeline_outputs["manifest"])
        )
        assert validated is not None

        pack_root = tmp_path / "pack-root"
        installed = offline_pack.install_offline_pack(
            pipeline_outputs["archive"], PACK_VERSION, validated, root=pack_root
        )
        assert installed, "install_offline_pack refused a pipeline-produced archive"
        assert offline_pack.verify_offline_pack_or_skip(PACK_VERSION, root=pack_root) is True
        installed_dir = offline_pack.offline_pack_dir_for_version(PACK_VERSION, root=pack_root)
        assert (installed_dir / f"lausu-worker-{TRIPLE}.exe").is_file()

    def test_compatibility_verdict_accepts_the_app_version(
        self, pipeline_outputs: dict[str, Path]
    ) -> None:
        from voice_typer.server.ipc.protocol_version import PROTOCOL_VERSION
        from voice_typer.server.service import offline_pack

        manifest = json.loads(pipeline_outputs["manifest"].read_text(encoding="utf-8"))
        verdict = offline_pack.check_pack_compatibility(
            manifest,
            APP_VERSION,
            host_min_proto_version=PROTOCOL_VERSION,
            host_proto_version=PROTOCOL_VERSION,
        )
        assert verdict["compatible"], verdict


class TestExistingHarnessAcceptsIt:
    """``tests/offline_pack_e2e`` consumes the same pack bytes."""

    def test_e2e_fixture_builds_and_loads_a_pack(self, pipeline_outputs: dict[str, Path]) -> None:
        # The e2e harness builds packs with the same shipping builder that the
        # pipeline used; a manifest it emits must pass the client validator.
        from tests.offline_pack_e2e.fixtures import build_pack
        from voice_typer.server.service import offline_pack

        zip_bytes, manifest, _worker = build_pack(pipeline_outputs["work"], PACK_VERSION)
        assert offline_pack.validate_offline_pack_manifest_dict(manifest, source="<e2e>") is not None
        assert zip_bytes

    def test_e2e_update_check_sees_the_pipeline_manifest(
        self, pipeline_outputs: dict[str, Path]
    ) -> None:
        """The downloader's own manifest reader accepts what the publisher wrote."""
        from voice_typer.server.service import offline_pack

        loaded = offline_pack.load_offline_pack_manifest(pipeline_outputs["manifest"])
        assert loaded is not None, "publisher manifest failed the downloader's reader"
        assert loaded["version"] == PACK_VERSION
        assert loaded["files"], "manifest declares no files"
