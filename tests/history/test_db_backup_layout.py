"""Verified pre-migration backups live in db/backup and are pruned after success."""

from __future__ import annotations

import os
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


def test_pruning_stale_legacy_backups_removes_their_sidecars(tmp_path: Path) -> None:
    path, conn = _db(tmp_path)
    try:
        for version in (5, 6):
            for suffix in ("", "-wal", "-shm"):
                legacy = path.with_name(f"{path.name}.pre-migration-v{version}.bak{suffix}")
                legacy.write_bytes(f"legacy-v{version}{suffix}".encode())
                os.utime(legacy, ns=(1_600_000_000_000_000_000, 1_600_000_000_000_000_000))
        moved = db_backups.relocate_legacy_backups(path)
        newest = db_backups.create_verified_backup(path, conn, 7)
    finally:
        conn.close()

    assert len(moved) == 6
    assert newest is not None
    db_backups.prune_verified_backups(path)

    assert newest.exists()
    for version in (5, 6):
        for suffix in ("", "-wal", "-shm"):
            assert not (path.parent / "backup" / f"{path.name}.pre-migration-v{version}.bak{suffix}").exists()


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
    for version in (5, 6):
        for suffix in ("", "-wal", "-shm"):
            legacy = path.with_name(f"{path.name}.pre-migration-v{version}.bak{suffix}")
            legacy.write_bytes(f"legacy-v{version}{suffix}".encode())
    moved = db_backups.relocate_legacy_backups(path)
    assert len(moved) == 6
    for version in (5, 6):
        for suffix in ("", "-wal", "-shm"):
            name = f"{path.name}.pre-migration-v{version}.bak{suffix}"
            assert not path.with_name(name).exists()
            assert (path.parent / "backup" / name).read_bytes() == f"legacy-v{version}{suffix}".encode()
    assert db_backups.relocate_legacy_backups(path) == []


def test_legacy_move_does_not_overwrite_a_destination_created_after_check(tmp_path: Path, monkeypatch) -> None:
    path = tmp_path / "history.db"
    source = path.with_name(f"{path.name}.pre-migration-v5.bak")
    source.write_bytes(b"legacy")
    destination = tmp_path / "backup" / source.name
    original_exists = Path.exists
    destination_created = False

    def exists_with_race(candidate: Path) -> bool:
        nonlocal destination_created
        if candidate == destination and not destination_created:
            destination.write_bytes(b"concurrent")
            destination_created = True
            return False
        return original_exists(candidate)

    monkeypatch.setattr(Path, "exists", exists_with_race)

    moved = db_backups.relocate_legacy_backups(path)

    assert moved == []
    assert source.read_bytes() == b"legacy"
    assert destination.read_bytes() == b"concurrent"


def test_gdpr_inventory_uses_new_backup_location(tmp_path: Path) -> None:
    from voice_typer.server._user_data_files import _GDPR_PERSONAL_GLOBS

    path, conn = _db(tmp_path)
    try:
        backup = db_backups.create_verified_backup(path, conn, 1)
    finally:
        conn.close()
    assert backup is not None
    assert backup.parent == path.parent / "backup"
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


def test_history_db_opens_when_legacy_backup_directory_creation_fails(tmp_path: Path, monkeypatch, caplog) -> None:
    from voice_typer.server.history_db import HistoryDB

    path = tmp_path / "history.db"

    def fail_directory(_path: Path) -> Path:
        raise PermissionError("backup directory denied")

    monkeypatch.setattr(db_backups, "ensure_backup_dir", fail_directory)
    with caplog.at_level("WARNING", logger="voice_typer.server.history_db"):
        db = HistoryDB(db_path=path)
    try:
        assert db.db_path == path
        assert path.is_file()
    finally:
        db.close()

    warnings = [record for record in caplog.records if "Legacy backup relocation failed" in record.getMessage()]
    assert len(warnings) == 1


def test_history_db_opens_when_legacy_backup_link_fails(tmp_path: Path, monkeypatch, caplog) -> None:
    from voice_typer.server.history_db import HistoryDB

    path = tmp_path / "history.db"
    source = path.with_name(f"{path.name}.pre-migration-v5.bak")
    source.write_bytes(b"legacy backup")

    def fail_link(*_args, **_kwargs) -> None:
        raise NotImplementedError("hard links unavailable")

    monkeypatch.setattr(db_backups.os, "link", fail_link)
    with caplog.at_level("WARNING", logger="voice_typer.server.history_db"):
        db = HistoryDB(db_path=path)
    try:
        assert db.db_path == path
        assert path.is_file()
        assert source.read_bytes() == b"legacy backup"
    finally:
        db.close()

    warnings = [record for record in caplog.records if "Legacy backup relocation failed" in record.getMessage()]
    assert len(warnings) == 1
