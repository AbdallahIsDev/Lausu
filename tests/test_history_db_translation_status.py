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


@pytest.fixture(autouse=True)
def _reset_self_heal_state():
    self_heal._auto_attempted.clear()
    self_heal._pending.clear()
    yield
    self_heal._auto_attempted.clear()
    self_heal._pending.clear()


class TestUpdateTranslationPreservesOriginal:
    """Task 4a: a rewrite keeps the previous text as original_text (ADR-0030)."""

    def test_plain_rewrite_preserves_previous_text_as_original(self, db):
        db.add_transcription("untranslated source")
        db.flush()
        row_id = _latest_id(db)
        assert db.update_transcription_translation(row_id, status="failed") is True
        assert db.update_transcription_translation(row_id, text="translated final", status="translated") is True
        full = db.get_transcription_text(row_id)
        assert full["text"] == "translated final"
        assert full["translation_status"] == "translated"
        assert full["original_text"] == "untranslated source"

    def test_second_rewrite_never_overwrites_existing_original(self, db):
        db.add_transcription("first source")
        db.flush()
        row_id = _latest_id(db)
        assert db.update_transcription_translation(row_id, text="first translation", status="translated") is True
        assert db.update_transcription_translation(row_id, text="second translation", status="translated") is True
        full = db.get_transcription_text(row_id)
        assert full["text"] == "second translation"
        assert full["original_text"] == "first source"

    def test_existing_original_from_insert_is_preserved(self, db):
        db.add_transcription("final text", original_text="kept original")
        db.flush()
        row_id = _latest_id(db)
        assert db.update_transcription_translation(row_id, text="rewritten final", status="translated") is True
        full = db.get_transcription_text(row_id)
        assert full["text"] == "rewritten final"
        assert full["original_text"] == "kept original"

    def test_status_only_update_never_fabricates_original(self, db):
        db.add_transcription("source words")
        db.flush()
        row_id = _latest_id(db)
        assert db.update_transcription_translation(row_id, status="failed") is True
        full = db.get_transcription_text(row_id)
        assert full["text"] == "source words"
        assert full["translation_status"] == "failed"
        assert "original_text" not in full

    def test_encrypted_rewrite_preserves_original_under_same_dek(self, db, monkeypatch):
        from voice_typer.server import _text_crypto

        dek = bytes(range(32))
        monkeypatch.setattr(_text_crypto, "get_dek_cached", lambda: dek)
        db.add_transcription("encrypted source")
        db.flush()
        row_id = _latest_id(db)
        raw_before = sqlite3.connect(str(db.db_path)).execute(
            "SELECT text_is_encrypted, original_text FROM transcriptions WHERE id = ?", (row_id,)
        ).fetchone()
        assert raw_before[0] == 1
        assert db.update_transcription_translation(row_id, text="translated final", status="translated") is True
        full = db.get_transcription_text(row_id)
        assert full["text"] == "translated final"
        assert full["translation_status"] == "translated"
        assert full["original_text"] == "encrypted source"
        raw_after = sqlite3.connect(str(db.db_path)).execute(
            "SELECT text, original_text FROM transcriptions WHERE id = ?", (row_id,)
        ).fetchone()
        # Stored blobs are ciphertext, never the plaintext source.
        assert "encrypted source" not in raw_after[1]
        assert "translated final" not in raw_after[0]
        assert _text_crypto.decrypt_text(raw_after[1], dek) == "encrypted source"

    def test_encrypted_rewrite_refused_without_dek(self, db, monkeypatch):
        from voice_typer.server import _text_crypto

        dek = bytes(range(32))
        monkeypatch.setattr(_text_crypto, "get_dek_cached", lambda: dek)
        db.add_transcription("encrypted source")
        db.flush()
        row_id = _latest_id(db)
        monkeypatch.setattr(_text_crypto, "get_dek_cached", lambda: None)
        assert db.update_transcription_translation(row_id, text="translated final", status="translated") is False
        monkeypatch.setattr(_text_crypto, "get_dek_cached", lambda: dek)
        full = db.get_transcription_text(row_id)
        assert full["text"] == "encrypted source"
        assert full["translation_status"] == ""
        assert "original_text" not in full

    def test_failed_ids_newest_first_excludes_legacy(self, db):
        for text in ("one", "two", "three", "four"):
            db.add_transcription(text)
        db.flush()
        rows = db.get_recent(limit=10)
        by_text = {row["text"]: row["id"] for row in rows}
        assert db.update_transcription_translation(by_text["two"], status="failed") is True
        assert db.update_transcription_translation(by_text["four"], status="failed") is True
        assert db.get_failed_translation_ids() == [by_text["four"], by_text["two"]]
        assert db.get_failed_translation_ids(limit=1) == [by_text["four"]]


class TestLiveDictationSignal:
    """Task 4b: deferral reads the real app signals, strict-bool only."""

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

    def _failed_row(self, db) -> int:
        db.add_transcription("النص المصدر")
        db.flush()
        row_id = _latest_id(db)
        assert db.update_transcription_translation(row_id, status="failed") is True
        return row_id

    def test_recorder_recording_defers(self, db, ready):
        from voice_typer.server._busyness import BusynessCoordinator

        row_id = self._failed_row(db)
        app = SimpleNamespace(
            config=_config(),
            history_db=db,
            _busyness=BusynessCoordinator(),
            recorder=SimpleNamespace(recording=True),
        )
        assert self_heal._is_recording(app) is True
        assert self_heal.retry_row(app, row_id) == "deferred"
        assert db.get_transcription_text(row_id)["text"] == "النص المصدر"

    def test_busyness_busy_defers_then_idle_proceeds(self, db, ready):
        from voice_typer.server._busyness import BusynessCoordinator

        row_id = self._failed_row(db)
        busyness = BusynessCoordinator()
        app = SimpleNamespace(
            config=_config(),
            history_db=db,
            _busyness=busyness,
            recorder=SimpleNamespace(recording=False),
        )
        busyness.set_busy()
        assert self_heal._is_recording(app) is True
        assert self_heal.retry_row(app, row_id) == "deferred"
        busyness.set_idle()
        assert self_heal._is_recording(app) is False
        assert self_heal.retry_row(app, row_id) == "translated"

    def test_plugin_session_owning_cycle_defers(self, db, ready):
        from tools.internal_plugins._common.bridge.session import PluginSession

        row_id = self._failed_row(db)
        app = SimpleNamespace(config=_config(), history_db=db)
        session = PluginSession(app)
        app._internal_plugin_active_session = session
        with session._lock:
            session._active = True
        assert session.owns_cycle is True
        assert self_heal._is_recording(app) is True
        assert self_heal.retry_row(app, row_id) == "deferred"
        assert db.get_transcription_text(row_id)["translation_status"] == "failed"
        with session._lock:
            session._active = False
        assert session.owns_cycle is False
        assert self_heal._is_recording(app) is False
        assert self_heal.retry_row(app, row_id) == "translated"

    def test_truthy_fake_busy_is_not_recording(self, db, ready):
        row_id = self._failed_row(db)
        app = SimpleNamespace(
            config=_config(),
            history_db=db,
            _busyness=SimpleNamespace(is_busy=lambda: 1),
            recorder=SimpleNamespace(recording=1),
        )
        assert self_heal._is_recording(app) is False
        assert self_heal.retry_row(app, row_id) == "translated"


class TestAutoRetry:
    """Task 4c(ii): failed-only, newest-first, <=5/trigger, once per row/run."""

    @pytest.fixture
    def ready(self, monkeypatch):
        monkeypatch.setattr(lifecycle, "is_applicable", lambda _cfg: True)
        monkeypatch.setattr(lifecycle, "ensure_translation_loaded", lambda *_a, **_k: True)
        monkeypatch.setattr(
            svc,
            "translate_text_outcome",
            lambda text, *_a, **_k: (f"translated:{text}", "translated"),
        )
        return lifecycle

    def _add(self, db, text: str, *, status: str | None = None) -> int:
        db.add_transcription(text)
        db.flush()
        row_id = _latest_id(db)
        if status is not None:
            assert db.update_transcription_translation(row_id, status=status) is True
        return row_id

    def test_newest_first_max_five_and_legacy_skipped(self, db, ready):
        legacy_id = self._add(db, "legacy source")
        failed_ids = [self._add(db, f"failed source {i}", status="failed") for i in range(7)]
        app = SimpleNamespace(config=_config(), history_db=db)

        results = self_heal.run_auto_retry(app)

        assert [row_id for row_id, _ in results] == list(reversed(failed_ids[-5:]))
        assert all(outcome == "translated" for _, outcome in results)
        remaining = db.get_failed_translation_ids(limit=10)
        assert remaining == list(reversed(failed_ids[:2]))
        legacy = db.get_transcription_text(legacy_id)
        assert legacy["text"] == "legacy source"
        assert legacy["translation_status"] == ""

    def test_once_per_row_per_run(self, db, ready):
        row_id = self._add(db, "source words", status="failed")
        app = SimpleNamespace(config=_config(), history_db=db)
        assert self_heal.run_auto_retry(app) == [(row_id, "translated")]
        # Re-fail the same row in the same run: auto must not touch it again.
        assert db.update_transcription_translation(row_id, status="failed") is True
        assert self_heal.run_auto_retry(app) == []
        assert db.get_transcription_text(row_id)["translation_status"] == "failed"

    def test_live_dictation_defers_without_marking_attempted(self, db, ready):
        from voice_typer.server._busyness import BusynessCoordinator

        row_id = self._add(db, "source words", status="failed")
        busyness = BusynessCoordinator()
        busyness.set_busy()
        app = SimpleNamespace(config=_config(), history_db=db, _busyness=busyness)
        assert self_heal.run_auto_retry(app) == []
        assert db.get_transcription_text(row_id)["translation_status"] == "failed"
        busyness.set_idle()
        assert self_heal.run_auto_retry(app) == [(row_id, "translated")]

    def test_cancel_event_stops_pass_before_any_row(self, db, ready):
        import threading

        row_id = self._add(db, "source words", status="failed")
        app = SimpleNamespace(config=_config(), history_db=db)
        cancelled = threading.Event()
        cancelled.set()
        assert self_heal.run_auto_retry(app, cancel_event=cancelled) == []
        assert db.get_transcription_text(row_id)["translation_status"] == "failed"

    def test_cancel_all_sets_auto_cancel_event(self, monkeypatch):
        import threading
        import time

        captured: dict[str, threading.Event] = {}
        entered = threading.Event()

        def fake_run(_app, cancel_event=None):
            captured["event"] = cancel_event
            entered.set()
            if cancel_event is not None:
                cancel_event.wait(timeout=5.0)
            return []

        monkeypatch.setattr(self_heal, "run_auto_retry", fake_run)
        app = SimpleNamespace(config=_config(), history_db=object())
        assert self_heal.schedule_auto_retry(app) is True
        assert entered.wait(timeout=3.0)
        assert self_heal.schedule_auto_retry(app) is False
        self_heal.cancel_all()
        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline and not captured["event"].is_set():
            time.sleep(0.01)
        assert captured["event"].is_set()

    def test_manual_retry_works_for_legacy_empty_rows(self, db, ready):
        row_id = self._add(db, "legacy source")
        app = SimpleNamespace(config=_config(), history_db=db)
        assert self_heal.retry_row(app, row_id) == "translated"
        full = db.get_transcription_text(row_id)
        assert full["text"] == "translated:legacy source"
        assert full["translation_status"] == "translated"
        assert full["original_text"] == "legacy source"

    def test_schedule_auto_retry_skips_when_translation_off(self, db):
        cfg = _config()
        cfg.translation_enabled = False
        app = SimpleNamespace(config=cfg, history_db=db)
        assert self_heal.schedule_auto_retry(app) is False


def _pipeline_app(db, *, translation_enabled: bool = True, language: str = "ar"):
    return SimpleNamespace(
        config=SimpleNamespace(
            history_enabled=True,
            crash_recovery_enabled=False,
            model_size="turbo",
            device="cpu",
            translation_enabled=translation_enabled,
            translation_target_language="en",
            translation_model="index-translate-2b-q4-k-m",
            translation_model_path="",
            translation_runtime_path="",
            translation_glossary="",
            language=language,
            log_transcriptions=False,
            incremental_translation_enabled=False,
        ),
        history_db=db,
        correction_usage=SimpleNamespace(record_dictation=lambda: None),
        tray=SimpleNamespace(notify=lambda *a: None),
        _cycle_id="c1",
    )


class TestInsertTranslationStatus:
    """Task 4c(i): stop-time outcome is stamped on the inserted row."""

    @pytest.fixture
    def ready(self, monkeypatch):
        monkeypatch.setattr(lifecycle, "is_applicable", lambda _cfg: True)
        monkeypatch.setattr(lifecycle, "ensure_translation_loaded", lambda *_a, **_k: True)
        return lifecycle

    def _run_local_pipeline(self, db, app, source: str) -> dict:
        from voice_typer.server.dictation_pipeline import DictationPipeline
        from voice_typer.server.dictation_stages import PipelineContext, StoreResultStage, TranslationStage

        pipeline = DictationPipeline(app)
        pipeline._cycle_id = "c1"
        pipeline._duration = 1.0
        ctx = PipelineContext(cycle_id="c1", audio=None, app=app, pipeline=pipeline)
        text = TranslationStage().run(source, ctx)
        StoreResultStage().run(text, ctx)
        db.flush()
        return db.get_transcription_text(_latest_id(db))

    def test_local_failure_insert_is_failed(self, db, ready, monkeypatch):
        monkeypatch.setattr(svc, "translate_text_outcome", lambda text, *_a, **_k: (text, "fallback"))
        full = self._run_local_pipeline(db, _pipeline_app(db), "source words")
        assert full["text"] == "source words"
        assert full["translation_status"] == "failed"
        assert "original_text" not in full

    def test_local_translated_insert_is_translated_with_original(self, db, ready, monkeypatch):
        monkeypatch.setattr(
            svc, "translate_text_outcome", lambda text, *_a, **_k: ("translated words", "translated")
        )
        full = self._run_local_pipeline(db, _pipeline_app(db), "source words")
        assert full["text"] == "translated words"
        assert full["translation_status"] == "translated"
        assert full["original_text"] == "source words"

    def test_local_same_language_insert_is_not_applicable(self, db, ready, monkeypatch):
        monkeypatch.setattr(svc, "translate_text_outcome", lambda text, *_a, **_k: (text, "unchanged"))
        full = self._run_local_pipeline(db, _pipeline_app(db, language="en"), "source words")
        assert full["text"] == "source words"
        assert full["translation_status"] == "not-applicable"

    def test_local_translation_off_insert_is_not_applicable(self, db, ready):
        full = self._run_local_pipeline(db, _pipeline_app(db, translation_enabled=False), "source words")
        assert full["text"] == "source words"
        assert full["translation_status"] == "not-applicable"

    def _run_plugin_delivery(self, db, app, text: str) -> dict:
        from tools.internal_plugins._common.bridge.session import PluginSession

        session = PluginSession(app, copy_mod=SimpleNamespace(MODEL_LABEL="fake_plugin"))
        session._deliver(text, 1.0)
        db.flush()
        return db.get_transcription_text(_latest_id(db))

    def _plugin_app(self, db, *, translation_enabled: bool = True):
        class _Clipboard:
            _clipboard_seq = 1

            def copy(self, copied):
                return copied

            def paste(self, **_kwargs):
                return None

        app = _pipeline_app(db, translation_enabled=translation_enabled)
        app.clipboard = _Clipboard()
        app.config.auto_capitalize = False
        return app

    def test_plugin_failure_insert_is_failed(self, db, ready, monkeypatch):
        monkeypatch.setattr(svc, "translate_text_outcome", lambda text, *_a, **_k: (text, "fallback"))
        full = self._run_plugin_delivery(db, self._plugin_app(db), "plugin source")
        assert full["text"] == "plugin source"
        assert full["translation_status"] == "failed"

    def test_plugin_same_language_insert_is_not_applicable(self, db, ready, monkeypatch):
        monkeypatch.setattr(svc, "translate_text_outcome", lambda text, *_a, **_k: (text, "unchanged"))
        full = self._run_plugin_delivery(db, self._plugin_app(db), "plugin source")
        assert full["text"] == "plugin source"
        assert full["translation_status"] == "not-applicable"

    def test_plugin_translation_off_insert_is_not_applicable(self, db, ready):
        full = self._run_plugin_delivery(db, self._plugin_app(db, translation_enabled=False), "plugin source")
        assert full["text"] == "plugin source"
        assert full["translation_status"] == "not-applicable"

    def test_plugin_translated_insert_keeps_original(self, db, ready, monkeypatch):
        monkeypatch.setattr(
            svc, "translate_text_outcome", lambda text, *_a, **_k: ("translated words", "translated")
        )
        full = self._run_plugin_delivery(db, self._plugin_app(db), "plugin source")
        assert full["text"] == "translated words"
        assert full["translation_status"] == "translated"
        assert full["original_text"] == "plugin source"


class TestStartupAndManualWiring:
    def test_load_microphones_startup_call_schedules_auto_retry(self, monkeypatch):
        import threading

        from voice_typer.server import startup_tasks

        calls: list = []
        monkeypatch.setattr(self_heal, "schedule_auto_retry", lambda app: calls.append(app) or True)
        monkeypatch.setattr(
            "voice_typer.server.server_platform.microphone_list.list_microphones", lambda: []
        )
        app = SimpleNamespace(
            config=SimpleNamespace(microphone=None, save=lambda: True),
            tray=SimpleNamespace(set_microphones=lambda mics: None),
            _microphones=[],
        )
        startup_tasks.load_microphones(app, threading.Event())
        assert calls == [app]
        startup_tasks.load_microphones(app)
        assert calls == [app], "mic refresh without a shutdown event must not retrigger"

    def test_service_manual_retry_schedules_and_translates(self, db, monkeypatch):
        import time

        from voice_typer.server.service.history import HistoryMixin

        monkeypatch.setattr(lifecycle, "is_applicable", lambda _cfg: True)
        monkeypatch.setattr(lifecycle, "ensure_translation_loaded", lambda *_a, **_k: True)
        monkeypatch.setattr(
            svc, "translate_text_outcome", lambda text, *_a, **_k: ("translated text", "translated")
        )
        db.add_transcription("legacy source")
        db.flush()
        row_id = _latest_id(db)
        app = SimpleNamespace(config=_config(), history_db=db)
        service = HistoryMixin.__new__(HistoryMixin)
        service._app = app
        assert service.retry_translation(row_id) is True
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            if db.get_transcription_text(row_id)["translation_status"] == "translated":
                break
            time.sleep(0.01)
        full = db.get_transcription_text(row_id)
        assert full["text"] == "translated text"
        assert full["original_text"] == "legacy source"
