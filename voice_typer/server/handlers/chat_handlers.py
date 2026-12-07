"""Chat IPC handler mixin: chat_listen_start / chat_listen_stop / chat_state / chat_reset.

Push-to-talk voice conversation (STT -> LLM -> TTS). Capture opens only
after the voice-biometric consent gate passes (same gate as dictation and
the mic test); the consent dialog is the renderer's shared JIT prompt.
The LLM's own consent gate (``llm_provider_consent``) is enforced inside
``resolve_llm`` and is never bypassed here.
"""

from __future__ import annotations

from voice_typer.server.handlers._base import HandlerBase
from voice_typer.server.ipc.validation import ResponseEnvelope


class ChatHandlersMixin(HandlerBase):
    """Mixin: voice conversation IPC handlers."""

    def _handle_chat_listen_start(self, data: object | None, resp: ResponseEnvelope) -> ResponseEnvelope | None:
        """Handle ``chat_listen_start``: stop TTS, then arm chat capture."""

        def body(d: dict) -> dict:
            self._require_voice_consent(
                engine_name="chat",
                message="voice biometric consent required to start chat capture",
                cmd_name="chat_listen_start",
            )
            return {"type": "chat_listen_start", "data": self.service.chat_listen_start()}

        return self._wrap(
            cmd_name="chat_listen_start",
            resp_type="chat_listen_start",
            data=data,
            resp=resp,
            body=body,
        )

    def _handle_chat_listen_stop(self, data: object | None, resp: ResponseEnvelope) -> ResponseEnvelope | None:
        """Handle ``chat_listen_stop``: returns now; the turn runs on a worker."""
        return self._wrap(
            cmd_name="chat_listen_stop",
            resp_type="chat_listen_stop",
            data=data,
            resp=resp,
            body=lambda d: {"data": self.service.chat_listen_stop()},
        )

    def _handle_chat_state(self, data: object | None, resp: ResponseEnvelope) -> ResponseEnvelope | None:
        """Handle ``chat_state`` (read-only): messages + busy + phase."""
        return self._wrap(
            cmd_name="chat_state",
            resp_type="chat_state",
            data=data,
            resp=resp,
            body=lambda d: {"data": self.service.chat_state()},
        )

    def _handle_chat_reset(self, data: object | None, resp: ResponseEnvelope) -> ResponseEnvelope | None:
        """Handle ``chat_reset``: abort any in-flight turn, clear history."""
        return self._wrap(
            cmd_name="chat_reset",
            resp_type="chat_reset",
            data=data,
            resp=resp,
            body=lambda d: {"data": self.service.chat_reset()},
        )


__all__ = ["ChatHandlersMixin"]
