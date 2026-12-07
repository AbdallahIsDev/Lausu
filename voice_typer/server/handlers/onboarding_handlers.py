"""permission flow now uses ``onboarding_check_permissions`` + a"""

from voice_typer.server._secrets import redact_secret, redact_url
from voice_typer.server.handlers._base import HandlerBase
from voice_typer.server.handlers._log import log
from voice_typer.server.ipc.validation import (
    ErrorCodes,
    ResponseEnvelope,
    _error_response,
)
from voice_typer.server.model_registry import DEFAULT_MODEL_SIZE


def _redact_service_error(result: dict) -> dict:
    """redact a service-returned ``{"error": str(exc)}`` dict

    Returns
    """
    err = result.get("error")
    if isinstance(err, str) and err:
        result["error"] = redact_url(redact_secret(err))
    return result


class OnboardingHandlersMixin(HandlerBase):
    """Mixin: onboarding-wizard IPC handlers (onboarding_start / onboarding_apply / ...)."""

    # The ``service`` / ``app`` / ``_send`` annotations are

    def _handle_onboarding_is_first_run(self, data: object | None, resp: ResponseEnvelope) -> ResponseEnvelope | None:
        """Handle the ``onboarding_is_first_run`` IPC command."""
        return self._wrap(
            cmd_name="onboarding_is_first_run",
            resp_type="onboarding_first_run",
            data=data,
            resp=resp,
            body=lambda d: {"data": self.service.onboarding_is_first_run()},
        )

    def _handle_onboarding_start(self, data: object | None, resp: ResponseEnvelope) -> ResponseEnvelope | None:
        """Handle the ``onboarding_start`` IPC command."""
        try:
            # re-run guard. ``data`` may be a non-dict (e.g. None
            data_dict = data if isinstance(data, dict) else {}
            force = bool(data_dict.get("force", False))
            first_run_result = self.service.onboarding_is_first_run()
            is_first_run = bool(first_run_result.get("is_first_run", True))
            if not is_first_run and not force:
                log.warning(
                    "[IPC] onboarding_start: rejected, onboarding already complete; pass {force: true} to re-run"
                )
                return _error_response(
                    resp,
                    "Onboarding already complete; pass {force: true} to re-run",
                    code=ErrorCodes.ONBOARDING_ALREADY_COMPLETE,
                )
            result = self.service.onboarding_start()
            # Mark the wizard as started so auto-heal doesn't
            try:
                from voice_typer.server.onboarding import OnboardingController

                OnboardingController().mark_started()
            except Exception:
                # was ``pass``. Promoted to WARNING + exc_info so
                log.warning(
                    "[IPC] onboarding_start: mark_started failed, auto-heal may clobber in-progress onboarding",
                    exc_info=True,
                )
            resp["type"] = "onboarding_step"
            resp["data"] = result
        except Exception as exc:
            # generic WS-path envelope.
            self._respond_with_error(resp, exc, "onboarding_start")
        return resp

    def _handle_onboarding_next_step(self, data: object | None, resp: ResponseEnvelope) -> ResponseEnvelope | None:
        """Handle the ``onboarding_next_step`` IPC command."""
        return self._wrap(
            cmd_name="onboarding_next_step",
            resp_type="onboarding_step",
            data=data,
            resp=resp,
            body=lambda d: {"data": self.service.onboarding_next_step()},
        )

    def _handle_onboarding_prev_step(self, data: object | None, resp: ResponseEnvelope) -> ResponseEnvelope | None:
        """Handle the ``onboarding_prev_step`` IPC command."""
        return self._wrap(
            cmd_name="onboarding_prev_step",
            resp_type="onboarding_step",
            data=data,
            resp=resp,
            body=lambda d: {"data": self.service.onboarding_prev_step()},
        )

    def _ack_or_error(self, cmd: str, result: dict) -> dict:
        """Build the ack-vs-error response envelope for a service result.

        Returns the response envelope ``{"type": "ack" | "error",
        """
        if result.get("error") is not None:
            # log the service-returned error at WARNING (raw,
            log.warning(
                "[IPC] %s: service returned error: %s",
                cmd,
                result.get("error"),
            )
            # redact the error string before forwarding to the
            result = _redact_service_error(result)
        # use ``result.get("error") is None`` so ``{"error": None}``
        return {"type": "ack" if result.get("error") is None else "error", "data": result}

    def _handle_onboarding_set_microphone(self, data: object | None, resp: ResponseEnvelope) -> ResponseEnvelope | None:
        """Handle the ``onboarding_set_microphone`` IPC command."""

        def body(d: dict) -> dict:
            result = self.service.onboarding_set_microphone(d["mic_id"])
            # from that key, logs the failure at WARNING, and redacts the
            return self._ack_or_error("onboarding_set_microphone", result)

        return self._wrap(
            cmd_name="onboarding_set_microphone",
            resp_type="ack",
            data=data,
            resp=resp,
            body=body,
            schema={"mic_id": {"type": (str, type(None)), "required": True}},
            pre_coerce=False,
        )

    def _handle_onboarding_set_hotkey(self, data: object | None, resp: ResponseEnvelope) -> ResponseEnvelope | None:
        """Handle the ``onboarding_set_hotkey`` IPC command."""

        def body(d: dict) -> dict:
            result = self.service.onboarding_set_hotkey(d["hotkey"])
            # redacts the error string before it reaches the renderer.
            return self._ack_or_error("onboarding_set_hotkey", result)

        return self._wrap(
            cmd_name="onboarding_set_hotkey",
            resp_type="ack",
            data=data,
            resp=resp,
            body=body,
            schema={"hotkey": {"type": str, "required": False, "default": "<caps_lock>"}},
            pre_coerce=False,
        )

    def _handle_onboarding_set_model(self, data: object | None, resp: ResponseEnvelope) -> ResponseEnvelope | None:
        """Handle the ``onboarding_set_model`` IPC command."""

        def body(d: dict) -> dict:
            result = self.service.onboarding_set_model(d["model"])
            # redacts the error string before it reaches the renderer.
            return self._ack_or_error("onboarding_set_model", result)

        return self._wrap(
            cmd_name="onboarding_set_model",
            resp_type="ack",
            data=data,
            resp=resp,
            body=body,
            schema={"model": {"type": str, "required": False, "default": DEFAULT_MODEL_SIZE}},
            pre_coerce=False,
        )

    def _handle_onboarding_set_backend(self, data: object | None, resp: ResponseEnvelope) -> ResponseEnvelope | None:
        """Handle the ``onboarding_set_backend`` IPC command."""

        def body(d: dict) -> dict:
            result = self.service.onboarding_set_backend(d["backend"])
            # Same ack-vs-error contract as the sibling onboarding
            return self._ack_or_error("onboarding_set_backend", result)

        return self._wrap(
            cmd_name="onboarding_set_backend",
            resp_type="ack",
            data=data,
            resp=resp,
            body=body,
            schema={"backend": {"type": str, "required": True}},
            pre_coerce=False,
        )

    def _handle_onboarding_skip(self, data: object | None, resp: ResponseEnvelope) -> ResponseEnvelope | None:
        """Handle the ``onboarding_skip`` IPC command."""
        return self._wrap(
            cmd_name="onboarding_skip",
            resp_type="ack",
            data=data,
            resp=resp,
            body=lambda d: self._ack_or_error("onboarding_skip", self.service.onboarding_skip()),
        )

    def _handle_onboarding_apply(self, data: object | None, resp: ResponseEnvelope) -> ResponseEnvelope | None:
        """Handle the ``onboarding_apply`` IPC command."""

        def body(d: dict) -> dict:
            result = self.service.onboarding_apply()
            envelope = self._ack_or_error("onboarding_apply", result)
            if envelope["data"].get("error") is not None:
                log.error(
                    "[IPC] onboarding_apply failed (redacted): %s",
                    envelope["data"].get("error"),
                )
            return envelope

        return self._wrap(
            cmd_name="onboarding_apply",
            resp_type="ack",
            data=data,
            resp=resp,
            body=body,
        )

    def _handle_onboarding_get_microphones(
        self, data: object | None, resp: ResponseEnvelope
    ) -> ResponseEnvelope | None:
        """Handle the ``onboarding_get_microphones`` IPC command."""
        return self._wrap(
            cmd_name="onboarding_get_microphones",
            resp_type="onboarding_microphones",
            data=data,
            resp=resp,
            body=lambda d: {"data": self.service.onboarding_get_microphones()},
        )

    def _handle_onboarding_get_model_options(
        self, data: object | None, resp: ResponseEnvelope
    ) -> ResponseEnvelope | None:
        """Handle the ``onboarding_get_model_options`` IPC command."""
        return self._wrap(
            cmd_name="onboarding_get_model_options",
            resp_type="onboarding_models",
            data=data,
            resp=resp,
            body=lambda d: {"data": self.service.onboarding_get_model_options()},
        )

    def _handle_onboarding_get_hotkey_presets(
        self, data: object | None, resp: ResponseEnvelope
    ) -> ResponseEnvelope | None:
        """Handle the ``onboarding_get_hotkey_presets`` IPC command."""
        return self._wrap(
            cmd_name="onboarding_get_hotkey_presets",
            resp_type="onboarding_hotkey_presets",
            data=data,
            resp=resp,
            body=lambda d: {"data": self.service.onboarding_get_hotkey_presets()},
        )

    def _handle_onboarding_check_permissions(
        self, data: object | None, resp: ResponseEnvelope
    ) -> ResponseEnvelope | None:
        """Handle the ``onboarding_check_permissions`` IPC command."""

        def body(d: dict) -> dict:
            from voice_typer.server.onboarding import OnboardingController

            result = OnboardingController().check_permissions()
            return {"type": "onboarding_permissions", "data": result}

        return self._wrap(
            cmd_name="onboarding_check_permissions",
            resp_type="onboarding_permissions",
            data=data,
            resp=resp,
            body=body,
        )

    def _handle_onboarding_reset(self, data: object | None, resp: ResponseEnvelope) -> ResponseEnvelope | None:
        """Registered in ``_COMMAND_REGISTRY`` under the ``onboarding_reset``"""
        try:
            from voice_typer.server.onboarding import OnboardingController

            OnboardingController().reset()
            resp["type"] = "ack"
            resp["data"] = {"ok": True}
        except Exception as exc:
            self._respond_with_error(resp, exc, "onboarding_reset")
        return resp
