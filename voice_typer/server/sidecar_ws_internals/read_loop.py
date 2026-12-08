"""Sidecar WS reader loop internals."""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import time
from collections import deque
from typing import TYPE_CHECKING

from voice_typer.server import worker_relay as _worker_relay_mod
from voice_typer.server.sidecar_ws_internals import outbound as _outbound_mod

if TYPE_CHECKING:  # pragma: no cover - type-checker-only
    from voice_typer.server.ipc_server import IPCServer

# Same logger object as the canonical module (``logging.getLogger`` is
log = logging.getLogger("voice_typer.server.sidecar_ws")

# Heartbeat fast-path rate cap.
_HEARTBEAT_RATE_WINDOW_SECONDS = 10.0
_HEARTBEAT_RATE_MAX_PER_WINDOW = 100


async def _read_loop(websocket, server: IPCServer, dispatch) -> None:
    """Read/dispatch loop body (extraction from ``_handle_connection_inner``)."""
    # Per-connection heartbeat sliding-window rate cap. The fast-path
    heartbeat_window: deque[float] = deque()
    # One WARNING per flood episode (C-LOG-8): repeats are debug lines
    # until an accepted heartbeat ends the episode.
    heartbeat_cap_warned = False
    # In-flight pipelined dispatch tasks (see the creation site). The
    dispatch_tasks: set[asyncio.Task] = set()
    async for raw in websocket:
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8")
        try:
            msg = json.loads(raw)
        except json.JSONDecodeError:
            await websocket.send(
                json.dumps(
                    {
                        "type": "error",
                        "data": {
                            # Namespaced form (canonical).
                            "code": "client.invalid_payload",
                            "message": "invalid JSON",
                        },
                    }
                )
            )
            continue

        if not isinstance(msg, dict):
            await websocket.send(
                json.dumps(
                    {
                        "type": "error",
                        "data": {
                            # Namespaced form (canonical).
                            "code": "client.invalid_payload",
                            "message": "frame must be an object",
                        },
                    }
                )
            )
            continue

        # The frame may carry an optional "id" for request/response
        request_id = msg.get("id")
        # heartbeat fast-path. Handle heartbeat INLINE in
        if msg.get("type") == "heartbeat":
            # Cheap heartbeat-specific rate cap. The fast-path bypasses
            now = time.monotonic()
            window_edge = now - _HEARTBEAT_RATE_WINDOW_SECONDS
            while heartbeat_window and heartbeat_window[0] < window_edge:
                heartbeat_window.popleft()
            if len(heartbeat_window) >= _HEARTBEAT_RATE_MAX_PER_WINDOW:
                if heartbeat_cap_warned:
                    log.debug("[SIDECAR-WS] Still dropping extra heartbeats (rate cap)")
                else:
                    heartbeat_cap_warned = True
                    log.warning(
                        "[SIDECAR-WS] Too many heartbeats in %.0fs. Dropping extras until the rate settles.",
                        _HEARTBEAT_RATE_WINDOW_SECONDS,
                    )
                continue
            heartbeat_cap_warned = False
            heartbeat_window.append(now)
            # Mirror ``_handle_heartbeat``'s update of
            with contextlib.suppress(AttributeError):
                server._last_heartbeat_at = now
            ack: dict[str, object] = {"type": "heartbeat_ack"}
            if request_id is not None:
                ack["id"] = request_id
            try:
                await websocket.send(json.dumps(ack))
            except Exception:
                log.warning("[SIDECAR-WS] heartbeat ack send failed", exc_info=True)
                break
            continue
        # PERF-005 fast-path (2026-08-30 tray-Restart postmortem): the
        if msg.get("type") == "relaunch_ack":
            with contextlib.suppress(AttributeError):
                server._relaunch_ack_event.set()
            continue
        # PIPELINED DISPATCH (2026-08-30 tray-Restart postmortem): the
        # ADR-0024 Step 2 host relay: `worker_started` is a host→sidecar
        # signal, not a dispatch command (absent from _COMMAND_REGISTRY,
        # dispatch would answer unknown_command). Inline like relaunch_ack.
        # NOTE: see docs/code-notes/worker-port-relay.md#sidecar-ingest
        if msg.get("type") == _worker_relay_mod.WORKER_STARTED_EVENT:
            _worker_relay_mod.handle_host_frame(msg)
            continue
        # A replacement request is an internal host→sidecar control frame,
        # not a renderer event or dispatch command. Acknowledge only after
        # the lifecycle marker is installed, so the host can stop safely.
        if msg.get("type") == _worker_relay_mod.WORKER_REPLACEMENT_REQUESTED:
            if _worker_relay_mod.handle_worker_replacement_requested(msg):
                try:
                    await websocket.send(
                        json.dumps(
                            {
                                "type": "worker_replacement_ack",
                                "id": request_id,
                            }
                        )
                    )
                except Exception:
                    from voice_typer.server.model_lifecycle import worker_lifecycle

                    worker_lifecycle.cancel_replace_requested()
                    log.warning(
                        "[SIDECAR-WS] worker replacement acknowledgement failed",
                        exc_info=True,
                    )
                    break
            continue
        # Host relay: outdated pack signal, not a dispatch command.
        if msg.get("type") == "offline_pack_outdated":  # PACK_OUTDATED_EVENT
            from voice_typer.server.service.offline_pack import outdated as _outdated_mod

            _outdated_mod.handle_host_frame(msg)
            continue
        task = asyncio.create_task(_dispatch_and_respond(msg, request_id, websocket, dispatch))
        dispatch_tasks.add(task)
        task.add_done_callback(dispatch_tasks.discard)

    # Drain in-flight dispatch tasks on every exit path (normal stream
    if dispatch_tasks:
        results = await asyncio.gather(*dispatch_tasks, return_exceptions=True)
        for r in results:
            if isinstance(r, BaseException) and not isinstance(r, asyncio.CancelledError):
                log.debug(
                    "[SIDECAR-WS] dispatch task raised during drain",
                    exc_info=(type(r), r, r.__traceback__),
                )


async def _dispatch_and_respond(msg: dict, request_id, websocket, dispatch) -> None:
    """Run one pipelined dispatch + send its response (read-loop task body)."""
    result = await dispatch(msg, websocket)
    if result is not None:
        if request_id is not None and isinstance(result, dict):
            result = {**result, "id": request_id}
        # Route the dispatch response through ``_safe_send`` so it
        send_status = await _outbound_mod._safe_send(websocket, result)
        if send_status != "sent":
            # ``"dropped"`` (oversized) or ``"failed"`` (timeout /
            with contextlib.suppress(Exception):
                await websocket.close(code=1011, reason="dispatch response not sent")
