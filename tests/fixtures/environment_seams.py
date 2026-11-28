"""Deterministic OS facts for disk, pack and native-runtime discovery.

Production thresholds stay in their own modules. This file only replaces the
OS-boundary reads those thresholds consume, so a test never observes the
owner's real free space, installed pack or native library. Tests that need a
LOW disk value or a specific pack layout call the helpers explicitly; the
autouse fixtures in ``tests/conftest.py`` install the safe defaults first.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path
from types import SimpleNamespace
from typing import Any

FAKE_FREE_BYTES = 512 * 1024**3
HOSTILE_FREE_BYTES = 1 * 1024**2
_TOTAL_BYTES = 1024 * 1024**3

ENV_PACK_ROOT = "VT_PACK_ROOT"
ENV_TRANSCRIBE_LIBRARY = "TRANSCRIBE_LIBRARY"
ENV_HOSTILE = "VOICE_TYPER_TEST_HOSTILE_ENV"


def fake_disk_usage(free_bytes: int = FAKE_FREE_BYTES) -> SimpleNamespace:
    """A ``shutil.disk_usage`` result with a fixed, generous free value."""
    return SimpleNamespace(total=_TOTAL_BYTES, used=_TOTAL_BYTES - free_bytes, free=free_bytes)


class _FakeStatVfs:
    """Small ``os.statvfs`` stand-in with a 1-byte block size."""

    def __init__(self, free_bytes: int) -> None:
        self.f_bsize = 1
        self.f_frsize = 1
        self.f_blocks = _TOTAL_BYTES
        self.f_bfree = _TOTAL_BYTES
        self.f_bavail = free_bytes
        self.f_files = 1
        self.f_ffree = 1
        self.f_favail = 1
        self.f_fsid = 0
        self.f_flag = 0
        self.f_namemax = 255


def patch_free_disk_space(monkeypatch: Any, *, free_bytes: int = FAKE_FREE_BYTES) -> None:
    """Replace every free-disk-space read production can make."""
    monkeypatch.setattr(shutil, "disk_usage", lambda _path: fake_disk_usage(free_bytes))
    # POSIX consumers read os.statvfs directly; Windows has no such attribute.
    if hasattr(os, "statvfs"):
        monkeypatch.setattr(os, "statvfs", lambda _path: _FakeStatVfs(free_bytes))


def patch_pack_root(monkeypatch: Any, tmp_path: Path, *, version: str | None = None) -> Path:
    """Point pack discovery at a fresh tmp root; optionally install a pack.

    Without *version* the root is empty, which is the "no pack" state. With a
    version, a manifest-backed pack is written so the real ``offline_pack_exists``
    verifier accepts it.
    """
    root = tmp_path / "runtime-pack"
    root.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv(ENV_PACK_ROOT, str(root))
    if version is not None:
        pack_dir = root / version
        pack_dir.mkdir(parents=True, exist_ok=True)
        payload = pack_dir / "runtime.txt"
        payload.write_text("fake runtime", encoding="utf-8")
        digest = hashlib.sha256(payload.read_bytes()).hexdigest()
        manifest = {
            "version": version,
            "sha256": digest,
            "files": [{"name": "runtime.txt", "sha256": digest, "size": len(payload.read_bytes())}],
            "min_proto_version": 0,
        }
        (pack_dir / "pack-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return root


def patch_native_runtime(monkeypatch: Any, tmp_path: Path, *, present: bool = True) -> Path:
    """Expose a tmp native library so discovery never finds an installed one."""
    runtime_dir = tmp_path / "test-native-runtime"
    runtime_dir.mkdir(parents=True, exist_ok=True)
    library = runtime_dir / ("transcribe.dll" if os.name == "nt" else "libtranscribe.so")
    if present:
        library.write_bytes(b"")
        from voice_typer.worker.asr_runner.contract import EXPECTED_HEADER_HASH, EXPECTED_VERSION

        (runtime_dir / "contract.json").write_text(
            json.dumps({"version": EXPECTED_VERSION, "header_hash": EXPECTED_HEADER_HASH}),
            encoding="utf-8",
        )
    else:
        library.unlink(missing_ok=True)
    monkeypatch.setenv(ENV_TRANSCRIBE_LIBRARY, str(library))
    return library


def patch_translation_runtime(base_dir: Path, *, present: bool = True, monkeypatch: Any | None = None) -> Path:
    """Expose a test-only llama-server through the real resolver env seam.

    The binary lives OUTSIDE the test's ``tmp_path`` so tests that assert that
    directory is empty (or walk it for warmable files) are not polluted.
    """
    runtime_dir = base_dir / "translation"
    runtime_dir.mkdir(parents=True, exist_ok=True)
    binary = runtime_dir / ("llama-server.exe" if os.name == "nt" else "llama-server")
    if present:
        binary.write_bytes(b"")
    else:
        binary.unlink(missing_ok=True)
    if monkeypatch is not None:
        monkeypatch.setenv("LAUSU_TRANSLATION_RUNTIME", str(binary))
    return binary


def hostile_enabled(config: Any) -> bool:
    """True for a hostile-environment pytest run (option or env var)."""
    return bool(getattr(config, "getoption", lambda _name, default=False: default)("--hostile-env", False)) or (
        os.environ.get(ENV_HOSTILE) == "1"
    )
