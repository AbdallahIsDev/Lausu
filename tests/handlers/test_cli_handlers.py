"""Handler-level tests for the CLI commands (cli-plan §5.0, Phase -1).

Real ``CliHandlersMixin`` methods on a real ``IPCServer``; fakes only at the
app / service boundary, per §11. The transport half of these commands lives in
``tests/cli/``.
"""

from __future__ import annotations

import json

import pytest
from voice_typer.server.ipc.registry import _CLI_ALLOWED_COMMANDS, _READONLY_COMMANDS


@pytest.fixture(autouse=True)
def _no_plugin_session(fake_app):
    """A MagicMock session would read as "starting"; pin the honest default."""
    fake_app._internal_plugin_active_session = None
    fake_app.tray._state = "idle"
    fake_app.tray._message = ""
    return fake_app


class TestRegistryContract:
    def test_the_new_commands_are_registered_and_allowlisted(self, ipc_server):
        from voice_typer.server.ipc.registry import _COMMAND_REGISTRY

        for command in ("cli_gate_state", "commit_dictation", "cli_retranslate"):
            assert command in _COMMAND_REGISTRY
            assert command in _CLI_ALLOWED_COMMANDS
            assert callable(getattr(ipc_server, _COMMAND_REGISTRY[command]))

    def test_only_the_gate_read_bypasses_the_dispatch_lock(self):
        # commit_dictation walks the recording lifecycle and cli_retranslate
        # runs a model: both must stay serialized behind the dispatch lock.
        assert "cli_gate_state" in _READONLY_COMMANDS
        assert "commit_dictation" not in _READONLY_COMMANDS
        assert "cli_retranslate" not in _READONLY_COMMANDS


class TestCliGateState:
    def _call(self, server):
        return server._dispatch({"type": "cli_gate_state", "data": {}}, role="cli")

    def test_gate_closed_reports_no_plugin_field_at_all(self, ipc_server):
        result = self._call(ipc_server)
        assert result["type"] == "cli_gate_state"
        assert result["data"]["gate_open"] is False
        # Identity is what must stay hidden: no plugin key, no plugin id, no
        # plugin target. `plugins_active: false` is the gate's own state - the
        # answer the CLI is allowed to ask for (§2.1 owner B).
        assert "plugin" not in result["data"], "a closed gate leaked a plugin identity field"
        # Every value is a boolean: nothing that could name a plugin or a
        # plugin target is in the payload at all.
        assert all(isinstance(value, bool) for value in result["data"].values())

    def test_gate_open_names_the_selected_plugin(self, ipc_server, monkeypatch, fake_app):
        from voice_typer.server import internal_plugin_hook

        monkeypatch.setattr(internal_plugin_hook, "internal_surface_enabled", lambda config=None: True)
        monkeypatch.setattr(internal_plugin_hook, "plugins_enabled", lambda app=None: True)
        monkeypatch.setattr(internal_plugin_hook, "requested_plugin_id", lambda app=None: "google-stt-web")
        fake_app._internal_plugin_active_session = None
        result = self._call(ipc_server)
        assert result["data"] == {
            "success": True,
            "gate_open": True,
            "plugins_active": True,
            "plugin": "google-stt-web",
        }

    def test_it_is_a_pure_read(self, ipc_server, fake_service, monkeypatch):
        # No config write, no gate change, no service call at all.
        from voice_typer.server import internal_plugin_hook

        calls: list[object] = []
        monkeypatch.setattr(internal_plugin_hook, "internal_surface_enabled", lambda config=None: False)
        monkeypatch.setattr(ipc_server, "_handle_set_config", lambda data, resp: calls.append(data))
        result = self._call(ipc_server)
        assert result["data"]["gate_open"] is False
        assert calls == []
        fake_service.set_config.assert_not_called()

    def test_a_handler_crash_stays_a_generic_envelope(self, ipc_server, monkeypatch):
        from voice_typer.server import internal_plugin_hook

        def boom(config=None):
            raise RuntimeError("secret /home/user/.path")

        monkeypatch.setattr(internal_plugin_hook, "internal_surface_enabled", boom)
        result = self._call(ipc_server)
        assert result["type"] == "error"
        assert result["data"]["code"] == "server.internal_error"
        assert "secret" not in json.dumps(result)


class TestCommitDictation:
    def test_idle_refuses_without_touching_the_recorder(self, ipc_server, fake_app):
        fake_app.tray._state = "idle"
        result = ipc_server._dispatch({"type": "commit_dictation", "data": {}}, role="cli")
        assert result["type"] == "error"
        assert result["data"]["code"] == "no_active_cycle"
        fake_app.recording.stop.assert_not_called()

    def test_recording_commits_through_the_apps_stop_delegate(self, ipc_server, fake_app):
        fake_app.tray._state = "recording"
        fake_app._cycle_id = 41
        result = ipc_server._dispatch({"type": "commit_dictation", "data": {}}, role="cli")
        assert result["type"] == "commit_dictation_result"
        assert result["data"] == {"success": True, "state": "transcribing", "cycle_id": "41"}
        # The UI's own stop authority (plugin wrapper included), not a toggle.
        fake_app._stop_dictation.assert_called_once_with()

    def test_a_cycle_already_committing_is_not_stopped_twice(self, ipc_server, fake_app):
        fake_app.tray._state = "transcribing"
        result = ipc_server._dispatch({"type": "commit_dictation", "data": {}}, role="cli")
        assert result["data"]["state"] == "stopping"
        fake_app._stop_dictation.assert_not_called()

    def test_a_plugin_session_counts_as_recording(self, ipc_server, fake_app):
        session = type("S", (), {"_active": True, "_starting": False, "_stopping": False})()
        fake_app._internal_plugin_active_session = session
        fake_app.tray._state = "idle"
        result = ipc_server._dispatch({"type": "commit_dictation", "data": {}}, role="cli")
        assert result["data"]["state"] == "transcribing"
        fake_app._stop_dictation.assert_called_once_with()

    def test_the_never_returns_transcript_text(self, ipc_server, fake_app):
        fake_app.tray._state = "recording"
        result = ipc_server._dispatch({"type": "commit_dictation", "data": {}}, role="cli")
        assert set(result["data"]) == {"success", "state", "cycle_id"}

    def test_a_stop_failure_is_not_leaked(self, ipc_server, fake_app):
        fake_app.tray._state = "recording"
        fake_app._stop_dictation.side_effect = RuntimeError("boom at /home/user/x")
        result = ipc_server._dispatch({"type": "commit_dictation", "data": {}}, role="cli")
        assert result["data"]["code"] == "server.internal_error"
        assert "boom" not in json.dumps(result)


class TestCliRetranslate:
    def _translate(self, monkeypatch, out: str):
        from voice_typer.server.translation import service as translation_service

        calls: list[tuple] = []

        def fake_translate(text, config, target, spoken_code="", app=None, **kwargs):
            calls.append((text, target))
            return out

        monkeypatch.setattr(translation_service, "translate_text", fake_translate)
        return calls

    def test_bad_payloads_are_validation_errors(self, ipc_server):
        for data in (None, {}, {"id": 1}, {"id": 0, "target": "es"}, {"id": -3, "target": "es"}):
            result = ipc_server._dispatch({"type": "cli_retranslate", "data": data}, role="cli")
            assert result["type"] == "error", data
            # Validation errors keep the app's established bare legacy codes
            # (see handlers/_base.py); the CLI maps them onto §5.1's names.
            assert result["data"]["code"] in (
                "missing_field",
                "invalid_field",
                "invalid_payload",
                "client.invalid_payload",
                "client.missing_field",
            )

    def test_unsupported_target_is_refused_before_any_model_work(self, ipc_server, fake_service):
        result = ipc_server._dispatch({"type": "cli_retranslate", "data": {"id": 1, "target": "klingon"}}, role="cli")
        assert result["type"] == "error"
        assert result["data"]["code"] == "invalid_field"
        assert result["data"]["field"] == "target"
        fake_service.get_transcription_text.assert_not_called()

    def test_unknown_id_is_not_found(self, ipc_server, fake_app):
        fake_app.history_db.get_transcription_text.return_value = {}
        result = ipc_server._dispatch({"type": "cli_retranslate", "data": {"id": 99, "target": "es"}}, role="cli")
        assert result["data"]["code"] == "client.not_found"  # namespaced: it is the renderer contract

    def test_preview_proposes_and_never_saves(self, ipc_server, fake_app, monkeypatch):
        calls = self._translate(monkeypatch, "hola mundo")
        fake_app.history_db.get_transcription_text.return_value = {"id": 7, "text": "hello world"}
        result = ipc_server._dispatch({"type": "cli_retranslate", "data": {"id": 7, "target": "es"}}, role="cli")
        assert result["type"] == "cli_retranslate_result"
        assert result["data"] == {
            "success": True,
            "id": 7,
            "target": "es",
            "original": "hello world",
            "proposed_translation": "hola mundo",
            "translated": True,
            "saved": False,
        }
        assert calls == [("hello world", "es")]

    def test_a_kept_original_is_reported_not_translated(self, ipc_server, fake_app, monkeypatch):
        # The translation pipeline keeps the source text whenever it declines
        # (model missing, same language): that is `translated: false`, not an
        # error, and the CLI renders it as "translation not applied".
        self._translate(monkeypatch, "hello world")
        fake_app.history_db.get_transcription_text.return_value = {"id": 8, "text": "hello world"}
        result = ipc_server._dispatch({"type": "cli_retranslate", "data": {"id": 8, "target": "es"}}, role="cli")
        assert result["data"]["translated"] is False
        assert result["data"]["proposed_translation"] == "hello world"

    def test_a_missing_history_store_is_not_initialised(self, ipc_server, fake_app):
        fake_app.history_db = None
        result = ipc_server._dispatch({"type": "cli_retranslate", "data": {"id": 1, "target": "es"}}, role="cli")
        assert result["data"]["code"] == "server.not_initialized" or result["data"]["code"] == "not_initialized"


class TestEnvelopeDiscipline:
    @pytest.mark.parametrize("command", ["cli_gate_state", "commit_dictation", "cli_retranslate"])
    def test_every_answer_echoes_the_request_id(self, ipc_server, command):
        result = ipc_server._dispatch({"type": command, "id": "c1", "data": {}}, role="cli")
        assert result["id"] == "c1"
