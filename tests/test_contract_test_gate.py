"""The pre-push contract gate must keep discovering every cross-cutting test."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run_contract_tests.py"


def _load_script():
    spec = importlib.util.spec_from_file_location("run_contract_tests", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_contract_gate_discovers_required_gates() -> None:
    gate = _load_script()
    files = gate.discover()
    expected = {
        "tests/test_event_types_parity.py",
        "tests/test_error_codes_registry.py",
        "tests/test_ipc_command_parity.py",
        "tests/test_ipc_reference_doc_accuracy.py",
        "tests/test_mypy_ratchet.py",
        "tests/test_i18n_completeness.py",
        "tests/test_no_legacy_asr_imports.py",
        "tests/test_pyrefly_baseline_accuracy.py",
        "tests/test_split_mixin_declarations.py",
        "tests/test_model_lifecycle.py",
    }
    assert expected <= set(files)
    assert files == sorted(files)
    assert all((ROOT / name).is_file() for name in files)


def test_contract_gate_runs_ratchets_and_notices() -> None:
    gate = _load_script()
    assert "scripts/mypy_ratchet_check.py" in gate.RATCHET_SCRIPTS
    assert "scripts/ruff_ratchet_check.py" in gate.RATCHET_SCRIPTS
    assert "scripts/slim_core_ml_ratchet_check.py" in gate.RATCHET_SCRIPTS
