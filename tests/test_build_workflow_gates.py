"""The binary size gates must fail closed on an absent, empty or stub file.

Both gates used to pass the two cases that matter most: the worker gate
printed "not present — skipping" and exited 0, and neither gate had a floor,
so a 0-byte freeze (or a truncated reused artifact) sailed through and the
installer was built around a broken binary.

These tests render the real ``run:`` blocks out of the workflow and execute
them with the real shells, in a throwaway ``src-tauri/bin``.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "tauri-windows-build.yml"
TARGET = "x86_64-pc-windows-msvc"
WORKER_GATE = "Assert runtime pack (worker onefile) size <= 200 MB (plan §11.4, Phase 2c target)"
SIDECAR_GATE = "Assert sidecar binary is a real freeze (size floor)"
BASH_CANDIDATES = (
    Path(r"C:\Program Files\Git\bin\bash.exe"),
    Path(r"C:\Program Files\Git\usr\bin\bash.exe"),
    Path("/usr/bin/bash"),
    Path("/bin/bash"),
)
PWSH = shutil.which("pwsh")


def _workflow() -> dict[str, Any]:
    doc = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    assert isinstance(doc, dict)
    return doc


def _step(job: str, name: str) -> dict[str, Any]:
    for step in _workflow()["jobs"][job]["steps"]:
        if step.get("name") == name:
            return step
    raise AssertionError(f"step {name!r} not found in job {job!r}")


def _render(step: dict[str, Any]) -> str:
    run = step["run"]
    assert isinstance(run, str)
    return run.replace("${{ matrix.target }}", TARGET)


@pytest.fixture(scope="module")
def bash_exe() -> Path:
    for candidate in BASH_CANDIDATES:
        if candidate.is_file():
            return candidate
    pytest.skip("Git Bash / POSIX bash is not installed")


def _bin(tmp_path: Path, name: str, size: int | None) -> Path:
    binary = tmp_path / "src-tauri" / "bin" / name
    binary.parent.mkdir(parents=True, exist_ok=True)
    if size is not None:
        with binary.open("wb") as handle:
            handle.truncate(size)
    return binary


def test_worker_size_gate_exists():
    step = _step("build-worker-exe", WORKER_GATE)
    script = _render(step)
    assert "exit 1" in script
    assert "skipping" not in script.lower()


@pytest.mark.skipif(PWSH is None, reason="pwsh is not installed on this host")
@pytest.mark.parametrize(
    ("size", "expected_ok"),
    [
        (None, False),  # absent
        (0, False),  # empty / truncated
        (1024 * 1024, False),  # far below the floor
        (12 * 1024 * 1024, True),  # plausible freeze
    ],
)
def test_worker_size_gate_fails_closed(tmp_path: Path, size: int | None, expected_ok: bool):
    step = _step("build-worker-exe", WORKER_GATE)
    _bin(tmp_path, f"lausu-worker-{TARGET}.exe", size)
    script = tmp_path / "gate.ps1"
    script.write_text(_render(step), encoding="utf-8")
    result = subprocess.run(
        [PWSH, "-NoProfile", "-NonInteractive", "-File", str(script)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert (result.returncode == 0) is expected_ok, result.stdout + result.stderr


def test_sidecar_floor_gate_exists():
    step = _step("tauri-windows-build", SIDECAR_GATE)
    script = _render(step)
    assert "10000000" in script


def test_sidecar_floor_gate_fails_closed(tmp_path: Path, bash_exe: Path):
    step = _step("tauri-windows-build", SIDECAR_GATE)
    script = tmp_path / "gate.sh"
    script.write_text(_render(step), encoding="utf-8", newline="\n")

    def run() -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [str(bash_exe), "-e", "-o", "pipefail", str(script)],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )

    absent = run()
    assert absent.returncode != 0, absent.stdout + absent.stderr

    _bin(tmp_path, f"python-sidecar-{TARGET}.exe", 0)
    empty = run()
    assert empty.returncode != 0, empty.stdout + empty.stderr

    _bin(tmp_path, f"python-sidecar-{TARGET}.exe", 12 * 1024 * 1024)
    good = run()
    assert good.returncode == 0, good.stdout + good.stderr
