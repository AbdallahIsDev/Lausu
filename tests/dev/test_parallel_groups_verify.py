"""Dev-only verification harness: argv rewrite and startup-number parsing."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "dev" / "parallel_groups_verify.py"
_spec = importlib.util.spec_from_file_location("parallel_groups_verify", SCRIPT)
assert _spec is not None and _spec.loader is not None
mod = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = mod
_spec.loader.exec_module(mod)

NEW_ARGV = [
    "llama-server",
    "-m",
    "model.gguf",
    "-c",
    "16384",
    "--parallel",
    "4",
    "--kv-unified",
    "--kv-unified-per-slot",
    "4096",
]


def test_old_launch_removes_parallel_flags_from_history_shape() -> None:
    old = mod._rewrite_argv(NEW_ARGV, ctx=4096, slots=1, kv_unified=False)
    assert old[old.index("-c") + 1] == "4096"
    for flag in ("--parallel", "-np", "--kv-unified", "--kv-unified-per-slot"):
        assert flag not in old


def test_new_launch_is_idempotent() -> None:
    new = mod._rewrite_argv(NEW_ARGV, ctx=16384, slots=4, kv_unified=True)
    assert new == NEW_ARGV
    assert new.count("--parallel") == 1 and new.count("--kv-unified") == 1


def test_smaller_launch_uses_smaller_total_context() -> None:
    small = mod._rewrite_argv(NEW_ARGV, ctx=8192, slots=2, kv_unified=True)
    assert small[small.index("-c") + 1] == "8192"
    assert small[small.index("--parallel") + 1] == "2"
    assert small[small.index("--kv-unified-per-slot") + 1] == "4096"


def test_startup_numbers_are_numeric_only(tmp_path: Path) -> None:
    log = tmp_path / "server.log"
    log.write_text(
        "kv cache size = 4096, 4 slots\n"
        "n_ctx = 16384 tokens\n"
        "irrelevant line with 999 numbers\n",
        encoding="utf-8",
    )
    values = mod._startup_numbers(log)
    assert values == ["4096,4", "16384"]
