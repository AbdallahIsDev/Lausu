#!/usr/bin/env python3
"""Verify a just-published pack with the app's OWN download/install gates.

Run by the publish workflow against the assets it just uploaded. It checks:
  * manifest shape via the app's validator;
  * archive SHA-256 against the manifest's top-level hash;
  * app-compatibility range against the built app version;
  * extraction + per-file hashes via install_offline_pack (the same function
    the silent downloader uses), then verify_offline_pack_or_skip;
  * a real worker and (when present) the pinned llama.cpp runtime files.

No signature or code is trusted before the SHA-256 comparison succeeds.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Runs on the CI's bare interpreter (no app dependencies): the pack service
# leaf is dependency-free, its facade parent is not.
from voice_typer.server.ipc.protocol_version import PROTOCOL_VERSION  # noqa: E402

from scripts._bare_import import service_submodule  # noqa: E402

offline_pack = service_submodule("offline_pack")
OfflinePackManifest = offline_pack.core.OfflinePackManifest

from scripts.build.assemble_runtime_pack import LLAMA_PINS, is_stub_worker  # noqa: E402
from scripts.build.fetch_llama_vulkan_win64 import load_pin  # noqa: E402


class VerificationError(RuntimeError):
    """A published asset failed verification."""


def _check_compatibility(manifest: OfflinePackManifest, app_version: str) -> None:
    verdict = offline_pack.check_pack_compatibility(
        manifest,
        app_version,
        host_min_proto_version=PROTOCOL_VERSION,
        host_proto_version=PROTOCOL_VERSION,
    )
    if not verdict["compatible"]:
        raise VerificationError(f"app {app_version} cannot use this pack: {verdict['reason']}")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        while chunk := handle.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def verify(manifest_path: Path, archive_path: Path, app_version: str, *, root: Path) -> list[str]:
    manifest_bytes = Path(manifest_path).read_bytes()
    data = json.loads(manifest_bytes.decode("utf-8"))
    manifest = offline_pack.validate_offline_pack_manifest_dict(data, source=str(manifest_path))
    if manifest is None:
        raise VerificationError("published manifest failed the app's validator")
    _check_compatibility(manifest, app_version)

    actual_sha = _sha256(Path(archive_path))
    if not hmac.compare_digest(actual_sha, str(manifest["sha256"]).lower()):
        raise VerificationError(f"archive SHA-256 mismatch: got {actual_sha}, manifest={manifest['sha256']}")

    names = {entry["name"] for entry in manifest["files"]}
    workers = sorted(name for name in names if name.startswith("lausu-worker-"))
    if len(workers) != 1:
        raise VerificationError(f"pack must declare exactly one worker, got {workers}")
    llama_names = sorted(name for name in names if name.startswith("translation/"))
    required: set[str] = set()
    for pin_path in LLAMA_PINS:
        pin = load_pin(pin_path)
        required.update(f"{pin['install_dir']}/{name}" for name in pin["required_names"])
    missing = sorted(required - names)
    if missing:
        raise VerificationError(f"published pack is missing pinned runtime files: {missing}")

    version = str(manifest["version"])
    pack_root = Path(root)
    installed = offline_pack.install_offline_pack(Path(archive_path), version, manifest, root=pack_root)
    if not installed:
        raise VerificationError("install_offline_pack refused the published archive")
    if not offline_pack.verify_offline_pack_or_skip(version, root=pack_root):
        raise VerificationError("post-install verification failed")
    installed_dir = offline_pack.offline_pack_dir_for_version(version, root=pack_root)
    worker = installed_dir / workers[0]
    if not worker.is_file() or is_stub_worker(worker):
        raise VerificationError("installed worker is missing or is a stub placeholder")
    return [
        f"manifest schema OK (version={version}, files={len(names)})",
        f"archive SHA-256 OK: {actual_sha}",
        f"app compatibility OK: {app_version}",
        f"install + per-file verification OK at {installed_dir}",
        f"real worker present: {worker.name}",
        f"pinned llama.cpp runtime files: {len(llama_names)}",
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--app-version", required=True, help="App version this release builds (X.Y.Z)")
    args = parser.parse_args(argv)
    try:
        with tempfile.TemporaryDirectory(prefix="lausu-published-pack-") as tmp:
            lines = verify(Path(args.manifest), Path(args.archive), args.app_version, root=Path(tmp))
    except (VerificationError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    for line in lines:
        print(f"PASS: {line}")
    print("published pack verification: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = ["VerificationError", "verify"]
