"""Public top-level accessors for the ``config`` package."""

from __future__ import annotations

import logging
import shutil
from pathlib import Path
from typing import TYPE_CHECKING

from voice_typer.server._user_data_files import (
    _LEGACY_RECOVERY_FILENAME,
    _RECOVERY_FILENAME,
    _USER_DATA_FILES,
)
from voice_typer.server.config._defaults import _USER_DATA_DIRS

if TYPE_CHECKING:  # pragma: no cover, typing-only, never imported at runtime
    pass

log = logging.getLogger("voice_typer.server.config")


def _legacy_voice_typer_dir() -> Path:
    """canonical ``~/.lausu`` path used by the legacy migration"""
    return Path.home() / ".lausu"


def _prune_kept_backups(directory: Path, *, prefix: str, keep: int) -> None:
    """prune oldest backup files in ``directory`` whose name"""
    candidates = sorted(directory.glob(f"{prefix}*"))
    if len(candidates) <= keep:
        return
    # Sort newest-first (mtime desc, name asc as tie-breaker).
    candidates.sort(key=lambda p: (-p.stat().st_mtime, p.name))
    for stale in candidates[keep:]:
        try:
            stale.unlink()
        except OSError:
            # Best-effort: skip un-prunable files (locked, permission
            continue


def purge_user_data(*, remove_config_dir: bool = False) -> dict[str, list[str]]:
    """remove all user-data files / subdirs created by Lausu."""
    removed: list[str] = []
    missing: list[str] = []
    errors: list[str] = []

    # ``_config_dir`` is re-exported by ``config/__init__.py`` and is
    import voice_typer.server.config as _cfg

    base = _cfg._config_dir()
    for name in _USER_DATA_FILES:
        path = base / name
        if not path.exists():
            missing.append(str(path))
            continue
        try:
            path.unlink()
            removed.append(str(path))
        except OSError as e:
            errors.append(f"{path}: {e}")

    for name in _USER_DATA_DIRS:
        path = base / name
        if not path.exists():
            missing.append(str(path))
            continue
        try:
            shutil.rmtree(path)
            removed.append(str(path))
        except OSError as e:
            errors.append(f"{path}: {e}")

    # Also clean up any versioned / corrupt / pre-migration backups
    if base.exists():
        for entry in base.iterdir():
            name = entry.name
            if name == "config.json":
                continue  # already handled above
            if not (
                name.startswith("config.json.")
                or name.startswith("history.db.corrupt-")
                or name.startswith("history.db.pre-migration-v")
                # The crash-recovery quarantine pattern uses the
                or name.startswith(f"{_RECOVERY_FILENAME}.corrupt")
                # Pre-migration installs quarantined the corrupt file
                or name.startswith(f"{_LEGACY_RECOVERY_FILENAME}.corrupt")
            ):
                continue
            if entry.is_dir():
                continue
            try:
                entry.unlink()
                removed.append(str(entry))
            except OSError as e:
                errors.append(f"{entry}: {e}")

    if remove_config_dir and base.exists():
        try:
            shutil.rmtree(base)
            removed.append(str(base))
        except OSError as e:
            errors.append(f"{base}: {e}")

    return {"removed": removed, "missing": missing, "errors": errors}
