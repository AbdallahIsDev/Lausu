#!/usr/bin/env python3
"""Fetch and stage the pinned llama.cpp Vulkan translation runtime.

Build-time only: the archive is downloaded from the immutable upstream GitHub
release asset named in ``scripts/llama-vulkan-win64.json``. Nothing is fetched
at application runtime. The upstream release-asset digest is supplied by the
workflow (read from the GitHub API) and must match the committed pin AND the
downloaded bytes; any mismatch is a hard failure.

    python scripts/build/fetch_llama_vulkan_win64.py --check-pin
    python scripts/build/fetch_llama_vulkan_win64.py --pin scripts/llama-vulkan-win64.json \
        --api-digest 'sha256:<digest>' --output-dir build/llama-runtime

For local dry runs, ``--archive`` reuses an already-present zip; it is still
size- and SHA-256-gated, and the API digest argument is still mandatory.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath, PureWindowsPath
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PIN = ROOT / "scripts" / "llama-vulkan-win64.json"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_EXPECTED_HOSTS = frozenset({"github.com", "objects.githubusercontent.com"})


class PinError(RuntimeError):
    """Raised when the pin, upstream digest or downloaded bytes disagree."""


def load_pin(path: Path = DEFAULT_PIN) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PinError(f"cannot read pin {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise PinError(f"pin {path} is not a JSON object")
    required = (
        "version",
        "release_tag",
        "asset_name",
        "download_url",
        "sha256",
        "archive_size_bytes",
        "required_names",
        "install_names",
        "install_dir",
    )
    missing = [key for key in required if key not in data]
    if missing:
        raise PinError(f"pin {path} missing keys: {', '.join(missing)}")
    sha = data["sha256"]
    if not isinstance(sha, str) or not SHA256_RE.fullmatch(sha.lower()):
        raise PinError(f"pin {path} has an invalid sha256")
    if not isinstance(data["archive_size_bytes"], int) or data["archive_size_bytes"] <= 0:
        raise PinError(f"pin {path} has an invalid archive_size_bytes")
    url = data["download_url"]
    if not isinstance(url, str) or urlparse(url).scheme != "https" or urlparse(url).hostname not in _EXPECTED_HOSTS:
        raise PinError(f"pin {path} download_url is not an allowlisted HTTPS GitHub URL")
    expected_url = f"https://github.com/ggml-org/llama.cpp/releases/download/{data['release_tag']}/{data['asset_name']}"
    if url != expected_url:
        raise PinError(f"pin {path} download_url does not match its immutable release tag/asset")
    for key in ("required_names", "install_names"):
        names = data[key]
        if not isinstance(names, list) or not names or not all(isinstance(n, str) and n for n in names):
            raise PinError(f"pin {path} {key} must be a non-empty list of names")
        if len(set(names)) != len(names):
            raise PinError(f"pin {path} {key} contains duplicates")
    if not set(data["required_names"]) <= set(data["install_names"]):
        raise PinError(f"pin {path} required_names must be a subset of install_names")
    if not isinstance(data["install_dir"], str) or not data["install_dir"]:
        raise PinError(f"pin {path} install_dir must be a non-empty relative directory")
    if not _safe_member_name(data["install_dir"]):
        raise PinError(f"pin {path} install_dir is not a safe relative directory")
    return data


def normalize_api_digest(value: str) -> str:
    digest = value.strip().lower()
    if digest.startswith("sha256:"):
        digest = digest.split(":", 1)[1]
    if not SHA256_RE.fullmatch(digest):
        raise PinError(f"upstream release-asset digest is not a SHA-256 value: {value!r}")
    return digest


def check_api_digest(pin: dict, api_digest: str) -> str:
    """Fail closed unless the GitHub API digest equals the committed pin."""
    actual = normalize_api_digest(api_digest)
    pinned = pin["sha256"].lower()
    if not hmac.compare_digest(actual, pinned):
        raise PinError(
            f"upstream release-asset digest mismatch: api={actual} pin={pinned}; refusing to stage an unpinned runtime"
        )
    return actual


def _safe_member_name(name: str) -> bool:
    """Reject traversal/absolute names under BOTH host path rule sets."""
    if not name or "\\" in name:
        return False
    for parser in (PurePosixPath, PureWindowsPath):
        path = parser(name)
        if path.is_absolute() or path.drive or ".." in path.parts:
            return False
    return True


def _archive_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        while chunk := handle.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def _verify_archive(pin: dict, archive: Path) -> None:
    size = archive.stat().st_size
    expected_size = pin["archive_size_bytes"]
    if size != expected_size:
        raise PinError(f"archive size mismatch: got {size}, pinned {expected_size}")
    actual = _archive_sha256(archive)
    if not hmac.compare_digest(actual, pin["sha256"].lower()):
        raise PinError(f"archive SHA-256 mismatch: got {actual}, pinned {pin['sha256']}")


def stage_runtime(pin: dict, archive: Path, output_dir: Path) -> list[str]:
    """Extract only allowlisted flat names into *output_dir*."""
    allow = set(pin["install_names"])
    required = set(pin["required_names"])
    cpu_variants = [name for name in pin["install_names"] if name.startswith("ggml-cpu-")]
    staged: list[str] = []
    target_dir = Path(output_dir) / pin["install_dir"]
    target_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as zf:
        members = [info for info in zf.infolist() if not info.is_dir()]
        by_name = {info.filename: info for info in members}
        for info in members:
            if not _safe_member_name(info.filename):
                raise PinError(f"unsafe archive member {info.filename!r}")
        missing = sorted(required - set(by_name))
        if missing:
            raise PinError(f"pinned runtime files absent from archive: {', '.join(missing)}")
        found_cpu = [name for name in cpu_variants if name in by_name]
        if len(found_cpu) < int(pin.get("min_cpu_variants", 1)):
            raise PinError("no pinned ggml-cpu-* backend found in the upstream archive")
        for name in pin["install_names"]:
            info = by_name.get(name)
            if info is None:
                continue  # optional variant / tool absent from this upstream build
            if name not in allow:
                raise PinError(f"refusing to stage non-allowlisted member {name!r}")
            target = target_dir / name
            with zf.open(info) as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            staged.append(name)
    if not set(staged) >= required:
        raise PinError("staged runtime is missing required files")
    return staged


def _download(pin: dict, destination: Path) -> None:
    import urllib.request

    req = urllib.request.Request(pin["download_url"], headers={"User-Agent": "lausu-runtime-packer"})
    with urllib.request.urlopen(req, timeout=300) as response, destination.open("wb") as out:
        shutil.copyfileobj(response, out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pin", type=Path, default=DEFAULT_PIN)
    parser.add_argument(
        "--api-digest",
        default=None,
        help="Digest string from the GitHub release-asset API ('sha256:<hex>' or bare hex). Required to stage.",
    )
    parser.add_argument("--archive", type=Path, default=None, help="Local zip for offline dry runs; still hash-gated")
    parser.add_argument("--output-dir", type=Path, default=None)
    parser.add_argument("--check-pin", action="store_true", help="Offline: validate the pin only, fetch nothing")
    args = parser.parse_args(argv)

    try:
        pin = load_pin(args.pin)
        if args.check_pin:
            print(f"llama.cpp pin OK: {pin['asset_name']} {pin['sha256']} ({pin['archive_size_bytes']} bytes)")
            return 0
        if not args.api_digest:
            raise PinError("--api-digest is required (the workflow reads it from the GitHub release-asset API)")
        if args.output_dir is None:
            raise PinError("--output-dir is required")
        digest = check_api_digest(pin, args.api_digest)
        with tempfile.TemporaryDirectory(prefix="lausu-llama-") as tmp:
            archive = args.archive
            if archive is None:
                archive = Path(tmp) / pin["asset_name"]
                _download(pin, archive)
            archive = Path(archive)
            if not archive.is_file():
                raise PinError(f"archive not found: {archive}")
            _verify_archive(pin, archive)
            staged = stage_runtime(pin, archive, Path(args.output_dir))
    except (PinError, OSError, zipfile.BadZipFile) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"staged {len(staged)} pinned llama.cpp files into {args.output_dir} (api digest verified: {digest})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "PinError",
    "check_api_digest",
    "load_pin",
    "normalize_api_digest",
    "stage_runtime",
    "_safe_member_name",
]
