"""The CLI's connection to the running app: endpoint discovery + one WS call.

Plan §5.0 / §4.3. The contract is deliberately small:

* resolve ``<config>/run/cli-endpoint.json`` into ``(port, credential_id)``;
* open one loopback WebSocket, present ``{type:"auth", credential_id,
  role:"cli"}`` - never the GUI's bearer token;
* send one flat ``{type: <command>, data: {...}, id: <n>}`` frame and wait for
  the frame carrying that ``id``.

Every failure returns an error (or raises :class:`CliEndpointError` with a
§5.1 code and exit) - nothing here may block on a socket without a deadline.
The pushed events the server broadcasts to every connection (``ready``,
``state_changed``, …) are skipped by design: the CLI is a request/response
client, and the WS server has no per-connection subscription handshake.
"""

from __future__ import annotations

import contextlib
import json
import time
from typing import Any

from websockets.sync.client import connect

from voice_typer.server import cli_endpoint
from voice_typer.server.cli_endpoint import NOT_RUNNING_MESSAGE, CliEndpointError

# The host's own dispatch patience (AGENTS.md: a command is answered inside
# ~15 s); past that the CLI reports the failure rather than sitting there.
DEFAULT_TIMEOUT_MS: int = 15_000

# A sticky 0 must not turn a bounded wait into an unbounded one: the floor is
# what makes "never a hang" true even for a caller that gets it wrong.
MIN_TIMEOUT_MS: int = 250

# Fallback only: the live cap is read from the WS server so the CLI can always
# receive the largest frame the app is willing to send.
FALLBACK_MAX_FRAME_BYTES: int = 1024 * 1024

ANSWER = "answer"
REFUSAL = "refusal"
SKIP = "skip"


class TransportDisconnectedError(RuntimeError):
    """The socket died before an answer arrived (server went away mid-call)."""


def resolve_timeout_ms(explicit_ms: int | None) -> int:
    """Clamp a caller-supplied timeout to something that can never hang."""
    if explicit_ms is None:
        return DEFAULT_TIMEOUT_MS
    try:
        value = int(explicit_ms)
    except (TypeError, ValueError):
        return DEFAULT_TIMEOUT_MS
    return max(MIN_TIMEOUT_MS, value)


def build_auth_frame(credential_id: str) -> dict[str, Any]:
    """The one frame that establishes a ``role=cli`` connection (§5.0)."""
    return {"type": "auth", "credential_id": credential_id, "role": cli_endpoint.ROLE_CLI}


def classify_frame(frame: dict[str, Any], *, request_id: object) -> str:
    """Split an inbound frame into our answer, a transport refusal, or noise.

    An ``error`` frame without our ``id`` was raised by the transport (auth,
    the connection slot, shutdown) - never by a handler, which always echoes
    the request id.
    """
    if "id" in frame and frame.get("id") == request_id:
        return ANSWER
    if frame.get("type") == "error":
        return REFUSAL
    return SKIP


def refusal_message(refusal: dict[str, Any]) -> str:
    """Plain English for a transport refusal (§5.1 defines no code of its own).

    The namespaced form is what the wire carries, so the match is on the last
    segment: ``server.duplicate_connection`` and ``duplicate_connection`` both
    read the same way here.
    """
    code = ""
    data = refusal.get("data")
    if isinstance(data, dict):
        code = str(data.get("code") or "")
    tail = code.rsplit(".", 1)[-1]
    if tail == "duplicate_connection":
        return "Another CLI connection is already active. Wait for the running lausu command to finish and retry."
    if tail == "shutting_down":
        return "Lausu is shutting down. Try again once it has restarted."
    return NOT_RUNNING_MESSAGE


def _max_frame_bytes() -> int:
    """The client-side read cap, matched to the server's own frame cap."""
    try:
        from voice_typer.server.sidecar_ws_internals.outbound import _MAX_FRAME_BYTES

        return int(_MAX_FRAME_BYTES)
    except Exception:
        return FALLBACK_MAX_FRAME_BYTES


def _open_authenticated_connection(
    *,
    port: int,
    credential_id: str,
    timeout_ms: int,
) -> tuple[Any, dict[str, Any] | None]:
    """Connect and send the auth frame; returns ``(connection, refusal)``.

    ``connection`` is ``None`` when the handshake never got a chance to
    complete, in which case ``refusal`` describes why. A refusal frame is
    returned rather than raised so the caller can pick the right §5.1 code.
    """
    seconds = timeout_ms / 1000.0
    uri = f"ws://{cli_endpoint.HOST}:{port}"
    try:
        # The context-manager form is the API every supported websockets
        # version offers; entering it by hand keeps the connection open for the
        # lifetime of the command rather than the body of a ``with`` block.
        stack = contextlib.ExitStack()
        conn = stack.enter_context(
            connect(
                uri,
                open_timeout=seconds,
                close_timeout=2.0,
                max_size=_max_frame_bytes(),
            )
        )
    except OSError as exc:
        # A dead port between the PID check and now: the app is gone, and the
        # user needs that sentence, not a ConnectionRefusedError traceback.
        raise CliEndpointError(cli_endpoint.APP_NOT_RUNNING, NOT_RUNNING_MESSAGE, exit_code=3) from exc
    try:
        conn.send(json.dumps(build_auth_frame(credential_id)))
    except Exception as exc:
        with contextlib.suppress(Exception):
            stack.close()
        raise CliEndpointError(cli_endpoint.APP_NOT_RUNNING, NOT_RUNNING_MESSAGE, exit_code=3) from exc
    return _Connected(conn=conn, stack=stack), None


class _Connected:
    """A live connection plus the exit stack that guarantees it is closed."""

    def __init__(self, conn: Any, stack: contextlib.ExitStack) -> None:
        self.conn = conn
        self._stack = stack

    def send(self, payload: str) -> None:
        self.conn.send(payload)

    def recv(self, timeout: float) -> Any:
        return self.conn.recv(timeout=timeout)

    def close(self) -> None:
        self._stack.close()

    @property
    def open(self) -> bool:
        return self.conn is not None


class WsEndpointTransport:
    """One authenticated CLI connection carrying one command."""

    def __init__(self, *, timeout_ms: int | None = None) -> None:
        self.timeout_ms = resolve_timeout_ms(timeout_ms)
        self._conn: Any = None
        self._port = 0

    def connect(self) -> None:
        """Resolve the endpoint and open the connection.

        Raises :class:`CliEndpointError` (``app_not_running``) when the app is
        not serving, not reachable, or refused this credential.
        """
        port, credential_id = cli_endpoint.resolve_cli_endpoint()
        conn, refusal = _open_authenticated_connection(
            port=port,
            credential_id=credential_id,
            timeout_ms=self.timeout_ms,
        )
        if refusal is not None:
            raise CliEndpointError(cli_endpoint.APP_NOT_RUNNING, refusal_message(refusal), exit_code=3)
        self._conn = conn
        self._port = port

    def request(self, command: str, data: dict[str, Any] | None = None, *, request_id: int = 1) -> dict[str, Any]:
        """Send *command* and return the frame that answers *request_id*."""
        if self._conn is None:
            raise CliEndpointError(cli_endpoint.APP_NOT_RUNNING, NOT_RUNNING_MESSAGE, exit_code=3)
        deadline = time.monotonic() + (self.timeout_ms / 1000.0)
        try:
            self._conn.send(json.dumps({"type": command, "data": data or {}, "id": request_id}))
        except Exception as exc:
            raise TransportDisconnectedError(f"Lausu closed the connection before answering {command!r}") from exc
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(f"Lausu did not answer {command!r} within {self.timeout_ms} ms")
            try:
                raw = self._conn.recv(timeout=remaining)
            except TimeoutError:
                raise TimeoutError(f"Lausu did not answer {command!r} within {self.timeout_ms} ms") from None
            except Exception as exc:
                raise TransportDisconnectedError(f"Lausu closed the connection before answering {command!r}") from exc
            try:
                frame = json.loads(raw.decode("utf-8") if isinstance(raw, bytes) else raw)
            except (UnicodeDecodeError, ValueError) as exc:
                raise TransportDisconnectedError(f"Lausu sent an unparseable frame for {command!r}") from exc
            if not isinstance(frame, dict):
                continue
            kind = classify_frame(frame, request_id=request_id)
            if kind == SKIP:
                continue
            if kind == REFUSAL:
                raise CliEndpointError(cli_endpoint.APP_NOT_RUNNING, refusal_message(frame), exit_code=3)
            return frame

    def close(self) -> None:
        conn, self._conn = self._conn, None
        if conn is None:
            return
        with contextlib.suppress(Exception):
            conn.close()

    @property
    def port(self) -> int:
        """The loopback port in use (0 before :meth:`connect`)."""
        return self._port

    def __enter__(self) -> WsEndpointTransport:
        self.connect()
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()


def call_command(
    command: str,
    data: dict[str, Any] | None = None,
    *,
    timeout_ms: int | None = None,
    request_id: int = 1,
) -> dict[str, Any]:
    """One command, one connection, one frame back. Raises on a dead app."""
    transport = WsEndpointTransport(timeout_ms=timeout_ms)
    try:
        transport.connect()
        return transport.request(command, data, request_id=request_id)
    finally:
        transport.close()


__all__ = [
    "DEFAULT_TIMEOUT_MS",
    "MIN_TIMEOUT_MS",
    "TransportDisconnectedError",
    "WsEndpointTransport",
    "build_auth_frame",
    "call_command",
    "classify_frame",
    "refusal_message",
    "resolve_timeout_ms",
]
