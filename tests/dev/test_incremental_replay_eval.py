"""Dev-only replay tool: synthetic fixtures, fakes at the service boundary."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "dev" / "incremental_replay_eval.py"
_spec = importlib.util.spec_from_file_location("incremental_replay_eval", SCRIPT)
assert _spec is not None and _spec.loader is not None
mod = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = mod
_spec.loader.exec_module(mod)

LONG = ("alpha beta gamma delta " * 45).strip() + ". "


def test_missing_folder_writes_nothing(tmp_path: Path, capsys) -> None:
    missing = tmp_path / "absent"
    assert mod.main(["--root", str(missing)]) == 2
    assert "NO INPUTS" in capsys.readouterr().out
    assert not (tmp_path / "report.md").exists()


def test_empty_folder_writes_nothing(tmp_path: Path, capsys) -> None:
    assert mod.main(["--root", str(tmp_path)]) == 2
    assert "NO INPUTS" in capsys.readouterr().out


def test_discover_requires_both_members(tmp_path: Path) -> None:
    (tmp_path / "1-original.txt").write_text(LONG, encoding="utf-8")
    assert mod.discover(tmp_path) == []
    (tmp_path / "1-final.txt").write_text("x", encoding="utf-8")
    assert [item for item, _a, _b in mod.discover(tmp_path)] == ["1"]


def test_run_b_uses_the_explicit_outcome() -> None:
    calls: list[str] = []

    def fake(text, config, target, spoken):
        calls.append(text)
        return "R:" + text.strip(), "translated"

    result = mod.run_b(LONG, None, "en", "ar", translate=fake)
    assert result.text == "R:" + LONG.strip()
    assert result.calls == 1 and result.seconds >= 0.0
    assert calls == [LONG]


def test_run_c_reuses_a_stable_prefix_and_times_stop_only() -> None:
    chunk_calls: list[str] = []
    tail_calls: list[str] = []

    def chunk(text, target):
        chunk_calls.append(text)
        return "C:" + text.strip()

    def tail(text, config, target, spoken):
        tail_calls.append(text)
        return "T:" + text.strip(), "translated"

    result = mod.run_c(
        LONG + "New tail sentence",
        None,
        "en",
        "ar",
        snapshot_s=1.0,
        stability_s=6.0,
        chunk_fn=chunk,
        tail_fn=tail,
    )
    assert chunk_calls and chunk_calls[0].startswith("alpha")
    assert tail_calls == ["New tail sentence"]
    assert result.chunks >= 1 and result.reused >= 1
    assert result.translated_at_stop == 0
    assert result.seconds >= 0.0
    assert result.text.startswith("C:alpha")


def test_compare_and_estimate() -> None:
    changed, seams = mod.compare("One. Two. Three.", "One. Changed. Three.")
    assert changed == 1 and seams == [1]
    assert mod.estimated_delivery(4.1) == pytest.approx(5.75)


def test_main_writes_report_through_the_real_entry(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "1-original.txt").write_text(LONG, encoding="utf-8")
    (tmp_path / "1-final.txt").write_text("stored", encoding="utf-8")
    monkeypatch.setattr(mod, "evaluate", lambda root, **kw: "REPORT-BODY")
    assert mod.main(["--root", str(tmp_path)]) == 0
    assert (tmp_path / "report.md").read_text(encoding="utf-8") == "REPORT-BODY"
