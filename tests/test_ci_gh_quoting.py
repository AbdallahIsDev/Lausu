"""Every ``jq`` expression we hand to ``gh`` must survive a real runner.

The Build Windows run 46741378506 died at ``scripts/build/reuse_freeze_artifact.ps1``
because the script built

    [.artifacts[] | select(.name == 'windows-worker-exe')] | length

jq only accepts DOUBLE-quoted string literals, so the runner answered
``failed to parse jq expression (line 1, column 33) unexpected token "'"``.

The local harness faked ``gh``, so nothing ever parsed the expression. This
module closes that gap two ways:

1. **Static (always runs).** No ``--jq`` argument may contain a single-quoted
   string literal, and no jq expression may interpolate a shell/PowerShell
   value into a double-quoted jq string.
2. **Runtime (when ``jq`` is installed).** Every extracted expression is
   parsed for real against a sample JSON document.

``jq`` is not installed on this machine, so the static half is the gate here;
the runtime half runs in CI and on any host that has it.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCAN_ROOTS = (
    REPO_ROOT / ".github" / "workflows",
    REPO_ROOT / "scripts",
)
SCAN_SUFFIXES = {".yml", ".yaml", ".ps1", ".sh", ".py"}
# ``--jq 'expr'`` / ``--jq "expr"`` / ``--jq, "expr"`` (PowerShell arg array).
# The separator is whitespace or a comma ONLY: a quote here belongs to the
# argument, and swallowing it hid the closing quote from the stripper.
JQ_ARG = re.compile(r"--jq[,\s]+(?P<arg>.*)$")
# A jq string literal carrying a shell/pwsh variable: ".name == \"$asset\""
INTERPOLATED = re.compile(r'\\?"[^"\\]*\$[^"\\]*\\?"')

SAMPLE_JSON = json.dumps(
    {
        "repository": {"full_name": "owner/repo"},
        "status": "completed",
        "conclusion": "success",
        "head_sha": "deadbeef",
        "total_count": 1,
        "artifacts": [{"name": "windows-worker-exe", "expired": False, "size_in_bytes": 10}],
        "jobs": [{"name": "build-worker-exe (x64)", "conclusion": "success"}],
        "assets": [{"name": "llama-b12521-bin-win-vulkan-x64.zip", "digest": "sha256:abc"}],
    }
)
# ``gh run list --jq '.[0].databaseId'`` is fed an ARRAY, not the object above.
# Older jq (macOS runners) exits 5 with "Cannot index object with number" when
# the root is an object, so compile each expression against both shapes.
SAMPLE_JSON_ARRAY = json.dumps([{"databaseId": 12345, "status": "completed"}])
SAMPLE_PAYLOADS = (SAMPLE_JSON, SAMPLE_JSON_ARRAY)


def _iter_sources():
    for root in SCAN_ROOTS:
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*")):
            if path.suffix in SCAN_SUFFIXES and path.is_file():
                yield path


def _extract_expressions(path: Path) -> list[tuple[int, str]]:
    """Return ``(line_number, expression)`` for every ``--jq`` argument."""
    found: list[tuple[int, str]] = []
    for number, raw in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), start=1):
        stripped = raw.lstrip()
        if stripped.startswith("#"):
            continue
        if "--jq" not in raw:
            continue
        match = JQ_ARG.search(raw)
        if match is None:
            continue
        arg = match.group("arg").strip()
        # Strip the enclosing quote character and the trailing shell syntax.
        if arg[:1] in {"'", '"'}:
            quote = arg[0]
            end = arg.find(quote, 1)
            arg = arg[1:end] if end > 0 else arg[1:]
        arg = arg.rstrip(")").strip()
        if arg:
            found.append((number, arg))
    return found


def test_every_jq_expression_is_collected():
    expressions = [(path, line, expr) for path in _iter_sources() for line, expr in _extract_expressions(path)]
    assert expressions, "no --jq expressions found; the extractor is broken"
    # The two fixed call sites must still be discovered, or the scan is blind.
    joined = " ".join(expr for _p, _l, expr in expressions)
    assert "@tsv" in joined


def _single_quote_offenders(expressions: list[tuple[int, str]]) -> list[tuple[int, str]]:
    return [(line, expr) for line, expr in expressions if "'" in expr]


def _interpolation_offenders(expressions: list[tuple[int, str]]) -> list[tuple[int, str]]:
    return [(line, expr) for line, expr in expressions if INTERPOLATED.search(expr)]


# A jq expression parked in a PowerShell variable: ``$q = "[...] | length"``.
# The pre-fix script did exactly this, which is why the ``--jq`` scan alone was
# blind to it — the argument at the call site was just ``$artifactsQuery``.
PS_JQ_VARIABLE = re.compile(r'^\s*\$(?P<name>[A-Za-z_][\w]*)\s*=\s*"(?P<body>[^"]*)"')
JQ_SHAPE = re.compile(r"select\(|@tsv|\|\s*length|\|\s*@|\.\[\]|\.[A-Za-z_]+\[")


def _ps_jq_variable_offenders(path: Path) -> list[tuple[int, str]]:
    """Flag jq expressions built into a PowerShell variable with bad quoting."""
    if path.suffix != ".ps1":
        return []
    offenders: list[tuple[int, str]] = []
    for number, raw in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), start=1):
        if raw.lstrip().startswith("#"):
            continue
        match = PS_JQ_VARIABLE.match(raw)
        if match is None:
            continue
        body = match.group("body")
        if not JQ_SHAPE.search(body):
            continue
        if "'" in body or '\\"' in raw:
            offenders.append((number, raw.strip()))
        if re.search(r"\$(?:ArtifactName|\w+)\b", body) and '"' in body:
            # Interpolating a value into a jq string: the same class, one
            # quoting layer up.
            offenders.append((number, raw.strip()))
    return offenders


def _ps_variable_jq_args(path: Path) -> list[tuple[int, str]]:
    """``--jq $expr`` hands the shell the job of quoting a jq program."""
    if path.suffix != ".ps1":
        return []
    # Both shapes: `--jq $q` and the arg-array form `"--jq", $q`.
    pattern = re.compile(r"--jq[\"']?\s*,?\s*(?P<arg>\$\S+)")
    offenders: list[tuple[int, str]] = []
    for number, raw in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), start=1):
        if raw.lstrip().startswith("#"):
            continue
        if pattern.search(raw):
            offenders.append((number, raw.strip()))
    return offenders


def test_the_original_defect_is_flagged(tmp_path: Path):
    """Discriminator: the exact pre-fix line from run 46741378506 must fail.

    Without this, a broken extractor could report "clean" forever.
    """
    bad = tmp_path / "old_script.ps1"
    bad.write_text(
        '$artifactsQuery = "[.artifacts[] | select(.name == \'$ArtifactName\')] | length"\n'
        'Invoke-Gh @("api", "repos/$repo/actions/runs/$RunId/artifacts", "--jq", $artifactsQuery)\n',
        encoding="utf-8",
    )
    assert _ps_jq_variable_offenders(bad), "the pre-fix variable assignment must be flagged"
    assert _ps_variable_jq_args(bad), "passing a variable to --jq must be flagged"


@pytest.mark.parametrize("path", [p for p in _iter_sources()], ids=lambda p: p.name)
def test_no_powershell_jq_expression_is_built_by_hand(path: Path):
    """The class that actually broke: a jq program assembled in PowerShell."""
    offenders = _ps_jq_variable_offenders(path) + _ps_variable_jq_args(path)
    assert not offenders, (
        f"{path.relative_to(REPO_ROOT)}: do not build a jq program in PowerShell; fetch the "
        f"JSON with `gh api` and filter with ConvertFrom-Json: {offenders}"
    )


@pytest.mark.parametrize("path", [p for p in _iter_sources()], ids=lambda p: p.name)
def test_no_single_quoted_literal_inside_a_jq_expression(path: Path):
    """The exact defect from run 46741378506."""
    offenders = _single_quote_offenders(_extract_expressions(path))
    assert not offenders, (
        f"{path.relative_to(REPO_ROOT)}: jq only accepts double-quoted string literals; "
        f"single quotes make the runner fail to parse the expression: {offenders}"
    )


@pytest.mark.parametrize("path", [p for p in _iter_sources()], ids=lambda p: p.name)
def test_no_value_is_interpolated_into_a_jq_string(path: Path):
    """``select(.name == "$asset")`` is the same class one shell quoting layer up."""
    offenders = _interpolation_offenders(_extract_expressions(path))
    assert not offenders, (
        f"{path.relative_to(REPO_ROOT)}: a shell/PowerShell value is interpolated into a jq "
        f"string; filter the JSON outside jq instead: {offenders}"
    )


@pytest.mark.skipif(shutil.which("jq") is None, reason="jq is not installed on this host")
@pytest.mark.parametrize("path", [p for p in _iter_sources()], ids=lambda p: p.name)
def test_jq_parses_every_expression(path: Path):
    """Runtime half: ask the real jq to compile the expression."""
    jq = shutil.which("jq")
    assert jq is not None
    for line, expr in _extract_expressions(path):
        completed_runs = []
        for payload in SAMPLE_PAYLOADS:
            completed = subprocess.run(
                [jq, "-e", expr],
                input=payload,
                capture_output=True,
                text=True,
                check=False,
            )
            assert "unexpected token" not in completed.stderr, (
                f"{path.relative_to(REPO_ROOT)}:{line}: {completed.stderr.strip()}"
            )
            completed_runs.append(completed)
        # An expression belongs to one shape (object OR array). A type error
        # on the other shape is expected and must not fail the compile gate.
        assert any(run.returncode in (0, 1, 4) for run in completed_runs), (
            f"{path.relative_to(REPO_ROOT)}:{line}: jq rejected the expression {expr!r}: "
            + " | ".join(run.stderr.strip() for run in completed_runs)
        )
