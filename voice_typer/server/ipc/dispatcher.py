"""Dispatcher mixin for the IPC server (split from ``ipc_server.py``)."""

from __future__ import annotations

import threading
import time
import typing
from typing import Any

from voice_typer.server.asr_errors import ConsentRequiredError
from voice_typer.server.cli_endpoint import ENDPOINT_FORBIDDEN, ROLE_HOST
from voice_typer.server.handlers._log import log
from voice_typer.server.ipc import cli_policy
from voice_typer.server.ipc.registry import (
    _CLI_ALLOWED_COMMANDS,
    _INSTANT_CONTROL_COMMANDS,
    _READONLY_COMMANDS,
    _SELF_SERIALIZED_COMMANDS,
)
from voice_typer.server.ipc.validation import (
    CommandHandler,
    ErrorCodes,
    ResponseEnvelope,
    _error_response,
    _validate_dict_payload,
)
from voice_typer.server.log import reset_correlation_id, set_correlation_id

# Dispatch-lock contention bounds: a stuck holder must degrade to a loud,
# retryable ``server.busy`` error, never an infinite hang (a hung holder
# plus a full dispatch pool wedges every command including readonly ones,
# which is exactly the silent 15s-timeout outage class). Slice logging
# names the waiter + holder so the wedged handler is identifiable.
# The give-up sits UNDER the host short timeout (15s;
# ``dispatch_timeout_for`` non-download default) so the busy envelope
# lands while the client still listens instead of into a voided entry.
_DISPATCH_LOCK_ACQUIRE_SLICE_S = 5.0
_DISPATCH_LOCK_GIVE_UP_S = 12.0


def _cli_denial(resp: dict, cmd_key: str) -> dict:
    """The one error shape every CLI least-privilege refusal returns (§5.0)."""
    denial: dict = dict(resp)
    denial["type"] = "error"
    denial["data"] = {
        "code": ENDPOINT_FORBIDDEN,
        "message": "this command is not available to lausu commands",
        "command": cmd_key,
    }
    return denial


class DispatcherMixin:
    """Command-dispatch methods for :class:`IPCServer`."""

    def _cli_allowlist_denial(self, cmd_key: str, resp: dict) -> dict | None:
        """Refuse a command the CLI credential was not granted (§5.0).

        ``None`` means "allowed". This is the ONLY place a CLI connection is
        bounded by command NAME: the Rust ``allowed_commands()`` set gates the
        renderer, and the host's own ``dispatch_inner`` path bypasses it, so a
        raw loopback client would otherwise reach every handler in the registry.

        What an allowed command may carry is a second, separate decision -
        :mod:`voice_typer.server.ipc.cli_policy` narrows the fields of the
        commands wide enough to write or read anything (``set_config``,
        ``get_config``), because a same-user process that read the endpoint file
        can speak this protocol directly and the CLI's own filters are bypassable.
        """
        if cmd_key in _CLI_ALLOWED_COMMANDS:
            return None
        return _cli_denial(resp, cmd_key)

    def _dispatch(self, msg: dict, *, role: str = ROLE_HOST) -> dict | None:
        """Route a command and return the response dict.

        *role* is the role the CONNECTION was authenticated as, bound by the
        handshake and passed down by the transport; it is never read from the
        frame itself, so a client cannot restate it. Only ``"host"`` skips the
        CLI allowlist, which makes an unknown role the tightest one.

        Returns ``None`` for commands that send their response internally
        """
        # thread silently. The TCP and stdin transports pre-check this
        if not isinstance(msg, dict):
            # ErrorEnvelope contract: see validation.py
            err: ResponseEnvelope = {
                "type": "error",
                "data": {
                    "code": ErrorCodes.UNKNOWN_COMMAND,
                    "message": "message must be a JSON object",
                    "command": msg,
                },
            }
            return err

        # cooperative shutdown gate. When the app is shutting
        if getattr(self, "_cached_shutting_down", False) is True:
            return self._shutting_down_error(msg)

        # NOTE: the per-process rate limiter is NO LONGER enforced
        cmd = msg.get("type")
        data = msg.get("data")
        resp: ResponseEnvelope = {"id": msg.get("id")} if "id" in msg else {}

        # the duration of this dispatch.  Every log emitted by a handler
        _corr_token = None
        _req_id = msg.get("id") if isinstance(msg, dict) else None
        if _req_id is not None:
            _corr_token = set_correlation_id(str(_req_id))
        try:
            #  (pyrefly): ``_COMMAND_REGISTRY`` is typed ``dict[str, str]``
            cmd_key = cmd if isinstance(cmd, str) else ""
            # Least privilege first, BEFORE handler lookup: a refused command must
            # not touch a handler, the dispatch lock, or the rate budget.
            cli_dropped: list[str] = []
            if role != ROLE_HOST:
                # ``app`` lives on the server, not on this mixin, so it is read the
                # way the rest of this file reads cross-mixin state. A missing app
                # degrades to the CLOSED gate, which is the narrow answer.
                cli_app: Any = getattr(self, "app", None)
                denial = self._cli_allowlist_denial(cmd_key, resp)
                if denial is not None:
                    log.warning("[IPC] refused %s for role=%s (not in the CLI allowlist)", cmd_key or "?", role)
                    return denial
                # A `set_config` payload is field-wide, so the CLI's key allowlist is
                # applied HERE rather than in the CLI process: the refused keys never
                # reach validation or the writer, and they are folded back into the
                # ack's `rejected` list so the answer is indistinguishable from an
                # unknown key (§6.5).
                if cmd_key == "set_config":
                    data, cli_dropped = cli_policy.narrow_config_update(cli_app, data)
            # resolve the handler via the class-level ``_COMMAND_REGISTRY``
            handler_name = self._COMMAND_REGISTRY.get(cmd_key)
            handler: CommandHandler | None = None
            if handler_name is not None:
                _resolved = getattr(self, handler_name, None)
                if callable(_resolved):
                    # the previous ``# type: ignore[assignment]`` suppression
                    handler = typing.cast(CommandHandler, _resolved)
            try:
                if handler is None:
                    result = self._handle_unknown_command(cmd, data, resp)
                elif (
                    cmd_key in _READONLY_COMMANDS
                    or cmd_key in _INSTANT_CONTROL_COMMANDS
                    or cmd_key in _SELF_SERIALIZED_COMMANDS
                ):
                    # Lock-bypass sets: pure reads, instant download controls,
                    # and self-serialized long-running handlers (which carry
                    # their own concurrency guards, so holding the global lock
                    # for a multi-GB transfer would only wedge later commands
                    # behind the give-up budget).
                    if getattr(self, "_cached_shutting_down", False) is True:
                        result = self._shutting_down_error(msg)
                    else:
                        result = handler(data, resp)
                else:
                    #  + : state-mutating handlers serialize on the
                    # dispatch lock, with bounded acquisition (see above):
                    # a holder stuck past the give-up budget yields a
                    # ``server.busy`` envelope instead of hanging forever.
                    if not self._acquire_dispatch_lock(cmd_key):
                        result = _error_response(
                            resp,
                            "server busy serializing a long-running command; retry shortly",
                            code=ErrorCodes.SERVER_BUSY,
                        )
                    else:
                        try:
                            if getattr(self, "_cached_shutting_down", False) is True:
                                result = self._shutting_down_error(msg)
                            else:
                                result = handler(data, resp)
                        finally:
                            self._release_dispatch_lock()
            except ConsentRequiredError as exc:
                # envelope (NOT the generic ``server.internal_error`` toast)
                resp["type"] = "error"
                resp["data"] = {
                    "code": "server.consent_required",
                    "message": str(exc),
                    "provider": getattr(exc, "provider", ""),
                    "scope": getattr(exc, "scope", ""),
                }
                log.warning(
                    "[IPC] consent required for %s: provider=%s scope=%s",
                    cmd_key,
                    getattr(exc, "provider", ""),
                    getattr(exc, "scope", ""),
                )
                result = resp
            except Exception as exc:
                # Top-level catch-all so a handler bug (e.g. an uncaught
                result = _error_response(resp, "internal error", code=ErrorCodes.HANDLER_ERROR)
                log.error(
                    "[IPC] handler %s raised: %s",
                    cmd_key,
                    exc,
                    exc_info=True,
                )

            if role != ROLE_HOST and result is not None:
                # Same reasoning on the read side: the fields a closed gate hides, and
                # everything that is a secret or a trust decision, never leave the
                # process through a CLI connection.
                if cli_dropped:
                    result = cli_policy.merge_rejections(result, data, cli_dropped)
                result = cli_policy.project_response(cmd_key, result, cli_app)

            # client can always read `resp.data` without a defensive guard.
            if result is not None:
                result.setdefault("data", {})
                # envelope so clients using id-based request/response
                if isinstance(msg, dict) and "id" in msg and "id" not in result:
                    result["id"] = msg["id"]

            return result
        finally:
            if _corr_token is not None:
                reset_correlation_id(_corr_token)

    def _acquire_dispatch_lock(self, cmd_key: str) -> bool:
        """Acquire ``_dispatch_lock`` with a bounded wait (see constants).

        Returns True holding the lock (holder recorded for diagnostics),
        False past the give-up budget (caller emits ``server.busy``).
        Same-thread re-entry succeeds immediately (RLock semantics).
        """
        start = time.monotonic()
        while True:
            if self._dispatch_lock.acquire(timeout=_DISPATCH_LOCK_ACQUIRE_SLICE_S):
                self._dispatch_lock_holder = cmd_key
                self._dispatch_lock_holder_ident = threading.get_ident()
                return True
            waited = time.monotonic() - start
            log.error(
                "[IPC] %s waiting %.0fs for _dispatch_lock (holder=%s); "
                "dispatch pool may be exhausted behind a stuck handler",
                cmd_key,
                waited,
                getattr(self, "_dispatch_lock_holder", None),
            )
            if waited >= _DISPATCH_LOCK_GIVE_UP_S:
                return False

    def _release_dispatch_lock(self) -> None:
        """Release ``_dispatch_lock`` and clear the holder record."""
        if getattr(self, "_dispatch_lock_holder_ident", None) == threading.get_ident():
            self._dispatch_lock_holder = None
            self._dispatch_lock_holder_ident = None
        self._dispatch_lock.release()

    def _shutting_down_error(self, msg: dict) -> ResponseEnvelope:
        """Build a structured ``server.shutting_down`` error envelope."""
        # ErrorEnvelope contract: see validation.py
        err: ResponseEnvelope = {
            "type": "error",
            "data": {
                "code": "server.shutting_down",
                "message": "server is shutting down",
            },
        }
        if isinstance(msg, dict) and "id" in msg:
            err["id"] = msg["id"]
        return err

    # the inline _COMMAND_REGISTRY dict literal previously lived

    def _handle_tray_click(self, data: object | None, resp: ResponseEnvelope) -> ResponseEnvelope:
        """ADR-0020 §6.5 / §16: dispatch a Tauri tray-menu click by item id."""
        validated, error = _validate_dict_payload(
            data,
            {
                "id": {"type": str, "required": True},
            },
        )
        if error:
            return error

        item_id = validated["id"]
        tray = getattr(self.app, "tray", None)
        #  align to the namespaced
        if tray is None or not hasattr(tray, "dispatch_tray_action"):
            # ErrorEnvelope contract: see validation.py
            resp["type"] = "error"
            resp["data"] = {"code": "server.unknown_tray_item", "id": item_id}
            return resp

        handled = tray.dispatch_tray_action(item_id)
        if not handled:
            # ErrorEnvelope contract: see validation.py
            resp["type"] = "error"
            resp["data"] = {"code": "server.unknown_tray_item", "id": item_id}
            return resp

        return {"type": "result", "data": {"ok": True}}

    def _handle_bubble_host_hidden(self, data: object | None, resp: ResponseEnvelope) -> ResponseEnvelope:
        """Host hid the bubble outside the backend; reconcile + re-assert."""
        bubble = getattr(self.app, "_waveform_bubble", None)
        note = getattr(bubble, "note_host_hidden", None)
        if callable(note):
            reason = "host-dismiss"
            if isinstance(data, dict) and isinstance(data.get("reason"), str):
                reason = data["reason"]
            note(reason=reason)
        return {"type": "result", "data": {"ok": True}}

    def _handle_unknown_command(
        self, cmd: object | None, data: object | None, resp: ResponseEnvelope
    ) -> ResponseEnvelope:
        """Handle the ``__unknown__`` IPC command."""
        # ErrorEnvelope contract: see validation.py
        resp["type"] = "error"
        # from "command handler raised" (server-side fault). The
        resp["data"] = {
            "code": "server.unknown_command",
            "message": f"Unknown command: {cmd}",
            "command": cmd,
        }
        # :class:`ErrorEnvelope` shape. The return type is
        return resp

    def _handle_shutdown(self, data: object | None, resp: ResponseEnvelope) -> ResponseEnvelope:
        """Handle the ``shutdown`` IPC command ( / )."""
        #  (Medium): per-instance shutdown re-entrancy gate. The
        if self._shutdown_started.is_set():
            # Already shutting down. Return the same ack envelope so
            resp["type"] = "result"
            resp["data"] = {"ack": True}
            return resp
        self._shutdown_started.set()

        # Runbook §6.6 / ADR-0020 §10: log the cooperative-shutdown
        log.info("[SIDECAR-WS] shutdown received: releasing mic and exiting")

        # build the ack envelope FIRST and return it. The dispatch
        resp["type"] = "result"
        resp["data"] = {"ack": True}

        # thread so the synchronous ~95s _do_cleanup does NOT block the
        def _bg_cleanup() -> None:
            # delegate to the service layer (NOT
            try:
                self.service.quit()
            except BaseException as e:  # noqa: BLE001 —
                # The service-layer shutdown controller is best-effort;
                log.error(
                    "[IPC] shutdown: service.quit() raised: %s",
                    e,
                    exc_info=True,
                )

        # register the cleanup thread on the central
        cleanup_thread = threading.Thread(
            target=_bg_cleanup,
            name="ipc-shutdown-cleanup",
            daemon=True,
        )
        _registry = getattr(self.app, "_thread_registry", None)
        if _registry is not None:
            _registry.register(
                name="ipc-shutdown-cleanup",
                thread=cleanup_thread,
                stop_event=None,
                join_timeout=2.0,
            )
        cleanup_thread.start()
        return resp
