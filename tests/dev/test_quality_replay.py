"""Dev quality harness: cache keys and production context seam checks."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "dev" / "quality_replay.py"
_spec = importlib.util.spec_from_file_location("quality_replay", SCRIPT)
assert _spec is not None and _spec.loader is not None
mod = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = mod
_spec.loader.exec_module(mod)


def test_context_is_capped_and_newest_end_kept() -> None:
    from voice_typer.server.translation.chunking import estimate_tokens
    from voice_typer.server.translation.service import _cap_chunk_context

    source = "word " * 400 + "TAIL."
    answer = "answer " * 400 + "END."
    capped_source, capped_answer = _cap_chunk_context(source, answer, cap_tokens=32)
    assert estimate_tokens(capped_source) + estimate_tokens(capped_answer) <= 40
    assert capped_source.endswith("TAIL.")
    assert capped_answer.endswith("END.")


def test_context_block_is_delimited_and_instructs_no_echo() -> None:
    from voice_typer.server.translation.service import _build_chunk_context_block

    block = _build_chunk_context_block("previous source", "previous answer")
    assert "Previous segment context" in block
    assert "do not translate or repeat" in block
    assert "previous source" in block and "previous answer" in block


def test_context_block_strips_protected_markers() -> None:
    from voice_typer.server.translation.service import _build_chunk_context_block

    block = _build_chunk_context_block("visit \u27e6VT0\u27e7 today", "translation \u27e6VT0\u27e7 here")
    assert "VT0" not in block


def test_echo_detector_flags_only_real_context_echo() -> None:
    from voice_typer.server.translation.service import _chunk_context_echoed

    source = "alpha beta gamma delta epsilon zeta"
    assert not _chunk_context_echoed("real answer", source, "prior answer")
    assert _chunk_context_echoed("real answer epsilon zeta", source, "prior answer")


def test_cache_key_separates_variants() -> None:
    from voice_typer.server.translation.service import _CHUNK_CONTEXT_PROMPT_VERSION

    first = mod._cache_key("Q0", "same chunk")
    second = mod._cache_key("Q1", "same chunk")
    assert first != second
    assert first[1] == second[1] == _CHUNK_CONTEXT_PROMPT_VERSION


def test_context_pair_modes() -> None:
    assert mod._context_pair("none", "src", "ans") == ("", "")
    assert mod._context_pair("source", "src", "ans") == ("src", "")
    assert mod._context_pair("translation", "src", "ans") == ("", "ans")
    assert mod._context_pair("both", "src", "ans") == ("src", "ans")


def test_step_three_probe_accepts_animation_wording() -> None:
    answer = "after the animation reaches step three, there is no space left"
    assert mod._probe_flag("step_three", answer) == "correct"


def test_item3_counts_recognises_fixed_and_broken_phrases() -> None:
    good = mod._item3_counts("using the plugin, a 2-by-2 grid, remove all the cards")
    bad = mod._item3_counts("English version, two different grids, moved aside")
    assert good == {"plugin": "correct", "grid": "correct", "remove": "correct"}
    assert bad == {"plugin": "error", "grid": "error", "remove": "error"}


def test_snapshot_plan_matches_100wpm() -> None:
    plan = mod._snapshot_plan("one two three four five six", 100, 1.0, 6.0)
    assert plan[0] == ("one two", 0.0)
    assert plan[2] == ("one two three four five six", 2.0)
    assert len(plan) == 3 + 8
    assert plan[-1][1] == 11.0


def test_item3_glossary_mode_runs_three_each_and_restores_glossary(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    source = tmp_path / "3-original.txt"
    source.write_text("source", encoding="utf-8")
    answer = "using the plugin, a 2-by-2 grid, remove all the cards"
    calls = {"b": 0, "p2": 0}

    def fake_b(config: object, text: str, target: str) -> tuple[str, str]:
        calls["b"] += 1
        return answer, "translated"

    def fake_virtual(*args: object, **kwargs: object) -> SimpleNamespace:
        calls["p2"] += 1
        return SimpleNamespace(
            text=answer,
            sources=["source"],
            chunk_tokens=[512],
            counters={"pre_stop_tokens": 42, "fallback": 0, "fail_reason": "none"},
            guard_hits=0,
        )

    monkeypatch.setattr(mod, "_REPORT_ROOT", tmp_path)
    monkeypatch.setattr(mod, "_b_run", fake_b)
    monkeypatch.setattr(mod, "_run_virtual", fake_virtual)

    service = SimpleNamespace(glossary="")
    report = mod._item3_glossary(
        SimpleNamespace(),
        service,
        [("3", source)],
        "en",
        wpm=100,
        snapshot_s=1.0,
        stability_s=6.0,
    )

    assert calls == {"b": 3, "p2": 3}
    assert service.glossary == ""
    assert "B_GLOSSARY_TOTAL correct=9 error=0 unclear=0" in report
    assert "P2_GLOSSARY_TOTAL correct=9 error=0 unclear=0" in report
    assert "P2_GLOSSARY_RUN run=2 chunks=1" in report
