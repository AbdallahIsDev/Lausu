"""Run the cross-cutting contract gates required before every push.

The file list is derived from test names (parity/registry/ratchet/contract/
ipc_reference/event) plus an explicit list of gates whose filenames do not
follow that convention. Run from anywhere:

    python scripts/run_contract_tests.py
    python scripts/run_contract_tests.py --list
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"

NAME_PATTERN = re.compile(r"(parity|registry|ratchet|contract|ipc_reference|event)", re.IGNORECASE)

EXPLICIT = (
    "tests/test_i18n_completeness.py",
    "tests/test_pyrefly_baseline_accuracy.py",
    "tests/test_no_legacy_asr_imports.py",
    "tests/test_branding_scan_coverage.py",
    "tests/test_test_fixture_hygiene.py",
    "tests/test_module_split_reexports.py",
    "tests/test_split_mixin_declarations.py",
    "tests/test_service_mixin_classvar_annotations.py",
    "tests/packaging/test_third_party_notices_generated.py",
    "tests/security/test_url_allowlist.py",
    "tests/security/test_url_allowlist_toctou.py",
    "tests/handlers/test_ipc_validation_coverage.py",
    "tests/config/test_config_validation.py",
    "tests/test_config_validators_cross_field.py",
    "tests/test_model_lifecycle.py",
    "tests/test_model_lifecycle_edge_cases.py",
)

RATCHET_SCRIPTS = (
    "scripts/mypy_ratchet_check.py",
    "scripts/ruff_ratchet_check.py",
    "scripts/slim_core_ml_ratchet_check.py",
    "scripts/comment_ratio_ratchet_check.py",
)


def discover() -> list[str]:
    """Return repo-relative contract test paths, sorted and deduplicated."""
    found = {
        str(path.relative_to(ROOT)).replace("\\", "/")
        for path in TESTS.rglob("test_*.py")
        if NAME_PATTERN.search(path.name)
    }
    found.update(EXPLICIT)
    missing = [name for name in EXPLICIT if not (ROOT / name).is_file()]
    if missing:
        raise FileNotFoundError(f"contract tests missing: {missing}")
    return sorted(found)


def run() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="print the derived test list and exit")
    args = parser.parse_args()
    files = discover()
    if args.list:
        print("\n".join(files))
        return 0

    python = sys.executable
    commands: list[list[str]] = [
        [
            python,
            "-m",
            "pytest",
            *files,
            "-n",
            "auto",
            "--dist=loadgroup",
            "-q",
            "--no-cov",
            "--tb=short",
            "--import-mode=importlib",
        ]
    ]
    commands.extend([python, script] for script in RATCHET_SCRIPTS)
    commands.append([python, "scripts/generate_third_party_notices.py", "--check"])
    commands.append([python, "scripts/check_branding.py"])

    for command in commands:
        print(f"[contract] {' '.join(command)}", flush=True)
        result = subprocess.run(command, cwd=ROOT, check=False)
        if result.returncode:
            print(f"[contract] FAILED ({result.returncode}): {' '.join(command)}")
            return result.returncode
    print(f"[contract] PASS: {len(files)} contract tests and {len(commands) - 1} gates")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
