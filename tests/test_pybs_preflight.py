"""RH-12f: the Windows freeze environment must fail fast, not after 2 hours."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
CHECK_SCRIPT = REPO_ROOT / "scripts" / "build" / "check_pybs_env.py"
PREPARE_SCRIPT = REPO_ROOT / "scripts" / "build" / "prepare_pybs_env.ps1"
# The shell the reuse script is written for (GitHub's windows runner default).
SHELL_EXE = "pwsh"


@pytest.mark.skipif(not CHECK_SCRIPT.is_file(), reason="preflight script missing")
def test_fresh_interpreter_without_deps_fails_loudly(tmp_path: Path):
    """A bare venv must name the missing modules, not hang in Nuitka."""
    venv = tmp_path / "bare-venv"
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(venv)], check=True)
    python = venv / "Scripts" / "python.exe"
    if not python.is_file():
        python = venv / "bin" / "python"
    result = subprocess.run(
        [str(python), str(CHECK_SCRIPT)],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode != 0
    combined = result.stdout + result.stderr
    assert "[PREFLIGHT] build environment is NOT ready" in combined
    assert "onnxruntime" in combined
    assert "pyrnnoise" in combined


@pytest.mark.skipif(not CHECK_SCRIPT.is_file(), reason="preflight script missing")
# The script is the Windows freeze preflight: it hardcodes rnnoise.dll.
@pytest.mark.skipif(sys.platform != "win32", reason="Windows freeze preflight (rnnoise.dll)")
def test_preflight_passes_when_every_dependency_is_present(tmp_path: Path, monkeypatch):
    """Stubs prove the positive path without installing freeze-only deps."""
    import os

    stub_root = tmp_path / "stubs"
    stub_root.mkdir()
    from scripts.build.check_pybs_env import REQUIRED_MODULES

    for name in REQUIRED_MODULES:
        if name == "pyrnnoise":
            package = stub_root / "pyrnnoise"
            package.mkdir()
            (package / "__init__.py").write_text("# stub\n", encoding="utf-8")
            (package / "rnnoise.dll").write_bytes(b"stub")
        else:
            (stub_root / f"{name}.py").write_text("# stub\n", encoding="utf-8")

    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join([str(stub_root), str(REPO_ROOT), env.get("PYTHONPATH", "")])
    result = subprocess.run(
        [sys.executable, str(CHECK_SCRIPT)],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "[PREFLIGHT] build environment ready" in result.stdout
    assert "rnnoise.dll" in result.stdout


def test_hash_locked_install_skips_retired_pyav_transitive():
    """The retired media stack stays out of the lock; --no-deps skips it."""
    text = (REPO_ROOT / "requirements-lock.txt").read_text(encoding="utf-8")
    assert not any(line.startswith("av==") for line in text.splitlines())
    script = PREPARE_SCRIPT.read_text(encoding="utf-8")
    assert '"--no-deps", "--require-hashes", "-r", "requirements-lock.txt"' in script


def test_prepare_script_checks_native_exit_codes():
    """pwsh does not turn a failed native command into a failed step."""
    text = PREPARE_SCRIPT.read_text(encoding="utf-8")
    assert "function Invoke-Python" in text
    assert "if ($LASTEXITCODE -ne 0)" in text
    assert text.count("Invoke-Python @(") >= 5
    assert "--require-hashes" in text
    assert "scripts/build/check_pybs_env.py" in text


def test_windows_workflow_wires_shared_install_preflight_and_reuse():
    """The two freeze jobs must use one install mechanism and cheap gates."""
    import yaml

    workflow = yaml.safe_load(
        (REPO_ROOT / ".github" / "workflows" / "tauri-windows-build.yml").read_text(encoding="utf-8")
    )
    for job_name, reuse_key, artifact in (
        ("build-sidecar-exe", "REUSE_SIDECAR_RUN_ID", "windows-sidecar-exe"),
        ("build-worker-exe", "REUSE_WORKER_RUN_ID", "windows-worker-exe"),
    ):
        job = workflow["jobs"][job_name]
        body = yaml.safe_dump(job)
        assert "prepare_pybs_env.ps1" in body
        assert "check_pybs_env.py" in body
        assert artifact in body
        assert reuse_key in body
        names = {step.get("name"): step for step in job["steps"]}
        assert "Preflight PYBS build environment" in names
        assert names["Download + verify python-build-standalone"]["if"] == f"env.{reuse_key} == ''"

    triggers = workflow[True]
    for event in ("workflow_call", "workflow_dispatch"):
        inputs = triggers[event]["inputs"]
        for key in ("reuse_worker_run_id", "reuse_sidecar_run_id", "reuse_allow_other_commit"):
            assert key in inputs


def test_workflow_freeze_flags_match_verifier_source():
    """The inline Nuitka flags must match what the bundle verifier derives."""
    import re

    import yaml

    workflow = yaml.safe_load(
        (REPO_ROOT / ".github" / "workflows" / "tauri-windows-build.yml").read_text(encoding="utf-8")
    )
    step = next(
        step
        for step in workflow["jobs"]["build-sidecar-exe"]["steps"]
        if step.get("name", "").startswith("Build the sidecar with Nuitka")
    )
    script = (REPO_ROOT / "scripts" / "build" / "build_sidecar_windows.sh").read_text(encoding="utf-8")
    for flag in ("--product-name=", "--onefile-tempdir-spec="):
        workflow_value = re.search(re.escape(flag) + r'\S+"?([^"\s]+)"?', step["run"])
        script_value = re.search(re.escape(flag) + r'\S+"?([^"\s]+)"?', script)
        assert workflow_value is not None and script_value is not None
        assert workflow_value.group(1) == script_value.group(1), flag


def test_reuse_script_rejects_foreign_repo_and_accepts_valid_run(tmp_path: Path):
    """Cross-run reuse is validated before any binary is trusted.

    The script asks gh for JSON (never a jq program), so the shim answers with
    JSON: run metadata, the jobs page and the artifacts page.
    """
    import os

    fake_bin = tmp_path / "fake-bin"
    fake_bin.mkdir()
    if os.name == "nt":
        (fake_bin / "gh.bat").write_text(
            f'@echo off\r\n"{sys.executable}" "{fake_bin / "fake_gh.py"}" %*\r\n',
            encoding="utf-8",
        )
    else:
        # POSIX CI runners also execute this PowerShell harness; without a
        # native `gh` shim they hit the real CLI and demand GH_TOKEN.
        gh = fake_bin / "gh"
        gh.write_text(
            f'#!/bin/sh\nexec "{sys.executable}" "{fake_bin / "fake_gh.py"}" "$@"\n',
            encoding="utf-8",
        )
        gh.chmod(0o755)
    fake_gh = fake_bin / "fake_gh.py"
    fake_gh.write_text(
        "import json, os, sys, pathlib\n"
        "args = sys.argv[1:]\n"
        "if args[:1] == ['api']:\n"
        "    endpoint = next((a for a in args if a.startswith('repos/')), '')\n"
        "    if '/jobs' in endpoint:\n"
        "        job = {'name': 'build-worker-exe (x86_64)', 'conclusion': 'success'}\n"
        "        print(json.dumps([{'total_count': 1, 'jobs': [job]}]))\n"
        "    elif '/artifacts' in endpoint:\n"
        "        art = {'name': 'windows-worker-exe', 'expired': False, 'size_in_bytes': 4096}\n"
        "        print(json.dumps([{'total_count': 1, 'artifacts': [art]}]))\n"
        "    else:\n"
        "        print(json.dumps(json.loads(os.environ['FAKE_RUN'])))\n"
        "elif args[:1] == ['run']:\n"
        "    dir_arg = args[args.index('--dir') + 1]\n"
        "    target = pathlib.Path(dir_arg) / os.environ['FAKE_EXPECTED_FILE']\n"
        "    target.parent.mkdir(parents=True, exist_ok=True)\n"
        "    target.write_bytes(b'MZfake-worker')\n"
        "sys.exit(int(os.environ.get('FAKE_RC', '0')))\n",
        encoding="utf-8",
    )

    download_dir = tmp_path / "src-tauri" / "bin"
    env = os.environ.copy()
    env["PATH"] = os.pathsep.join([str(fake_bin), env.get("PATH", "")])
    env["GITHUB_REPOSITORY"] = "AbdallahIsDev/Lausu"
    sha = "a" * 40
    env["GITHUB_SHA"] = sha
    env["FAKE_EXPECTED_FILE"] = "lausu-worker-x86_64-pc-windows-msvc.exe"

    def run(repo: str, run_sha: str, *, allow_other: str = "false") -> subprocess.CompletedProcess[str]:
        env["FAKE_RUN"] = json.dumps(
            {
                "repository": {"full_name": repo},
                "status": "completed",
                "conclusion": "success",
                "head_sha": run_sha,
            }
        )
        return subprocess.run(
            [
                SHELL_EXE,
                "-NoProfile",
                "-File",
                str(REPO_ROOT / "scripts" / "build" / "reuse_freeze_artifact.ps1"),
                "-RunId",
                "12345",
                "-ArtifactName",
                "windows-worker-exe",
                "-ExpectedFile",
                env["FAKE_EXPECTED_FILE"],
                "-DownloadDir",
                str(download_dir),
                "-AllowOtherCommit",
                allow_other,
            ],
            cwd=REPO_ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )

    result = run("AbdallahIsDev/Lausu", sha)
    assert result.returncode == 0, result.stdout + result.stderr
    assert (download_dir / env["FAKE_EXPECTED_FILE"]).is_file()

    result = run("someone/else", sha)
    assert result.returncode != 0
    assert "not AbdallahIsDev/Lausu" in result.stdout + result.stderr

    result = run("AbdallahIsDev/Lausu", "b" * 40)
    assert result.returncode != 0
    assert "reuse_allow_other_commit" in result.stdout + result.stderr

    # With the opt-in the script still has to PROVE the diff is inert. An
    # unknown sha cannot be diffed, so the gate fails closed.
    result = run("AbdallahIsDev/Lausu", "b" * 40, allow_other="true")
    assert result.returncode != 0
    assert "cannot compute" in result.stdout + result.stderr
