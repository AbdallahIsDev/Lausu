#!/usr/bin/env python3
"""Write the installer's pack-compatibility metadata from a real manifest.

The emitted file travels with the Windows installer and is compared against
the published pack manifest by check_pack_compatibility.py and by the bundle
gate. It is a derived copy: the manifest is the only authority.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Runs on the CI's bare interpreter (no app dependencies): the pack service
# leaf is dependency-free, its facade parent is not.
from scripts._bare_import import service_submodule  # noqa: E402
from voice_typer.server.ipc.protocol_version import PROTOCOL_VERSION  # noqa: E402

offline_pack = service_submodule("offline_pack")

SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")


def build_metadata(manifest_bytes: bytes, app_version: str) -> dict:
    if not SEMVER_RE.fullmatch(app_version):
        raise ValueError(f"app version must be X.Y.Z, got {app_version!r}")
    data = json.loads(manifest_bytes.decode("utf-8"))
    manifest = offline_pack.validate_offline_pack_manifest_dict(data, source="<pack-manifest.json>")
    if manifest is None:
        raise ValueError("published pack manifest failed the app's own validator")
    verdict = offline_pack.check_pack_compatibility(
        manifest,
        app_version,
        host_min_proto_version=PROTOCOL_VERSION,
        host_proto_version=PROTOCOL_VERSION,
    )
    if not verdict["compatible"]:
        raise ValueError(f"app {app_version} is not compatible with this pack: {verdict['reason']}")
    plain: dict = dict(manifest)
    components = plain.get("components") or {}
    return {
        "app_version": app_version,
        "pack_version": manifest["version"],
        "min_proto_version": manifest["min_proto_version"],
        "app_compatibility": plain.get("app_compatibility", {}),
        "components": {
            name: {"version": value["version"], "files": value["files"]}
            for name, value in components.items()
            if isinstance(value, dict)
        },
        "worker_protocol_version": plain.get("worker_protocol_version", manifest["min_proto_version"]),
        "contract_version": plain.get("contract_version", 0),
        "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--app-version", required=True, help="App version being built (X.Y.Z)")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        metadata = build_metadata(Path(args.manifest).read_bytes(), args.app_version)
    except (OSError, ValueError, json.JSONDecodeError, TypeError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {output} (pack={metadata['pack_version']} app={metadata['app_version']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = ["build_metadata"]
