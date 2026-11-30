"""CLI IPC handlers: cli_gate_state / commit_dictation / cli_retranslate.

The app-side half of the ``lausu`` command surface (docs/cli-plan.md §5.0).
These are ordinary handlers reached through ``_COMMAND_REGISTRY``; what makes
them CLI commands is that they exist *for* the ``role=cli`` connection, which is
allowlisted in :data:`voice_typer.server.ipc.registry._CLI_ALLOWED_COMMANDS`.

The boundaries this file must never cross:

* no microphone, no dictation start, no recording lifecycle other than the
  commit of a cycle the user already started (C-START-USER-1);
* no gate writes. :meth:`_handle_cli_gate_state` reports the app's plugin gate
  so the CLI can mirror it per command (§2.1 owner B) and nothing here exposes
  a setter, a flag, or a config key that could open or close it;
* no transcript text. :meth:`_handle_commit_dictation` returns status only:
  the text goes to paste and History, exactly as it does for the UI (C-TRANS-1).
"""

from __future__ import annotations

from typing import Any

from voice_typer.server.handlers._base import HandlerBase
from voice_typer.server.handlers._log import log
from voice_typer.server.ipc.validation import (
    ErrorCodes,
    LegacyErrorCodes,
    ResponseEnvelope,
    _validate_dict_payload,
)


class CliHandlersMixin(HandlerBase):
    """Mixin: commands issued by the ``lausu`` CLI connection."""

    def _handle_cli_gate_state(self, data: object | None, resp: ResponseEnvelope) -> ResponseEnvelope | None:
        """Report the app's plugin-gate state, the CLI's only source for it.

        Gate closed means the response carries no plugin field at all, not an
        empty one: the CLI's help text, settings keys and model targets are
        generated from this answer, so a ``plugin: null`` would still be a
        plugin token. Timing and message shape are the same in both states.
        """
        try:
            if data is None:
                data = {}
            _, error = _validate_dict_payload(data, {})
            if error:
                return error
            from voice_typer.server import internal_plugin_hook

            app = self.app
            config = getattr(app, "config", None)
            gate_open = bool(internal_plugin_hook.internal_surface_enabled(config))
            plugins_active = bool(internal_plugin_hook.plugins_enabled(app))
            payload: dict[str, Any] = {"success": True, "gate_open": gate_open, "plugins_active": plugins_active}
            if gate_open:
                # Real names only, and only while the gate is open: this is the
                # same accessor the GUI's Plugins page uses, so both surfaces
                # read one source of truth.
                payload["plugin"] = str(internal_plugin_hook.requested_plugin_id(app) or "")
            resp["type"] = "cli_gate_state"
            resp["data"] = payload
        except Exception as exc:
            self._respond_with_error(resp, exc, "cli_gate_state")
        return resp

    def _handle_commit_dictation(self, data: object | None, resp: ResponseEnvelope) -> ResponseEnvelope | None:
        """Stop the active dictation and keep its result (the UI's commit).

        The registry's ``toggle_dictation`` is the only existing stop control
        and it also starts a cycle, so it stays out of the CLI allowlist; this
        handler refuses when nothing is running instead of guessing. The engine
        state is read through the gate's own mapping so "already committing"
        cannot turn into a second stop.
        """
        try:
            if data is None:
                data = {}
            _, error = _validate_dict_payload(data, {})
            if error:
                return error
            app = self.app
            state = self._dictation_state(app)
            if state == "idle":
                return self._error_response(
                    resp,
                    "Nothing is being dictated right now.",
                    code=LegacyErrorCodes.NO_ACTIVE_CYCLE,
                )
            if state != "stopping":
                # The same delegate the hotkey release and the bubble's stop
                # button use, plugin wrapper included: it commits the cycle and
                # hands the text to paste + History on its own thread.
                app._stop_dictation()
                state = "transcribing"
            resp["type"] = "commit_dictation_result"
            resp["data"] = {
                "success": True,
                "state": state,
                "cycle_id": str(getattr(app, "_cycle_id", "") or ""),
            }
        except Exception as exc:
            self._respond_with_error(resp, exc, "commit_dictation")
        return resp

    @staticmethod
    def _dictation_state(app: Any) -> str:
        """``starting`` / ``recording`` / ``stopping`` / ``idle`` for *app*.

        Delegates to the gate's mapping rather than re-deriving it here: a CLI
        reading and a hotkey press must agree on what "recording" means, and a
        plugin session counts even when the tray has not caught up.
        """
        from voice_typer.server.dictation_gate import DictationGate

        try:
            return str(DictationGate._engine_state(app))
        except Exception:
            log.debug("[IPC] cli commit could not read the dictation state", exc_info=True)
            return "idle"

    def _handle_cli_retranslate(self, data: object | None, resp: ResponseEnvelope) -> ResponseEnvelope | None:
        """Translate one stored History row into a target language (preview).

        Read-only by contract: it computes the proposal the CLI shows and never
        writes a History row. Saving is the ``history translate`` command's own
        decision with its own confirmation flag (§5.1), so a bare CLI call can
        always be re-run without side effects.
        """
        try:
            body, error = _validate_dict_payload(
                data,
                {"id": {"type": int, "required": True}, "target": {"type": str, "required": True}},
            )
            if error:
                return error
            assert body is not None  # narrowed by the error guard above (_base.py:493 idiom)
            raw_id = body["id"]
            if not isinstance(raw_id, int) or isinstance(raw_id, bool):
                # The schema already refused that shape; this is the same check
                # restated so the typed read below is honest rather than a cast.
                return self._error_response(
                    resp,
                    "id must be an integer",
                    code=LegacyErrorCodes.INVALID_FIELD,
                    field="id",
                )
            row_id = int(raw_id)
            if row_id <= 0:
                return self._error_response(
                    resp,
                    "id must be a positive integer",
                    code=LegacyErrorCodes.INVALID_FIELD,
                    field="id",
                )
            target = str(body["target"]).strip()
            from voice_typer.server.translation.catalogue import TRANSLATION_TARGETS, normalize_language_code

            language = normalize_language_code(target)
            if language not in TRANSLATION_TARGETS:
                return self._error_response(
                    resp,
                    "unsupported target language",
                    code=LegacyErrorCodes.INVALID_FIELD,
                    field="target",
                )
            app = self.app
            store = getattr(app, "history_db", None)
            if store is None:
                return self._error_response(resp, "history is not available", code=LegacyErrorCodes.NOT_INITIALIZED)
            row = store.get_transcription_text(row_id)
            if not isinstance(row, dict) or not row.get("text"):
                return self._error_response(resp, "no History row has that id", code=ErrorCodes.NOT_FOUND)
            original = str(row["text"])
            from voice_typer.server.translation.service import translate_text

            proposed = translate_text(original, app.config, language, app=app)
            resp["type"] = "cli_retranslate_result"
            resp["data"] = {
                "success": True,
                "id": row_id,
                "target": language,
                "original": original,
                "proposed_translation": proposed,
                # False means the pipeline kept the original (translation off,
                # same language, or a refused model) - never an error.
                "translated": bool(proposed and proposed != original),
                "saved": False,
            }
        except Exception as exc:
            self._respond_with_error(resp, exc, "cli_retranslate")
        return resp
