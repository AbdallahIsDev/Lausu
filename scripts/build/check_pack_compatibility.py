#!/usr/bin/env python3
"""Fail closed when installer and pack compatibility metadata disagree.

Used by the Windows build workflow before the installer is produced and again
by scripts/verify_windows_bundle.py after the build. The manifest is the
authority; the installer metadata is a derived copy of it. Version-window
semantics come from the app's own check_pack_compatibility, never a copy.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Runs on the CI's bare interpreter (no app dependencies): the pack service
# leaf is dependency-free, its facade parent is not.
from scripts._bare_import import service_submodule  # noqa: E402
from voice_typer.server.ipc.protocol_version import PROTOCOL_VERSION  # noqa: E402

offline_pack = service_submodule("offline_pack")

REQUIRED_METADATA_KEYS = (
    "app_version",
    "pack_version",
    "min_proto_version",
    "app_compatibility",
    "components",
    "worker_protocol_version",
    "contract_version",
    "manifest_sha256",
)


def compare_manifest_to_metadata(manifest_bytes: bytes, metadata: Any) -> list[str]:
    """Return every mismatch; empty list means the pair is consistent."""
    data = json.loads(manifest_bytes.decode("utf-8"))
    manifest = offline_pack.validate_offline_pack_manifest_dict(data, source="<published pack-manifest.json>")
    if manifest is None:
        return ["published pack manifest failed the app's own validator"]
    if not isinstance(metadata, dict):
        return ["installer pack-compatibility metadata is not a JSON object"]
    missing = [key for key in REQUIRED_METADATA_KEYS if key not in metadata]
    if missing:
        return [f"installer metadata missing keys: {', '.join(missing)}"]

    plain: dict = dict(manifest)
    problems: list[str] = []
    if metadata["pack_version"] != manifest["version"]:
        problems.append(
            f"pack_version mismatch: installer={metadata['pack_version']!r} manifest={manifest['version']!r}"
        )
    if metadata["min_proto_version"] != manifest["min_proto_version"]:
        problems.append(
            f"min_proto_version mismatch: installer={metadata['min_proto_version']!r} "
            f"manifest={manifest['min_proto_version']!r}"
        )
    expected_sha = hashlib.sha256(manifest_bytes).hexdigest()
    actual_sha = str(metadata["manifest_sha256"]).lower()
    if not hmac.compare_digest(actual_sha, expected_sha):
        problems.append(f"manifest_sha256 mismatch: installer={actual_sha} actual={expected_sha}")

    for key in ("app_compatibility", "worker_protocol_version", "contract_version"):
        if metadata[key] != plain.get(key, 0 if key != "app_compatibility" else {}):
            problems.append(f"{key} mismatch: installer={metadata[key]!r} manifest={plain.get(key)!r}")
    declared_components = plain.get("components") or {}
    for name, component in declared_components.items():
        recorded = (metadata["components"] or {}).get(name) if isinstance(metadata["components"], dict) else None
        expected = {"version": component["version"], "files": component["files"]}
        if recorded != expected:
            problems.append(f"component {name!r} mismatch: installer={recorded!r} manifest={expected!r}")

    verdict = offline_pack.check_pack_compatibility(
        manifest,
        str(metadata["app_version"]),
        host_min_proto_version=PROTOCOL_VERSION,
        host_proto_version=PROTOCOL_VERSION,
    )
    if not verdict["compatible"]:
        problems.append(f"app {metadata['app_version']} incompatible with published pack: {verdict['reason']}")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        manifest_bytes = Path(args.manifest).read_bytes()
        metadata = json.loads(Path(args.metadata).read_text(encoding="utf-8"))
        problems = compare_manifest_to_metadata(manifest_bytes, metadata)
    except (OSError, ValueError, json.JSONDecodeError, TypeError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if problems:
        for problem in problems:
            print(f"error: {problem}", file=sys.stderr)
        return 1
    print(f"pack compatibility OK: app={metadata['app_version']} pack={metadata['pack_version']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = ["compare_manifest_to_metadata", "main"]
