"""Execute GitHub Actions ``run:`` blocks locally under Git Bash.

The runtime-pack workflow failed on its first real GitHub run because a JSON
output was interpolated into a bash command line and the shell stripped the
inner quotes. Source-text pins cannot catch that class of bug: these tests
render the expressions, run the real step scripts under bash, and inspect the
exit codes and GITHUB_OUTPUT contents.

Skipped only when no Git Bash is installed (none of the other shells on this
machine reproduce GitHub's ``bash -e -o pipefail`` behaviour).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = REPO_ROOT / ".github" / "workflows" / "runtime-pack-publish.yml"
BASH_CANDIDATES = (
    Path(r"C:\Program Files\Git\bin\bash.exe"),
    Path(r"C:\Program Files\Git\usr\bin\bash.exe"),
    Path("/usr/bin/bash"),
    Path("/bin/bash"),
)
EXPRESSION = re.compile(r"\$\{\{\s*(.*?)\s*\}\}")


@pytest.fixture(scope="module")
def bash_exe() -> Path:
    for candidate in BASH_CANDIDATES:
        if candidate.is_file():
            return candidate
    pytest.skip("Git Bash / POSIX bash is not installed")


@pytest.fixture(scope="module")
def workflow() -> dict[str, Any]:
    doc = yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))
    assert isinstance(doc, dict)
    return doc


def step_by_name(workflow: dict[str, Any], job: str, name: str) -> dict[str, Any]:
    for step in workflow["jobs"][job]["steps"]:
        if step.get("name") == name:
            return step
    raise AssertionError(f"step {name!r} not found in job {job!r}")


def render(expression: str, context: dict[str, str]) -> str:
    key = expression.strip()
    if key.startswith("${{") and key.endswith("}}"):
        key = key[3:-2].strip()
    if key not in context:
        raise AssertionError(
            f"test harness has no value for workflow expression {key!r}; "
            "add it to the context instead of letting an unrendered expression reach bash"
        )
    return context[key]


def render_script(script: str, context: dict[str, str]) -> str:
    return EXPRESSION.sub(lambda match: render(match.group(1), context), script)


def run_step(
    bash: Path,
    step: dict[str, Any],
    context: dict[str, str],
    tmp_path: Path,
    *,
    env_overrides: dict[str, str] | None = None,
    cwd: Path | None = None,
    gh_shim: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    output_file = tmp_path / "github_output.txt"
    env_file = tmp_path / "github_env.txt"
    output_file.touch()
    env_file.touch()
    env = os.environ.copy()
    env.update(
        {
            "GITHUB_OUTPUT": output_file.as_posix(),
            "GITHUB_ENV": env_file.as_posix(),
            "GITHUB_WORKSPACE": REPO_ROOT.as_posix(),
            "GITHUB_REPOSITORY": "AbdallahIsDev/Lausu",
            "RUNNER_TEMP": tmp_path.as_posix(),
            "PACK_VERSION": "3",
            "APP_VERSION": "1.0.0",
            "RELEASE_TAG": "pack-v3",
            "PRIMARY_TRIPLE": "x86_64-pc-windows-msvc",
            "TARGETS": "windows-x64",
        }
    )
    env.update({key: render(str(value), context) for key, value in (step.get("env") or {}).items()})
    env.update(env_overrides or {})
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
    if gh_shim is not None:
        env["PATH"] = gh_shim.as_posix() + os.pathsep + env["PATH"]
    return subprocess.run(
        [str(bash), "-c", render_script(step["run"], context)],
        cwd=str(cwd or REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )


def scope_context(triple: str = "x86_64-pc-windows-msvc", labels: str = "windows-x64") -> dict[str, str]:
    return {
        "steps.scope.outputs.triples": json.dumps([triple]),
        "steps.scope.outputs.labels": labels,
        "needs.prepare.outputs.triples": json.dumps([triple]),
        "matrix.triple": triple,
        "matrix.arch": "x86_64",
        "matrix.script": "build_worker_windows.sh",
        "runner.os": "Windows",
        "inputs.draft == true && '--draft' || ''": "",
        "inputs.prerelease == true && '--prerelease' || ''": "--prerelease",
    }


def test_no_outputs_or_inputs_interpolated_into_run_blocks() -> None:
    """Global guard for the GitHub bug class that broke the first real run.

    JSON and free text must travel through step/job ``env:``. Simple static
    identifiers (``matrix.*``, ``runner.os``, ``env.*``) are allowed in a
    ``run:`` body; outputs, inputs and JSON functions are not.
    """
    forbidden = re.compile(r"outputs\.|inputs\.|github\.event\.|\bfromJSON\b|\btoJSON\b|\bformat\(")
    offenders: list[str] = []
    for path in sorted((REPO_ROOT / ".github" / "workflows").glob("*.yml")):
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        for job_name, job in (doc or {}).get("jobs", {}).items():
            for step in job.get("steps") or []:
                body = step.get("run")
                if not isinstance(body, str):
                    continue
                for expression in EXPRESSION.findall(body):
                    if forbidden.search(expression):
                        offenders.append(f"{path.name}:{job_name}:{step.get('name')}: {expression}")
    assert not offenders, "workflow output/input interpolated into a shell script:\n" + "\n".join(offenders)


def mini_repo(tmp_path: Path) -> Path:
    """A throwaway checkout with the scripts a pack step really executes.

    Steps run with cwd=this directory, so no test writes into the real repo.
    """
    root = tmp_path / "workspace"
    root.mkdir()
    shutil.copytree(REPO_ROOT / "scripts", root / "scripts")
    (root / "voice_typer").mkdir()
    shutil.copy2(REPO_ROOT / "voice_typer/__init__.py", root / "voice_typer/__init__.py")
    # The pack leaf imports a few sibling server helpers at import time; copy
    # the Python sources (never caches/models) to mirror the real import graph.
    for source in (REPO_ROOT / "voice_typer/server").rglob("*.py"):
        if "__pycache__" in source.parts:
            continue
        target = root / source.relative_to(REPO_ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    docs = root / "docs"
    docs.mkdir()
    shutil.copy2(REPO_ROOT / "docs/THIRD_PARTY_NOTICES.md", docs / "THIRD_PARTY_NOTICES.md")
    return root


def fake_worker(root: Path, triple: str = "x86_64-pc-windows-msvc") -> Path:
    worker = root / "src-tauri" / "bin" / f"lausu-worker-{triple}.exe"
    worker.parent.mkdir(parents=True, exist_ok=True)
    worker.write_bytes(b"MZ" + b"x" * (1024 * 1024))
    return worker


def make_pack_zip(root: Path, triple: str = "x86_64-pc-windows-msvc") -> Path:
    """A minimal archive accepted by the real manifest + publish verifiers."""
    worker = fake_worker(root, triple)
    dist = root / "dist"
    dist.mkdir(exist_ok=True)
    zip_path = dist / f"lausu-runtime-pack-3-{triple}.zip"
    with zipfile.ZipFile(zip_path, "w") as archive:
        archive.write(worker, arcname=worker.name)
        for install_dir, names in (
            (
                "translation/vulkan",
                (
                    "llama-server.exe",
                    "llama-server-impl.dll",
                    "llama.dll",
                    "llama-common.dll",
                    "ggml.dll",
                    "ggml-base.dll",
                    "ggml-vulkan.dll",
                    "libomp.dll",
                ),
            ),
            (
                "translation/cpu",
                (
                    "llama-server.exe",
                    "llama-server-impl.dll",
                    "llama.dll",
                    "llama-common.dll",
                    "ggml.dll",
                    "ggml-base.dll",
                    "libomp.dll",
                ),
            ),
        ):
            for name in names:
                archive.writestr(f"{install_dir}/{name}", b"fake-runtime")
    return zip_path


def test_prepare_scope_steps_run_under_bash(bash_exe: Path, workflow: dict[str, Any], tmp_path: Path):
    """The exact step that failed on GitHub must exit 0 for a valid dispatch."""
    context = scope_context()
    scope = step_by_name(workflow, "prepare", "Resolve selected triples")
    result = run_step(bash_exe, scope, context, tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    outputs = (tmp_path / "github_output.txt").read_text(encoding="utf-8")
    assert json.loads(outputs.split("triples=", 1)[1].splitlines()[0]) == ["x86_64-pc-windows-msvc"]

    primary = step_by_name(workflow, "prepare", "Primary triple must be a selected target")
    result = run_step(bash_exe, primary, context, tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "primary triple x86_64-pc-windows-msvc is selected" in result.stdout


def test_prepare_rejects_unselected_primary_triple(bash_exe: Path, workflow: dict[str, Any], tmp_path: Path):
    """The negative path must fail with a human-readable ::error:: line."""
    context = scope_context(triple="aarch64-apple-darwin", labels="macos-arm64")
    primary = step_by_name(workflow, "prepare", "Primary triple must be a selected target")
    result = run_step(
        bash_exe,
        primary,
        context,
        tmp_path,
        env_overrides={"PRIMARY_TRIPLE": "x86_64-pc-windows-msvc"},
    )
    assert result.returncode != 0
    assert "::error::primary_triple=" in result.stdout + result.stderr


def test_build_pack_steps_assemble_a_real_zip(bash_exe: Path, workflow: dict[str, Any], tmp_path: Path) -> None:
    """The cheap pack job must run its non-network steps with a fake worker."""
    root = mini_repo(tmp_path)
    worker = fake_worker(root)
    context = scope_context()
    shown = step_by_name(workflow, "build-pack", "Show the worker we were handed")
    result = run_step(bash_exe, shown, context, tmp_path, cwd=root)
    assert result.returncode == 0, result.stdout + result.stderr

    assemble = step_by_name(workflow, "build-pack", "Resolve canonical zip name + assemble the runtime pack")
    result = run_step(bash_exe, assemble, context, tmp_path, cwd=root)
    assert result.returncode == 0, result.stdout + result.stderr
    zip_name = "lausu-runtime-pack-3-x86_64-pc-windows-msvc.zip"
    assert (root / zip_name).is_file()
    with zipfile.ZipFile(root / zip_name) as archive:
        assert worker.name in archive.namelist()
    written_env = (tmp_path / "github_env.txt").read_text(encoding="utf-8")
    assert f"ZIP_NAME={zip_name}" in written_env


def test_publish_manifest_step_and_flag_env(bash_exe: Path, workflow: dict[str, Any], tmp_path: Path) -> None:
    """The publish steps must consume env flags, not interpolated shell text."""
    root = mini_repo(tmp_path)
    dist = root / "dist"
    make_pack_zip(root)

    import voice_typer

    app_version = str(voice_typer.__version__)
    context = scope_context()
    manifest_step = step_by_name(workflow, "publish", "Build pack-manifest.json + downloader alias")
    result = run_step(
        bash_exe,
        manifest_step,
        context,
        tmp_path,
        cwd=root,
        env_overrides={"APP_VERSION": app_version},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert (dist / "pack-manifest.json").is_file()
    assert (dist / "pack-3.zip").is_file()

    publish_step = step_by_name(workflow, "publish", "Publish release assets via publish_pack_release.py")
    assert "DRAFT_FLAG" in (publish_step.get("env") or {})
    assert "PRERELEASE_FLAG" in (publish_step.get("env") or {})
    rendered = render_script(publish_step["run"], context)
    assert '"${FLAGS[@]}"' in rendered
    assert "${{ " not in rendered


def test_verify_loop_uses_env_triples(bash_exe: Path, workflow: dict[str, Any], tmp_path: Path) -> None:
    """`needs.prepare.outputs.triples` must reach bash as env, not as text."""
    root = mini_repo(tmp_path)
    triple = "x86_64-pc-windows-msvc"
    primary_zip = make_pack_zip(root, triple)

    import voice_typer

    app_version = str(voice_typer.__version__)
    context = scope_context()
    manifest_step = step_by_name(workflow, "publish", "Build pack-manifest.json + downloader alias")
    result = run_step(
        bash_exe,
        manifest_step,
        context,
        tmp_path,
        cwd=root,
        env_overrides={"APP_VERSION": app_version},
    )
    assert result.returncode == 0, result.stdout + result.stderr

    fixtures = tmp_path / "fixtures"
    fixtures.mkdir()
    for name in ("pack-manifest.json", "pack-sha256sums.txt", "pack-3.zip", primary_zip.name):
        shutil.copy2(root / "dist" / name, fixtures / name)
    shim_dir = tmp_path / "bin"
    shim_dir.mkdir()
    shim = shim_dir / "gh"
    shim.write_text(
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        'if [ "$1" = release ] && [ "$2" = download ]; then\n'
        "  dir=''\n"
        "  while [ $# -gt 0 ]; do\n"
        '    if [ "$1" = --dir ]; then dir="$2"; shift 2; else shift; fi\n'
        "  done\n"
        "  for name in pack-manifest.json pack-sha256sums.txt pack-3.zip "
        "lausu-runtime-pack-3-x86_64-pc-windows-msvc.zip; do\n"
        '    cp "$GH_FIXTURE_DIR/$name" "$dir/$name"\n'
        "  done\n"
        "fi\n",
        encoding="utf-8",
    )
    shim.chmod(0o755)

    download = step_by_name(workflow, "verify-published", "Download the assets that were just published")
    result = run_step(
        bash_exe,
        download,
        context,
        tmp_path,
        cwd=root,
        gh_shim=shim_dir,
        env_overrides={"GH_FIXTURE_DIR": fixtures.as_posix()},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert (root / "published" / primary_zip.name).is_file()
    assert not (root / "rolling" / primary_zip.name).exists()

    verify = step_by_name(
        workflow, "verify-published", "Verify archive + per-file hashes through the app's install path"
    )
    result = run_step(
        bash_exe,
        verify,
        context,
        tmp_path,
        cwd=root,
        env_overrides={"APP_VERSION": app_version},
    )
    assert result.returncode == 0, result.stdout + result.stderr
