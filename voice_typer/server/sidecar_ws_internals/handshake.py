"""Patch-path contract (C-ARCH-2 canonical form): this module OWNS
(``_authenticate``); the canonical module re-exports the function so
the direct-call surface (``sidecar_ws._authenticate(ws)``, the
``inspect.getsource`` pins (tests/test_sidecar_ws_bearer_token_doc.py)
``_authenticate``. The canonical ``_handle_connection_inner`` resolves
(``_handshake_mod._authenticate(...)``), so a ``monkeypatch.setattr``
``_AUTH_TIMEOUT_SECONDS`` from the canonical module object at CALL
read/patch surface ``sidecar_ws._AUTH_TIMEOUT_SECONDS``, asserted
(``expected_token`` / ``provided`` / the raw frame) is NEVER
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os

from voice_typer.server._paths import IPC_TOKEN_ENV_VAR
from voice_typer.server.ipc.auth import extract_auth_token, tokens_equal
from voice_typer.server.ipc.protocol_version import PROTOCOL_VERSION

# Same logger object as the canonical module (``logging.getLogger`` is
log = logging.getLogger("voice_typer.server.sidecar_ws")


def _bind_role(websocket, role: str) -> None:
    """Record the authenticated role on the connection object.

    The dispatch layer reads it back from the socket, never from a command
    frame, so a client cannot restate or upgrade what it was granted. Setting
    it on a foreign object is fine to skip: an unlabelled connection is treated
    as the pre-existing host role by the readers below, and the CLI gate is
    applied to anything explicitly labelled ``cli``.
    """
    from voice_typer.server import cli_endpoint

    with contextlib.suppress(Exception):
        setattr(websocket, cli_endpoint.CONNECTION_ROLE_ATTR, role)


async def _authenticate_cli(websocket, frame: dict) -> bool:
    """Second, narrower handshake for ``lausu`` commands (CLI plan §5.0).

    The CLI presents the opaque id from ``run/cli-endpoint.json``; that id only
    ever maps to the ``cli`` role, so no CLI process can reach the bearer
    token's privileges. A refusal is reported exactly like a bad bearer token
    (``auth_failed`` + close 1008): an unknown credential is not worth a
    distinct code, and a distinct code would tell a probe which half of the
    pair it got right.
    """
    from voice_typer.server import cli_endpoint

    if frame.get("role") != cli_endpoint.ROLE_CLI:
        log.warning("[SIDECAR-WS] auth frame carried an unknown role, rejecting")
        return False
    if cli_endpoint.lookup_cli_credential(frame.get("credential_id")) is None:
        log.warning("[SIDECAR-WS] cli credential rejected, closing connection")
        return False
    _bind_role(websocket, cli_endpoint.ROLE_CLI)
    log.info("[SIDECAR-WS] auth accepted for role=cli")
    return True


async def _authenticate(websocket) -> bool:
    """Read the first WS frame and validate the bearer token.

    One-shot bearer-token check, NOT an HMAC scheme (no per-message MAC);
    compensating controls are loopback-only bind + ephemeral port + rotation.
    A frame that names ``role`` "cli" is authenticated against the CLI
    credential table instead, and only that table: a bearer token presented
    with a CLI role is still refused (§5.0). Returns ``True`` if authenticated,
    ``False`` if rejected.
    """
    # at CALL time (C-ARCH-2 canonical patch form). The mig15-17
    from voice_typer.server import sidecar_ws as _canonical

    deadline = _canonical._AUTH_TIMEOUT_SECONDS

    expected_token = os.environ.get(IPC_TOKEN_ENV_VAR, "")
    if not expected_token:
        log.error(
            "[SIDECAR-WS] VOICE_TYPER_IPC_TOKEN not set, refusing to "
            "accept connections (the host must always set this env var)."
        )
        return False

    try:
        first_raw = await asyncio.wait_for(websocket.recv(), timeout=deadline)
    except TimeoutError:
        log.warning("[SIDECAR-WS] auth frame timeout, closing connection")
        return False
    except Exception:
        log.warning("[SIDECAR-WS] auth frame read failed", exc_info=True)
        return False

    try:
        if isinstance(first_raw, bytes):
            first_raw = first_raw.decode("utf-8")
        first = json.loads(first_raw)
    except (json.JSONDecodeError, UnicodeDecodeError):
        log.warning("[SIDECAR-WS] auth frame is not valid JSON")
        return False

    if not isinstance(first, dict) or first.get("type") != "auth":
        log.warning("[SIDECAR-WS] first frame is not an auth frame")
        return False

    # Additive by design: no ``role`` key means the pre-existing host path, so
    # every current client keeps working byte-for-byte. Anything naming a
    # non-host role is settled by the CLI branch, which never consults the
    # bearer token.
    from voice_typer.server import cli_endpoint as _cli_endpoint

    role = first.get("role")
    if isinstance(role, bytes):
        role = role.decode("utf-8", "replace")
    if isinstance(role, str) and role != _cli_endpoint.ROLE_HOST:
        return await _authenticate_cli(websocket, first)
    elif role is not None and not isinstance(role, str):
        log.warning("[SIDECAR-WS] auth frame role is not a string, rejecting")
        return False

    # Shared with the TCP transport: ``extract_auth_token``
    provided = extract_auth_token(first)
    if provided is None:
        log.warning("[SIDECAR-WS] auth frame missing token")
        return False

    if not tokens_equal(provided, expected_token):
        log.warning("[SIDECAR-WS] auth token mismatch, rejecting")
        return False

    # detect host/sidecar protocol-version skew at handshake
    host_protocol = first.get("protocol_version")
    if host_protocol is not None:
        try:
            host_protocol_int = int(host_protocol)
        except (TypeError, ValueError):
            log.warning(
                "[SIDECAR-WS] auth frame protocol_version is not an int: %r",
                host_protocol,
            )
        else:
            if host_protocol_int != PROTOCOL_VERSION:
                log.warning(
                    "[SIDECAR-WS] protocol version skew: host=%d sidecar=%d (continuing, field is advisory)",
                    host_protocol_int,
                    PROTOCOL_VERSION,
                )

    _bind_role(websocket, _cli_endpoint.ROLE_HOST)
    log.info("[SIDECAR-WS] auth accepted")
    return True
