#!/usr/bin/env python3
"""Write SHA-256SUMS for the published pack archive, manifest and file members."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from voice_typer.server._hashing import sha256_file


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
        entries = manifest["files"]
        if not isinstance(entries, list):
            raise ValueError("manifest files is not a list")
        rows = [
            (sha256_file(Path(args.zip)), Path(args.zip).name),
            (sha256_file(Path(args.manifest)), Path(args.manifest).name),
        ]
        rows.extend((entry["sha256"], entry["name"]) for entry in entries)
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text("".join(f"{digest}  {name}\n" for digest, name in rows), encoding="utf-8")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"wrote {output} ({len(rows)} entries)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
