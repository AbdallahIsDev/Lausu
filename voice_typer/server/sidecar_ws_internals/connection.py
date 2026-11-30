"""Per-connection WS helpers: invariant, semaphore, origin, queue, session.

Extracted verbatim from :mod:`voice_typer.server.sidecar_ws`; the
canonical module re-exports every name so both the direct-call test
surface (``sidecar_ws._check_duplicate_auth(...)``,
``sidecar_ws._get_ws_connection_semaphore(server)``,
``sidecar_ws._reject_browser_origins`` passed as ``process_request``,
``sidecar_ws._enqueue_safe``) and the monkeypatch seams keep working:

- ``_install_subscriber`` and ``_emit_ready_if_first`` are PATCHED by
  ``tests/test_sidecar_ws_ready_ordering.py`` and OBSERVED by
  ``_handle_connection_inner`` (which stays in the canonical module) —
  the re-export binding puts these names in the canonical module's
  globals, so a patch replaces exactly what the orchestrator calls.
  The C-WS-1 ordering (``_install_subscriber`` → ``_emit_ready_if_first``
  → ``_emit_initial_state_snapshot``) lives in the canonical module,
  untouched.
- Signatures are pinned by
  ``tests/test_sidecar_ws_handle_connection_split.py``, moved verbatim.
- The lazy ``from voice_typer.server import event_bus`` imports inside
  ``_install_subscriber`` / ``_emit_ready_if_first`` /
  ``_emit_initial_state_snapshot`` stay call-time (tests patch
  ``event_bus.publish``), preserved by the verbatim move.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
from typing import TYPE_CHECKING

from voice_typer.server.ipc.validation import ErrorCodes

if TYPE_CHECKING:  # pragma: no cover - type-checker-only
    from voice_typer.server.ipc_server import IPCServer

# Same logger object as the canonical module (``logging.getLogger`` is
log = logging.getLogger("voice_typer.server.sidecar_ws")


def _enqueue_safe(outbound: asyncio.Queue, event: dict) -> None:
    """Drop-oldest enqueue. MUST run on the event-loop thread."""
    if outbound.full():
        try:
            outbound.get_nowait()
            log.debug("[SIDECAR-WS] outbound queue full, dropped oldest event")
        except asyncio.QueueEmpty:
            pass
    try:
        outbound.put_nowait(event)
    except asyncio.QueueFull:
        log.warning("[SIDECAR-WS] outbound queue still full, dropping event")


def _get_ws_connection_semaphore(server: IPCServer) -> asyncio.Semaphore:
    """lazily create / return the per-server connection semaphore."""
    # Resolve the cap from the canonical module at CALL time (a
    from voice_typer.server import sidecar_ws as _canonical

    sem = getattr(server, "_ws_connection_semaphore", None)
    if not isinstance(sem, asyncio.Semaphore):
        sem = asyncio.Semaphore(_canonical._MAX_WS_CONNECTIONS)
        with contextlib.suppress(Exception):
            server._ws_connection_semaphore = sem
    return sem


def _cli_role() -> str:
    from voice_typer.server import cli_endpoint

    return cli_endpoint.ROLE_CLI


def _connection_role(websocket) -> str:
    """The role bound at auth time; an unlabelled connection is the pre-existing host.

    ``_bind_role`` is the only writer and stores one of the two ``cli_endpoint.ROLE_*``
    strings. A duck-typed stand-in that never went through the handshake has no
    such string, so it reads back as host; but any *issued* value is returned as
    written, so an unrecognised role keeps the tightest treatment it was given
    downstream (``_dispatch`` bounds everything that is not host).
    """
    from voice_typer.server import cli_endpoint

    bound = getattr(websocket, cli_endpoint.CONNECTION_ROLE_ATTR, None)
    if isinstance(bound, str) and bound:
        return bound
    return cli_endpoint.ROLE_HOST


def _connection_is_open(conn) -> bool:
    """Whether *conn* is still usable, across the websockets implementations.

    The asyncio ``ServerConnection`` the app actually serves with (13+) exposes
    ``state`` and has no ``closed`` flag; the legacy protocol has ``closed``.
    Read whichever is there, and treat an unreadable connection as open: for a
    slot that admits exactly one holder, assuming "still busy" is the safe
    answer, and a client that needs the slot can retry.
    """
    state = getattr(conn, "state", None)
    if state is not None:
        try:
            return str(getattr(state, "name", state)).upper() not in ("CLOSED", "CLOSING")
        except Exception:
            return True
    try:
        return not bool(getattr(conn, "closed", False))
    except Exception:
        return True


def _active_slot(role: str) -> str:
    """Which server attribute holds the single connection for *role*.

    Two slots, not one shared counter: the CLI plan (§5.0) needs a second
    authenticated connection for ``lausu`` without weakening the invariant the
    renderer relies on, and a second CLI connection buys nothing (one command
    per connection), so each role keeps exactly one slot.
    """
    from voice_typer.server import cli_endpoint

    return "_active_cli_connection" if role == cli_endpoint.ROLE_CLI else "_active_ws_connection"


async def _check_duplicate_auth(websocket, server: IPCServer, peer) -> bool:
    """enforce single-authenticated-connection invariant, per role."""
    role = _connection_role(websocket)
    slot = _active_slot(role)
    with server._lock:
        existing = getattr(server, slot, None)
    is_existing_open = False
    if existing is not None and existing is not websocket:
        if role == _cli_role():
            is_existing_open = _connection_is_open(existing)
        else:
            # The host probe is deliberately untouched: its semantics are
            # pinned by the connection-cap tests and bounded by the
            # ``_MAX_WS_CONNECTIONS`` semaphore, and relaxing it is out of
            # scope here. The CLI slot is new, so it is right from day one.
            try:
                is_existing_open = not bool(getattr(existing, "closed", True))
            except Exception:
                is_existing_open = False
    if is_existing_open:
        log.warning(
            "[SIDECAR-WS] duplicate %s connection from %s, "
            "an existing authenticated connection is already active; "
            "rejecting new connection with 1008 to preserve the "
            "single-connection invariant",
            role,
            peer,
        )
        # cannot crash the handler. C-WS-2 is satisfied either way —
        with contextlib.suppress(Exception):
            await websocket.send(
                json.dumps(
                    {
                        "type": "error",
                        "data": {
                            "code": ErrorCodes.DUPLICATE_CONNECTION,
                            "message": f"another {role} connection is already active",
                        },
                    }
                )
            )
        with contextlib.suppress(Exception):
            await websocket.close(code=1008, reason="duplicate connection")
        return False
    # Mark this as the active connection for its role. Cleared in the
    # ``finally`` block of the connection handler.
    with server._lock:
        setattr(server, slot, websocket)
    return True


def _emit_ready_if_first(server: IPCServer) -> None:
    """ADR-0020 round-2: emit ``ready`` on the first authenticated"""
    with server._lock:
        if getattr(server, "_ready_emitted", False):
            already_emitted = True
        else:
            already_emitted = False
            server._ready_emitted = True
    if not already_emitted:
        from voice_typer.server import event_bus

        log.info("[SIDECAR-WS] first authenticated connection, emitting `ready` event")
        event_bus.publish({"type": "ready"})


def _install_subscriber(server: IPCServer, loop: asyncio.AbstractEventLoop, outbound: asyncio.Queue) -> object:
    """register ``_push_to_ws`` as an"""

    def _push_to_ws(event: dict) -> None:
        """Subscriber for event_bus.publish, enqueues for the writer task.

         this subscriber is invoked synchronously in the
        publisher's thread (``event_bus._deliver`` calls ``fn(event)``
        directly, modulo the RT-thread deferred path). Because the
        publisher is typically a non-event-loop thread, we MUST NOT
        touch ``outbound`` (an ``asyncio.Queue``) here, ``asyncio.Queue``
        is documented as NOT thread-safe and direct mutation from a
        non-loop thread corrupts the queue's internal deque + Future
        state. Instead we schedule ``_enqueue_safe`` on the loop thread
        via ``call_soon_threadsafe``: the only documented thread-safe
        way to hand work to an asyncio loop from outside it. The
        drop-oldest dance (``full`` / ``get_nowait`` / ``put_nowait``)
        lives in ``_enqueue_safe`` and runs entirely on the loop thread.

        removed the pre-marshaling queue-overflow check and
        the ``put_nowait`` fallback. They touched the asyncio.Queue from
        the publisher's thread, exactly the corruption ``_enqueue_safe``
        was created to prevent. ``_enqueue_safe`` already does the
        drop-oldest dance ON the loop thread. Also removed the dead
        ``except asyncio.QueueFull`` clause (``call_soon_threadsafe``
        never raises QueueFull).

        ``RuntimeError`` is raised by ``call_soon_threadsafe`` when
        the loop has been closed (process shutdown / respawn).
        The writer task has already been cancelled by the connection
        ``finally`` block, so there is no consumer for the event —
        drop silently at DEBUG level. This is the documented
        shutdown contract; we do NOT want a traceback per published
        event during teardown.
        """
        try:
            loop.call_soon_threadsafe(_enqueue_safe, outbound, event)
        except RuntimeError:
            log.debug("[SIDECAR-WS] event dropped during shutdown, event loop closed")

    from voice_typer.server import event_bus

    event_bus.subscribe(_push_to_ws)

    return _push_to_ws


def _emit_initial_state_snapshot(server: IPCServer) -> None:
    """Emit the connect-time ``state_changed`` snapshot ( / parity).

    Published on EVERY authenticated connection (not just the first
    ``ready``). This mirrors the TCP path's connect-time snapshot at
    ``ipc_server.py:_handle_tcp_connection`` (~L1003-1017) so a WS
    reconnect after a transient drop immediately re-hydrates the
    renderer's tray state badge instead of leaving it stale until the
    next state transition.

    ORDERING CONTRACT (do not reorder): this MUST be called AFTER
    :func:`_emit_ready_if_first` in ``_handle_connection_inner``. The
    Tauri host's ``wait_for_auth_ok`` requires ``ready`` as the FIRST
    post-auth frame, any other frame type is treated as a protocol
    violation and triggers a supervisor respawn loop. This snapshot
    previously lived inside :func:`_install_subscriber`, so it raced
    in AHEAD of ``ready`` on the wire and killed every Tauri
    handshake with "WS auth unexpected frame type: state_changed".
    Binding rule: AGENTS.md constraint C-WS-1.

    Defensive: on the very first connection the tray may not exist yet,
    and in early server-started mode ``server.app`` ITSELF is still
    ``None`` (the entry point late-binds it after the WS listener is
    live). The hop-by-hop ``getattr`` chain + the ``is None`` guard
    skip the emit in that case, the host will pick up the next state
    transition via the normal ``status_change`` hook.
    """
    from voice_typer.server import event_bus

    try:
        # ``getattr(server.app.tray, ...)`` defaults only the FINAL hop:
        # on a pre-app server the intermediate ``.tray`` read raises, so
        # resolve app -> tray hop by hop and bail when a hop is absent.
        app = getattr(server, "app", None)
        tray = getattr(app, "tray", None)
        current_state = getattr(tray, "_state", None)
        if current_state is None:
            return
        event_bus.publish(
            {
                "type": "state_changed",
                "data": {
                    "status": getattr(current_state, "value", str(current_state)),
                    "message": getattr(tray, "_message", ""),
                },
            }
        )
    except Exception:
        log.debug(
            "[SIDECAR-WS] failed to emit initial state_changed on connect",
            exc_info=True,
        )


def _emit_bubble_config_snapshot(server: IPCServer) -> None:
    """Push the bubble-relevant config on EVERY authenticated connection.

    The Tauri host places the pill from ``bubble_position`` before it
    shows the window, so this frame must reach the host ahead of any
    ``bubble_show``. Once-per-process pushes are not enough: a restarted
    host has an empty placement tracker and would paint the pill at the
    OS default (top-left) until the main window's hydration happened to
    run. Idempotent on the host (it skips when already at the edge) and
    ignored after a user drag.
    """
    try:
        app = getattr(server, "app", None)
        config = getattr(app, "config", None)
        bubble = getattr(app, "_waveform_bubble", None)
        on_config = getattr(bubble, "on_config", None)
        if config is None or on_config is None:
            return
        on_config(config)
        log.info(
            "[SIDECAR-WS] bubble config pushed on connect (position=%s)",
            getattr(config, "bubble_position", "bottom"),
        )
    except Exception:
        log.debug(
            "[SIDECAR-WS] bubble config push on connect failed",
            exc_info=True,
        )


def _emit_bubble_startup_show(server: IPCServer) -> bool:
    """Show the always-visible bubble at backend-ready (first WS auth).

    The late startup phases (mic enumeration, model/worker connect) take
    seconds; the bubble waited for them in ``_phase_8_finalize_and_signal``
    even though the host can display it as soon as this WS is up. Firing
    here moves the first paint from worker-connect to ``ready``.

    The once-per-process guard is set only AFTER a successful show, so an
    early connect that bails (app/config not ready yet) can be retried.
    Reconnects after a success never re-fire. Skips unless the
    config asks for ``always_visible`` + show-on-startup, the bubble
    coordinator is wired (``on_show`` set), and nothing is already
    visible or recording. Phase 8 stays as the backstop for paths where
    this skips (app not constructed yet, unwired coordinator).
    """
    with server._lock:
        if getattr(server, "_bubble_startup_show_done", False):
            return False
    try:
        app = getattr(server, "app", None)
        config = getattr(app, "config", None)
        if config is None:
            return False
        if getattr(config, "bubble_behavior", "") != "always_visible":
            return False
        if not getattr(config, "bubble_show_on_startup", False):
            return False
        bubble = getattr(app, "_waveform_bubble", None)
        if bubble is None or getattr(bubble, "on_show", None) is None:
            return False
        if getattr(bubble, "visible", False):
            return False
        if getattr(bubble, "state", "idle") in ("recording", "transcribing"):
            return False
        # Config BEFORE show: the host places the hidden window from this
        # frame, so the first paint is the configured edge.
        on_config = getattr(bubble, "on_config", None)
        if on_config is not None:
            on_config(config)
        bubble.apply_visibility("idle", reason="backend-ready")
        with server._lock:
            server._bubble_startup_show_done = True
        log.info("[STARTUP] Bubble shown at backend-ready (always_visible mode)")
        return True
    except Exception:
        log.debug("[SIDECAR-WS] backend-ready bubble show failed", exc_info=True)
        return False


async def _reject_browser_origins(connection, request):
    """Reject WS connections that carry an ``Origin`` header."""
    origin = request.headers.get("Origin")
    if origin is not None:
        log.debug("[WS] rejected connection with Origin: %s", origin)
        from websockets.datastructures import Headers
        from websockets.http11 import Response

        return Response(
            403,
            "Forbidden",
            Headers(Connection="close"),
            b"origin not allowed\n",
        )
    return None
