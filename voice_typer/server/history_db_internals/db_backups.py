"""Verified, latest-only pre-migration backups for the encrypted history DB.

A backup is created with SQLite's online backup API (a consistent snapshot of
a WAL-mode database), checked with ``PRAGMA quick_check``, then atomically
renamed into ``db/backup``. Pruning happens only after a successful new backup
AND a successful migration. Legacy root-level ``.bak*`` files are moved here
without overwriting anything.
"""

from __future__ import annotations

import logging
import os
import sqlite3
import time
from contextlib import suppress
from pathlib import Path

from voice_typer.server.platform_utils import is_windows

log = logging.getLogger(__name__)

BACKUP_SUBDIR = "backup"
LEGACY_SUFFIXES = ("", "-wal", "-shm")


def backup_dir_for(db_path: Path) -> Path:
    return Path(db_path).parent / BACKUP_SUBDIR


def ensure_backup_dir(db_path: Path) -> Path:
    directory = backup_dir_for(db_path)
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _is_ok(path: Path) -> bool:
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    except sqlite3.Error:
        return False
    try:
        return conn.execute("PRAGMA quick_check").fetchone()[0] == "ok"
    except (sqlite3.Error, IndexError, TypeError):
        return False
    finally:
        with suppress(sqlite3.Error):
            conn.close()


def create_verified_backup(db_path: Path, conn: sqlite3.Connection, from_version: int) -> Path | None:
    """Write one verified snapshot into ``db/backup``; never raises."""
    path = Path(db_path)
    temp: Path | None = None
    temp_created = False
    try:
        directory = ensure_backup_dir(path)
        temp = directory / f".{path.name}.backup-{time.time_ns()}.tmp"
        # O_EXCL avoids following or truncating an existing temp path; mode
        # 0o600 keeps the snapshot private before SQLite opens it.
        flags = os.O_CREAT | os.O_EXCL | os.O_RDWR | getattr(os, "O_BINARY", 0)
        temp_fd = os.open(str(temp), flags, 0o600)
        temp_created = True
        try:
            if not is_windows():
                os.chmod(temp, 0o600)
        finally:
            os.close(temp_fd)
        target_conn = sqlite3.connect(str(temp))
        try:
            conn.backup(target_conn)
        finally:
            target_conn.close()
        if not _is_ok(temp):
            log.warning("[HISTORY_DB] Pre-migration backup failed quick_check; no prune")
            return None
        name = f"{path.name}.pre-migration-v{from_version}-{time.time_ns()}.bak"
        final = directory / name
        os.replace(temp, final)
        temp_created = False
        log.info("[HISTORY_DB] Verified pre-migration backup: %s", name)
        return final
    except Exception as exc:
        log.warning("[HISTORY_DB] Pre-migration backup failed: %s", exc, exc_info=True)
        return None
    finally:
        if temp_created and temp is not None:
            with suppress(OSError):
                temp.unlink()


def prune_verified_backups(db_path: Path, *, backup_succeeded: bool = True) -> list[Path]:
    """Keep only the newest verified backup after a successful migration."""
    if not backup_succeeded:
        return []
    directory = backup_dir_for(db_path)
    if not directory.is_dir():
        return []
    try:
        backups = sorted(
            directory.glob(f"{Path(db_path).name}.pre-migration-v*.bak"),
            key=lambda p: (p.stat().st_mtime_ns, p.name),
            reverse=True,
        )
    except OSError:
        return []
    removed: list[Path] = []
    for stale in backups[1:]:
        try:
            stale.unlink()
        except FileNotFoundError:
            pass
        except OSError:
            continue
        else:
            removed.append(stale)
        for suffix in LEGACY_SUFFIXES[1:]:
            with suppress(OSError):
                stale.with_name(f"{stale.name}{suffix}").unlink()
    return removed


def relocate_legacy_backups(db_path: Path) -> list[Path]:
    """Move root ``.bak*`` files into ``backup/`` without overwriting."""
    path = Path(db_path)
    directory = ensure_backup_dir(path)
    moved: list[Path] = []
    for suffix in LEGACY_SUFFIXES:
        legacy = path.with_name(f"{path.name}.pre-migration-v*{suffix}")
        for source in path.parent.glob(legacy.name):
            destination = directory / source.name
            if destination.exists():
                continue
            try:
                # `rename` replaces an existing file on Unix. `link` is an
                # atomic create-only operation on the same filesystem, and
                # this destination is a child of the source directory.
                os.link(source, destination, follow_symlinks=False)
                source.unlink()
                moved.append(destination)
            except OSError as exc:
                log.warning("[HISTORY_DB] Could not move legacy backup %s: %s", source.name, exc)
    return moved


def find_backups(db_path: Path) -> list[Path]:
    """Backup candidates, newest first; callers must verify before restoring."""
    directory = backup_dir_for(db_path)
    if not directory.is_dir():
        return []
    return sorted(
        directory.glob(f"{Path(db_path).name}.pre-migration-v*.bak"),
        key=lambda p: (p.stat().st_mtime_ns, p.name),
        reverse=True,
    )


__all__ = [
    "BACKUP_SUBDIR",
    "backup_dir_for",
    "create_verified_backup",
    "ensure_backup_dir",
    "find_backups",
    "prune_verified_backups",
    "relocate_legacy_backups",
]
