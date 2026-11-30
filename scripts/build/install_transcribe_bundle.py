#!/usr/bin/env python3
"""Stage the pinned transcribe.cpp native bundle and remove the dev marker.

Called by ``fetch_transcribe_cpp_win64.sh`` after the archive passed the
size + SHA-256 gates. Keeping the staging logic in Python makes the
no-placeholder contract testable without network access.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

STUB_MARKER = b"STUB_NOT_FOR_RELEASE"
STUB_FILENAME = "STUB.txt"


class BundleInstallError(RuntimeError):
    """The downloaded bundle cannot be staged as a release resource."""


def install_bundle(manifest_path: Path, work: Path, install_dir: Path) -> list[str]:
    """Copy every pinned file into *install_dir*, removing any dev stub."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    names = list(manifest["install_names"])
    install_dir.mkdir(parents=True, exist_ok=True)

    sources: dict[str, Path] = {}
    for name in names:
        matches = [path for path in work.rglob(name) if path.is_file()]
        if not matches:
            raise BundleInstallError(f"Native bundle is missing expected file: {name}")
        sources[name] = matches[0]
    contracts = list(work.rglob("contract.json"))
    if not contracts:
        raise BundleInstallError("Native bundle is missing contract.json")
    sources["contract.json"] = contracts[0]

    staged: list[str] = []
    for name, source in sources.items():
        if STUB_MARKER in source.read_bytes():
            raise BundleInstallError(f"stub marker {STUB_MARKER.decode()} inside downloaded file: {name}")
        target = install_dir / name
        shutil.copy2(source, target)
        staged.append(name)

    # A clean checkout carries this marker so tauri-build finds the directory
    # resource. After a REAL download it must never be staged beside the DLLs.
    stub = install_dir / STUB_FILENAME
    if stub.is_file():
        stub.unlink()
    return staged


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("usage: install_transcribe_bundle.py <manifest> <work-dir> <install-dir>", file=sys.stderr)
        return 2
    try:
        staged = install_bundle(*(Path(arg) for arg in argv))
    except (OSError, ValueError, KeyError, BundleInstallError) as exc:
        print(f"transcribe.cpp bundle install failed: {exc}", file=sys.stderr)
        return 1
    print(f"staged {len(staged)} transcribe.cpp files (dev marker removed)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
