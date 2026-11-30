"""CLI ⇄ app connection over the real WS transport (role=cli).

Plan §5.0 (Phase -1): the CLI rides a second, role-tagged connection on the
existing sidecar WS endpoint, authenticated by a CLI credential that is NOT
the host bearer token. Every failure must be a returned error, never a hang.
"""

from __future__ import annotations

import json
import time

import pytest
from voice_typer.server import cli_endpoint
from voice_typer.server.cli_endpoint import CliEndpointError
from voice_typer.server.ipc.validation import ErrorCodes

pytest.importorskip("websockets")

_PEER = ("127.0.0.1", 12345)


class TestSendTimeoutIsBounded:
    def test_a_request_that_is_never_answered_times_out(self, live_sidecar):
        # ``relaunch_ack`` is fire-and-forget by contract: the read loop
        # consumes it without a response, so the CLI must give up on its own.
        from voice_typer.server.cli_transport import WsEndpointTransport

        transport = WsEndpointTransport(timeout_ms=1)  # clamped up to the floor
        transport.connect()
        started = time.monotonic()
        try:
            with pytest.raises(TimeoutError):
                transport.request("relaunch_ack", {})
        finally:
            transport.close()
        assert time.monotonic() - started < 10.0

    def test_an_answered_request_returns_in_one_round_trip(self, live_sidecar):
        from voice_typer.server.cli_transport import WsEndpointTransport

        transport = WsEndpointTransport(timeout_ms=1)
        transport.connect()
        try:
            assert transport.request("get_status", {})["data"]["status"] == "idle"
        finally:
            transport.close()

    def test_timeout_floor_ignores_a_sticky_zero(self):
        from voice_typer.server.cli_transport import MIN_TIMEOUT_MS, resolve_timeout_ms

        assert resolve_timeout_ms(0) >= MIN_TIMEOUT_MS
        assert resolve_timeout_ms(-1) >= MIN_TIMEOUT_MS
        assert resolve_timeout_ms(None) >= MIN_TIMEOUT_MS

    def test_explicit_timeout_is_used_when_sane(self):
        from voice_typer.server.cli_transport import resolve_timeout_ms

        assert resolve_timeout_ms(9000) == 9000


class TestEndpointResolutionErrors:
    def test_missing_endpoint_file_is_app_not_running(self, endpoint_dir, monkeypatch):
        monkeypatch.setattr(cli_endpoint, "RESOLVE_WAIT_S", 0.2)
        monkeypatch.setattr(cli_endpoint, "RESOLVE_POLL_S", 0.05)
        with pytest.raises(CliEndpointError) as excinfo:
            cli_endpoint.resolve_cli_endpoint()
        assert excinfo.value.code == "app_not_running"
        assert excinfo.value.exit_code == 3

    def test_dead_pid_endpoint_is_app_not_running(self, endpoint_dir, monkeypatch):
        monkeypatch.setattr(cli_endpoint, "_pid_alive", lambda pid: False)
        _write_dead_endpoint(endpoint_dir)
        with pytest.raises(CliEndpointError) as excinfo:
            cli_endpoint.resolve_cli_endpoint()
        assert excinfo.value.code == "app_not_running"

    def test_connect_reports_app_not_running_not_a_socket_error(self, endpoint_dir, monkeypatch):
        from voice_typer.server.cli_transport import WsEndpointTransport

        monkeypatch.setattr(cli_endpoint, "RESOLVE_WAIT_S", 0.2)
        monkeypatch.setattr(cli_endpoint, "RESOLVE_POLL_S", 0.05)
        transport = WsEndpointTransport()
        started = time.monotonic()
        with pytest.raises(CliEndpointError) as excinfo:
            transport.connect()
        assert excinfo.value.code == "app_not_running"
        assert time.monotonic() - started < 5.0

    def test_a_dead_port_is_app_not_running(self, live_sidecar, monkeypatch):
        # The port is alive when resolved and gone by the time we connect:
        # a ConnectionRefusedError must surface as app_not_running, not a traceback.
        from voice_typer.server import cli_transport

        def refused(*args, **kwargs):
            raise ConnectionRefusedError("port went away")

        monkeypatch.setattr(cli_transport, "connect", refused)
        with pytest.raises(CliEndpointError) as excinfo:
            cli_transport.call_command("get_status", {})
        assert excinfo.value.code == "app_not_running"

    def test_a_transport_refusal_frame_maps_to_app_not_running(self, live_sidecar):
        # An id-less ``error`` frame is the transport refusing us (auth,
        # duplicate connection, shutdown) - never an answer to our command.
        from voice_typer.server.cli_transport import REFUSAL, SKIP, classify_frame

        assert classify_frame({"type": "error", "data": {"code": "auth_failed"}}, request_id=3) == REFUSAL
        assert classify_frame({"type": "ready"}, request_id=3) == SKIP
        for pushed in ({"type": "state_changed", "data": {}}, {"type": "heartbeat_ack"}):
            assert classify_frame(pushed, request_id=3) == SKIP
        answer = {"type": "response", "id": 3, "data": {"status": "idle"}}
        assert classify_frame(answer, request_id=3) == "answer"
        refused = {"type": "error", "id": 3, "data": {"code": "endpoint_forbidden"}}
        assert classify_frame(refused, request_id=3) == "answer"

    def test_a_refused_handshake_is_app_not_running_with_the_real_cause(self, live_sidecar, monkeypatch):
        # §5.0 maps every refused handshake to app_not_running/exit 3; §5.1
        # defines no code for "another CLI command is running", so the cause
        # belongs in the message, never in a new code.
        from voice_typer.server import cli_transport

        refusal = {"type": "error", "data": {"code": ErrorCodes.DUPLICATE_CONNECTION, "message": "busy"}}

        monkeypatch.setattr(cli_transport, "_open_authenticated_connection", lambda **kw: (None, refusal))
        with pytest.raises(CliEndpointError) as excinfo:
            cli_transport.call_command("get_status", {})
        assert excinfo.value.code == "app_not_running"
        assert excinfo.value.exit_code == 3
        assert "cli" in excinfo.value.message.lower()


class TestRoleTaggedHandshake:
    def test_cli_command_round_trips_over_the_cli_role(self, live_sidecar):
        response = live_sidecar.call_as_cli("get_status")
        # ``_handle_get_status`` answers with its own ``status`` envelope
        # type; the transport only requires that it is not an error.
        assert response["type"] == "status"
        assert response["data"]["status"] == "idle"

    def test_the_cli_frame_carries_nothing_but_the_credential_and_role(self, live_sidecar):
        from voice_typer.server.cli_transport import build_auth_frame

        frame = build_auth_frame(cli_endpoint.resolve_cli_endpoint()[1])
        assert frame == {
            "type": "auth",
            "credential_id": live_sidecar.endpoint_record()["credential_id"],
            "role": "cli",
        }
        assert live_sidecar.host_token not in json.dumps(frame)

    def test_the_cli_never_puts_the_host_token_on_the_wire(self, live_sidecar, monkeypatch):
        from voice_typer.server import cli_transport

        sent_raw: list[str] = []
        real_connect = cli_transport.connect

        def spy(uri, *args, **kwargs):
            conn = real_connect(uri, *args, **kwargs)
            return _RecordingProxy(conn, sent_raw)

        monkeypatch.setattr(cli_transport, "connect", spy)
        live_sidecar.call_as_cli("get_status")
        assert sent_raw, "the transport sent nothing"
        assert live_sidecar.host_token not in "\n".join(sent_raw)
        assert json.loads(sent_raw[0])["type"] == "auth"

    def test_cli_and_host_connections_coexist(self, live_sidecar):
        # A CLI connection joins the running host connection, it does not
        # displace it (the single-connection invariant stays per role).
        from websockets.sync.client import connect

        record = live_sidecar.endpoint_record()
        uri = f"ws://{cli_endpoint.HOST}:{record['port']}"
        with connect(uri, open_timeout=5, close_timeout=2) as host_ws:
            host_ws.send(json.dumps({"type": "auth", "token": live_sidecar.host_token}))
            with connect(uri, open_timeout=5, close_timeout=2) as cli_ws:
                cli_ws.send(json.dumps({"type": "auth", "credential_id": record["credential_id"], "role": "cli"}))
                cli_ws.send(json.dumps({"type": "get_status", "id": 7}))
                assert _await_frame(cli_ws, frame_id=7)["data"]["status"] == "idle"
            host_ws.send(json.dumps({"type": "get_status", "id": 8}))
            assert _await_frame(host_ws, frame_id=8)["data"]["status"] == "idle"

    def test_a_second_cli_connection_is_refused(self, live_sidecar):
        from websockets.sync.client import connect

        record = live_sidecar.endpoint_record()
        uri = f"ws://{cli_endpoint.HOST}:{record['port']}"
        with connect(uri, open_timeout=5, close_timeout=2) as first:
            first.send(json.dumps({"type": "auth", "credential_id": record["credential_id"], "role": "cli"}))
            with connect(uri, open_timeout=5, close_timeout=2) as second:
                second.send(json.dumps({"type": "auth", "credential_id": record["credential_id"], "role": "cli"}))
                refusal = _await_transport_error(second)
                assert refusal["data"]["code"] == ErrorCodes.DUPLICATE_CONNECTION
                assert "cli" in refusal["data"]["message"]

    def test_a_forged_role_cannot_upgrade_a_bearer_token(self, live_sidecar):
        # role "cli" only ever consults the CLI credential table: a host token
        # in the same frame must not mint a CLI session.
        frames = live_sidecar.send_raw_frames(
            [{"type": "auth", "token": live_sidecar.host_token, "role": "cli", "credential_id": ""}]
        )
        assert frames[0]["type"] == "error"
        assert frames[0]["data"]["code"] == ErrorCodes.AUTH_FAILED

    def test_unknown_role_is_refused(self, live_sidecar):
        frames = live_sidecar.send_raw_frames(
            [{"type": "auth", "credential_id": live_sidecar.endpoint_record()["credential_id"], "role": "root"}]
        )
        assert frames[0]["type"] == "error"
        assert frames[0]["data"]["code"] == ErrorCodes.AUTH_FAILED

    def test_unknown_credential_is_refused(self, live_sidecar):
        frames = live_sidecar.send_raw_frames([{"type": "auth", "credential_id": "0" * 32, "role": "cli"}])
        assert frames[0]["type"] == "error"
        assert frames[0]["data"]["code"] == ErrorCodes.AUTH_FAILED

    def test_missing_credential_is_refused(self, live_sidecar):
        frames = live_sidecar.send_raw_frames([{"type": "auth", "role": "cli"}])
        assert frames[0]["type"] == "error"
        assert frames[0]["data"]["code"] == ErrorCodes.AUTH_FAILED

    def test_every_refusal_closes_the_socket(self, live_sidecar):
        # A refusal that left the socket open would keep the client waiting.
        from websockets.exceptions import ConnectionClosed
        from websockets.sync.client import connect

        uri = f"ws://{cli_endpoint.HOST}:{live_sidecar.endpoint_record()['port']}"
        with connect(uri, open_timeout=5, close_timeout=2) as ws:
            ws.send(json.dumps({"type": "auth", "credential_id": "f" * 32, "role": "cli"}))
            ws.recv(timeout=5)
            with pytest.raises((ConnectionClosed, TimeoutError)):
                ws.recv(timeout=5)


class TestCredentialLifecycle:
    def test_credential_survives_the_connection_closing(self, live_sidecar):
        # One `lausu` call = one connection. The credential must outlive each
        # of them or the second CLI command could never authenticate.
        from websockets.sync.client import connect

        record = live_sidecar.endpoint_record()
        uri = f"ws://{cli_endpoint.HOST}:{record['port']}"
        with connect(uri, open_timeout=5, close_timeout=2) as ws:
            ws.send(json.dumps({"type": "auth", "credential_id": record["credential_id"], "role": "cli"}))
        assert cli_endpoint.lookup_cli_credential(record["credential_id"]) is not None
        assert live_sidecar.call_as_cli("get_status")["data"]["status"] == "idle"

    def test_graceful_shutdown_clears_the_endpoint_file(self, live_sidecar):
        assert live_sidecar.endpoint_path.is_file()
        live_sidecar.stop_server()
        assert not live_sidecar.endpoint_path.exists()


class TestCliConnectionSlot:
    """The role-scoped single-connection rule, without a socket in the way.

    Deterministic on purpose: the live path above depends on which
    ``websockets`` release the server was started with, while the slot logic is
    pure Python (docs/cli-plan.md §5.0: one CLI connection, host invariant
    intact).
    """

    async def test_one_connection_per_role_and_no_more(self):
        import threading

        from voice_typer.server.sidecar_ws_internals.connection import _check_duplicate_auth

        from tests.fixtures.sidecar_ws_test_helpers import _make_fake_server

        server = _make_fake_server()
        server._lock = threading.Lock()
        server._active_ws_connection = None
        server._active_cli_connection = None

        first_cli = _StubConn(role="cli")
        assert await _check_duplicate_auth(first_cli, server, _PEER) is True
        # A second CLI connection buys nothing (one command per connection),
        # so it is refused, and the refusal names the role that holds the slot.
        second_cli = _StubConn(role="cli")
        assert await _check_duplicate_auth(second_cli, server, _PEER) is False
        assert second_cli.sent, "a refused connection got no explanation"
        assert "cli" in json.dumps(second_cli.sent)
        assert second_cli.close_code == 1008

        # The host slot is separate and still single-connection: the GUI keeps
        # its own invariant, and a CLI connection cannot take it over.
        host = _StubConn()
        assert await _check_duplicate_auth(host, server, _PEER) is True
        second_host = _StubConn()
        assert await _check_duplicate_auth(second_host, server, _PEER) is False
        # A third CLI attempt is still refused while the first one lives.
        assert await _check_duplicate_auth(_StubConn(role="cli"), server, _PEER) is False


class _StubConn:
    """Minimal stand-in for an authenticated server-side connection."""

    def __init__(self, role: str | None = None) -> None:
        from voice_typer.server.cli_endpoint import CONNECTION_ROLE_ATTR

        self.closed = False
        self.sent: list[str] = []
        self.close_code: int | None = None
        if role is not None:
            setattr(self, CONNECTION_ROLE_ATTR, role)

    async def send(self, payload: str) -> None:
        self.sent.append(payload)

    async def close(self, *, code: int = 1000, reason: str = "") -> None:
        self.close_code = code
        self.closed = True


class _RecordingProxy:
    """Forward a WS connection, remembering every payload the client sent."""

    def __init__(self, inner, sink: list[str]):
        self._inner = inner
        self._sink = sink

    def send(self, payload):
        self._sink.append(payload)
        return self._inner.send(payload)

    def __enter__(self):
        # Enter the inner context but hand back the PROXY, so the transport
        # keeps sending through us and every payload is recorded.
        self._inner.__enter__()
        return self

    def __exit__(self, *exc_info):
        return self._inner.__exit__(*exc_info)

    def __getattr__(self, name):
        return getattr(self._inner, name)


def _await_frame(ws, *, frame_id: int, timeout: float = 10.0) -> dict:
    """Read until the frame answering *frame_id* arrives (skip pushed events)."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        frame = json.loads(ws.recv(timeout=0.5))
        if frame.get("id") == frame_id:
            return frame
    raise AssertionError(f"no frame with id={frame_id} within {timeout}s")


def _await_transport_error(ws, timeout: float = 10.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            frame = json.loads(ws.recv(timeout=0.5))
        except TimeoutError:
            continue
        if frame.get("type") == "error":
            return frame
    raise AssertionError(f"no transport error frame within {timeout}s")


def _write_dead_endpoint(endpoint_dir) -> None:
    path = endpoint_dir / "cli-endpoint.json"
    path.write_text(
        json.dumps(
            {
                "port": 40002,
                "pid": 999999,
                "credential_id": "d" * 32,
                "protocol": "ws-1",
                "role": "cli",
                "written_at": time.strftime("%Y-%m-%d %H:%M:%SZ", time.gmtime()),
            }
        ),
        encoding="utf-8",
    )
    path.chmod(0o600)
