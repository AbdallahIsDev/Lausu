"""Hybrid Win32 clipboard writer: text + image + file list in one open."""

from __future__ import annotations

import logging
from pathlib import Path

log = logging.getLogger(__name__)

CF_UNICODETEXT = 13
CF_DIB = 8
CF_HDROP = 15
_GMEM_MOVEABLE = 0x0002


def is_supported() -> bool:
    from voice_typer.server.platform_utils import is_windows

    return is_windows()


def _png_to_dib_bytes(png_path: Path) -> bytes:
    # Pillow import stays lazy so non-Windows cold import never loads it.
    import io

    from PIL import Image

    with Image.open(png_path) as img:
        buf = io.BytesIO()
        img.convert("RGB").save(buf, format="BMP")
        return buf.getvalue()[14:]


def _set_global_bytes(user32, kernel32, fmt: int, payload: bytes) -> bool:
    import ctypes

    handle = kernel32.GlobalAlloc(_GMEM_MOVEABLE, len(payload) + 1)
    if not handle:
        return False
    locked = kernel32.GlobalLock(handle)
    if not locked:
        kernel32.GlobalFree(handle)
        return False
    try:
        ctypes.memmove(locked, payload, len(payload))
    finally:
        kernel32.GlobalUnlock(handle)
    # OS takes ownership on success; only free when the call fails.
    if not user32.SetClipboardData(fmt, handle):
        kernel32.GlobalFree(handle)
        return False
    return True
