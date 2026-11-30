"""Per-role FIELD policy on a role=cli connection (docs/cli-plan.md §5.0 + §6.5).

Correction A of the planner review: the settings key allowlist cannot live only
in the CLI process, because the threat model is a same-user local process that
read ``run/cli-endpoint.json`` and speaks the WebSocket protocol by hand. These
tests therefore drive the server boundary itself - the real ``IPCServer`` (and,
for the ones marked ``live``, the production WS handshake) - with fakes only at
the app / service objects, which is the §4.3 transport boundary.

Three things are pinned here:

* the seven-key write allowlist (plus the two plugin keys while the gate is
  open), with a refusal that is indistinguishable from an unknown key;
* the read-side projection, so no credential, provider endpoint, trust decision
  or plugin field crosses a CLI connection;
* owner B's rule that the gate is read per command: flipping it changes the very
  next request, with no restart and no cache.
"""

from __future__ import annotations

import pytest
from voice_typer.server.ipc import cli_policy

# Every key §6.5 lists for the gate-closed state, and nothing else.
GATE_CLOSED_KEYS = {
    "autostart",
    "fast_startup",
    "show_notifications",
    "model_idle_unload_minutes",
    "translation_enabled",
    "translation_target_language",
    "microphone",
}
GATE_OPEN_EXTRA_KEYS = {"plugin_visible", "plugin_notify"}

# A representative of each family the correction names as must-refuse: the gate
# itself, a provider credential, a hotkey, a path, and a key that does not exist.
REFUSED_EXAMPLES = {
    "developer_mode": True,
    "active_plugin": "google-stt-web",
    "cloud_api_key": "sk-secret",
    "hotkey": "<ctrl>+<f2>",
    "trusted_extra_hosts": ["evil.lan"],
    "translation_model_path": "D:\\models\\q4.gguf",
    "this_key_does_not_exist": 1,
}


@pytest.fixture
def set_config_writer(monkeypatch):
    """Record what reaches the real writer, and keep the fake app unharmed.

    The assertion these tests care about is *what the handler was allowed to
    apply*; the writer is the last stop before persistence, so it is the honest
    place to look while the whole validation and response path stays real.
    """

    def _install(server):
        applied: list[dict] = []

        def _fake_apply(validated):
            applied.append(dict(validated))
            return [], [], [], set()

        monkeypatch.setattr(server, "_apply_set_config_under_lock", _fake_apply)
        monkeypatch.setattr(server, "_run_set_config_side_effects", lambda *a: None)
        return applied

    return _install


def _open_gate(app, monkeypatch, tmp_path):
    """Unlock the plugin gate the way the app does, for the next call only."""
    from voice_typer.server import plugins

    app.config.developer_mode = True
    monkeypatch.setattr(plugins, "plugins_dir", lambda: tmp_path / "plugins")


class TestWritableKeyAllowlist:
    def test_gate_closed_allowlist_is_exactly_the_seven_documented_keys(self):
        assert frozenset(GATE_CLOSED_KEYS) == cli_policy.CLI_SETTINGS_WRITABLE_KEYS

    def test_gate_open_adds_only_the_two_shared_plugin_settings(self):
        assert frozenset(GATE_OPEN_EXTRA_KEYS) == cli_policy.CLI_GATE_OPEN_SETTINGS_KEYS

    def test_the_gate_and_the_active_plugin_are_never_writable_in_either_state(self):
        # §6.5: the gate is the GUI secret sequence's to change.
        assert frozenset({"developer_mode", "active_plugin"}) == cli_policy.CLI_NEVER_WRITABLE_KEYS
        assert not (cli_policy.CLI_NEVER_WRITABLE_KEYS & GATE_CLOSED_KEYS)
        assert not (cli_policy.CLI_NEVER_WRITABLE_KEYS & GATE_OPEN_EXTRA_KEYS)

    def test_narrowing_keeps_allowed_keys_and_reports_the_rest(self):
        kept, dropped = cli_policy.narrow_config_update(
            None,
            {"autostart": False, "developer_mode": True, "hotkey": "<f2>"},
        )
        assert kept == {"autostart": False}
        assert sorted(dropped) == ["developer_mode", "hotkey"]

    def test_a_non_dict_payload_is_passed_through_untouched(self):
        # The handler's own ``invalid_payload`` answer must stay intact.
        kept, dropped = cli_policy.narrow_config_update(None, "not-a-dict")
        assert kept == "not-a-dict"
        assert dropped == []

    def test_the_gate_is_read_on_every_call_never_cached(self, ipc_server, monkeypatch, tmp_path):
        # Owner B: no CLI answer about the plugin surface may be memoised.
        server = ipc_server
        assert "plugin_visible" not in cli_policy.cli_writable_config_keys(server.app)
        _open_gate(server.app, monkeypatch, tmp_path)
        assert "plugin_visible" in cli_policy.cli_writable_config_keys(server.app)
        server.app.config.developer_mode = False
        assert "plugin_visible" not in cli_policy.cli_writable_config_keys(server.app)


class TestSetConfigThroughTheDispatcher:
    def test_every_refused_key_is_answered_like_an_unknown_key(self, ipc_server, set_config_writer):
        """The indistinguishability rule, end to end.

        ``{"bogus": 1}`` from the renderer is dropped by the schema and named in
        ``rejected``; a refused key from a CLI frame must land in exactly that
        response, because anything stricter ("this key exists but you may not
        write it") turns the CLI into an oracle for the config schema.
        """
        applied = set_config_writer(ipc_server)
        unknown = ipc_server._dispatch({"type": "set_config", "data": {"zzz_nope": 1}}, role="host")
        for key, value in REFUSED_EXAMPLES.items():
            result = ipc_server._dispatch({"type": "set_config", "data": {key: value}}, role="cli")
            assert result["type"] == unknown["type"], f"{key} got a different response type"
            assert set(result["data"]) == set(unknown["data"]), f"{key} exposed extra response fields"
            assert result["data"]["accepted"] == []
            assert result["data"]["rejected"] == [key]
        assert applied, "the writer ran even though every key was refused"
        assert all(payload == {} for payload in applied), f"a refused key reached the writer: {applied}"

    def test_allowed_keys_still_apply_and_a_refused_one_sits_beside_them(self, ipc_server, set_config_writer):
        applied = set_config_writer(ipc_server)
        result = ipc_server._dispatch(
            {"type": "set_config", "data": {"autostart": False, "developer_mode": True}},
            role="cli",
        )
        assert result["type"] == "ack"
        assert result["data"] == {"accepted": ["autostart"], "rejected": ["developer_mode"]}
        assert applied == [{"autostart": False}], "the allowed key must still be applied"

    def test_the_host_role_keeps_the_whole_schema(self, ipc_server, set_config_writer):
        # C-PRESERVE-1: the GUI writes developer_mode through this same command.
        applied = set_config_writer(ipc_server)
        result = ipc_server._dispatch({"type": "set_config", "data": {"developer_mode": True}}, role="host")
        assert "rejected" not in result.get("data", {})
        assert applied == [{"developer_mode": True}]

    def test_type_validation_still_runs_on_the_surviving_keys(self, ipc_server, set_config_writer):
        # The allowlist must not weaken the schema check it sits in front of.
        set_config_writer(ipc_server)
        result = ipc_server._dispatch({"type": "set_config", "data": {"autostart": "yes"}}, role="cli")
        assert result["type"] == "error"
        assert "autostart" in str(result["data"]["message"])

    def test_plugin_keys_are_writable_only_while_the_gate_is_open(
        self, ipc_server, monkeypatch, tmp_path, set_config_writer
    ):
        # Owner B's "the very next command reflects the state" rule, on a write.
        applied = set_config_writer(ipc_server)
        refused = ipc_server._dispatch({"type": "set_config", "data": {"plugin_visible": False}}, role="cli")
        assert refused["data"]["rejected"] == ["plugin_visible"]
        assert applied == [{}]

        _open_gate(ipc_server.app, monkeypatch, tmp_path)
        accepted = ipc_server._dispatch({"type": "set_config", "data": {"plugin_visible": False}}, role="cli")
        assert "rejected" not in accepted.get("data", {}), accepted
        assert applied == [{}, {"plugin_visible": False}]

    def test_a_refused_key_is_not_echoed_as_an_error_message(self, ipc_server, set_config_writer):
        # C-LOG-1 and §6.5 together: the ack names the key exactly as an unknown
        # key is named, and nothing more is said about it anywhere in the frame.
        set_config_writer(ipc_server)
        result = ipc_server._dispatch({"type": "set_config", "data": {"developer_mode": True}}, role="cli")
        assert result["data"] == {"accepted": [], "rejected": ["developer_mode"]}
        assert "message" not in result["data"]


class TestReadProjection:
    def test_get_config_never_returns_a_non_allowlisted_key(self, ipc_server):
        ipc_server.service.get_config.return_value = {
            "autostart": True,
            "model_size": "small.en",
            "hotkey": "<f2>",
            "cloud_api_key": "sk-secret",
            "active_plugin": "google-stt-web",
            "developer_mode": True,
            "trusted_extra_hosts": ["evil.lan"],
            "config_dir": "C:\\Users\\me\\AppData\\Roaming\\lausu",
        }
        data = ipc_server._dispatch({"type": "get_config"}, role="cli")["data"]
        assert set(data) == {"autostart", "model_size"}
        for leaked in (
            "hotkey",
            "cloud_api_key",
            "active_plugin",
            "developer_mode",
            "trusted_extra_hosts",
            "config_dir",
        ):
            assert leaked not in data, f"{leaked} crossed a CLI connection"

    def test_the_renderer_view_is_untouched(self, ipc_server):
        payload = {"autostart": True, "hotkey": "<f2>", "cloud_api_key": "sk-secret"}
        ipc_server.service.get_config.return_value = dict(payload)
        assert set(ipc_server._dispatch({"type": "get_config"}, role="host")["data"]) == set(payload)

    def test_plugin_fields_appear_in_a_cli_read_only_while_the_gate_is_open(self, ipc_server, monkeypatch, tmp_path):
        ipc_server.service.get_config.return_value = {"plugin_visible": True, "autostart": True}
        assert "plugin_visible" not in ipc_server._dispatch({"type": "get_config"}, role="cli")["data"]
        _open_gate(ipc_server.app, monkeypatch, tmp_path)
        assert "plugin_visible" in ipc_server._dispatch({"type": "get_config"}, role="cli")["data"]

    def test_a_status_read_loses_the_engine_that_served_it(self, ipc_server):
        # `loaded_via` can name a plugin runtime; §5.10 exempts only the stored
        # History label, so a closed gate hides it.
        ipc_server.service.get_status.return_value = {
            "status": "idle",
            "xruns_since_start": 0,
            "loaded_via": "google-stt-web",
            "config_dir": "/tmp/lausu",
        }
        data = ipc_server._dispatch({"type": "get_status", "data": {}}, role="cli")["data"]
        assert data == {"status": "idle", "xruns_since_start": 0}
        assert "loaded_via" not in ipc_server._dispatch({"type": "get_status", "data": {}}, role="cli")["data"]

    def test_history_rows_are_projected_as_well_as_the_top_level(self, ipc_server, monkeypatch):
        # get_history answers with the row list itself; a row that names a
        # provider credential or the serving runtime must not survive that.
        #
        # The real history handler labels each row through
        # ``internal_plugin_hook.plugin_display_name_for_model_label``, which
        # memoises a module-level map. This test must not leave that warm for the
        # next test in the session, so the slot is pinned and restored by
        # monkeypatch rather than left to whoever runs after us.
        from voice_typer.server import internal_plugin_hook as _hook

        monkeypatch.setattr(_hook, "_DISPLAY_NAMES_BY_MODEL_LABEL", None, raising=False)
        ipc_server.service.get_history.return_value = [
            {"id": 1, "text": "hello", "model": "whisper", "loaded_via": "google", "cloud_api_key": "sk"}
        ]
        rows = ipc_server._dispatch({"type": "get_history", "data": {}}, role="cli")["data"]
        assert rows == [{"id": 1, "text": "hello", "model": "whisper"}]

    def test_an_unfiltered_command_response_is_returned_unchanged(self, ipc_server):
        # `cli_gate_state` is not in the projection table: it answers from a
        # handler that already gates its own fields, and re-writing it here would
        # silently drop the very payload the CLI reads the gate from.
        result = ipc_server._dispatch({"type": "cli_gate_state", "data": {}}, role="cli")
        assert result["data"]["success"] is True

    def test_the_read_grant_contains_no_credential_endpoint_or_plugin_field(self):
        """The guard the plan asks for on `CLI_CONFIG_READ_ONLY_KEYS`.

        Read-only keys are a deliberate grant, so each one is checked against
        the families that must never cross a CLI connection - a future addition
        that is a secret, a URL, a trust decision or a plugin field fails here.
        """
        for key in cli_policy.CLI_CONFIG_READ_ONLY_KEYS:
            assert not cli_policy._never_visible(key, True), f"{key} is listed as readable but is never visible"
            assert key not in cli_policy.CLI_NEVER_WRITABLE_KEYS
            assert "_api" not in key and not key.endswith(("_url", "_dir", "_path")), f"{key} is a path or endpoint"
            assert "plugin" not in key and "developer" not in key, f"{key} is a plugin-surface field"

    def test_every_allowlisted_read_key_is_a_declared_config_field(self):
        """No projection may reference a config field that does not exist."""
        from dataclasses import fields

        from voice_typer.server.config import Config

        declared = {f.name for f in fields(Config)}
        writable = set(GATE_CLOSED_KEYS) | set(GATE_OPEN_EXTRA_KEYS)
        missing = sorted(k for k in (writable | set(cli_policy.CLI_CONFIG_READ_ONLY_KEYS)) if k not in declared)
        assert not missing, f"CLI config keys with no Config field: {missing}"


class TestThroughTheRealSocket:
    """The same rules through the production WS handshake, one real frame each.

    Everything above runs the dispatcher directly; this class proves the policy
    is attached to the *connection*, so it cannot be stepped around by a client
    that skipped the CLI process entirely.
    """

    @staticmethod
    def _frames(payloads: list[dict]) -> tuple[list[dict], tuple[int, ...]]:
        frames = [{"type": "set_config", "data": payload, "id": i} for i, payload in enumerate(payloads, start=1)]
        return frames, tuple(range(1, len(payloads) + 1))

    def test_a_cli_socket_cannot_write_anything_outside_the_seven_keys(self, live_sidecar, monkeypatch):
        applied: list[dict] = []

        def _record(validated):
            applied.append(dict(validated))
            return [], [], [], set()

        monkeypatch.setattr(live_sidecar.server, "_apply_set_config_under_lock", _record)
        monkeypatch.setattr(live_sidecar.server, "_run_set_config_side_effects", lambda *a: None)

        payloads = [{key: value} for key, value in REFUSED_EXAMPLES.items()]
        payloads.append({"zzz_nope": 1})  # the baseline an unknown key gets
        frames, ids = self._frames(payloads)
        answers = live_sidecar.raw_cli_exchange(frames, expect_ids=ids)

        baseline = answers[ids[-1]]["data"]
        for index in ids[:-1]:
            data = answers[index]["data"]
            assert data.keys() == baseline.keys(), f"frame {index} answered differently from an unknown key"
            assert data["accepted"] == [] and len(data["rejected"]) == 1
        assert applied and all(payload == {} for payload in applied), f"a refused key reached the writer: {applied}"

    def test_an_allowed_key_and_a_refused_one_travel_apart_over_the_socket(self, live_sidecar, monkeypatch):
        applied: list[dict] = []

        def _record(validated):
            applied.append(dict(validated))
            return [], [], [], set()

        monkeypatch.setattr(live_sidecar.server, "_apply_set_config_under_lock", _record)
        monkeypatch.setattr(live_sidecar.server, "_run_set_config_side_effects", lambda *a: None)
        frames, ids = self._frames([{"autostart": False, "developer_mode": True}])
        data = live_sidecar.raw_cli_exchange(frames, expect_ids=ids)[1]["data"]
        assert data == {"accepted": ["autostart"], "rejected": ["developer_mode"]}
        assert applied == [{"autostart": False}]

    def test_a_refused_key_never_reaches_the_history_of_writes(self, live_sidecar, monkeypatch):
        # The whole point of narrowing before the handler: the config object the
        # app persists is untouched, not "written then rolled back".
        seen: list[dict] = []

        def _record(validated):
            seen.append(dict(validated))
            return [], [], [], set()

        monkeypatch.setattr(live_sidecar.server, "_apply_set_config_under_lock", _record)
        monkeypatch.setattr(live_sidecar.server, "_run_set_config_side_effects", lambda *a: None)
        for key in ("developer_mode", "active_plugin", "cloud_api_key", "hotkey"):
            live_sidecar.call_as_cli("set_config", {key: True})
        assert all(payload == {} for payload in seen), f"a refused key was applied: {seen}"

    def test_opening_the_gate_changes_the_very_next_cli_command(self, live_sidecar, monkeypatch, tmp_path):
        # Owner B: a CLI never caches the gate, so the next command — on its own
        # fresh connection — answers from the state as it is now.
        from voice_typer.server import plugins

        monkeypatch.setattr(
            live_sidecar.server,
            "_apply_set_config_under_lock",
            lambda validated: ([], [], [], set()),
        )
        monkeypatch.setattr(live_sidecar.server, "_run_set_config_side_effects", lambda *a: None)

        refused = live_sidecar.call_as_cli("set_config", {"plugin_visible": False})
        assert refused["data"]["rejected"] == ["plugin_visible"]

        live_sidecar.app.config.developer_mode = True
        monkeypatch.setattr(plugins, "plugins_dir", lambda: tmp_path / "plugins")
        accepted = live_sidecar.call_as_cli("set_config", {"plugin_visible": False})
        assert "rejected" not in accepted.get("data", {}), accepted

    def test_a_cli_socket_read_never_carries_a_config_field_it_was_not_granted(self, live_sidecar):
        live_sidecar.service.get_config.return_value = {
            "autostart": True,
            "model_size": "small.en",
            "hotkey": "<f2>",
            "cloud_api_key": "sk-secret",
            "active_plugin": "google-stt-web",
            "developer_mode": True,
            "trusted_extra_hosts": ["evil.lan"],
        }
        answer = live_sidecar.call_as_cli("get_config")["data"]
        assert set(answer) == {"autostart", "model_size"}


class TestRefusalShapeStaysForCommandNames:
    def test_an_ungranted_command_is_still_endpoint_forbidden(self, ipc_server):
        # Narrowing fields must not soften the command gate (§5.0).
        result = ipc_server._dispatch({"type": "clear_history", "data": {}}, role="cli")
        assert result["data"]["code"] == "endpoint_forbidden"

    def test_history_clearing_names_are_absent_from_the_grant(self):
        # Correction B's Phase -1 half: `history clear` will need its own
        # app-side command (`cli_history_clear`, §6.4); until then the CLI
        # credential holds no path to a history-mutating command at all.
        from voice_typer.server.ipc.registry import _CLI_ALLOWED_COMMANDS

        for name in ("clear_history", "delete_history", "restore_history"):
            assert name not in _CLI_ALLOWED_COMMANDS
        assert "cli_history_clear" not in _CLI_ALLOWED_COMMANDS
