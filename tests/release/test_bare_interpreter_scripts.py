"""Bare-interpreter (no app dependencies) regression gate for release scripts.

Every release/verification script the CI runs AFTER the Nuitka worker freeze
executes on a stock ``actions/setup-python`` interpreter with NONE of the
project's dependencies. That environment difference is invisible locally
(the dev venv has numpy) and it already cost a 2-hour CI run: owner run
46198730552, Windows leg, step "Resolve canonical zip name + assemble the
runtime pack":

    File ".../scripts/build/assemble_runtime_pack.py", line 28
      from voice_typer.server.service.offline_pack import core as pack_core
    File ".../voice_typer/server/service/__init__.py", line 11
      from voice_typer.server.service.microphone_test import MicrophoneTestMixin
    ...
    File ".../voice_typer/server/conversation/capture.py", line 13
      import numpy as np
    ModuleNotFoundError: No module named 'numpy'

These tests run each script in a SUBPROCESS with a meta-path blocker that
refuses numpy / scipy / sounddevice / onnxruntime / pystray / pynput, so the
whole class of bug ("the release tooling silently depends on the app's heavy
runtime") cannot come back. The blocker is the enforcement; the allowlist in
``scripts/_bare_import.py`` keeps the seam narrow.

The scripts are exercised with the SAME arguments the workflows pass (see
``_CI_INVOCATIONS``), against fake inputs: a real PE-shaped worker stub, the
committed llama.cpp pins and fake llama runtime files. Only the network is
never touched (`gh`/HTTP paths are not part of these invocations).
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
BARE_IMPORT = SCRIPTS_DIR / "_bare_import.py"

#: Third-party packages the frozen worker needs and the CI scripts must NOT.
BLOCKED_TOP_LEVEL = (
    "numpy",
    "scipy",
    "sounddevice",
    "onnxruntime",
    "pystray",
    "pynput",
    "torch",
    "av",
    "soundfile",
    "tokenizers",
    "huggingface_hub",
    "keyring",
    "pyrnnoise",
    "audiolab",
)

WORKER_TRIPLE = "x86_64-pc-windows-msvc"

BLOCKER = textwrap.dedent(
    f"""
    \"\"\"Subprocess harness: refuse the app's heavy runtime deps, then run a script.\"\"\"
    import runpy
    import sys

    BLOCKED = {set(BLOCKED_TOP_LEVEL)!r}


    class _HeavyImportBlocker:
        \"\"\"Meta-path finder that fails any import of a blocked top-level package.\"\"\"

        def find_spec(self, fullname, path=None, target=None):
            if fullname.split(".")[0] in BLOCKED:
                raise ModuleNotFoundError(
                    "bare-interpreter gate: %r is blocked by the release-script "
                    "contract (scripts must not need app runtime dependencies)" % fullname,
                    name=fullname,
                )
            return None


    sys.meta_path.insert(0, _HeavyImportBlocker())
    script = sys.argv[1]
    sys.argv = sys.argv[1:]
    if script == "-":
        import pathlib

        exec(compile(sys.stdin.read(), "<stdin>", "exec"), {{"__name__": "__main__"}})
    else:
        runpy.run_path(script, run_name="__main__")
    """
)


def _bare_python() -> list[str]:
    """Interpreter command: same one running the suite (CI = bare python)."""
    return [sys.executable, "-c", BLOCKER]


def _run_script(script: Path, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    """Run ``script`` in a subprocess whose interpreter blocks heavy imports."""
    command = [*_bare_python(), str(script), *args]
    env = {
        k: v for k, v in os.environ.items() if not k.startswith(("VT_", "VOICE_TYPER_", "LAUSU_", "TRANSCRIBE_", "HF_"))
    }
    env["PYTHONPATH"] = str(REPO_ROOT)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run(
        command,
        cwd=str(cwd or REPO_ROOT),
        capture_output=True,
        text=True,
        env=env,
        timeout=180,
    )


def _assert_ok(result: subprocess.CompletedProcess[str], what: str) -> None:
    assert result.returncode == 0, (
        f"{what} failed under the bare-interpreter gate (rc={result.returncode}).\n"
        f"STDOUT:\n{result.stdout[-4000:]}\nSTDERR:\n{result.stderr[-4000:]}"
    )
    assert "bare-interpreter gate" not in result.stderr, result.stderr[-4000:]


# --------------------------------------------------------------------------
# fixtures: fake inputs shaped like the real CI inputs
# --------------------------------------------------------------------------


def _fake_worker(tmp_path: Path) -> Path:
    """A PE-shaped, non-stub, >1 MB worker exe (what the freeze would emit)."""
    worker = tmp_path / f"lausu-worker-{WORKER_TRIPLE}.exe"
    worker.write_bytes(b"MZ" + b"\0" * (1024 * 1024 + 64))
    return worker


def _fake_llama_dir(tmp_path: Path) -> Path:
    """Every install name from both committed llama.cpp pins, with content."""
    sys.path.insert(0, str(SCRIPTS_DIR.parent))
    from scripts.build.fetch_llama_vulkan_win64 import load_pin

    root = tmp_path / "llama-runtime"
    for pin_name in ("llama-vulkan-win64.json", "llama-cpu-win64.json"):
        pin = load_pin(SCRIPTS_DIR / pin_name)
        for name in pin["install_names"]:
            target = root / pin["install_dir"] / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b"fake-runtime-bytes" * 8)
    return root


#: script -> argv builder. Mirrors the exact CLI shape used by
#: ``.github/workflows/runtime-pack-publish.yml`` and ``tauri-windows-build.yml``.
_CI_INVOCATIONS = {
    "scripts/build/artifact_names.py": lambda t: ["--runtime-pack", "--pack-version", "3", "--triple", WORKER_TRIPLE],
    "scripts/build/assemble_runtime_pack.py": lambda t: [
        "--worker",
        str(t / "work" / f"lausu-worker-{WORKER_TRIPLE}.exe"),
        "--target",
        WORKER_TRIPLE,
        "--llama-dir",
        str(t / "work" / "llama-runtime"),
        "--output",
        str(t / "work" / f"lausu-runtime-pack-3-{WORKER_TRIPLE}.zip"),
    ],
    "scripts/release/build_pack_manifest.py": lambda t: [
        "--zip",
        str(t / "work" / f"lausu-runtime-pack-3-{WORKER_TRIPLE}.zip"),
        "--pack-version",
        "3",
        "--app-version",
        "1.0.0",
        "--output",
        str(t / "work" / "pack-manifest.json"),
    ],
    "scripts/release/write_pack_checksums.py": lambda t: [
        "--zip",
        str(t / "work" / f"lausu-runtime-pack-3-{WORKER_TRIPLE}.zip"),
        "--manifest",
        str(t / "work" / "pack-manifest.json"),
        "--output",
        str(t / "work" / "pack-sha256sums.txt"),
    ],
    "scripts/build/write_pack_compatibility.py": lambda t: [
        "--manifest",
        str(t / "work" / "pack-manifest.json"),
        "--app-version",
        "1.0.0",
        "--output",
        str(t / "work" / "pack-compatibility.json"),
    ],
    "scripts/build/check_pack_compatibility.py": lambda t: [
        "--manifest",
        str(t / "work" / "pack-manifest.json"),
        "--metadata",
        str(t / "work" / "pack-compatibility.json"),
    ],
    "scripts/release/verify_published_pack.py": lambda t: [
        "--manifest",
        str(t / "work" / "pack-manifest.json"),
        "--archive",
        str(t / "work" / f"lausu-runtime-pack-3-{WORKER_TRIPLE}.zip"),
        "--app-version",
        "1.0.0",
    ],
    "scripts/build/fetch_llama_vulkan_win64.py": lambda t: [
        "--pin",
        str(SCRIPTS_DIR / "llama-vulkan-win64.json"),
        "--check-pin",
    ],
    "scripts/build/update_tauri_manifests.py": lambda t: ["--check", "--triple", WORKER_TRIPLE],
    "scripts/verify_windows_bundle.py": lambda t: ["--self-test"],
    "scripts/release/publish_pack_release.py": lambda t: ["--help"],
}

#: Ordering contract of the pipeline (each step consumes the previous one).
_PIPELINE_ORDER = (
    "scripts/build/artifact_names.py",
    "scripts/build/assemble_runtime_pack.py",
    "scripts/release/build_pack_manifest.py",
    "scripts/release/write_pack_checksums.py",
    "scripts/build/write_pack_compatibility.py",
    "scripts/build/check_pack_compatibility.py",
    "scripts/release/verify_published_pack.py",
)


def _prepare_inputs(tmp_path: Path) -> Path:
    work = tmp_path / "work"
    work.mkdir()
    _fake_worker(work)
    _fake_llama_dir(work)
    return work


class TestPipelineRunsWithoutAppDependencies:
    """The whole post-freeze pipeline runs with app deps blocked."""

    def test_pipeline_runs_end_to_end(self, tmp_path: Path) -> None:
        _prepare_inputs(tmp_path)
        work = tmp_path / "work"
        for rel in _PIPELINE_ORDER:
            result = _run_script(REPO_ROOT / rel, *_CI_INVOCATIONS[rel](tmp_path))
            _assert_ok(result, rel)

        manifest = json.loads((work / "pack-manifest.json").read_text(encoding="utf-8"))
        names = {entry["name"] for entry in manifest["files"]}
        assert f"lausu-worker-{WORKER_TRIPLE}.exe" in names
        assert "translation/vulkan/llama-server.exe" in names, (
            "the Windows pack must carry the pinned llama.cpp runtimes: " + ", ".join(sorted(names))
        )
        assert "THIRD_PARTY_NOTICES.md" in names
        # The installer metadata is a derived copy of the manifest, and the
        # verifier installed the archive through the app's own install path.
        metadata = json.loads((work / "pack-compatibility.json").read_text(encoding="utf-8"))
        assert metadata["pack_version"] == manifest["version"] == "3"
        assert metadata["manifest_sha256"] == hashlib.sha256((work / "pack-manifest.json").read_bytes()).hexdigest()
        assert (work / "pack-sha256sums.txt").is_file()

    @pytest.mark.parametrize("rel", sorted(_CI_INVOCATIONS))
    def test_script_help_works_without_app_dependencies(self, tmp_path: Path, rel: str) -> None:
        """Every CI-invoked script can at least be imported + asked for --help."""
        _prepare_inputs(tmp_path)
        result = _run_script(REPO_ROOT / rel, "--help")
        _assert_ok(result, f"{rel} --help")


class TestNoWorkflowScriptNeedsAppDependencies:
    """Static sweep: no CI-invoked script may import a runtime dependency."""

    def test_ci_invoked_scripts_have_no_heavy_imports(self) -> None:
        offenders: list[str] = []
        for rel in _CI_INVOCATIONS:
            tree = ast.parse((REPO_ROOT / rel).read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                names: list[str] = []
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                    names = [node.module]
                for name in names:
                    if name.split(".")[0] in BLOCKED_TOP_LEVEL:
                        offenders.append(f"{rel}:{node.lineno}: import {name}")
        assert not offenders, (
            "release scripts must not import app runtime dependencies "
            "(they run on a bare CI interpreter):\n" + "\n".join(offenders)
        )


class TestServiceLeafAllowlist:
    """``scripts/_bare_import.py`` stays a narrow, honest seam."""

    def test_allowlisted_leaves_import_without_the_facade(self) -> None:
        code = textwrap.dedent(
            f"""
            import sys
            sys.path.insert(0, {str(REPO_ROOT)!r})
            from scripts._bare_import import _ALLOWED_SUBMODULES, service_submodule

            assert "offline_pack" in _ALLOWED_SUBMODULES, sorted(_ALLOWED_SUBMODULES)
            for name in sorted(_ALLOWED_SUBMODULES):
                module = service_submodule(name)
                assert module.__file__.startswith({str(REPO_ROOT / "voice_typer")!r}), module.__file__
            facade = sys.modules.get("voice_typer.server.service")
            assert facade is None or not hasattr(facade, "LausuService"), (
                "the service facade must NOT be executed for a dependency-free leaf; "
                "the temporary stand-in is removed after the import"
            )
            print("ALLOWLIST-OK")
            """
        )
        result = subprocess.run(
            [*_bare_python(), "-"],
            input=code,
            capture_output=True,
            text=True,
            cwd=str(REPO_ROOT),
            timeout=180,
        )
        _assert_ok(result, "_bare_import allowlist")
        assert "ALLOWLIST-OK" in result.stdout

    def test_script_import_does_not_poison_later_facade_import(self) -> None:
        """Fresh process: a release script import must not shadow the real facade.

        The shim is needed only on CI's bare interpreter. In a dev/test process
        that imports a release script FIRST, a later
        ``from voice_typer.server.service import LausuService`` must still work.
        """
        code = textwrap.dedent(
            f"""
            import sys
            sys.path.insert(0, {str(REPO_ROOT)!r})

            import scripts.build.assemble_runtime_pack  # installs the leaf shim

            from voice_typer.server.service import LausuService
            import voice_typer.server.service as facade

            assert sys.modules["voice_typer.server.service"] is facade
            assert facade.__name__ == "voice_typer.server.service"
            assert LausuService.__name__ == "LausuService"
            assert hasattr(facade, "LausuService")
            print("FACADE-AFTER-SCRIPT-OK")
            """
        )
        result = subprocess.run(
            [sys.executable, "-"],
            input=code,
            capture_output=True,
            text=True,
            cwd=str(REPO_ROOT),
            timeout=180,
        )
        _assert_ok(result, "facade import after release-script import")
        assert "FACADE-AFTER-SCRIPT-OK" in result.stdout

    def test_helper_refuses_non_allowlisted_names(self) -> None:
        code = textwrap.dedent(
            f"""
            import sys
            sys.path.insert(0, {str(REPO_ROOT)!r})
            from scripts._bare_import import BareImportError, service_submodule

            try:
                service_submodule("dictation")
            except BareImportError as exc:
                assert "dictation" in str(exc), exc
                print("REFUSED-OK")
            else:
                raise SystemExit("non-allowlisted leaf was importable")
            """
        )
        result = subprocess.run(
            [*_bare_python(), "-"],
            input=code,
            capture_output=True,
            text=True,
            cwd=str(REPO_ROOT),
            timeout=180,
        )
        _assert_ok(result, "_bare_import refusal")
        assert "REFUSED-OK" in result.stdout

    def test_shim_is_inert_when_the_facade_is_already_loaded(self) -> None:
        """Dev venv / app process: the helper must not shadow the real package."""
        code = textwrap.dedent(
            f"""
            import sys
            sys.path.insert(0, {str(REPO_ROOT)!r})
            import voice_typer.server.service as facade
            from scripts._bare_import import service_submodule

            module = service_submodule("offline_pack")
            assert sys.modules["voice_typer.server.service"] is facade
            assert hasattr(facade, "LausuService"), "real facade stays in place"
            print("INERT-OK")
            """
        )
        result = subprocess.run(
            [sys.executable, "-"],
            input=code,
            capture_output=True,
            text=True,
            cwd=str(REPO_ROOT),
            timeout=180,
        )
        _assert_ok(result, "_bare_import inert path")
        assert "INERT-OK" in result.stdout
