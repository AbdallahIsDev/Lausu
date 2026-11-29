#!/usr/bin/env python3
"""Assemble a runtime-pack zip from a REAL frozen worker + staged runtime.

The zip layout is the contract the downloader installs verbatim:

    lausu-worker-<triple>.exe
    translation/vulkan/<pinned file names>   (Windows x64 pack)
    translation/cpu/<pinned file names>      (Windows x64 pack)
    THIRD_PARTY_NOTICES.md

A generator stub is never a worker: this script fails closed on the stub
marker, a missing MZ header, or a suspiciously small exe. The archive and the
per-file hashes are generated later by scripts/release/build_pack_manifest.py.
"""

from __future__ import annotations

import argparse
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts._bare_import import service_submodule  # noqa: E402
from scripts.build.fetch_llama_vulkan_win64 import PinError, _safe_member_name, load_pin  # noqa: E402

# Runs on the CI's bare interpreter (no app dependencies): reach the pack's
# dependency-free core leaf without the service facade (numpy/sounddevice...).
pack_core = service_submodule("offline_pack").core

WORKER_STUB_MARKERS = (b"STUB: not a real sidecar", b"STUB_NOT_FOR_RELEASE")
MIN_REAL_WORKER_BYTES = 1024 * 1024
NOTICES_NAME = "THIRD_PARTY_NOTICES.md"
LLAMA_PINS = (
    ROOT / "scripts" / "llama-vulkan-win64.json",
    ROOT / "scripts" / "llama-cpu-win64.json",
)


class AssemblyError(RuntimeError):
    """Raised when a pack input is missing, stub-shaped or oversized."""


def is_stub_worker(path: Path) -> bool:
    """True for a generator placeholder, never for a real PE onefile."""
    with Path(path).open("rb") as handle:
        head = handle.read(8192)
    return any(marker in head for marker in WORKER_STUB_MARKERS)


def validate_worker(path: Path, target: str) -> None:
    worker = Path(path)
    if not worker.is_file():
        raise AssemblyError(f"worker exe not found: {worker}")
    expected = f"lausu-worker-{target}.exe" if target.startswith("x86_64-pc-windows") else f"lausu-worker-{target}"
    if worker.name != expected:
        raise AssemblyError(f"worker name {worker.name!r} does not match expected {expected!r}")
    if is_stub_worker(worker):
        raise AssemblyError(f"refusing to pack a stub worker exe: {worker}")
    with worker.open("rb") as handle:
        magic = handle.read(4)
    if target.startswith("x86_64-pc-windows") or target.startswith("aarch64-pc-windows"):
        if not magic.startswith(b"MZ"):
            raise AssemblyError(f"worker exe has no PE/MZ header: {worker}")
    elif magic[:4] not in (b"\x7fELF", b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe"):
        raise AssemblyError(f"worker binary has no ELF/Mach-O header: {worker}")
    if worker.stat().st_size < MIN_REAL_WORKER_BYTES:
        raise AssemblyError(f"worker exe is too small to be a frozen build: {worker}")


def collect_members(
    worker: Path,
    target: str,
    llama_dir: Path | None,
    notices: Path,
) -> list[tuple[Path, str]]:
    members: list[tuple[Path, str]] = []
    validate_worker(worker, target)
    members.append((Path(worker), worker.name))

    if llama_dir is not None:
        for pin_path in LLAMA_PINS:
            pin = load_pin(pin_path)
            required = set(pin["required_names"])
            for name in pin["install_names"]:
                candidate = Path(llama_dir) / pin["install_dir"] / name
                if name in required and not candidate.is_file():
                    raise AssemblyError(f"required llama.cpp runtime file missing: {candidate}")
                if candidate.is_file():
                    arcname = f"{pin['install_dir']}/{name}"
                    if not _safe_member_name(arcname):
                        raise AssemblyError(f"unsafe pack member name: {arcname!r}")
                    members.append((candidate, arcname))

    notices = Path(notices)
    if not notices.is_file():
        raise AssemblyError(f"third-party notices missing: {notices}")
    members.append((notices, NOTICES_NAME))
    return members


def write_pack(members: list[tuple[Path, str]], output: Path) -> dict:
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    unpacked = sum(path.stat().st_size for path, _ in members)
    if unpacked > pack_core.OFFLINE_PACK_UNPACKED_MB * 1024 * 1024:
        raise AssemblyError(f"unpacked pack {unpacked} bytes exceeds {pack_core.OFFLINE_PACK_UNPACKED_MB} MB budget")
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as zf:
        for path, arcname in members:
            zf.write(path, arcname=arcname)
    compressed = output.stat().st_size
    if compressed > pack_core.OFFLINE_PACK_COMPRESSED_MB * 1024 * 1024:
        raise AssemblyError(
            f"compressed pack {compressed} bytes exceeds {pack_core.OFFLINE_PACK_COMPRESSED_MB} MB budget"
        )
    return {
        "path": str(output),
        "members": len(members),
        "unpacked_bytes": unpacked,
        "compressed_bytes": compressed,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", type=Path, required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--llama-dir", type=Path, default=None)
    parser.add_argument("--notices", type=Path, default=ROOT / "docs" / "THIRD_PARTY_NOTICES.md")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        members = collect_members(args.worker, args.target, args.llama_dir, args.notices)
        result = write_pack(members, args.output)
    except (AssemblyError, PinError, OSError, zipfile.BadZipFile) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(
        f"wrote {result['path']}: {result['members']} files, "
        f"{result['compressed_bytes']} bytes compressed, "
        f"{result['unpacked_bytes']} bytes unpacked"
    )
    for _, arcname in members:
        print(f"  {arcname}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = ["AssemblyError", "collect_members", "is_stub_worker", "validate_worker", "write_pack"]
