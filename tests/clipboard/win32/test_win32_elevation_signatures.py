"""Win64 ctypes signatures for the paste-safety elevation probe."""

from __future__ import annotations

import ctypes
import sys
from unittest.mock import MagicMock

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Win32 ctypes signatures")


def test_real_process_elevation_probe_returns_bool_without_overflow(monkeypatch: pytest.MonkeyPatch) -> None:
    """The pseudo-handle -1 must cross into OpenProcessToken as a HANDLE."""
    from ctypes import wintypes

    import voice_typer.server.clipboard_target_safety as target_pkg
    from voice_typer.server.clipboard_target_safety import targets

    monkeypatch.setattr(target_pkg, "_WE_ELEVATED", None)
    assert isinstance(targets._get_we_elevated(), bool)

    assert ctypes.windll.kernel32.GetCurrentProcess.restype is wintypes.HANDLE
    assert ctypes.windll.advapi32.OpenProcessToken.argtypes[:2] == [wintypes.HANDLE, wintypes.DWORD]
    assert ctypes.windll.advapi32.GetTokenInformation.argtypes[-1] is ctypes.POINTER(wintypes.DWORD)


def test_target_elevated_and_we_are_not_refuses_paste(monkeypatch: pytest.MonkeyPatch) -> None:
    """A synthetic elevated target blocks the real paste-safety entry point."""
    import voice_typer.server.clipboard as clip
    import voice_typer.server.clipboard_target_safety as target_pkg
    from voice_typer.server.clipboard_target_safety import targets

    class _ByRef:
        def __init__(self, obj):
            self._obj = obj

    fake_user32 = MagicMock()
    fake_kernel32 = MagicMock()
    fake_advapi32 = MagicMock()
    fake_windll = MagicMock(user32=fake_user32, kernel32=fake_kernel32, advapi32=fake_advapi32)

    def _foreground():
        return 0x1234

    def _thread_pid(_hwnd, pid_ref):
        pid_ref._obj.value = 4242
        return 1

    def _open_process(_access, _inherit, _pid):
        return 0xABCD

    token_checked = {"calls": 0}

    def _token_info(_token, _cls, buf, _size, ret_len):
        token_checked["calls"] += 1
        if buf is None:
            ret_len._obj.value = 4
        else:
            ctypes.cast(buf, ctypes.POINTER(ctypes.c_uint32))[0] = 1
        return 1

    def _class_name(_hwnd, buf, size):
        buf.value = "Edit"
        return 4

    fake_user32.GetForegroundWindow.side_effect = _foreground
    fake_user32.GetWindowThreadProcessId.side_effect = _thread_pid
    fake_user32.GetClassNameW.side_effect = _class_name
    fake_kernel32.OpenProcess.side_effect = _open_process
    fake_kernel32.OpenProcessToken.side_effect = lambda _proc, _access, tok: setattr(tok._obj, "value", 0x99) or 1
    fake_kernel32.GetLastError.return_value = 0
    fake_kernel32.CloseHandle.return_value = 1
    fake_advapi32.OpenProcessToken.side_effect = fake_kernel32.OpenProcessToken.side_effect
    fake_advapi32.GetTokenInformation.side_effect = _token_info

    monkeypatch.setattr(ctypes, "windll", fake_windll, raising=False)
    monkeypatch.setattr(clip, "is_windows", lambda: True)
    monkeypatch.setattr(target_pkg, "is_windows", lambda: True)
    monkeypatch.setattr(target_pkg, "_WE_ELEVATED", False)
    monkeypatch.setattr(target_pkg, "_PASTE_SAFETY_WARNED", set())
    monkeypatch.setattr(clip, "_is_password_field", lambda *args, **kwargs: False)
    monkeypatch.setattr(clip, "create_unicode_buffer", ctypes.create_unicode_buffer, raising=False)

    assert targets._is_elevated_target(0x1234) is True
    assert token_checked["calls"] == 2

    # The real static entry point used by ClipboardManager.paste().
    assert clip.ClipboardManager._is_safe_paste_target() is False


def test_shared_signatures_cover_all_audited_apis() -> None:
    """Every Win64 handle-returning API the audit touched has a prototype."""
    from ctypes import wintypes

    from voice_typer.server.clipboard_target_safety import win32_signatures as sig

    user32, kernel32 = MagicMock(), MagicMock()
    advapi32, gdi32, imm32 = MagicMock(), MagicMock(), MagicMock()
    shell32, wtsapi32 = MagicMock(), MagicMock()
    sig.configure_process_signatures(kernel32, advapi32)
    sig.configure_window_signatures(user32, kernel32)
    sig.configure_clipboard_signatures(user32, kernel32)
    sig.configure_security_signatures(advapi32, kernel32)
    sig.configure_misc_signatures(user32, kernel32, gdi32=gdi32, imm32=imm32)
    sig.configure_shell_signatures(shell32, kernel32)
    sig.configure_remote_session_signatures(wtsapi32, kernel32, user32)

    assert kernel32.GetCurrentProcess.restype is wintypes.HANDLE
    assert advapi32.OpenProcessToken.argtypes[0] is wintypes.HANDLE
    assert user32.GetForegroundWindow.restype is wintypes.HWND
    assert user32.SetClipboardData.argtypes[1] is wintypes.HANDLE
    assert kernel32.CreateMutexW.restype is wintypes.HANDLE
    assert gdi32.GetDeviceCaps.argtypes[0] is wintypes.HDC
    assert imm32.ImmGetContext.restype is wintypes.HANDLE
    assert shell32.ShellExecuteExW.restype is wintypes.BOOL
    assert kernel32.WTSGetActiveConsoleSessionId.restype is wintypes.DWORD


def test_genuine_api_failure_logged_once_with_windows_error(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """A real API failure still fails open, with a single WARNING and code."""
    import voice_typer.server.clipboard_target_safety as target_pkg
    from voice_typer.server.clipboard_target_safety import targets

    fake_kernel32 = MagicMock()
    fake_kernel32.GetCurrentProcess.return_value = -1
    fake_kernel32.GetLastError.return_value = 5
    fake_advapi32 = MagicMock()
    fake_advapi32.OpenProcessToken.return_value = 0
    fake_windll = MagicMock(kernel32=fake_kernel32, advapi32=fake_advapi32)

    monkeypatch.setattr(ctypes, "windll", fake_windll, raising=False)
    monkeypatch.setattr(target_pkg, "_WE_ELEVATED", None)
    monkeypatch.setattr(target_pkg, "_PASTE_SAFETY_WARNED", set())

    with caplog.at_level("WARNING", logger="voice_typer.server.clipboard"):
        assert targets._get_we_elevated() is False
        assert targets._get_we_elevated() is False

    warnings = [r.message for r in caplog.records if "win_error=5" in r.message]
    assert len(warnings) == 1
    assert "failing open" in warnings[0]
