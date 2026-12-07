#!/usr/bin/env python3
"""Prove the Windows pytest shards ran the whole suite, exactly once.

Two gates over the shard JUnit artifacts:

1. Files: each shard's files match its committed list in
   ``tests/shard-files-windows.json``, shards are pairwise disjoint,
   and their union equals the expected file list.
2. Count: the summed testcase count reaches the committed
   ``min_tests`` floor (98% of the timing-source run, tolerating
   platform collection variance).

Test failures inside a shard do not fail this script; the shard leg
itself already reports them. This script only answers "did every
expected file run, once?". Classnames that map to no file (classes
created dynamically, or defined in a module since renamed) are
tolerated: a genuinely missing file still fails the file gate because
none of its cases map to it.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

_SHARD_RE = re.compile(r"shard[-_]?(\d+)")


def classname_to_file(classname: str, known_files: set[str]) -> str | None:
    """Map a JUnit classname to its test file by longest known prefix."""
    parts = classname.split(".") if classname else []
    for end in range(len(parts), 0, -1):
        candidate = "/".join(parts[:end]) + ".py"
        if candidate in known_files:
            return candidate
    return None


def _read_shard_xml(path: Path, known_files: set[str]) -> tuple[set[str], int, list[str]]:
    """Return (files present, testcase count, unmapped classnames)."""
    present: set[str] = set()
    unmapped: list[str] = []
    count = 0
    root = ET.parse(path).getroot()
    for case in root.iter("testcase"):
        count += 1
        classname = case.get("classname") or ""
        rel = classname_to_file(classname, known_files)
        if rel is None:
            unmapped.append(classname)
        else:
            present.add(rel)
    return present, count, sorted(set(unmapped))


def verify_shards(shard_data: dict, junit_by_shard: dict[int, Path]) -> list[str]:
    """Return a list of gate failures; empty means both gates passed."""
    errors: list[str] = []
    shards: list[list[str]] = shard_data["shards"]
    expected_files: set[str] = set(shard_data["expected_files"])
    present_by_shard: dict[int, set[str]] = {}
    total_tests = 0
    for idx, expected in enumerate(shards):
        xml_path = junit_by_shard.get(idx)
        if xml_path is None:
            errors.append(f"shard {idx}: no JUnit artifact found")
            continue
        try:
            present, count, _unmapped = _read_shard_xml(xml_path, expected_files)
        except (ET.ParseError, OSError) as exc:
            errors.append(f"shard {idx}: cannot parse {xml_path}: {exc}")
            continue
        present_by_shard[idx] = present
        total_tests += count
        missing = sorted(set(expected) - present)
        extra = sorted(present - set(expected))
        if missing:
            errors.append(f"shard {idx}: {len(missing)} expected files absent (first: {missing[0]})")
        if extra:
            errors.append(f"shard {idx}: {len(extra)} unexpected files (first: {extra[0]})")

    seen: dict[str, int] = {}
    for idx, present in present_by_shard.items():
        for rel in present:
            if rel in seen:
                errors.append(f"file in both shard {seen[rel]} and shard {idx}: {rel}")
            seen[rel] = idx
    union = set().union(*present_by_shard.values()) if present_by_shard else set()
    if union != expected_files:
        errors.append(
            f"union mismatch: ran {len(union)} files, expected {len(expected_files)} "
            f"(missing={len(expected_files - union)}, extra={len(union - expected_files)})"
        )

    min_tests = shard_data.get("min_tests")
    if min_tests is not None and total_tests < min_tests:
        errors.append(f"test count {total_tests} below floor {min_tests}")
    return errors


def find_shard_artifacts(junit_dir: Path, expect_python: str | None) -> dict[int, Path]:
    """Map shard index to its JUnit XML under *junit_dir* (recursive)."""
    found: dict[int, Path] = {}
    for path in sorted(junit_dir.rglob("*.xml")):
        text_path = path.as_posix()
        matches = _SHARD_RE.findall(text_path)
        if not matches:
            continue
        if expect_python is not None and expect_python not in text_path:
            continue
        found.setdefault(int(matches[-1]), path)
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shard-file", type=Path, default=Path("tests/shard-files-windows.json"))
    parser.add_argument("--junit-dir", type=Path, required=True)
    parser.add_argument("--expect-python", default=None, help="only artifacts whose path contains this version")
    args = parser.parse_args(argv)

    shard_data = json.loads(args.shard_file.read_text(encoding="utf-8"))
    junit_by_shard = find_shard_artifacts(args.junit_dir, args.expect_python)
    errors = verify_shards(shard_data, junit_by_shard)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    total = sum(len(s) for s in shard_data["shards"])
    print(f"OK: {len(shard_data['shards'])} shards cover {total} files exactly once")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
