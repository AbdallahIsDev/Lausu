"""Tests for the Windows pytest shard generator and verifier scripts."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_SCRIPTS = _ROOT / "scripts" / "ci"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, _SCRIPTS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


gen = _load("generate_pytest_shards")
ver = _load("verify_pytest_shards")


def _xml(tmp_path: Path, name: str, cases: list[tuple[str, float]]) -> Path:
    body = "".join(
        f'<testcase classname="{cn}" name="test_x" time="{t}"/>' for cn, t in cases
    )
    path = tmp_path / name
    path.write_text(
        f'<testsuites><testsuite name="pytest" tests="{len(cases)}">{body}</testsuite></testsuites>',
        encoding="utf-8",
    )
    return path


def _shard_data() -> dict:
    return {
        "shards": [["tests/test_a.py"], ["tests/test_b.py"]],
        "expected_files": ["tests/test_a.py", "tests/test_b.py"],
        "min_tests": 2,
    }


def test_has_collectable_tests(tmp_path: Path) -> None:
    plain = tmp_path / "test_plain.py"
    plain.write_text("def test_one():\n    pass\n", encoding="utf-8")
    assert gen.has_collectable_tests(plain)

    classy = tmp_path / "test_classy.py"
    classy.write_text("class TestThing:\n    def test_one(self):\n        pass\n", encoding="utf-8")
    assert gen.has_collectable_tests(classy)

    shim = tmp_path / "test_shim.py"
    shim.write_text("from tests.test_x import TestThing\n\n__test__ = False\n", encoding="utf-8")
    assert not gen.has_collectable_tests(shim)

    marker = tmp_path / "test_marker.py"
    marker.write_text('"""docstring only, no tests"""\n', encoding="utf-8")
    assert not gen.has_collectable_tests(marker)


def test_classname_strips_class_path() -> None:
    known = {"tests/test_a.py", "tests/sub/test_b.py"}
    assert gen.classname_to_file("tests.test_a.TestThing", known) == "tests/test_a.py"
    assert gen.classname_to_file("tests.sub.test_b.TestThing.Nested", known) == "tests/sub/test_b.py"
    assert gen.classname_to_file("tests.unknown.TestThing", known) is None
    assert gen.classname_to_file("", known) is None


def test_bin_pack_keeps_group_together_and_covers_all() -> None:
    files = ["tests/test_a.py", "tests/test_b.py", "tests/test_c.py", "tests/test_d.py"]
    timings = {f: 10.0 for f in files}
    groups = {"g1": ["tests/test_a.py", "tests/test_b.py"]}
    shards, totals = gen.bin_pack(files, timings, groups, 3)
    flat = [f for shard in shards for f in shard]
    assert sorted(flat) == files
    assert len(flat) == len(set(flat))
    owner = {f: i for i, shard in enumerate(shards) for f in shard}
    assert owner["tests/test_a.py"] == owner["tests/test_b.py"]
    assert max(totals) - min(totals) <= 10.0


def test_timings_from_junit_sums_by_file(tmp_path: Path) -> None:
    xml = _xml(
        tmp_path,
        "r.xml",
        [("tests.test_a.TestOne", 1.5), ("tests.test_a.TestTwo", 2.5), ("tests.test_b", 4.0)],
    )
    timings, count = gen.timings_from_junit([xml], {"tests/test_a.py", "tests/test_b.py"})
    assert timings == {"tests/test_a.py": 4.0, "tests/test_b.py": 4.0}
    assert count == 3


def test_verify_passes_on_complete_shards(tmp_path: Path) -> None:
    a = _xml(tmp_path, "shard-0.xml", [("tests.test_a.TestOne", 0.1)])
    b = _xml(tmp_path, "shard-1.xml", [("tests.test_b.TestOne", 0.1)])
    assert ver.verify_shards(_shard_data(), {0: a, 1: b}) == []


def test_verify_catches_removed_file(tmp_path: Path) -> None:
    a = _xml(tmp_path, "shard-0.xml", [("tests.test_a.TestOne", 0.1)])
    b = _xml(tmp_path, "shard-1.xml", [("tests.other.TestOne", 0.1)])
    errors = ver.verify_shards(_shard_data(), {0: a, 1: b})
    assert errors
    assert any("test_b.py" in e for e in errors)


def test_verify_catches_duplicate_file_across_shards(tmp_path: Path) -> None:
    both = [("tests.test_a.TestOne", 0.1), ("tests.test_b.TestOne", 0.1)]
    a = _xml(tmp_path, "shard-0.xml", both)
    b = _xml(tmp_path, "shard-1.xml", both)
    errors = ver.verify_shards(_shard_data(), {0: a, 1: b})
    assert any("both shard" in e for e in errors)


def test_verify_catches_count_below_floor(tmp_path: Path) -> None:
    data = _shard_data()
    data["min_tests"] = 99
    a = _xml(tmp_path, "shard-0.xml", [("tests.test_a.TestOne", 0.1)])
    b = _xml(tmp_path, "shard-1.xml", [("tests.test_b.TestOne", 0.1)])
    errors = ver.verify_shards(data, {0: a, 1: b})
    assert any("below floor" in e for e in errors)


def test_find_shard_artifacts_filters_python(tmp_path: Path) -> None:
    keep = tmp_path / "pytest-results-windows-2022-3.12-shard1" / "pytest-results.xml"
    keep.parent.mkdir(parents=True)
    keep.write_text("<testsuites/>", encoding="utf-8")
    drop = tmp_path / "pytest-results-windows-2022-3.11-shard1" / "pytest-results.xml"
    drop.parent.mkdir(parents=True)
    drop.write_text("<testsuites/>", encoding="utf-8")
    found = ver.find_shard_artifacts(tmp_path, "3.12")
    assert found == {1: keep}


def test_generator_main_writes_shard_file(tmp_path: Path, monkeypatch) -> None:
    tests_root = tmp_path / "tests"
    tests_root.mkdir()
    group_line = 'pytestmark = pytest.mark.xdist_' + 'group("g1")\n'
    (tests_root / "test_a.py").write_text("import pytest\n" + group_line, encoding="utf-8")
    (tests_root / "test_b.py").write_text("import pytest\n" + group_line, encoding="utf-8")
    (tests_root / "test_c.py").write_text("def test_c():\n    pass\n", encoding="utf-8")
    monkeypatch.setattr(gen, "_REPO_ROOT", tmp_path)
    timings = tmp_path / "timings.json"
    timings.write_text(
        json.dumps({"tests/test_a.py": 30.0, "tests/test_b.py": 30.0, "tests/test_c.py": 5.0}),
        encoding="utf-8",
    )
    out = tmp_path / "shards.json"
    assert gen.main(["--timings", str(timings), "--out", str(out), "--shards", "2"]) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["expected_files"] == ["tests/test_a.py", "tests/test_b.py", "tests/test_c.py"]
    owner = {f: i for i, shard in enumerate(data["shards"]) for f in shard}
    assert owner["tests/test_a.py"] == owner["tests/test_b.py"]
