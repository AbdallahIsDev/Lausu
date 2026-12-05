"""A log field name must survive the redaction filter.

The log redactor masks any bare 20+ char ``word=`` token as a possible secret
(``secret_patterns._KEY_PATTERNS``), so ``configured_gpu_layers=99`` printed as
``***=99`` and the field name disappeared from the line — the same class as the
Rust C-LOG-7 Job Object flag. The value was never secret; the NAME was eaten.

This guard renders every ``log.<level>`` format string in the server, runs it
through the real :class:`PIIRedactionFilter`, and fails when a ``name=`` key
from the format string is missing from the filtered text.
"""

from __future__ import annotations

import ast
import logging
import re
from pathlib import Path

import pytest
from voice_typer.server.security import PIIRedactionFilter

REPO_ROOT = Path(__file__).resolve().parents[2]
SERVER_DIR = REPO_ROOT / "voice_typer" / "server"
KEY = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)=")
# printf placeholders a logging format string can carry.
PLACEHOLDER = re.compile(r"%[-#0 +]*(?:\d+|\*)?(?:\.(?:\d+|\*))?[hlL]?[diouxXeEfFgGcrsa%]")

LOG_METHODS = frozenset({"debug", "info", "warning", "error", "exception", "critical"})


def _log_format_strings() -> list[tuple[str, int, str]]:
    """Every ``log.<level>(...)`` first-argument string, with file and line."""
    found: list[tuple[str, int, str]] = []
    for path in sorted(SERVER_DIR.rglob("*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:  # pragma: no cover - a broken file fails elsewhere
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            if not isinstance(func, ast.Attribute) or func.attr not in LOG_METHODS:
                continue
            if not node.args:
                continue
            first = node.args[0]
            if isinstance(first, ast.Constant) and isinstance(first.value, str):
                found.append((str(path.relative_to(REPO_ROOT)), node.lineno, first.value))
            elif isinstance(first, ast.JoinedStr):
                literal = "".join(part.value for part in first.values if isinstance(part, ast.Constant))
                found.append((str(path.relative_to(REPO_ROOT)), node.lineno, literal))
    return found


def _render(fmt: str) -> str:
    """Fill placeholders with neutral text so the line can be filtered."""
    def _sub(match: re.Match[str]) -> str:
        spec = match.group(0)
        if spec == "%%":
            return "%"
        return "v" if spec[-1] in "sr" else "1"

    return PLACEHOLDER.sub(_sub, fmt)


def _filtered(message: str) -> str:
    record = logging.LogRecord(
        name="voice_typer.guard",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg=message,
        args=(),
        exc_info=None,
    )
    PIIRedactionFilter().filter(record)
    return str(record.msg)


def test_the_scanner_sees_the_log_lines():
    strings = _log_format_strings()
    assert len(strings) > 300, f"only found {len(strings)} log format strings; the scanner is broken"
    assert any("gpu_layers_cfg" in fmt for _p, _l, fmt in strings)


@pytest.mark.parametrize(
    ("path", "line", "fmt"),
    _log_format_strings(),
    ids=lambda value: str(value)[:60] if isinstance(value, (str, int)) else "fmt",
)
def test_no_log_field_name_is_redacted(path: str, line: int, fmt: str) -> None:
    keys = {match.group(1) for match in KEY.finditer(fmt) if len(match.group(1)) >= 2}
    if not keys:
        return
    rendered = _filtered(_render(fmt))
    missing = sorted(key for key in keys if f"{key}=" not in rendered)
    assert not missing, (
        f"{path}:{line}: the redaction filter ate the field name(s) {missing}; "
        f"a 20+ char key is masked as a secret. Rename it to under 20 chars. "
        f"filtered={rendered!r}"
    )


def test_the_old_field_name_would_have_been_eaten():
    """Discriminator: prove the guard catches the exact pre-fix line."""
    old = (
        "[TRANSLATE] done: in=%d out=%d chars configured_backend=%s "
        "configured_gpu_layers=%s prompt_tokens=%d"
    )
    rendered = _filtered(_render(old))
    assert "configured_gpu_layers=" not in rendered
    assert "***" in rendered


def test_inert_reason_field_survives_the_real_filter() -> None:
    """Every fixed inert reason prints with an intact field name (13c)."""
    from voice_typer.server.translation.incremental_session import INERT_REASONS

    assert len(INERT_REASONS) == 11
    for reason in sorted(INERT_REASONS):
        assert len("reason") < 20
        line = f"[TRANSLATE] incremental inert: reason={reason}"
        assert _filtered(line) == line


def test_failure_reason_field_survives_the_real_filter() -> None:
    """Every fixed failure reason prints with an intact field name (13e/13h)."""
    from voice_typer.server.translation.incremental import FAIL_REASONS

    assert len(FAIL_REASONS) == 9
    assert len("fail_reason") < 20 and len("fail_chunk") < 20
    for reason in sorted(FAIL_REASONS):
        line = f"[TRANSLATE] incremental done: fallback=failed fail_reason={reason} fail_chunk=1"
        assert _filtered(line) == line
