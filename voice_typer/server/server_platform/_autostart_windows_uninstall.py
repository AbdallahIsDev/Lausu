"""Uninstaller helpers for the Windows autostart entries."""

from __future__ import annotations

import contextlib
import logging

from voice_typer.server._paths import APP_IDENTIFIER, APP_RDNN_ROOT

log = logging.getLogger(__name__)


def _delete_runkeys_matching(predicate, *, open_log: str, deleted_log: str, failed_log: str) -> list[str]:
    """Delete every HKCU Run value ``predicate(name, value)`` accepts."""
    try:
        import winreg
    except ImportError:
        return []  # not Windows, caller logs + exits 0
    deleted: list[str] = []
    try:
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0,
            winreg.KEY_ALL_ACCESS,
        )
    except OSError as exc:
        log.warning(open_log, exc)
        return deleted
    try:
        i = 0
        while True:
            try:
                name, value, _vtype = winreg.EnumValue(key, i)
            except OSError:
                # End of enumeration (Windows signals via OSError).
                break
            if predicate(name, value):
                try:
                    winreg.DeleteValue(key, name)
                    deleted.append(name)
                    log.info(deleted_log, name)
                    # Don't increment i, the next value shifts into the slot.
                    continue
                except OSError as exc:
                    log.warning(failed_log, name, exc)
            i += 1
    finally:
        with contextlib.suppress(OSError):
            winreg.CloseKey(key)
    return deleted


def _unregister_all_lausu_runkeys() -> list[str]:
    """Remove ALL Lausu HKCU Run-key entries."""
    return _delete_runkeys_matching(
        lambda name, value: isinstance(name, str) and name.startswith((APP_IDENTIFIER, APP_RDNN_ROOT)),
        open_log="[UNINSTALL] Could not open HKCU Run key for cleanup: %s",
        deleted_log="[UNINSTALL] Removed HKCU Run key: %s",
        failed_log="[UNINSTALL] Failed to delete HKCU Run key %r: %s",
    )


def _unregister_all_lausu_tasks() -> list[str]:
    """Remove ALL Lausu Task Scheduler tasks."""
    try:
        from voice_typer.server import task_scheduler
    except Exception as exc:  # pragma: no cover, defensive
        log.warning("[UNINSTALL] task_scheduler import failed: %s", exc)
        return []
    if not task_scheduler.is_supported():
        return []
    import subprocess

    from voice_typer.server.server_platform.autostart import _windows_create_no_window_flags as _create_no_window_flags

    deleted: list[str] = []
    try:
        # PowerShell pipeline: Get-ScheduledTask returns matching tasks,
        ps_cmd = (
            f"Get-ScheduledTask -TaskName '{APP_IDENTIFIER}*','{APP_RDNN_ROOT}*' "
            "-ErrorAction SilentlyContinue | "
            "ForEach-Object { schtasks.exe /Delete /TN $_.TaskName /F; "
            "Write-Output $_.TaskName }"
        )
        result = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                ps_cmd,
            ],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
            # CREATE_NO_WINDOW (0x08000000) prevents a console
            creationflags=_create_no_window_flags(),
        )
        if result.returncode == 0:
            for line in (result.stdout or "").splitlines():
                line = line.strip()
                if line.startswith((APP_IDENTIFIER, APP_RDNN_ROOT)):
                    deleted.append(line)
                    log.info("[UNINSTALL] Removed Task Scheduler task: %s", line)
        else:
            log.warning(
                "[UNINSTALL] PowerShell task sweep failed (rc=%s): %s",
                result.returncode,
                (result.stderr or "").strip(),
            )
    except (OSError, subprocess.SubprocessError) as exc:
        log.warning("[UNINSTALL] Task Scheduler sweep raised: %s", exc)
    return deleted
