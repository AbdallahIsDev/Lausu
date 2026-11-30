"""Per-role rate budget: a looping CLI cannot crowd the GUI's window.

Plan §5.0 "Concurrency / rate limits". The host keeps the existing shared
200-burst / 600-sustained budget; a `role=cli` connection runs on its own,
smaller budget so an agent looping commands cannot starve the renderer.
"""

from __future__ import annotations

import json

import pytest
from voice_typer.server.ipc.rate_limiter import (
    _RATE_LIMIT_BURST,
    _RATE_LIMIT_SUSTAINED,
    CLI_RATE_LIMIT_BURST,
    CLI_RATE_LIMIT_SUSTAINED,
    _RateLimiter,
)

pytest.importorskip("websockets")


class TestBudgetShape:
    def test_cli_budget_is_smaller_than_the_host_budget(self):
        assert 0 < CLI_RATE_LIMIT_BURST < _RATE_LIMIT_BURST
        assert 0 < CLI_RATE_LIMIT_SUSTAINED < _RATE_LIMIT_SUSTAINED

    def test_cli_costs_are_declared_for_the_new_commands(self):
        from voice_typer.server.ipc.rate_limiter import COMMAND_COSTS

        # Cheap reads cost 1; the two that do real work cost more, so a
        # looping agent exhausts its own budget instead of the dispatch pool.
        assert COMMAND_COSTS["cli_gate_state"] == 1
        assert COMMAND_COSTS["commit_dictation"] >= 2
        assert COMMAND_COSTS["cli_retranslate"] >= 5

    def test_the_host_budget_is_unchanged(self):
        # A regression here would silently re-tune every GUI command.
        assert (_RATE_LIMIT_BURST, _RATE_LIMIT_SUSTAINED) == (200, 600)


class TestRoleLimitersAreSeparate:
    def test_the_cli_gets_its_own_limiter_object(self, ipc_server):
        from voice_typer.server.ipc.rate_limiter import _get_cli_rate_limiter, _get_rate_limiter

        host = _get_rate_limiter(ipc_server)
        cli = _get_cli_rate_limiter(ipc_server)
        assert cli is not host
        assert isinstance(cli, _RateLimiter)
        assert cli._burst == CLI_RATE_LIMIT_BURST
        assert cli._sustained == CLI_RATE_LIMIT_SUSTAINED

    def test_the_cli_limiter_is_stable_across_connections(self, ipc_server):
        # Reconnecting must not reset the budget (same rule as the host one).
        from voice_typer.server.ipc.rate_limiter import _get_cli_rate_limiter

        assert _get_cli_rate_limiter(ipc_server) is _get_cli_rate_limiter(ipc_server)

    def test_exhausting_the_cli_budget_leaves_the_host_budget_alone(self, ipc_server):
        from voice_typer.server.ipc.rate_limiter import _get_cli_rate_limiter, _get_rate_limiter

        cli = _get_cli_rate_limiter(ipc_server)
        host = _get_rate_limiter(ipc_server)
        now = 1000.0
        for _ in range(CLI_RATE_LIMIT_BURST):
            assert cli.allow(command="get_status", now=now) is True
        assert cli.allow(command="get_status", now=now) is False
        for _ in range(50):
            assert host.allow(command="get_status", now=now) is True

    def test_the_heartbeat_still_bypasses_everything(self, ipc_server):
        from voice_typer.server.ipc.rate_limiter import _get_cli_rate_limiter

        cli = _get_cli_rate_limiter(ipc_server)
        now = 2000.0
        for _ in range(CLI_RATE_LIMIT_BURST + 50):
            assert cli.allow(command="heartbeat", now=now) is True

    def test_the_budget_refills(self, ipc_server):
        from voice_typer.server.ipc.rate_limiter import _get_cli_rate_limiter

        cli = _get_cli_rate_limiter(ipc_server)
        for _ in range(CLI_RATE_LIMIT_BURST + 5):
            cli.allow(command="get_status", now=3000.0)
        assert cli.allow(command="get_status", now=3000.0) is False
        assert cli.allow(command="get_status", now=3000.0 + cli._window + 1) is True


class TestGatePrecedesRateLimiting:
    def test_a_refused_command_costs_nothing(self, ipc_server):
        # The allowlist gate answers before the budget is consulted, so a
        # flooding CLI that is refused cannot spend the host's window either.
        from voice_typer.server.ipc.rate_limiter import _get_rate_limiter

        host = _get_rate_limiter(ipc_server)
        before = host._sustained_total
        result = ipc_server._dispatch({"type": "quit_app", "data": {}}, role="cli")
        assert result["data"]["code"] == "endpoint_forbidden"
        assert host._sustained_total == before


class TestLiveCliBudget:
    def test_a_looping_cli_gets_rate_limited_while_the_host_still_flows(self, live_sidecar, monkeypatch):
        # Real transport, tiny budget installed BEFORE the calls: proves the
        # WS layer selects the limiter by the connection's bound role.
        from voice_typer.server.cli_endpoint import CliEndpointError

        live_sidecar.server._cli_rate_limiter_instance = _RateLimiter(
            burst=3, sustained_per_sec=3, window=60.0, burst_window=60.0
        )
        codes = []
        for _ in range(8):
            try:
                frame = live_sidecar.call_as_cli("get_status")
            except CliEndpointError as exc:  # pragma: no cover - transport failure
                pytest.fail(f"CLI transport failed: {exc}")
            codes.append(frame["data"]["code"] if frame["type"] == "error" else "ok")
        assert "client.rate_limited" in codes, f"no rate limit was applied to the CLI role: {codes}"
        # The host budget on the same server is untouched by those 8 calls.
        host = live_sidecar.server._rate_limiter_instance
        assert host._sustained_total == 0
        assert host.allow(command="get_status") is True

    def test_the_cli_connection_stays_usable_after_a_refusal(self, live_sidecar):
        # A refused command must not kill the connection (the caller retries).
        first = live_sidecar.call_as_cli("toggle_dictation")
        assert first["data"]["code"] == "endpoint_forbidden"
        assert live_sidecar.call_as_cli("get_status")["data"]["status"] == "idle"

    def test_the_refusal_is_id_addressable(self, live_sidecar):
        from voice_typer.server.cli_transport import call_command

        frame = call_command("clear_history", {"confirm": True}, request_id=99)
        assert frame["id"] == 99
        assert frame["data"]["code"] == "endpoint_forbidden"
        assert json.dumps(frame["data"]).count("endpoint_forbidden") == 1
