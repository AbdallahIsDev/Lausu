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
# What ``gh api --jq '.artifacts[].name'`` prints for the worker artifact.
HAVE = "worker-exe-x86_64-pc-windows-msvc\n"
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
            "GITHUB_SHA": "a" * 40,
            "PYBS_TRIPLE": "x86_64-pc-windows-msvc",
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


def stateful_gh_shim(tmp_path: Path) -> Path:
    """Fake ``gh`` that records calls and can simulate the publish race."""
    shim_dir = tmp_path / "fake-bin"
    shim_dir.mkdir(exist_ok=True)
    log = tmp_path / "gh-calls.txt"
    log.touch()
    script = shim_dir / "gh.sh"
    script.write_text(
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        'printf \'%s\\n\' "$*" >> "$GH_FAKE_LOG"\n'
        'case "$1 $2" in\n'
        "  'release view'*)\n"
        '    if [ -n "$GH_FAKE_VIEW_MISSING_FILE" ] && [ -f "$GH_FAKE_VIEW_MISSING_FILE" ]; then exit 1; fi\n'
        '    case "$*" in\n'
        "      *'--json url --jq .url'*) echo \"https://github.com/owner/repo/releases/tag/${3}\" ; exit 0 ;;\n"
        '      *\'--json\'*) echo \'{"isDraft":false,"isPrerelease":true,"databaseId":1}\' ; exit 0 ;;\n'
        "    esac\n"
        "    exit 0 ;;\n"
        "  'release create'|'release edit'|'release upload')\n"
        '    if [ "$1 $2" = \'release upload\' ] && [ -n "$GH_FAKE_FAIL_ONCE_FILE" ] '
        '&& [ ! -f "$GH_FAKE_FAIL_ONCE_FILE" ]; then\n'
        '      : > "$GH_FAKE_FAIL_ONCE_FILE"\n'
        "      echo 'HTTP 404: Not Found (https://uploads.github.com/repos/owner/repo/releases/1/assets)' >&2\n"
        "      exit 1\n"
        "    fi\n"
        "    exit 0 ;;\n"
        "esac\n"
        'case "$1 $2" in\n'
        "  'api '*) \n"
        '    if [[ "$*" == */artifacts* ]]; then cat "$GH_FAKE_ARTIFACTS"; else cat "$GH_FAKE_RUN_META"; fi\n'
        '    exit "${GH_FAKE_API_RC:-0}" ;;\n'
        "  'run download')\n"
        "    dir='.'\n"
        "    while [ $# -gt 0 ]; do\n"
        '      if [ "$1" = --dir ]; then dir="$2"; shift 2; else shift; fi\n'
        "    done\n"
        '    mkdir -p "$dir"\n'
        "    printf 'MZ%s' 'fake-worker' > \"$dir/lausu-worker-${PYBS_TRIPLE}.exe\"\n"
        "    exit 0 ;;\n"
        "esac\n"
        "exit 0\n",
        encoding="utf-8",
    )
    script.chmod(0o755)
    (shim_dir / "gh").write_bytes(script.read_bytes())
    (shim_dir / "gh").chmod(0o755)
    # Windows Python's shutil.which() only sees PATHEXT files; the publisher
    # resolves `gh` from PATH, so provide a .bat trampoline as well.
    (shim_dir / "gh.bat").write_text(
        f'@echo off\r\n"{BASH_CANDIDATES[0]}" "{script.as_posix()}" %*\r\n',
        encoding="utf-8",
    )
    return shim_dir


def gh_fake_env(tmp_path: Path, *, fail_once: bool = False) -> dict[str, str]:
    env = {
        "GH_CLI": (tmp_path / "fake-bin" / ("gh.bat" if os.name == "nt" else "gh")).as_posix(),
        "GH_FAKE_LOG": (tmp_path / "gh-calls.txt").as_posix(),
        "GH_FAKE_VIEW_MISSING_FILE": "",
        "GH_FAKE_FAIL_ONCE_FILE": (tmp_path / "gh-fail-once.txt").as_posix() if fail_once else "",
        "GH_FAKE_RUN_META": (tmp_path / "gh-run-meta.txt").as_posix(),
        "GH_FAKE_ARTIFACTS": (tmp_path / "gh-artifacts.txt").as_posix(),
        "GH_FAKE_API_RC": "0",
    }
    (tmp_path / "gh-run-meta.txt").write_text(
        "AbdallahIsDev/Lausu\tcompleted\tsuccess\t" + "a" * 40 + "\n", encoding="utf-8"
    )
    (tmp_path / "gh-artifacts.txt").write_text("1\n", encoding="utf-8")
    return env


def test_publish_steps_upload_same_assets_to_both_tags(bash_exe: Path, workflow: dict[str, Any], tmp_path: Path):
    """Both tags must receive the identical asset set; no duplicate upload."""
    root = mini_repo(tmp_path)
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

    shim_dir = stateful_gh_shim(tmp_path)
    fake_env = gh_fake_env(tmp_path)
    for step_name in (
        "Publish release assets via publish_pack_release.py",
        "Publish rolling offline-pack tag (stable manifest URL)",
    ):
        step = step_by_name(workflow, "publish", step_name)
        result = run_step(
            bash_exe,
            step,
            context,
            tmp_path,
            cwd=root,
            gh_shim=shim_dir,
            env_overrides={**fake_env, "APP_VERSION": app_version},
        )
        assert result.returncode == 0, f"{step_name}: {result.stdout}{result.stderr}"

    calls = [line.replace("\\", "/") for line in (tmp_path / "gh-calls.txt").read_text(encoding="utf-8").splitlines()]
    uploads = [line for line in calls if line.startswith("release upload ")]
    assert len(uploads) == 2, calls
    for line in uploads:
        assert "dist/pack-manifest.json" in line
        assert "dist/pack-sha256sums.txt" in line
        assert "dist/pack-3.zip" in line
        assert "dist/lausu-runtime-pack-3-x86_64-pc-windows-msvc.zip" in line
        assert line.count("dist/pack-manifest.json") == 1, line
    assert not any(line.startswith("release delete ") for line in calls)


def test_rolling_upload_retries_the_404_race(bash_exe: Path, workflow: dict[str, Any], tmp_path: Path):
    """The first upload 404 must be retried after a fresh tag lookup."""
    root = mini_repo(tmp_path)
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

    shim_dir = stateful_gh_shim(tmp_path)
    fake_env = gh_fake_env(tmp_path, fail_once=True)
    step = step_by_name(workflow, "publish", "Publish rolling offline-pack tag (stable manifest URL)")
    result = run_step(
        bash_exe,
        step,
        context,
        tmp_path,
        cwd=root,
        gh_shim=shim_dir,
        env_overrides={**fake_env, "APP_VERSION": app_version},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    calls = (tmp_path / "gh-calls.txt").read_text(encoding="utf-8").splitlines()
    assert len([line for line in calls if line.startswith("release upload ")]) == 2
    assert not any(line.startswith("release delete ") for line in calls)


@pytest.mark.parametrize(
    ("meta", "artifacts", "api_rc", "allow_other", "expected"),
    [
        ("AbdallahIsDev/Lausu\tcompleted\tsuccess\t" + "a" * 40 + "\n", HAVE, "0", "false", 0),
        ("other/repo\tcompleted\tsuccess\t" + "a" * 40 + "\n", HAVE, "0", "false", 1),
        ("owner/repo\tcompleted\tfailure\t" + "a" * 40 + "\n", HAVE, "0", "false", 1),
        ("AbdallahIsDev/Lausu\tcompleted\tsuccess\t" + "b" * 40 + "\n", HAVE, "0", "false", 1),
        ("AbdallahIsDev/Lausu\tcompleted\tsuccess\t" + "b" * 40 + "\n", HAVE, "0", "true", 0),
        ("AbdallahIsDev/Lausu\tcompleted\tsuccess\t" + "a" * 40 + "\n", "", "0", "false", 1),
    ],
)
def test_reuse_worker_run_validation(
    bash_exe: Path,
    workflow: dict[str, Any],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    meta: str,
    artifacts: str,
    api_rc: str,
    allow_other: str,
    expected: int,
):
    """Reused workers must come from this repo, a successful run, and a known commit.

    The step asks gh for ``.artifacts[].name`` and matches the name with
    ``grep -cx`` (no value is interpolated into a jq string), so the fake
    emits one name per line.
    """
    job = workflow["jobs"]["build-worker"]
    step = next(s for s in job["steps"] if s.get("name") == "Validate reused worker run")
    shim_dir = stateful_gh_shim(tmp_path)
    fake_env = gh_fake_env(tmp_path)
    (tmp_path / "gh-run-meta.txt").write_text(meta, encoding="utf-8")
    (tmp_path / "gh-artifacts.txt").write_text(artifacts, encoding="utf-8")
    fake_env["GH_FAKE_API_RC"] = api_rc
    result = run_step(
        bash_exe,
        step,
        scope_context(),
        tmp_path,
        gh_shim=shim_dir,
        env_overrides={
            **fake_env,
            "REUSE_WORKER_RUN_ID": "12345",
            "REUSE_ALLOW_OTHER_COMMIT": allow_other,
            "GITHUB_SHA": "a" * 40,
        },
    )
    assert result.returncode == expected, result.stdout + result.stderr


def test_reuse_download_keeps_size_and_stub_gates(bash_exe: Path, workflow: dict[str, Any], tmp_path: Path) -> None:
    """A reused worker still lands at the canonical path and is stub-checked."""
    job = workflow["jobs"]["build-worker"]
    step = next(s for s in job["steps"] if s.get("name") == "Download reused worker artifact")
    shim_dir = stateful_gh_shim(tmp_path)
    result = run_step(
        bash_exe,
        step,
        scope_context(),
        tmp_path,
        cwd=tmp_path,
        gh_shim=shim_dir,
        env_overrides={**gh_fake_env(tmp_path), "REUSE_WORKER_RUN_ID": "12345"},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    worker = tmp_path / "src-tauri/bin/lausu-worker-x86_64-pc-windows-msvc.exe"
    assert worker.is_file()

    for name in ("gh.sh", "gh"):
        shim_stub = shim_dir / name
        shim_stub.write_text(
            shim_stub.read_text(encoding="utf-8").replace(
                "printf 'MZ%s' 'fake-worker'",
                "printf 'STUB: not a real sidecar'",
            ),
            encoding="utf-8",
        )
    result = run_step(
        bash_exe,
        step,
        scope_context(),
        tmp_path,
        cwd=tmp_path,
        gh_shim=shim_dir,
        env_overrides={**gh_fake_env(tmp_path), "REUSE_WORKER_RUN_ID": "12345"},
    )
    assert result.returncode == 1
    assert "stub placeholder" in result.stdout + result.stderr


def test_reuse_input_skips_only_the_freeze(bash_exe: Path, workflow: dict[str, Any]) -> None:
    """Cheap retry must skip compilation but keep every gate and upload."""
    job = workflow["jobs"]["build-worker"]
    skip = {
        "Install uv",
        "Install Rust targets for cross-arch pip builds",
        "Install Python build deps (nuitka==2.8.10)",
        "Download + verify python-build-standalone (Windows)",
        "Download + verify python-build-standalone (POSIX)",
        "Build the worker with Nuitka (plan §4.4)",
    }
    keep = {
        "Validate reused worker run",
        "Download reused worker artifact",
        "Assert worker size <= 200 MB (plan §11.4)",
        "Sign the worker exe (Windows)",
        "Upload worker binary",
    }
    for step in job["steps"]:
        name = step.get("name")
        condition = str(step.get("if", ""))
        if name in skip:
            assert "env.REUSE_WORKER_RUN_ID == ''" in condition, f"{name} must be skipped on reuse"
        if name in keep:
            assert "REUSE_WORKER_RUN_ID == ''" not in condition, f"{name} must still run on reuse"
