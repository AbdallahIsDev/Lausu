"""``history_db._backup_before_migration``."""

from __future__ import annotations

import logging
import os
import stat
import sys

import pytest


@pytest.fixture
def db(tmp_path):
    """Create a HistoryDB with a temp path."""
    from voice_typer.server.history_db import HistoryDB

    db_instance = HistoryDB(db_path=tmp_path / "test_history.db")
    yield db_instance
    db_instance.close()


def _is_linux() -> bool:
    return sys.platform.startswith("linux")


class TestSecureCopyDbFile:
    """Direct unit tests for the ``_secure_copy_db_file`` helper."""

    def test_copies_bytesfaithfully(self, tmp_path):
        """A normal file copy preserves bytes exactly on every platform."""
        from voice_typer.server.history_db import _secure_copy_db_file

        src = tmp_path / "src.bin"
        dst = tmp_path / "dst.bin"
        payload = b"hello\x00\x01\x02world" * 1024  # ~11 KB
        src.write_bytes(payload)

        _secure_copy_db_file(src, dst)

        assert dst.read_bytes() == payload

    @pytest.mark.skipif(
        not sys.platform.startswith("linux"),
        reason="0o600 mode-bit assertion is POSIX-only (Windows uses ACLs)",
    )
    def test_sets_0o600_perms_on_posix(self, tmp_path):
        """On POSIX, the secure copy sets mode 0o600 on the copy."""
        from voice_typer.server.history_db import _secure_copy_db_file

        src = tmp_path / "src.bin"
        dst = tmp_path / "dst.bin"
        payload = b"hello\x00\x01\x02world" * 1024  # ~11 KB
        src.write_bytes(payload)

        _secure_copy_db_file(src, dst)

        mode = stat.S_IMODE(os.lstat(dst).st_mode)
        assert mode == 0o600, f"expected 0o600, got {oct(mode)}"

    def test_refuses_to_follow_source_symlink_posix(self, tmp_path):
        """On POSIX, a symlink source raises OSError (ELOOP) at open time."""
        if not _is_linux():
            pytest.skip("O_NOFOLLOW enforcement is POSIX-only")
        from voice_typer.server.history_db import _secure_copy_db_file

        target = tmp_path / "target.bin"
        target.write_bytes(b"secret")
        link = tmp_path / "link.bin"
        link.symlink_to(target)

        with pytest.raises(OSError):
            _secure_copy_db_file(link, tmp_path / "out.bin")

    def test_refuses_to_write_through_destination_symlink_posix(self, tmp_path):
        """On POSIX, a symlink destination raises OSError (ELOOP) at open time."""
        if not _is_linux():
            pytest.skip("O_NOFOLLOW enforcement is POSIX-only")
        from voice_typer.server.history_db import _secure_copy_db_file

        src = tmp_path / "src.bin"
        src.write_bytes(b"payload")
        # Plant a symlink where the backup would land, the secure copy
        target = tmp_path / "exfil-target.bin"
        link = tmp_path / "out.bin"
        link.symlink_to(target)

        with pytest.raises(OSError):
            _secure_copy_db_file(src, link)
        # The attacker's target must NOT have been written.
        assert not target.exists() or target.read_bytes() == b""


# ─_backup_before_migration integration tests ─────────────────────────────


class TestBackupBeforeMigrationSecure:
    """Migration backups are verified SQLite snapshots in ``db/backup``."""

    def test_backup_uses_live_connection_snapshot(self, db):
        import sqlite3

        conn = sqlite3.connect(str(db.db_path))
        try:
            conn.execute("CREATE TABLE backup_probe (value TEXT NOT NULL)")
            conn.execute("INSERT INTO backup_probe VALUES ('snapshot')")
            conn.commit()

            backup = db._backup_before_migration(2, conn)
        finally:
            conn.close()

        assert backup is not None
        assert backup.parent == db.db_path.parent / "backup"
        check = sqlite3.connect(f"file:{backup}?mode=ro", uri=True)
        try:
            assert check.execute("PRAGMA quick_check").fetchone()[0] == "ok"
            assert check.execute("SELECT value FROM backup_probe").fetchone()[0] == "snapshot"
        finally:
            check.close()

    def test_backup_file_has_private_posix_permissions(self, db):
        if os.name == "nt":
            pytest.skip("POSIX mode-bit assertion; Windows uses directory ACLs")
        import sqlite3

        conn = sqlite3.connect(str(db.db_path))
        try:
            backup = db._backup_before_migration(2, conn)
        finally:
            conn.close()

        assert backup is not None
        mode = stat.S_IMODE(os.lstat(backup).st_mode)
        assert mode == 0o600, f"expected 0o600, got {oct(mode)}"

    def test_failed_snapshot_removes_partial_temp_file(self, db, caplog):
        import sqlite3

        conn = sqlite3.connect(str(db.db_path))
        conn.close()

        with caplog.at_level(
            logging.WARNING,
            logger="voice_typer.server.history_db_internals.db_backups",
        ):
            assert db._backup_before_migration(2, conn) is None

        assert any("Pre-migration backup failed" in record.getMessage() for record in caplog.records)
        assert not list((db.db_path.parent / "backup").glob(".*.tmp"))


class TestSecureCopyDbFileSingleDefinition:
    """``history_db.py``."""

    def test_secure_copy_db_file_defined_exactly_once(self):
        import inspect

        from voice_typer.server import history_db
        from voice_typer.server.history_db_internals import corruption_recovery

        facade_source = inspect.getsource(history_db)
        impl_source = inspect.getsource(corruption_recovery)
        total = facade_source.count("def _secure_copy_db_file(") + impl_source.count("def _secure_copy_db_file(")
        assert total == 1, (
            f"expected exactly 1 definition of "
            f"_secure_copy_db_file across history_db + "
            f"history_db_internals.corruption_recovery, found {total}. The "
            f"module must not contain duplicate definitions (the second "
            f"silently shadows the first)."
        )
        assert history_db._secure_copy_db_file is corruption_recovery._secure_copy_db_file, (
            "history_db._secure_copy_db_file must be the SAME function object as "
            "the corruption_recovery definition (re-export, not a copy)."
        )
