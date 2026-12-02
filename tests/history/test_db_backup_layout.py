"""Verified pre-migration backups live in db/backup and are pruned after success."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from voice_typer.server.history_db_internals import db_backups


def _db(tmp_path: Path, version: int = 1) -> tuple[Path, sqlite3.Connection]:
    path = tmp_path / "history.db"
    conn = sqlite3.connect(str(path))
    conn.execute("CREATE TABLE schema_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    conn.execute("INSERT INTO schema_meta VALUES ('version', ?)", (str(version),))
    conn.execute("CREATE TABLE transcriptions (text TEXT NOT NULL)")
    conn.execute("INSERT INTO transcriptions VALUES ('before')")
    conn.commit()
    return path, conn


def test_first_backup_is_verified_in_backup_subdir(tmp_path: Path) -> None:
    path, conn = _db(tmp_path)
    try:
        backup = db_backups.create_verified_backup(path, conn, 1)
    finally:
        conn.close()
    assert backup is not None
    assert backup.parent == path.parent / "backup"
    assert backup.name.startswith(f"{path.name}.pre-migration-v1-")
    check = sqlite3.connect(f"file:{backup}?mode=ro", uri=True)
    try:
        assert check.execute("PRAGMA quick_check").fetchone()[0] == "ok"
        assert check.execute("SELECT text FROM transcriptions").fetchone()[0] == "before"
    finally:
        check.close()


def test_second_backup_prunes_older_only_after_success(tmp_path: Path) -> None:
    path, conn = _db(tmp_path)
    try:
        first = db_backups.create_verified_backup(path, conn, 1)
        second = db_backups.create_verified_backup(path, conn, 2)
    finally:
        conn.close()
    assert first is not None and second is not None
    db_backups.prune_verified_backups(path)
    assert not first.exists()
    assert second.exists()


def test_failed_backup_keeps_existing_files(tmp_path: Path) -> None:
    path, conn = _db(tmp_path)
    try:
        first = db_backups.create_verified_backup(path, conn, 1)
    finally:
        conn.close()
    assert first is not None
    db_backups.prune_verified_backups(path, backup_succeeded=False)
    assert first.exists()


def test_legacy_files_are_moved_without_overwrite(tmp_path: Path) -> None:
    path, conn = _db(tmp_path)
    conn.close()
    for suffix in ("", "-wal", "-shm"):
        legacy = path.with_name(f"{path.name}.pre-migration-v5.bak{suffix}")
        legacy.write_bytes(f"legacy{suffix}".encode())
    moved = db_backups.relocate_legacy_backups(path)
    assert len(moved) == 3
    for suffix in ("", "-wal", "-shm"):
        assert not path.with_name(f"{path.name}.pre-migration-v5.bak{suffix}").exists()
        assert (path.parent / "backup" / f"{path.name}.pre-migration-v5.bak{suffix}").read_bytes() == (
            f"legacy{suffix}".encode()
        )
    assert db_backups.relocate_legacy_backups(path) == []


def test_find_backups_and_gdpr_inventory_use_new_location(tmp_path: Path) -> None:
    from voice_typer.server._user_data_files import _GDPR_PERSONAL_GLOBS

    path, conn = _db(tmp_path)
    try:
        backup = db_backups.create_verified_backup(path, conn, 1)
    finally:
        conn.close()
    assert backup is not None
    assert db_backups.find_backups(path) == [backup]
    assert "db/backup/history.db.pre-migration-v*.bak" in _GDPR_PERSONAL_GLOBS


def test_live_db_files_are_untouched(tmp_path: Path) -> None:
    path, conn = _db(tmp_path)
    before = path.read_bytes()
    try:
        db_backups.create_verified_backup(path, conn, 1)
        db_backups.prune_verified_backups(path)
    finally:
        conn.close()
    assert path.read_bytes() == before
