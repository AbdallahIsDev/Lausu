"""The Python-side CLI allowlist: least privilege for the second connection.

Plan §5.0. A raw WS client bypasses the Rust renderer allowlist entirely
(``dispatch.rs`` goes through ``dispatch_inner``), so ``_dispatch`` is the only
place that can hold a CLI-role connection to what it was granted.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from voice_typer.server.cli_endpoint import CONNECTION_ROLE_ATTR, ROLE_CLI, ROLE_HOST
from voice_typer.server.ipc import cli_policy
from voice_typer.server.ipc.registry import _CLI_ALLOWED_COMMANDS, _COMMAND_REGISTRY
from voice_typer.server.log import get_correlation_id

REPO_ROOT = Path(__file__).resolve().parents[2]

# Every name §5.0 lists under "Must stay unreachable for the CLI credential".
MUST_BE_UNREACHABLE = (
    "toggle_dictation",
    "microphone_test_start",
    "level_monitor_start",
    "live_preview",
    "chat_listen_start",
    "onboarding_start",
    "onboarding_apply",
    "start_cuda_download",
    "run_prewarm",
    "transcribe_offline",
    "clear_history",
    "delete_history",
    "restore_history",
    "undo_last",
    "restart_app",
    "quit_app",
    "shutdown",
    "tray_click",
    "heartbeat",
    "relaunch_ack",
    "bubble_host_hidden",
    "provider_set_key",
    "provider_clear_key",
    "add_trusted_endpoint",
    "test_cloud_connection",
    "reset_macos_accessibility",
    "reset_linux_permissions",
    "open_data_folder",
    "open_mic_settings",
    "open_prewarm_log",
)

# §5.0's table of names the CLI credential IS allowed to call, verbatim.
EXPECTED_ALLOWED = frozenset(
    {
        "get_status",
        "cli_gate_state",
        "force_cancel_transcription",
        "commit_dictation",
        "set_config",
        "get_config",
        "get_history",
        "get_history_count",
        "get_transcription_text",
        "search_history",
        "get_favorites",
        "cli_retranslate",
        "get_today_stats",
        "get_correction_usage",
        "get_model_status",
        "get_vocabulary",
        "save_vocabulary",
        "test_vocabulary_correction",
        "get_templates",
        "save_templates",
        "get_model_catalog",
        "get_download_queue",
        "download_model",
        "pause_model_download",
        "resume_model_download",
        "cancel_model_download",
        "import_model",
        "delete_model",
        "tts_status",
        "tts_prepare",
        "tts_delete",
        "tts_speak",
        "tts_stop",
        "get_microphones",
        "get_microphone_volume",
        "media_transcribe_start",
        "media_transcribe_status",
        "media_transcribe_cancel",
        "get_defaults",
    }
)


def _code_identifiers(path: Path) -> str:
    """Every identifier / attribute / string constant *path* uses in code.

    Comments and docstrings are deliberately excluded: this file explains why
    ``toggle_dictation`` is unreachable, and that prose must not read as a call.
    """
    import ast

    tree = ast.parse(path.read_text(encoding="utf-8"))
    docstrings: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = getattr(node, "body", None)
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                docstrings.add(id(body[0].value))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            names.add(node.id)
        elif isinstance(node, ast.Attribute):
            names.add(node.attr)
        elif isinstance(node, ast.keyword) and node.arg:
            names.add(node.arg)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings:
            names.add(node.value)
    return "\n".join(sorted(names))


def _error_code(result: object) -> str:
    """The ``code`` of an error envelope, "" for anything else."""
    if not isinstance(result, dict) or result.get("type") != "error":
        return ""
    data = result.get("data")
    return str(data.get("code") or "") if isinstance(data, dict) else ""


GATE_TOGGLERS = (
    "internal_plugins_set_enabled",
    "set_developer_mode",
    "plugins_set_enabled",
)


class TestAllowlistMembership:
    def test_allowlist_is_a_frozenset(self):
        assert isinstance(_CLI_ALLOWED_COMMANDS, frozenset)

    def test_allowlist_is_exactly_the_documented_set(self):
        missing = EXPECTED_ALLOWED - _CLI_ALLOWED_COMMANDS
        extra = _CLI_ALLOWED_COMMANDS - EXPECTED_ALLOWED
        assert not missing and not extra, f"missing={sorted(missing)} extra={sorted(extra)}"

    def test_every_allowed_name_is_a_real_command(self):
        unknown = sorted(name for name in _CLI_ALLOWED_COMMANDS if name not in _COMMAND_REGISTRY)
        assert not unknown, f"_CLI_ALLOWED_COMMANDS names not in _COMMAND_REGISTRY: {unknown}"

    @pytest.mark.parametrize("name", MUST_BE_UNREACHABLE)
    def test_documented_exclusion_is_unreachable(self, name):
        assert name not in _CLI_ALLOWED_COMMANDS, f"{name} must never be reachable from a CLI connection"

    def test_no_screenshot_or_microphone_test_command_leaks_in(self):
        leaked = sorted(
            name
            for name in _CLI_ALLOWED_COMMANDS
            if name.startswith("screenshot_") or name.startswith("microphone_test_") or name.startswith("onboarding_")
        )
        assert not leaked, f"device/OS-touching commands in the CLI allowlist: {leaked}"

    @pytest.mark.parametrize("name", GATE_TOGGLERS)
    def test_the_plugin_gate_cannot_be_toggled_from_the_cli(self, name):
        assert name not in _CLI_ALLOWED_COMMANDS


class TestDispatcherGate:
    """The gate runs BEFORE handler lookup, on the connection's bound role."""

    def test_forbidden_command_never_reaches_a_handler(self, ipc_server, monkeypatch):
        calls: list[str] = []
        monkeypatch.setattr(ipc_server, "_handle_clear_history", lambda data, resp: calls.append("clear_history"))
        monkeypatch.setattr(ipc_server, "_handle_toggle_dictation", lambda data, resp: calls.append("toggle"))
        for command in ("clear_history", "toggle_dictation"):
            result = ipc_server._dispatch({"type": command, "data": {}}, role="cli")
            assert result["type"] == "error", f"{command} was dispatched, not refused"
            assert result["data"]["code"] == "endpoint_forbidden"
            assert "message" in result["data"]
        assert calls == [], f"a handler ran on the CLI role: {calls}"

    def test_the_error_envelope_carries_the_command_name(self, ipc_server):
        result = ipc_server._dispatch({"type": "toggle_dictation", "id": "r1"}, role="cli")
        assert result["id"] == "r1"
        assert result["data"]["command"] == "toggle_dictation"

    def test_a_denied_dispatch_does_not_leak_its_correlation_id(self, ipc_server):
        # The denial early return must reset the correlation-id token it set
        # from the request id, or "r1" stays on this thread's context for life
        # and every later log line inherits it.
        assert get_correlation_id() == ""
        result = ipc_server._dispatch({"type": "toggle_dictation", "id": "r1"}, role="cli")
        assert result == {
            "id": "r1",
            "type": "error",
            "data": {
                "code": "endpoint_forbidden",
                "message": "this command is not available to lausu commands",
                "command": "toggle_dictation",
            },
        }
        assert get_correlation_id() == ""

    def test_allowed_commands_are_not_gated(self, ipc_server):
        # get_status is allowlisted: it must reach its handler (the fake
        # service answers), not the gate.
        result = ipc_server._dispatch({"type": "get_status", "data": {}}, role="cli")
        assert result.get("type") != "error" or result["data"]["code"] != "endpoint_forbidden"

    @pytest.mark.parametrize("role", ["host", None])
    def test_the_host_role_is_untouched(self, ipc_server, role):
        kwargs = {} if role is None else {"role": role}
        for command in ("clear_history", "toggle_dictation", "quit_app"):
            result = ipc_server._dispatch({"type": command, "data": {}}, **kwargs)
            assert _error_code(result) != "endpoint_forbidden", f"{command} was gated for role={role!r}"

    def test_a_gui_label_is_not_a_privilege(self, ipc_server):
        # Only the exact host role is exempt: anything else gets the CLI gate,
        # so a mislabelled or future role can never widen itself by accident.
        result = ipc_server._dispatch({"type": "clear_history", "data": {}}, role="gui")
        assert _error_code(result) == "endpoint_forbidden"

    def test_an_unknown_role_is_treated_as_the_tightest_one(self, ipc_server):
        # Never default-to-open: an unrecognised role gets the CLI gate.
        result = ipc_server._dispatch({"type": "clear_history", "data": {}}, role="wizard")
        assert result["data"]["code"] == "endpoint_forbidden"

    def test_a_stripped_message_is_refused_before_the_unknown_command_path(self, ipc_server):
        result = ipc_server._dispatch({"type": "definitely_not_a_command"}, role="cli")
        assert result["data"]["code"] in ("endpoint_forbidden", "server.unknown_command")

    def test_set_config_is_narrowed_by_field_not_only_by_command(self, ipc_server, monkeypatch):
        # §5.0 plus correction A: the command allowlist is not enough, because
        # set_config can write anything. The keys a CLI frame may not write never
        # reach the handler, so the handler cannot apply them by accident.
        seen: list[object] = []
        monkeypatch.setattr(
            ipc_server,
            "_validate_set_config_payload",
            lambda data, resp: seen.append(dict(data)) or ({}, None, list(data), []),
        )
        monkeypatch.setattr(ipc_server, "_apply_set_config_under_lock", lambda validated: ([], [], [], set()))
        monkeypatch.setattr(ipc_server, "_run_set_config_side_effects", lambda *a: None)
        ipc_server._dispatch(
            {"type": "set_config", "data": {"translation_enabled": True, "developer_mode": True}}, role="cli"
        )
        assert seen == [{"translation_enabled": True}], "the gate key travelled into the config handler"

    def test_an_allowed_key_still_works_for_a_cli_frame(self, ipc_server, monkeypatch):
        seen: list[object] = []
        monkeypatch.setattr(
            ipc_server,
            "_apply_set_config_under_lock",
            lambda validated: seen.append(dict(validated)) or ([], [], [], set()),
        )
        monkeypatch.setattr(ipc_server, "_run_set_config_side_effects", lambda *a: None)
        result = ipc_server._dispatch({"type": "set_config", "data": {"translation_enabled": True}}, role="cli")
        assert _error_code(result) != "endpoint_forbidden"
        assert seen == [{"translation_enabled": True}]

    def test_the_host_role_can_still_write_the_gate(self, ipc_server, monkeypatch):
        # The GUI toggles the gate through the same command: narrowing must not
        # touch it (C-PRESERVE-1).
        seen: list[object] = []
        monkeypatch.setattr(
            ipc_server,
            "_apply_set_config_under_lock",
            lambda validated: seen.append(dict(validated)) or ([], [], [], set()),
        )
        monkeypatch.setattr(ipc_server, "_run_set_config_side_effects", lambda *a: None)
        result = ipc_server._dispatch({"type": "set_config", "data": {"developer_mode": True}}, role="host")
        assert _error_code(result) != "endpoint_forbidden"
        assert seen == [{"developer_mode": True}]

    def test_the_blocked_key_set_is_exactly_the_gui_only_pair(self):
        assert set(cli_policy.CLI_NEVER_WRITABLE_KEYS) == {"developer_mode", "active_plugin"}

    def test_the_never_writable_keys_are_not_the_only_way_to_write_the_gate(self):
        # Belt and braces: no separate IPC command may set the flag either, so
        # the pair above is the whole story rather than one door of several.
        offenders = sorted(
            name
            for name in _CLI_ALLOWED_COMMANDS
            if "developer" in name or ("plugin" in name and name != "cli_gate_state")
        )
        assert offenders == []


class TestConnectionRoleBinding:
    """``_connection_role``: the tightest reading of what the handshake bound."""

    def test_an_unlabelled_connection_reads_as_host(self):
        from unittest.mock import MagicMock

        from voice_typer.server.sidecar_ws_internals.connection import _connection_role

        # Pre-existing duck-typed servers (MagicMock websockets in the WS test
        # suite) never went through a role handshake and must keep the host path
        # they have always had.
        assert _connection_role(MagicMock()) == ROLE_HOST

    def test_the_bound_cli_role_survives_the_trip(self):
        from types import SimpleNamespace

        from voice_typer.server.sidecar_ws_internals.connection import _connection_role

        conn = SimpleNamespace(**{CONNECTION_ROLE_ATTR: ROLE_CLI})
        assert _connection_role(conn) == ROLE_CLI

    def test_an_issued_but_unknown_role_is_passed_through_tight(self):
        from types import SimpleNamespace

        from voice_typer.server.sidecar_ws_internals.connection import _connection_role

        # Any string the handshake actually stored is returned verbatim, so an
        # unrecognised role is never widened to host by this accessor.
        conn = SimpleNamespace(**{CONNECTION_ROLE_ATTR: "wizard"})
        assert _connection_role(conn) == "wizard"


class TestTransportRoleBinding:
    def test_the_ws_layer_passes_the_bound_role_to_dispatch(self):
        source = (REPO_ROOT / "voice_typer/server/sidecar_ws_internals/dispatch.py").read_text(encoding="utf-8")
        assert "server._dispatch(msg, role=role)" in source, (
            "the WS dispatch layer must hand the connection's bound role to "
            "_dispatch, or the gate can only ever see the default role"
        )

    def test_the_role_is_bound_at_auth_time_not_read_from_command_frames(self):
        handshake = (REPO_ROOT / "voice_typer/server/sidecar_ws_internals/handshake.py").read_text(encoding="utf-8")
        assert "CONNECTION_ROLE_ATTR" in handshake, "the handshake must record the role on the connection"
        read_loop = (REPO_ROOT / "voice_typer/server/sidecar_ws_internals/read_loop.py").read_text(encoding="utf-8")
        assert "CONNECTION_ROLE_ATTR" not in read_loop, (
            "a command frame must not be able to restate the connection's role"
        )

    @pytest.mark.parametrize(
        "relative",
        [
            "voice_typer/server/cli_endpoint.py",
            "voice_typer/server/cli_transport.py",
        ],
    )
    def test_the_cli_side_never_reads_the_host_bearer_token(self, relative):
        # Both CLI-facing modules authenticate with the endpoint credential
        # only; reaching for the host token would defeat the whole point.
        source = (REPO_ROOT / relative).read_text(encoding="utf-8")
        assert "VOICE_TYPER_IPC_TOKEN" not in source, f"{relative} reads the host bearer token"
        assert "IPC_TOKEN_ENV_VAR" not in source, f"{relative} reads the host bearer token"


class TestCliCannotTouchTheGateOrTheMic:
    """Source guard: no CLI path may start a cycle or flip the plugin gate."""

    # Anything that could OPEN a cycle, open a microphone, or move the gate.
    # The read-only gate accessors are deliberately absent: `cli_gate_state`
    # must call them, and `commit_dictation` must reach the app's stop delegate.
    FORBIDDEN = (
        "toggle_dictation",
        "_start_dictation",
        "user_action",
        "dictation_origin",
        "gate_for(",
        "set_esc_cancel_paused",
        "microphone_test_start",
        "level_monitor_start",
        "live_preview",
        "set_internal_plugins",
        "developer_mode",
        "VOICE_TYPER_INTERNAL_PLUGINS",
        "_handle_set_config",
    )

    @pytest.mark.parametrize(
        "relative",
        [
            "voice_typer/server/cli_transport.py",
            "voice_typer/server/cli_endpoint.py",
            "voice_typer/server/cli.py",
        ],
    )
    def test_cli_transport_surface_is_clean(self, relative):
        path = REPO_ROOT / relative
        source = path.read_text(encoding="utf-8")
        hits = [name for name in self.FORBIDDEN if name in source]
        assert not hits, f"{relative} reaches a recording/gate authority: {hits}"

    def test_phase_minus_one_creates_no_cli_package(self):
        # Owner decision (2026-11-29): Phase -1 keeps the transport a SIBLING of
        # cli_endpoint.py, because voice_typer/server/cli.py is the production
        # launcher pinned at pyproject.toml:315 and a package of the same name
        # would shadow it. Phase 0 creates cli/ by moving cli.py in.
        assert not (REPO_ROOT / "voice_typer" / "server" / "cli").exists(), (
            "the cli/ package is Phase 0's git mv, not Phase -1's"
        )
        assert (REPO_ROOT / "voice_typer" / "server" / "cli_transport.py").exists()

    def test_no_cli_command_name_writes_the_gate(self):
        # Reading the gate (`cli_gate_state`) is required by §5.0; nothing that
        # SETS a plugin, a developer flag or the ESC-cancel state may be
        # reachable from a CLI connection, under any name.
        offenders = sorted(
            name
            for name in _CLI_ALLOWED_COMMANDS
            if re.search(r"^(set|toggle|enable|disable|clear|reset)_(plugin|internal|developer)", name)
            or "internal_plugins" in name
            or "esc_cancel" in name
        )
        assert offenders == []

    def test_cli_handlers_expose_no_gate_or_start_path(self):
        source = _code_identifiers(REPO_ROOT / "voice_typer/server/handlers/cli_handlers.py")
        for name in self.FORBIDDEN:
            assert name not in source, f"cli_handlers.py reaches {name!r}"
