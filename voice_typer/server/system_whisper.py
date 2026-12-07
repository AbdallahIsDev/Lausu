"""Whisper model ownership for pack-less runs.

The shipped app transcribes inside the runtime-pack worker through the GGUF
speech runner. In-process Whisper decoding was removed with the legacy ASR
stack: there is no system-library fallback left in this process. The worker
loader and its proxy engine stay here because the registry and the model-load
IPC still use them; ``try_load_system_whisper`` remains as an explicit refusal
so callers fall through to the offline-pack error.
"""

from __future__ import annotations

import logging
from typing import Any

from voice_typer.server.asr_utils import asr_language_param
from voice_typer.server.worker_proxy_asr import WorkerProxyEngine, _finish_worker_load

log = logging.getLogger(__name__)


def try_load_system_whisper(config: Any) -> None:
    """Always refuse: system-library ASR was removed with the legacy stack."""
    return None


def try_load_worker_whisper(config: Any, timeout: float = 300.0) -> Any | None:
    """Ask the pack worker to load whisper; return a proxy engine or ``None``.

    Worker-first path for pack-absent runs: when the worker is connected
    its already-cached model serves transcription with no model load in
    this process. Returns ``None`` when the worker is down, refuses, or
    times out so the caller shows the offline-pack error. Never raises.
    """
    try:
        model_size = getattr(config, "model_size", "") or ""
        if not model_size:
            return None
        device = getattr(config, "device", "auto") or "auto"
        # Auto ("") must reach the engine as None: an empty string or a
        # forced "en" both mean "this audio is English", which is how a
        # non-English dictation got decoded/pinned wrong.
        language = asr_language_param(getattr(config, "language", ""))
        from voice_typer.server.worker_client import get_shared_client

        client = get_shared_client()
        if client.port is None:
            log.debug("[MODEL] worker whisper unavailable (worker not connected)")
            return None
        future = client.request_load_whisper_model(model_size, device, language, timeout=timeout)
        return _finish_worker_load(
            label="whisper",
            future=future,
            timeout=timeout,
            make_engine=lambda device_info: WorkerWhisperProxyEngine(
                model_size=model_size, device_info=device_info, language=language or ""
            ),
            serving_msg=f"[MODEL] serving whisper/{model_size} from pack worker",
        )
    except Exception:
        log.debug("[MODEL] worker whisper fallback failed", exc_info=True)
        return None


class WorkerWhisperProxyEngine(WorkerProxyEngine):
    """Registry backend that transcribes via the pack worker's loaded model."""

    def __init__(
        self,
        *,
        model_size: str,
        device_info: str = "pack worker",
        language: str = "en",
        client: Any | None = None,
    ) -> None:
        self._model_size = model_size
        super().__init__(
            backend=model_size,
            device_info=device_info,
            language=language,
            client=client,
        )
        # Whisper pins its language raw ("en" default, never Auto): the
        # loader passes the config language through asr_language_param,
        # so "" arrives here and must become "en", not None.
        self._language = language or "en"
