"""A press during the first-launch pack download must say exactly that.

REAL-PATH TEST RULE: enters through ``app.toggle_dictation`` with a real
button origin; only the OS/process boundary (recorder, tray, event bus sink)
is faked.

Round 12i: the pack download became silent on the happy path, so a hotkey
press is the only moment the user touches that state. Telling them the pack
is "not installed" while it is visibly downloading is wrong copy and sends
them to the wrong fix.
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from voice_typer.server import dictation_origin, event_bus, i18n, local_asr_readiness
from voice_typer.server.service.offline_pack import progress as pack_progress


@pytest.fixture
def pack_absent(monkeypatch, tmp_path):
    """Real readiness probe, real Config, no pack and no bundled worker."""
    from voice_typer.server import tray_models
    from voice_typer.server.media_ingest import ffmpeg_binaries
    from voice_typer.server.service import update_check

    monkeypatch.setattr(local_asr_readiness, "readiness_probe", local_asr_readiness.local_asr_problem)
    monkeypatch.setattr(tray_models, "is_active_model_downloaded", lambda _config: True)
    monkeypatch.setattr(update_check, "_local_offline_pack_version", lambda root=None: None)
    monkeypatch.setattr(local_asr_readiness, "_worker_is_available", lambda: False)
    monkeypatch.setattr(ffmpeg_binaries, "is_frozen_build", lambda *a, **k: True)
    monkeypatch.setattr(ffmpeg_binaries, "bundled_bin_dir", lambda *a, **k: tmp_path)
    pack_progress.reset_download_progress()
    yield
    pack_progress.reset_download_progress()


def _local_app(app):
    app.config.model_size = "parakeet"
    app.config.asr_backend = "parakeet"
    app.config.active_plugin = ""
    app.recorder = MagicMock()
    app.recorder.recording = False
    app.tray = MagicMock()
    return app


def test_press_while_downloading_names_the_download(app, monkeypatch, pack_absent):
    published: list[dict] = []
    monkeypatch.setattr(event_bus, "publish", lambda event: published.append(event))
    _local_app(app)
    pack_progress.record_download_started("3", 118 * 1024 * 1024)

    with dictation_origin.user_action("button"):
        app.toggle_dictation()

    app.recorder.start.assert_not_called()
    expected = i18n.t("notify.model_manager.offline_pack_downloading")
    assert expected != "notify.model_manager.offline_pack_downloading", "i18n key missing"
    notices = [event for event in published if event.get("type") == "notification"]
    assert notices, "no notification published"
    assert notices[0]["data"]["message"] == expected
    # The fix lives on the Settings page (pack card), not on Models.
    assert notices[0]["data"]["click_path"] == "/settings"
    app.tray.notify.assert_called_once()


def test_press_with_no_download_keeps_the_not_installed_copy(app, monkeypatch, pack_absent):
    published: list[dict] = []
    monkeypatch.setattr(event_bus, "publish", lambda event: published.append(event))
    _local_app(app)

    with dictation_origin.user_action("button"):
        app.toggle_dictation()

    app.recorder.start.assert_not_called()
    expected = i18n.t("notify.model_manager.offline_pack_missing")
    notices = [event for event in published if event.get("type") == "notification"]
    assert notices[0]["data"]["message"] == expected


def test_verifying_after_download_still_counts_as_in_progress(app, monkeypatch, pack_absent):
    """``record_download_completed`` pins 100% while the archive is verified."""
    published: list[dict] = []
    monkeypatch.setattr(event_bus, "publish", lambda event: published.append(event))
    _local_app(app)
    pack_progress.record_download_started("3", 118 * 1024 * 1024)
    pack_progress.record_download_completed("3")

    with dictation_origin.user_action("button"):
        app.toggle_dictation()

    expected = i18n.t("notify.model_manager.offline_pack_downloading")
    notices = [event for event in published if event.get("type") == "notification"]
    assert notices[0]["data"]["message"] == expected
