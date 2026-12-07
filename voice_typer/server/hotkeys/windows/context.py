"""Win32 ctypes context setup helpers for ``WindowsNativeHotkey``."""

from __future__ import annotations

import ctypes
import ctypes.wintypes
from typing import Any


def setup_main_argtypes(user32: Any, kernel32: Any) -> None:
    """Set ``argtypes``/``restype`` for the main Win32 calls used by ``start()``."""
    from ctypes.wintypes import BOOL, DWORD, HWND, INT, UINT, WPARAM

    # BOOL RegisterHotKey(HWND, int, UINT, UINT)
    user32.RegisterHotKey.argtypes = [HWND, INT, UINT, UINT]
    user32.RegisterHotKey.restype = BOOL

    # BOOL UnregisterHotKey(HWND, int)
    user32.UnregisterHotKey.argtypes = [HWND, INT]
    user32.UnregisterHotKey.restype = BOOL

    # BOOL PostThreadMessageW(DWORD threadId, UINT msg, WPARAM, LPARAM)
    user32.PostThreadMessageW.argtypes = [
        DWORD,
        UINT,
        WPARAM,
        ctypes.wintypes.LPARAM,
    ]
    user32.PostThreadMessageW.restype = BOOL

    # DWORD GetLastError(void)
    kernel32.GetLastError.argtypes = []
    kernel32.GetLastError.restype = DWORD

    # SHORT GetAsyncKeyState(int)
    user32.GetAsyncKeyState.argtypes = [INT]
    user32.GetAsyncKeyState.restype = ctypes.c_short

    # VOID Sleep(DWORD)
    kernel32.Sleep.argtypes = [DWORD]
    kernel32.Sleep.restype = None

    # UINT SendInput(UINT cInputs, LPINPUT pInputs, int cbSize), modern
    user32.SendInput.argtypes = [UINT, ctypes.c_void_p, ctypes.c_int]
    user32.SendInput.restype = UINT

    # SHORT GetKeyState(int nVirtKey)
    user32.GetKeyState.argtypes = [INT]
    user32.GetKeyState.restype = ctypes.c_short
