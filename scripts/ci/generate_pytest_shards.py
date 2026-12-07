#!/usr/bin/env python3
"""Build the committed Windows pytest shard lists.

Reads per-file timings (a ``{path: seconds}`` JSON map via ``--timings``,
or JUnit XML files via ``--junit``), discovers every test file under
``tests/``, and bin-packs the files into time-balanced shards with a
greedy longest-processing-time pass. Files sharing an ``xdist_group``
marker are packed as one supernode so a loadgroup never splits across
shards. Files with no timing get the median known timing.

Output is ``tests/shard-files-windows.json``; CI consumes the committed
file and never regenerates it, so shard membership only changes in a
deliberate regeneration PR.

Files absent from the timing source that define no collectable tests
(``__test__ = False`` shims, docstring-only markers) are recorded as
``zero_collect_files`` and excluded: no JUnit file could ever contain
them, so the completeness gate must not expect them.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import statistics
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

_GROUP_RE = re.compile(r"""xdist_group\(\s*["']([^"']+)["']\)""")
_REPO_ROOT = Path(__file__).resolve().parents[2]


def classname_to_file(classname: str, known_files: set[str]) -> str | None:
    """Map a JUnit classname to its test file by longest known prefix."""
    parts = classname.split(".") if classname else []
    for end in range(len(parts), 0, -1):
        candidate = "/".join(parts[:end]) + ".py"
        if candidate in known_files:
            return candidate
    return None


def discover_test_files(tests_root: Path) -> list[str]:
    """All pytest-collectable files under *tests_root*, repo-relative."""
    files: list[str] = []
    for path in sorted(tests_root.rglob("*.py")):
        if path.name.startswith("test_") or path.name.endswith("_test.py"):
            files.append(path.relative_to(tests_root.parent).as_posix())
    return files


def has_collectable_tests(path: Path) -> bool:
    """True when pytest could collect at least one test from *path*."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
    except (OSError, SyntaxError):
        return True
    for node in tree.body:
        if (
            isinstance(node, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == "__test__" for t in node.targets)
            and isinstance(node.value, ast.Constant)
            and node.value.value is False
        ):
            return False
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and any(
            alias.name.startswith("Test") for alias in node.names
        ):
            return True
        if isinstance(node, ast.Import) and any(
            alias.name.startswith("Test") for alias in node.names
        ):
            return True
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
            return True
        if (
            isinstance(node, ast.ClassDef)
            and node.name.startswith("Test")
            and any(
                isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) and child.name.startswith("test_")
                for child in ast.walk(node)
            )
        ):
            return True
    return False


def parse_xdist_groups(tests_root: Path, files: list[str]) -> dict[str, list[str]]:
    """Map each ``xdist_group`` name to the files declaring it."""
    groups: dict[str, list[str]] = {}
    for rel in files:
        text = (tests_root.parent / rel).read_text(encoding="utf-8", errors="ignore")
        for name in _GROUP_RE.findall(text):
            groups.setdefault(name, []).append(rel)
    return groups


def timings_from_junit(paths: list[Path], known_files: set[str]) -> tuple[dict[str, float], int]:
    """Sum per-file testcase ``time=`` seconds and count testcases."""
    timings: dict[str, float] = {}
    count = 0
    for path in paths:
        root = ET.parse(path).getroot()
        for case in root.iter("testcase"):
            count += 1
            rel = classname_to_file(case.get("classname") or "", known_files)
            if rel is None:
                continue
            timings[rel] = timings.get(rel, 0.0) + float(case.get("time") or 0.0)
    return timings, count


def bin_pack(
    files: list[str],
    timings: dict[str, float],
    groups: dict[str, list[str]],
    shard_count: int,
) -> tuple[list[list[str]], list[float]]:
    """Greedy LPT bin-pack; grouped files stay in one bin."""
    known = [timings[f] for f in files if f in timings]
    default = statistics.median(known) if known else 1.0
    grouped: set[str] = set()
    file_set = set(files)
    supernodes: list[list[str]] = []
    for members in groups.values():
        present = [f for f in members if f in file_set]
        if present:
            supernodes.append(sorted(present))
            grouped.update(present)
    supernodes.extend([[f] for f in files if f not in grouped])

    def cost(members: list[str]) -> float:
        return sum(timings.get(f, default) for f in members)

    supernodes.sort(key=lambda m: (-cost(m), m[0]))
    bins: list[list[str]] = [[] for _ in range(shard_count)]
    totals = [0.0] * shard_count
    for members in supernodes:
        idx = min(range(shard_count), key=lambda i: (totals[i], i))
        bins[idx].extend(members)
        totals[idx] += cost(members)
    return [sorted(b) for b in bins], totals


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timings", type=Path, help="JSON map of test file path to seconds")
    parser.add_argument("--junit", type=Path, action="append", default=[], help="JUnit XML to time from (repeatable)")
    parser.add_argument("--shards", type=int, default=3)
    parser.add_argument("--source-label", default="manual timings")
    parser.add_argument("--out", type=Path, default=_REPO_ROOT / "tests" / "shard-files-windows.json")
    args = parser.parse_args(argv)

    files = discover_test_files(_REPO_ROOT / "tests")
    file_set = set(files)
    timings: dict[str, float] = {}
    test_count: int | None = None
    if args.timings:
        timings.update({k: float(v) for k, v in json.loads(args.timings.read_text(encoding="utf-8")).items()})
    if args.junit:
        junit_timings, test_count = timings_from_junit(args.junit, file_set)
        timings.update(junit_timings)
    unknown = sorted(set(timings) - file_set)
    if unknown:
        print(f"warning: timings name {len(unknown)} unknown files (first: {unknown[0]})", file=sys.stderr)

    zero_collect = sorted(
        f for f in files if f not in timings and not has_collectable_tests(_REPO_ROOT / f)
    )
    files = [f for f in files if f not in set(zero_collect)]
    groups = parse_xdist_groups(_REPO_ROOT / "tests", files)
    shards, totals = bin_pack(files, timings, groups, args.shards)
    known = [timings[f] for f in files if f in timings]
    default = statistics.median(known) if known else 1.0
    data = {
        "version": 1,
        "source": args.source_label,
        "shards": shards,
        "expected_files": sorted(files),
        "zero_collect_files": zero_collect,
        "timings_seconds": {f: round(timings.get(f, default), 3) for f in files},
        "bin_totals_seconds": [round(t, 1) for t in totals],
        "expected_tests": test_count,
        "min_tests": int(test_count * 0.98) if test_count is not None else None,
    }
    args.out.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {args.out}: {len(files)} files, bin totals {data['bin_totals_seconds']}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
