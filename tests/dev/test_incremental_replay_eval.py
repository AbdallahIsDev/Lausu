"""Dev-only replay tool: synthetic fixtures, fakes at the service boundary."""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from types import SimpleNamespace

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

    def chunk(text, cancel_event):
        assert hasattr(cancel_event, "is_set")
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


def test_run_c_default_chunk_uses_the_engine_contract(monkeypatch) -> None:
    """Regression: the 13d replay passed cancel_event as the target code."""
    from voice_typer.server.translation import service as svc

    seen: list[object] = []

    def fake_complete(self, prompt, *, cancel_event=None, metrics, group):
        seen.append(cancel_event)
        return "C:stable answer"

    def fresh_service(_config: object) -> object:
        # No runtime in pytest's redirected config dir. The HTTP/process
        # boundary is _complete, which is faked below; translate_chunk and the
        # group/plausibility path stay real.
        import threading

        service = object.__new__(svc.TranslationService)
        service.glossary = ""
        service._metrics_lock = threading.Lock()
        return service

    monkeypatch.setattr(svc.TranslationService, "_complete", fake_complete)
    monkeypatch.setattr(svc, "get_service", fresh_service)

    result = mod.run_c(LONG + "Another stable sentence.", None, "en", "ar", stability_s=0.0)

    assert seen
    assert all(hasattr(event, "is_set") for event in seen)
    assert result.chunks >= 1 and result.reused >= 1
    assert result.fail_reason == "none"
    assert result.fail_chunk == 0


def test_run_c_app_paces_with_the_real_clock_without_injected_time(monkeypatch) -> None:
    """13f: measured replay must use real time at speed 1.0."""
    from voice_typer.server.translation import incremental_session as sess, service as svc

    seen: list[str] = []

    class FakeEngine:
        def observe(self, text: str, now: float | None = None) -> None:
            assert now is None, "run_c_app must not inject replay timestamps"
            seen.append(text)

        def counters(self):
            return SimpleNamespace(
                chunks=0,
                reused=0,
                translated_at_stop=0,
                pre_stop_tokens=0,
                queued_tokens=0,
                stop_wait_s=0.0,
                fallback="none",
                fail_reason="none",
                fail_chunk=0,
                queued=0,
                completed_tokens=0,
                reused_tokens=0,
                discarded=0,
                discarded_tokens=0,
                discard_reasons={},
                queued_at_stop=0,
                inflight_at_stop=0,
                finish_times=[],
            )

    def fake_start(app):
        app._incremental_translation = FakeEngine()
        return app._incremental_translation

    monkeypatch.setattr(sess, "start_for_dictation", fake_start)
    monkeypatch.setattr(sess, "finish_for_dictation", lambda app, text: None)
    monkeypatch.setattr(svc, "translate_text", lambda *_a, **_k: "T:done")
    monkeypatch.setattr(svc, "notify_translation_failure", lambda *_a, **_k: None)

    from voice_typer.server.translation import lifecycle

    monkeypatch.setattr(lifecycle, "is_applicable", lambda _cfg: True)
    monkeypatch.setattr(lifecycle, "ensure_translation_loaded", lambda *_a, **_k: True)

    config = SimpleNamespace(
        translation_enabled=True,
        translation_target_language="en",
        language="ar",
        translation_gpu_enabled=True,
        translation_glossary="",
        translation_model="test",
        incremental_translation_enabled=True,
    )
    result = mod.run_c_app(
        "One sentence. Two sentence.",
        config,
        "en",
        "ar",
        wpm=100,
        snapshot_s=0.02,
        stability_s=0.1,
        speed=50.0,
    )
    assert seen and result.text == "T:done"
    assert result.replay_seconds > 0.0


def test_compare_and_estimate() -> None:
    changed, seams = mod.compare("One. Two. Three.", "One. Changed. Three.", reused=2)
    assert changed == 1 and seams == [1]
    assert mod.estimated_delivery(4.1) == pytest.approx(5.75)


def test_main_writes_report_through_the_real_entry(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "1-original.txt").write_text(LONG, encoding="utf-8")
    (tmp_path / "1-final.txt").write_text("stored", encoding="utf-8")
    monkeypatch.setattr(mod, "evaluate", lambda root, **kw: "REPORT-BODY")
    assert mod.main(["--root", str(tmp_path)]) == 0
    assert (tmp_path / "report.md").read_text(encoding="utf-8") == "REPORT-BODY"


def test_failed_replay_exits_three_with_a_loud_banner(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    (tmp_path / "1-original.txt").write_text(LONG, encoding="utf-8")
    (tmp_path / "1-final.txt").write_text("stored", encoding="utf-8")

    def failing_evaluate(root, **kwargs):
        mod._LAST_INVALID = [
            "item 1: fallback=failed fail_reason=contract fail_chunk=1 reused=0"
        ]
        return "REPORT-BODY"

    monkeypatch.setattr(mod, "evaluate", failing_evaluate)
    monkeypatch.setattr(mod, "_own_temp_dir", lambda: tmp_path)
    monkeypatch.setattr(mod, "_cleanup", lambda own: [])

    assert mod.main(["--root", str(tmp_path)]) == 3
    out = capsys.readouterr().out
    assert "FAILED: incremental replay" in out
    assert "fail_reason=contract" in out


def test_input_reading_is_bom_tolerant(tmp_path: Path) -> None:
    path = tmp_path / "1-original.txt"
    path.write_bytes(b"\xef\xbb\xbf" + b"hello")
    assert mod._read_input(path) == "hello"


def test_bad_encoding_fails_with_one_clear_line(tmp_path: Path) -> None:
    path = tmp_path / "1-original.txt"
    path.write_bytes(b"\xff\xfe")
    with pytest.raises(ValueError) as exc:
        mod._read_input(path)
    line = str(exc.value)
    assert line.startswith("BAD_ENCODING: 1-original.txt")
    assert "\n" not in line


def test_own_temp_dir_redirects_config_and_temp(tmp_path: Path, monkeypatch) -> None:
    from voice_typer.server import _paths

    monkeypatch.setattr(mod, "_ORIGINAL_CONFIG_DIR", None)
    build = tmp_path / "lausu-build"
    monkeypatch.setattr(mod, "_TEMP_ROOT", build)
    root = mod._own_temp_dir()
    assert root.parent == build
    for name in ("TMPDIR", "TEMP", "TMP", "VOICE_TYPER_CONFIG_DIR"):
        assert os.environ[name] == str(root)
    assert os.environ["HF_HUB_OFFLINE"] == "1"
    assert Path(_paths.config_dir()) == root
    monkeypatch.setattr(mod, "_remaining_pids", lambda: [])
    mod._cleanup(root)


def test_cleanup_stops_only_owned_service_and_removes_own_dir(tmp_path: Path, monkeypatch) -> None:
    from voice_typer.server.translation import service as svc

    own = tmp_path / "replay-eval-own"
    own.mkdir()
    stopped: list[bool] = []
    monkeypatch.setattr(svc, "shutdown", lambda: stopped.append(True))
    monkeypatch.setattr(mod, "_ORIGINAL_CONFIG_DIR", lambda: tmp_path)
    monkeypatch.setattr(mod, "_remaining_pids", lambda: ["llama-server.exe:4242"])

    assert mod._cleanup(own) == ["llama-server.exe:4242"]
    assert stopped == [True]
    assert mod._ORIGINAL_CONFIG_DIR is None
    assert not own.exists()


def test_remaining_pids_parses_tasklist_without_command_lines(monkeypatch) -> None:
    result = SimpleNamespace(stdout="llama-server.exe      42  Console      1  1,234 K\r\n", stderr="")
    monkeypatch.setattr(mod.subprocess, "run", lambda *_a, **_k: result)
    assert mod._remaining_pids(("llama-server.exe",)) == ["llama-server.exe:42"]
