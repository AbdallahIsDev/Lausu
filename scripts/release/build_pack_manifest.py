#!/usr/bin/env python3
"""Build ``pack-manifest.json`` for a runtime-pack zip (schema §4.6).

Emits the exact ``OfflinePackManifest`` shape the downloader validates
(``voice_typer.server.service.offline_pack``): the top-level ``sha256`` is
the hash of the zip ARCHIVE (what ``download_offline_pack_with_resume``
verifies), and ``files[]`` lists every file member inside the zip (what
``_verify_manifest_files`` checks after extraction). The output is run
through the SAME validator the client uses before it is written, so a
manifest this script emits is guaranteed to be accepted on the download
side (E7: one authoritative schema).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

# Make ``voice_typer`` + ``scripts.build.artifact_names`` importable under
# every execution mode (direct script run, flat test import, package
# import). Same bootstrap pattern as ``scripts/release/publish_pack_release.py``.
_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

# Runs on the CI's bare interpreter (no app dependencies): reach the pack's
# dependency-free leaf without executing the service facade's mixin imports.
from scripts._bare_import import service_submodule  # noqa: E402

_offline_pack = service_submodule("offline_pack")
OFFLINE_PACK_MAX_PER_FILE_BYTES = _offline_pack.OFFLINE_PACK_MAX_PER_FILE_BYTES
OfflinePackManifest = _offline_pack.OfflinePackManifest
validate_offline_pack_manifest_dict = _offline_pack.validate_offline_pack_manifest_dict
_safe_pack_member_name = _offline_pack.core._safe_pack_member_name

# Worker wire-protocol floor. The worker handshake reports ``protocol=1``
# (ADR-0024 Step 6 evidence); a pack may only declare a floor it satisfies.
DEFAULT_MIN_PROTO_VERSION = 1

# v2 component/compatibility metadata is emitted only when --app-version is
# passed, so every existing caller keeps the original four-key schema.
_SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
_VERSION_TAG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]*$")


def _validate_component_versions(
    app_version: str | None,
    translation_version: str | None,
    max_app_version: str | None,
) -> None:
    if app_version is None:
        return
    if not _SEMVER_RE.fullmatch(app_version):
        raise ValueError(f"app version must be X.Y.Z, got {app_version!r}")
    if not translation_version or not _VERSION_TAG_RE.fullmatch(translation_version):
        raise ValueError(f"translation version tag invalid: {translation_version!r}")
    if max_app_version and not _SEMVER_RE.fullmatch(max_app_version):
        raise ValueError(f"max app version must be X.Y.Z or empty, got {max_app_version!r}")


def _pinned_translation_version() -> str:
    import json

    pin_path = _REPO_ROOT / "scripts" / "llama-vulkan-win64.json"
    return str(json.loads(pin_path.read_text(encoding="utf-8"))["version"])


# Written by ``install_offline_pack`` AFTER file verification, so it must
# never travel inside the archive itself.
MANIFEST_BASENAME = "pack-manifest.json"


def _sha256_file(path: Path, *, chunk_bytes: int = 1 << 20) -> str:
    """Stream-hash *path* with SHA-256 (1 MB chunks)."""
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        while True:
            buf = fh.read(chunk_bytes)
            if not buf:
                break
            h.update(buf)
    return h.hexdigest()


def iter_zip_file_members(zip_path: Path) -> list[tuple[str, int, str]]:
    """Return ``(name, size, sha256_hex)`` for every file member of *zip_path*.

    Directory entries are skipped (``_extract_pack_archive`` skips them too),
    so only real files reach the manifest.
    """
    entries: list[tuple[str, int, str]] = []
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            name = info.filename
            if not _safe_pack_member_name(name):
                raise ValueError(f"unsafe archive member {name!r} (path traversal)")
            if name == MANIFEST_BASENAME:
                raise ValueError(
                    f"archive must not contain {MANIFEST_BASENAME} (install_offline_pack writes it after verification)"
                )
            if info.file_size > OFFLINE_PACK_MAX_PER_FILE_BYTES:
                raise ValueError(
                    f"archive member {name!r} size {info.file_size} exceeds "
                    f"per-file cap {OFFLINE_PACK_MAX_PER_FILE_BYTES}"
                )
            digest = hashlib.sha256()
            with zf.open(info) as src:
                while True:
                    buf = src.read(1 << 20)
                    if not buf:
                        break
                    digest.update(buf)
            entries.append((name, info.file_size, digest.hexdigest()))
    return entries


def build_pack_manifest(
    zip_path: Path,
    *,
    version: str,
    min_proto_version: int = DEFAULT_MIN_PROTO_VERSION,
    app_version: str | None = None,
    max_app_version: str | None = None,
    translation_version: str | None = None,
    worker_version: str | None = None,
    contract_version: int = 1,
) -> OfflinePackManifest:
    """Build the ``OfflinePackManifest`` describing *zip_path*.

    Raises ``ValueError`` when the archive is unusable or when the built
    manifest would be rejected by the client-side validator.
    """
    if translation_version is None and app_version is not None:
        translation_version = _pinned_translation_version()
    _validate_component_versions(app_version, translation_version, max_app_version)
    zip_path = Path(zip_path)
    if not zip_path.is_file():
        raise ValueError(f"pack zip not found: {zip_path}")
    if not version:
        raise ValueError("pack version must be non-empty")

    members = iter_zip_file_members(zip_path)
    if not members:
        raise ValueError(f"pack zip {zip_path} contains no files")

    raw: dict[str, object] = {
        "version": version,
        "sha256": _sha256_file(zip_path),
        "files": [{"name": name, "sha256": digest, "size": size} for name, size, digest in members],
        "min_proto_version": min_proto_version,
    }
    if app_version is not None and translation_version is not None:
        worker_files = sorted(name for name, _, _ in members if name.startswith("lausu-worker-"))
        translation_files = sorted(name for name, _, _ in members if name.startswith("translation/"))
        if not worker_files or not translation_files:
            raise ValueError("v2 pack manifest requires a worker and a translation/* component")
        raw["components"] = {
            "worker": {"version": worker_version or app_version, "files": worker_files},
            "translation": {"version": translation_version, "files": translation_files},
        }
        compatibility: dict[str, str] = {"min_app_version": app_version}
        if max_app_version:
            compatibility["max_app_version"] = max_app_version
        raw["app_compatibility"] = compatibility
        raw["worker_protocol_version"] = min_proto_version
        raw["contract_version"] = contract_version

    validated = validate_offline_pack_manifest_dict(raw, source=str(zip_path))
    if validated is None:
        raise ValueError(f"built manifest for {zip_path} failed schema validation")
    return validated


def write_pack_manifest(manifest: OfflinePackManifest, output: Path) -> Path:
    """Write *manifest* to *output* as UTF-8 JSON and return the path."""
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(dict(manifest), indent=2) + "\n", encoding="utf-8")
    return output


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Build pack-manifest.json for a runtime-pack zip "
            "(OfflinePackManifest schema, plan-runtime-pack-split.md §4.6)."
        ),
    )
    parser.add_argument("--zip", type=Path, required=True, help="Path to the runtime-pack zip")
    parser.add_argument(
        "--pack-version",
        required=True,
        help="Pack version (plain integer, e.g. 3) — must match the zip's §11.9 name",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(MANIFEST_BASENAME),
        help=f"Output path (default: ./{MANIFEST_BASENAME})",
    )
    parser.add_argument(
        "--min-proto-version",
        type=int,
        default=DEFAULT_MIN_PROTO_VERSION,
        help=f"Worker wire-protocol floor (default: {DEFAULT_MIN_PROTO_VERSION})",
    )
    parser.add_argument("--app-version", default=None, help="First compatible app version (X.Y.Z); enables v2 metadata")
    parser.add_argument("--max-app-version", default=None, help="Optional last compatible app version (X.Y.Z)")
    parser.add_argument(
        "--translation-version",
        default=None,
        help="llama.cpp build tag (default: version from the committed runtime pin)",
    )
    parser.add_argument("--worker-version", default=None, help="Worker component version (default: app version)")
    parser.add_argument("--contract-version", type=int, default=1)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point. Returns 0 on success, 2 on usage/data error."""
    args = _build_arg_parser().parse_args(argv)
    try:
        manifest = build_pack_manifest(
            args.zip,
            version=args.pack_version,
            min_proto_version=args.min_proto_version,
            app_version=args.app_version,
            max_app_version=args.max_app_version,
            translation_version=args.translation_version,
            worker_version=args.worker_version,
            contract_version=args.contract_version,
        )
    except (ValueError, OSError, zipfile.BadZipFile) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    out = write_pack_manifest(manifest, args.output)
    print(f"wrote {out} (version={manifest['version']} files={len(manifest['files'])})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "DEFAULT_MIN_PROTO_VERSION",
    "MANIFEST_BASENAME",
    "_validate_component_versions",
    "build_pack_manifest",
    "iter_zip_file_members",
    "main",
    "write_pack_manifest",
]
