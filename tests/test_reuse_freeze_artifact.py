"""End-to-end tests for ``scripts/build/reuse_freeze_artifact.ps1``.

The local harness used to fake ``gh`` with a Python shim, so the jq expression
the real script handed to ``gh`` was never parsed — which is how run
46741378506 shipped a script that could not possibly work.

These tests run the REAL PowerShell script under the REAL pwsh, with ``gh``
replaced by a PowerShell function that speaks the same argv contract and
returns realistic JSON. That exercises the script's own quoting, its
ConvertFrom-Json parsing, its pagination loop and its exit-code handling.

Skipped when pwsh is unavailable.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "build" / "reuse_freeze_artifact.ps1"
PWSH = shutil.which("pwsh")

pytestmark = pytest.mark.skipif(PWSH is None, reason="pwsh is not installed on this host")

RUNNER = r"""
param(
    [string] $Script,
    [string] $Scenario,
    [string] $RunId,
    [string] $ArtifactName,
    [string] $ExpectedFile,
    [string] $DownloadDir,
    [string] $AllowOtherCommit
)
$ErrorActionPreference = 'Stop'
$data = Get-Content -Raw -LiteralPath $Scenario | ConvertFrom-Json

function global:gh {
    $argv = @($args | ForEach-Object { [string] $_ })
    if ($env:FAKE_GH_LOG) {
        Add-Content -LiteralPath $env:FAKE_GH_LOG -Value ($argv -join ' ')
    }
    if ($data.fail_subcommand -and ($argv -contains [string] $data.fail_subcommand)) {
        Write-Output 'simulated gh failure'
        $global:LASTEXITCODE = 1
        return
    }
    if ($argv.Count -ge 2 -and $argv[0] -eq 'run' -and $argv[1] -eq 'download') {
        $dir = $DownloadDir
        for ($i = 0; $i -lt $argv.Count; $i++) {
            if ($argv[$i] -eq '--dir') { $dir = $argv[$i + 1] }
        }
        if ($data.download_files) {
            foreach ($p in $data.download_files.PSObject.Properties) {
                $full = Join-Path $dir $p.Name
                $parent = Split-Path -Parent $full
                if (-not (Test-Path -LiteralPath $parent)) {
                    New-Item -ItemType Directory -Force -Path $parent | Out-Null
                }
                [IO.File]::WriteAllText($full, [string] $p.Value)
            }
        }
        $global:LASTEXITCODE = 0
        return
    }
    $path = if ($argv.Count -ge 2) { $argv[1] } else { '' }
    $slurp = $argv -contains '--slurp'
    # The endpoint is the only argv entry that looks like a REST path.
    $endpoint = @($argv | Where-Object { $_ -like 'repos/*' } | Select-Object -First 1)
    if ($endpoint.Count -gt 0) { $path = $endpoint[0] }
    $pages = $null
    $empty = $null
    if ($path -match '/artifacts') {
        $pages = $data.artifacts_pages
        $empty = [pscustomobject]@{ total_count = 0; artifacts = @() }
    } elseif ($path -match '/jobs') {
        $pages = $data.jobs_pages
        $empty = [pscustomobject]@{ total_count = 0; jobs = @() }
    } else {
        $data.run | ConvertTo-Json -Depth 12 -Compress
        $global:LASTEXITCODE = 0
        return
    }
    $ordered = @()
    if ($pages) {
        foreach ($name in ($pages.PSObject.Properties.Name | Sort-Object { [int] $_ })) {
            $ordered += $pages.$name
        }
    }
    if ($ordered.Count -eq 0) { $ordered = @($empty) }
    if ($slurp) {
        , $ordered | ConvertTo-Json -Depth 12 -Compress
    } else {
        $ordered[0] | ConvertTo-Json -Depth 12 -Compress
    }
    $global:LASTEXITCODE = 0
}

& $Script -RunId $RunId -ArtifactName $ArtifactName -ExpectedFile $ExpectedFile `
    -DownloadDir $DownloadDir -AllowOtherCommit $AllowOtherCommit
exit $LASTEXITCODE
"""


def _run(
    tmp_path: Path,
    scenario: dict[str, Any],
    *,
    run_sha: str = "sha-run",
    github_sha: str = "sha-run",
    allow_other_commit: str = "false",
    artifact: str = "windows-worker-exe",
    expected: str = "lausu-worker-x86_64-pc-windows-msvc.exe",
    repo: str = "AbdallahIsDev/Lausu",
    cwd: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    scenario_path = tmp_path / "scenario.json"
    scenario_path.write_text(json.dumps(scenario), encoding="utf-8")
    runner = tmp_path / "runner.ps1"
    runner.write_text(RUNNER, encoding="utf-8")
    download_dir = tmp_path / "bin"
    download_dir.mkdir(exist_ok=True)
    env = {
        **os.environ,
        "GITHUB_REPOSITORY": repo,
        "GITHUB_SHA": github_sha,
        "FAKE_GH_LOG": str(tmp_path / "gh.log"),
    }
    if run_sha != github_sha:
        scenario = dict(scenario)
        scenario["run"] = {**scenario["run"], "head_sha": run_sha}
        scenario_path.write_text(json.dumps(scenario), encoding="utf-8")
    return subprocess.run(
        [
            PWSH,
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(runner),
            "-Script",
            str(SCRIPT),
            "-Scenario",
            str(scenario_path),
            "-RunId",
            "123456",
            "-ArtifactName",
            artifact,
            "-ExpectedFile",
            expected,
            "-DownloadDir",
            str(download_dir),
            "-AllowOtherCommit",
            allow_other_commit,
        ],
        capture_output=True,
        text=True,
        cwd=str(cwd or tmp_path),
        env=env,
        timeout=180,
        check=False,
    )


def _scenario(
    *,
    conclusion: str = "success",
    status: str = "completed",
    job_conclusion: str = "success",
    job_name: str = "build-worker-exe (x86_64, x86_64-pc-windows-msvc)",
    artifacts: list[dict[str, Any]] | None = None,
    payload: str = "MZ-real-binary",
    total_count: int | None = None,
    download_name: str = "lausu-worker-x86_64-pc-windows-msvc.exe",
) -> dict[str, Any]:
    items = artifacts if artifacts is not None else [
        {"name": "windows-worker-exe", "expired": False, "size_in_bytes": 4096}
    ]
    return {
        "run": {
            "repository": {"full_name": "AbdallahIsDev/Lausu"},
            "status": status,
            "conclusion": conclusion,
            "head_sha": "sha-run",
        },
        "jobs_pages": {"1": {"total_count": 1, "jobs": [{"name": job_name, "conclusion": job_conclusion}]}},
        "artifacts_pages": {
            "1": {
                "total_count": total_count if total_count is not None else len(items),
                "artifacts": items,
            }
        },
        "download_files": {download_name: payload},
    }


def test_successful_run_is_accepted(tmp_path: Path):
    result = _run(tmp_path, _scenario())
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Reused windows-worker-exe" in result.stdout
    assert (tmp_path / "bin" / "lausu-worker-x86_64-pc-windows-msvc.exe").is_file()


def test_failed_run_with_a_green_producing_job_is_accepted(tmp_path: Path):
    """Run 46741378506 shape: overall failure, but build-sidecar-exe succeeded."""
    result = _run(
        tmp_path,
        _scenario(
            conclusion="failure",
            job_name="build-sidecar-exe (x86_64)",
            artifacts=[{"name": "windows-sidecar-exe", "expired": False, "size_in_bytes": 4096}],
            download_name="python-sidecar-x86_64-pc-windows-msvc.exe",
        ),
        artifact="windows-sidecar-exe",
        expected="python-sidecar-x86_64-pc-windows-msvc.exe",
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "concluded 'failure'" in result.stdout


def test_failed_run_with_a_red_producing_job_is_refused(tmp_path: Path):
    result = _run(tmp_path, _scenario(conclusion="failure", job_conclusion="failure"))
    assert result.returncode != 0
    assert "did not succeed" in result.stdout + result.stderr


def test_incomplete_run_is_refused(tmp_path: Path):
    result = _run(tmp_path, _scenario(status="in_progress"))
    assert result.returncode != 0
    assert "need completed" in result.stdout + result.stderr


def test_missing_artifact_is_refused(tmp_path: Path):
    result = _run(tmp_path, _scenario(artifacts=[]))
    assert result.returncode != 0
    assert "has no artifact named" in result.stdout + result.stderr


def test_prefix_name_match_is_refused(tmp_path: Path):
    result = _run(
        tmp_path,
        _scenario(artifacts=[{"name": "windows-worker-exe-old", "expired": False, "size_in_bytes": 4096}]),
    )
    assert result.returncode != 0
    assert "has no artifact named" in result.stdout + result.stderr


def test_expired_artifact_is_refused(tmp_path: Path):
    result = _run(
        tmp_path,
        _scenario(artifacts=[{"name": "windows-worker-exe", "expired": True, "size_in_bytes": 4096}]),
    )
    assert result.returncode != 0
    assert "expired" in result.stdout + result.stderr


def test_empty_artifact_is_refused(tmp_path: Path):
    result = _run(
        tmp_path,
        _scenario(artifacts=[{"name": "windows-worker-exe", "expired": False, "size_in_bytes": 0}]),
    )
    assert result.returncode != 0
    assert "empty" in result.stdout + result.stderr


def test_stub_marker_is_refused(tmp_path: Path):
    result = _run(tmp_path, _scenario(payload="STUB: not a real sidecar"))
    assert result.returncode != 0
    assert "stub placeholder" in result.stdout + result.stderr


def test_artifact_on_the_second_page_is_found(tmp_path: Path):
    """``gh api`` pages at 30 items; the count must not stop at page one."""
    scenario = _scenario()
    scenario["artifacts_pages"] = {
        "1": {"total_count": 2, "artifacts": [{"name": "other-artifact", "expired": False, "size_in_bytes": 1}]},
        "2": {"total_count": 2, "artifacts": [{"name": "windows-worker-exe", "expired": False, "size_in_bytes": 4096}]},
    }
    result = _run(tmp_path, scenario)
    assert result.returncode == 0, result.stdout + result.stderr
    assert (tmp_path / "bin" / "lausu-worker-x86_64-pc-windows-msvc.exe").is_file()
    # Prove the whole paginated payload was read, not just the first page.
    log = (tmp_path / "gh.log").read_text(encoding="utf-8")
    assert "--paginate" in log and "--slurp" in log, log


def test_gh_failure_surfaces_the_command(tmp_path: Path):
    scenario = _scenario()
    scenario["fail_subcommand"] = "download"
    result = _run(tmp_path, scenario)
    assert result.returncode != 0
    combined = result.stdout + result.stderr
    assert "gh command failed" in combined
    assert "run download" in combined


def test_cross_commit_reuse_without_allow_is_refused(tmp_path: Path):
    result = _run(tmp_path, _scenario(), run_sha="aaaa", github_sha="bbbb")
    assert result.returncode != 0
    assert "reuse_allow_other_commit" in result.stdout + result.stderr


def _git_repo(tmp_path: Path) -> tuple[Path, str, str, str]:
    """Three commits: docs-only change, then a freeze-input change."""
    repo = tmp_path / "repo"
    repo.mkdir()
    env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}

    def git(*args: str) -> str:
        return subprocess.run(
            ["git", *args], cwd=repo, capture_output=True, text=True, check=True, env={**_base_env(), **env}
        ).stdout.strip()

    git("init", "-q")
    (repo / "docs").mkdir()
    (repo / "docs" / "x.md").write_text("a\n", encoding="utf-8")
    git("add", "-A")
    git("commit", "-qm", "c1")
    c1 = git("rev-parse", "HEAD")
    (repo / "docs" / "x.md").write_text("b\n", encoding="utf-8")
    git("commit", "-qam", "c2")
    c2 = git("rev-parse", "HEAD")
    (repo / "voice_typer").mkdir()
    (repo / "voice_typer" / "y.py").write_text("x = 1\n", encoding="utf-8")
    git("add", "-A")
    git("commit", "-qm", "c3")
    c3 = git("rev-parse", "HEAD")
    return repo, c1, c2, c3


def _base_env() -> dict[str, str]:
    import os

    keep = ("PATH", "SYSTEMROOT", "TEMP", "TMP", "USERPROFILE", "HOMEDRIVE", "HOMEPATH", "COMSPEC")
    return {k: os.environ[k] for k in keep if k in os.environ}


def test_cross_commit_reuse_is_allowed_when_only_docs_changed(tmp_path: Path):
    repo, c1, c2, _c3 = _git_repo(tmp_path)
    result = _run(tmp_path, _scenario(), run_sha=c1, github_sha=c2, allow_other_commit="true", cwd=repo)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "no freeze input changed" in result.stdout


def test_cross_commit_reuse_is_refused_when_a_freeze_input_changed(tmp_path: Path):
    repo, _c1, c2, c3 = _git_repo(tmp_path)
    result = _run(tmp_path, _scenario(), run_sha=c2, github_sha=c3, allow_other_commit="true", cwd=repo)
    assert result.returncode != 0
    combined = result.stdout + result.stderr
    assert "freeze inputs changed" in combined
    assert "voice_typer/y.py" in combined
