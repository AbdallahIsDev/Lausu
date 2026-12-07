"""Quiet offline probe misses: no traceback for expected cache misses."""

from __future__ import annotations

import logging

import pytest
import voice_typer.server.transcription_download as td
from huggingface_hub.errors import (
    CacheNotFound,
    IncompleteSnapshotError,
    LocalEntryNotFoundError,
)

_LOGGER = "voice_typer.server.transcription"


def _miss_records(caplog: pytest.LogCaptureFixture) -> list:
    return [r for r in caplog.records if r.getMessage().startswith("[MODEL]")]


class TestSnapshotCompleteQuietMiss:
    def test_incomplete_snapshot_logs_concise_line_without_traceback(self, tmp_config_dir, monkeypatch, caplog):
        from voice_typer.server.config import _config_dir

        repo_dir = _config_dir() / "huggingface" / "hub" / "models--Systr\u0061n--faster-\u0077hisper-tiny"
        repo_dir.mkdir(parents=True)

        def fake_snapshot(**kwargs):
            raise IncompleteSnapshotError(
                "The cached snapshot is incomplete: 1 files are missing "
                "(vocabulary.json). Outgoing traffic is disabled ('local_files_only=True').",
                snapshot_path=str(repo_dir),
            )

        monkeypatch.setattr("huggingface_hub.snapshot_download", fake_snapshot)
        with caplog.at_level(logging.DEBUG, logger=_LOGGER):
            assert td.is_model_snapshot_complete("Systr\u0061n/faster-\u0077hisper-tiny") is False
        assert len(_miss_records(caplog)) == 1
        assert _miss_records(caplog)[0].exc_info is None
        assert "Traceback" not in caplog.text

    def test_cache_not_found_logs_concise_line_without_traceback(self, tmp_config_dir, monkeypatch, caplog):
        from voice_typer.server.config import _config_dir

        repo_dir = _config_dir() / "huggingface" / "hub" / "models--Systr\u0061n--faster-\u0077hisper-tiny"
        repo_dir.mkdir(parents=True)

        def fake_snapshot(**kwargs):
            raise CacheNotFound("no cache entry", cache_dir=str(repo_dir))

        monkeypatch.setattr("huggingface_hub.snapshot_download", fake_snapshot)
        with caplog.at_level(logging.DEBUG, logger=_LOGGER):
            assert td.is_model_snapshot_complete("Systr\u0061n/faster-\u0077hisper-tiny") is False
        assert _miss_records(caplog)[0].exc_info is None
        assert "Traceback" not in caplog.text


class TestRepeatedOfflineMissDedupe:
    def test_same_key_and_exception_type_logs_once(self, tmp_config_dir, monkeypatch, caplog):
        from voice_typer.server.config import _config_dir

        repo_dir = _config_dir() / "huggingface" / "hub" / "models--test--dedupe-same-key"
        repo_dir.mkdir(parents=True)

        def fake_snapshot(**kwargs):
            raise LocalEntryNotFoundError("no cached snapshot")

        monkeypatch.setattr("huggingface_hub.snapshot_download", fake_snapshot)
        with caplog.at_level(logging.DEBUG, logger=_LOGGER):
            for _ in range(3):
                assert td.is_model_snapshot_complete("test/dedupe-same-key") is False

        assert len(_miss_records(caplog)) == 1
        assert _miss_records(caplog)[0].exc_info is None


class TestProbeMissLinesSurviveLogRedaction:
    """A 20+ char identifier in the fixed text must not render as ``***``.

    The generic bare-secret catch-all masks any 20+ char ``[A-Za-z0-9_]``
    run, so printing ``is_model_snapshot_complete`` produced
    ``[MODEL] *** probe miss ...`` and read like a leaked key.
    """

    def test_snapshot_miss_message_is_not_masked(self, tmp_config_dir, monkeypatch, caplog):
        from voice_typer.server.config import _config_dir
        from voice_typer.server.security import redact_secret

        repo_dir = _config_dir() / "huggingface" / "hub" / "models--test--redaction"
        repo_dir.mkdir(parents=True)

        def fake_snapshot(**kwargs):
            raise LocalEntryNotFoundError("no cached snapshot")

        monkeypatch.setattr("huggingface_hub.snapshot_download", fake_snapshot)
        with caplog.at_level(logging.DEBUG, logger=_LOGGER):
            assert td.is_model_snapshot_complete("test/redaction") is False

        records = _miss_records(caplog)
        assert len(records) == 1
        rendered = records[0].getMessage()
        assert "***" not in rendered
        assert redact_secret(rendered) == rendered
