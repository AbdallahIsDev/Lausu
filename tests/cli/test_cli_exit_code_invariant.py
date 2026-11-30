"""The exit-code invariant, asserted against the plan's own table.

Owner rule (AGENTS.md, and the §5.1 envelope shapes in `docs/cli-plan.md`):
`{"status":"success"}` exits 0 and `{"status":"failure"}` exits non-zero. An
earlier revision of the plan proposed an exception (`app_start_timeout` at exit
0); the owner rejected it, so this file is the guard that keeps the exception
from coming back - in the document, and in the code Phase -1 already ships.

Two layers on purpose:

* the table itself - every code listed as a failure must carry a non-zero exit,
  and the exit rows must agree with the codes they name;
* the shipped CLI half (`cli_endpoint.py` / `cli_transport.py`) - every
  `CliEndpointError(code, ..., exit_code=N)` must use the exit the table gives
  that code, so a plan edit and a code edit cannot drift apart unnoticed.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
PLAN = REPO_ROOT / "docs" / "cli-plan.md"

PLAN_TEXT = PLAN.read_text(encoding="utf-8")


def _section(start_marker: str, end_marker: str) -> str:
    start = PLAN_TEXT.index(start_marker)
    end = PLAN_TEXT.index(end_marker, start)
    return PLAN_TEXT[start:end]


ERROR_TABLE = _section("Stable error codes with their exact exit", "\n### 5.2")
EXIT_TABLE = _section("### 5.1 Success, failure and exit codes", "Stable error codes with their exact exit")


def _table_rows(block: str) -> list[list[str]]:
    """Cells of every ``| a | b | c |`` row, header and separator skipped."""
    rows: list[list[str]] = []
    for line in block.split("\n"):
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if all(set(c) <= set("-: ") for c in cells):
            continue  # |---|---|
        rows.append(cells)
    return rows


def _error_codes() -> dict[str, int]:
    """`{code: exit}` from the §5.1 stable-error-code table."""
    out: dict[str, int] = {}
    for cells in _table_rows(ERROR_TABLE)[1:]:  # drop the "Error code | Exit | When" header
        name = cells[0].strip("` ")
        exit_raw = cells[1]
        match = re.match(r"^\*{0,2}(\d+)\*{0,2}", exit_raw)
        assert match, f"error code {name!r} has no plain exit number in its table cell: {exit_raw!r}"
        assert name not in out, f"error code {name!r} appears twice in the §5.1 table"
        out[name] = int(match.group(1))
    return out


CODES = _error_codes()


def test_the_error_table_is_parsed_at_all() -> None:
    # A parser that silently matches nothing would make every assertion below
    # vacuously true, so the shape of the table is pinned first.
    assert len(CODES) >= 25, f"only {len(CODES)} error codes parsed from §5.1 - the table moved"
    assert CODES["app_not_running"] == 3
    assert CODES["confirmation_required"] == 4


class TestFailureIsNeverZero:
    """Every row of the §5.1 table describes a `failure` envelope (the section
    header says so and the envelope above it shows `{"status":"failure",...}`)."""

    @pytest.mark.parametrize("code,exit_code", sorted(CODES.items()))
    def test_every_error_code_exits_non_zero(self, code: str, exit_code: int) -> None:
        assert exit_code != 0, (
            f"`{code}` maps to exit 0 in the §5.1 table. The owner's rule is "
            "success = 0 and failure = non-zero, so a scripted caller must never "
            "read a failure as success. If a code should really be success, change "
            "the envelope to `status:success` in the plan and the handler together."
        )

    @pytest.mark.parametrize("code,exit_code", sorted(CODES.items()))
    def test_every_error_code_exits_in_the_documented_range(self, code: str, exit_code: int) -> None:
        assert exit_code in {1, 2, 3, 4}, f"`{code}` exits {exit_code}, outside the §5.1 exit map 0-4"

    def test_exit_zero_row_names_no_error_code(self) -> None:
        success_rows = [cells for cells in _table_rows(EXIT_TABLE)[1:] if cells[0].strip() == "0"]
        assert len(success_rows) == 1, "the §5.1 exit table must have exactly one row for exit 0"
        text = success_rows[0][1]
        assert "Success" in text, f"the exit-0 row no longer describes success: {text!r}"
        quoted = re.findall(r"`([a-z_]+)`", text)
        assert not [name for name in quoted if name in CODES], (
            f"the exit-0 row advertises error code(s) {quoted}; a code belongs on a non-zero row"
        )


class TestExitRowsAgreeWithTheCodeRows:
    """The exit table names specific codes (`app_not_running`,
    `confirmation_required`); those must agree with the per-code table."""

    @pytest.mark.parametrize("exit_value", ["1", "2", "3", "4"])
    def test_codes_named_in_an_exit_row_carry_that_exit(self, exit_value: str) -> None:
        rows = {cells[0].strip(): cells[1] for cells in _table_rows(EXIT_TABLE)[1:]}
        text = rows[exit_value]
        for name in re.findall(r"`([a-z_]{4,})`", text):
            if name in CODES:
                assert CODES[name] == int(exit_value), (
                    f"`{name}` is listed under exit {exit_value} in the exit table but "
                    f"the code table gives it exit {CODES[name]}"
                )


class TestShippedCliHalfMatchesTheTable:
    """Phase -1 already raises §5.1 codes from the CLI side, with an explicit
    ``exit_code``. Read those calls out of the AST - not by grepping text, which
    a docstring mention would defeat - and check each pair against the table."""

    MODULES = (
        REPO_ROOT / "voice_typer" / "server" / "cli_endpoint.py",
        REPO_ROOT / "voice_typer" / "server" / "cli_transport.py",
    )

    def _constant_to_code(self, module_ast: ast.Module) -> dict[str, str]:
        """``APP_NOT_RUNNING = "app_not_running"`` style bindings."""
        table: dict[str, str] = {}
        for node in module_ast.body:
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant):
                for target in node.targets:
                    if isinstance(target, ast.Name) and isinstance(node.value.value, str):
                        table[target.id] = node.value.value
        return table

    def _raises(self, tree: ast.Module) -> list[tuple[str, int]]:
        found: list[tuple[str, int]] = []
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)):
                continue
            if node.func.id != "CliEndpointError":
                continue
            code_arg = node.args[0] if node.args else None
            # `CliEndpointError(APP_NOT_RUNNING, ...)` in the endpoint module and
            # `CliEndpointError(cli_endpoint.APP_NOT_RUNNING, ...)` in the
            # transport are the same code spelled two ways.
            if isinstance(code_arg, ast.Name):
                code_name: str | None = code_arg.id
            elif isinstance(code_arg, ast.Attribute):
                code_name = code_arg.attr
            else:
                code_name = None
            exit_kw = next((kw for kw in node.keywords if kw.arg == "exit_code"), None)
            if code_name is None or exit_kw is None or not isinstance(exit_kw.value, ast.Constant):
                continue
            assert isinstance(exit_kw.value.value, int), "exit_code must be an int literal"
            found.append((code_name, int(exit_kw.value.value)))
        return found

    def test_every_raised_pair_matches_the_plan_table(self) -> None:
        checked = 0
        for path in self.MODULES:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            names = self._constant_to_code(tree)
            for code_name, exit_value in self._raises(tree):
                code = names.get(code_name, code_name.lower())
                assert code in CODES, f"{path.name} raises {code_name} -> `{code}`, which §5.1 does not define"
                assert CODES[code] == exit_value, (
                    f"{path.name} raises `{code}` with exit {exit_value} but the §5.1 table says {CODES[code]}"
                )
                assert exit_value != 0, f"{path.name} raises `{code}` at exit 0 - a failure must exit non-zero"
                checked += 1
        assert checked >= 4, f"only {checked} CliEndpointError raise sites checked - did the transport move?"

    def test_app_not_running_carries_the_not_running_message(self) -> None:
        # The exact §5.1/§5.0 text is a contract; assert it where it is built.
        from voice_typer.server import cli_endpoint

        assert cli_endpoint.APP_NOT_RUNNING == "app_not_running"
        assert CODES[cli_endpoint.APP_NOT_RUNNING] == 3
        assert cli_endpoint.NOT_RUNNING_MESSAGE == "Lausu is not running. Start it and retry."
