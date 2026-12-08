"""Schema-v8 per-row Stage B status + bounded self-heal retry."""

from __future__ import annotations

import sqlite3
from types import SimpleNamespace

import pytest
from voice_typer.server.history_db import HistoryDB
from voice_typer.server.history_db_internals.schema import _CURRENT_SCHEMA_VERSION
from voice_typer.server.translation import lifecycle, self_heal, service as svc


def _config():
    return SimpleNamespace(
        translation_enabled=True,
        translation_model="index-translate-2b-q4-k-m",
        translation_model_path="",
        translation_runtime_path="",
        translation_glossary="",
        translation_target_language="en",
        language="ar",
        model_size="turbo",
        asr_backend="whisper",
    )


@pytest.fixture
def db(tmp_path):
    instance = HistoryDB(db_path=tmp_path / "status.db")
    yield instance
    instance.close()


def _latest_id(db) -> int:
    return int(db.get_recent(limit=1)[0]["id"])


class TestTranslationStatusSchema:
    def test_fresh_db_is_v8_with_status_column(self, tmp_path):
        path = tmp_path / "fresh.db"
        instance = HistoryDB(db_path=path)
        instance.close()
        conn = sqlite3.connect(str(path))
        try:
            version = conn.execute("SELECT value FROM schema_meta WHERE key='version'").fetchone()[0]
            columns = {row[1] for row in conn.execute("PRAGMA table_info(transcriptions)")}
            assert int(version) == _CURRENT_SCHEMA_VERSION == 8
            assert "translation_status" in columns
        finally:
            conn.close()

    def test_translated_row_derives_status_from_original(self, db):
        db.add_transcription("the translated final", original_text="النص الأصلي")
        db.flush()
        row = db.get_recent(limit=1)[0]
        assert row["translation_status"] == "translated"
        full = db.get_transcription_text(row["id"])
        assert full["translation_status"] == "translated"

    def test_plain_row_stays_legacy_unknown(self, db):
        db.add_transcription("plain dictation")
        db.flush()
        assert db.get_recent(limit=1)[0]["translation_status"] == ""

    def test_upgrade_from_v7_backfills_empty_status(self, tmp_path):
        path = tmp_path / "v7.db"
        conn = sqlite3.connect(str(path))
        conn.execute(
            """
            CREATE TABLE transcriptions (
                id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP, duration REAL DEFAULT 0,
                model TEXT DEFAULT '', device TEXT DEFAULT '', word_count INTEGER DEFAULT 0,
                char_count INTEGER DEFAULT 0, favorite INTEGER DEFAULT 0,
                language TEXT DEFAULT '', text_is_encrypted BOOLEAN DEFAULT 0,
                kind TEXT DEFAULT 'dictation', source_type TEXT, source_title TEXT,
                source_url TEXT, file_name TEXT, thumbnail_url TEXT,
                media_duration_seconds REAL, processing_seconds REAL,
                download_seconds REAL, method TEXT, original_text TEXT
            )
            """
        )
        conn.execute("CREATE TABLE schema_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        conn.execute("INSERT INTO schema_meta (key, value) VALUES ('version', '7')")
        conn.execute("INSERT INTO transcriptions (text) VALUES ('old row')")
        conn.commit()
        conn.close()
        instance = HistoryDB(db_path=path)
        try:
            assert instance._init_error is None, instance._init_error
            row = instance.get_recent(limit=1)[0]
            assert row["text"] == "old row"
            assert row["translation_status"] == ""
        finally:
            instance.close()


class TestUpdateTranslation:
    def test_status_only_update_keeps_text(self, db):
        db.add_transcription("source words stay")
        db.flush()
        row_id = _latest_id(db)
        assert db.update_transcription_translation(row_id, status="failed") is True
        full = db.get_transcription_text(row_id)
        assert full["text"] == "source words stay"
        assert full["translation_status"] == "failed"

    def test_text_rewrite_updates_counts_and_status(self, db):
        db.add_transcription("one two")
        db.flush()
        row_id = _latest_id(db)
        assert db.update_transcription_translation(row_id, text="one two three four", status="translated") is True
        row = db.get_recent(limit=1)[0]
        assert row["word_count"] == 4
        assert row["char_count"] == len("one two three four")
        assert row["translation_status"] == "translated"

    def test_unknown_status_and_missing_row_refused(self, db):
        db.add_transcription("keep me")
        db.flush()
        row_id = _latest_id(db)
        assert db.update_transcription_translation(row_id, status="bogus") is False
        assert db.update_transcription_translation(999999, status="failed") is False
        assert db.get_transcription_text(row_id)["translation_status"] == ""


class TestSelfHeal:
    @pytest.fixture
    def ready(self, monkeypatch):
        monkeypatch.setattr(lifecycle, "is_applicable", lambda _cfg: True)
        monkeypatch.setattr(lifecycle, "ensure_translation_loaded", lambda *_a, **_k: True)
        monkeypatch.setattr(
            svc,
            "translate_text_outcome",
            lambda text, *_a, **_k: ("translated text", "translated"),
        )
        return lifecycle

    def test_failed_row_is_translated_and_rewritten(self, db, ready):
        db.add_transcription("النص المصدر")
        db.flush()
        row_id = _latest_id(db)
        assert db.update_transcription_translation(row_id, status="failed") is True
        app = SimpleNamespace(config=_config(), history_db=db)
        assert self_heal.retry_row(app, row_id) == "translated"
        full = db.get_transcription_text(row_id)
        assert full["text"] == "translated text"
        assert full["translation_status"] == "translated"
        assert self_heal.retry_row(app, row_id) == "not-applicable"

    def test_retry_defers_while_recording(self, db, ready):
        db.add_transcription("النص المصدر")
        db.flush()
        row_id = _latest_id(db)
        busy = SimpleNamespace(is_busy=lambda: True)
        app = SimpleNamespace(config=_config(), history_db=db, _busyness=busy)
        assert self_heal.retry_row(app, row_id) == "deferred"
        assert db.get_transcription_text(row_id)["text"] == "النص المصدر"

    def test_schedule_retry_is_single_flight(self, db, ready):
        db.add_transcription("النص المصدر")
        db.flush()
        row_id = _latest_id(db)
        app = SimpleNamespace(config=_config(), history_db=db)
        import threading
        import time

        assert self_heal.schedule_retry(app, row_id) is True
        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline:
            if db.get_transcription_text(row_id)["translation_status"] == "translated":
                break
            time.sleep(0.01)
        assert db.get_transcription_text(row_id)["translation_status"] == "translated"
        assert threading.enumerate() and self_heal._pending == {}
