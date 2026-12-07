"""Worker-backed local ASR backend for the registry's whisper slot.

One purpose only: expose the in-process ``AsrBackend`` surface while
running ZERO inference here. Every call forwards to the runtime-pack
worker over the C2/C3 bridge; decode uses one GGUF model through
transcribe.cpp, so the Nuitka sidecar needs no native speech library.

``parakeet``/``qwen`` are worker-first too (see ``worker_proxy_asr.py``).
There is deliberately no ``transcribe_words`` here: word-level streaming
goes through the C6 worker session (the coordinator checks for this
class), never through a sidecar-local decoder.
"""

from __future__ import annotations

import logging
from typing import Any

from voice_typer.server._audio_constants import WHISPER_SAMPLE_RATE
from voice_typer.server.ipc.protocol_version import MAX_SAMPLES_CHUNKS
from voice_typer.server.worker_client import (
    WorkerAbortedError,
    get_shared_client,
    samples_chunk_count,
)

log = logging.getLogger(__name__)

# Bounded wait for one worker inference (matches the C5 dictation path).
_TRANSCRIBE_TIMEOUT_SECONDS = 120.0


class WorkerTranscriptionError(RuntimeError):
    """Worker-backed transcription failed (no in-process fallback exists)."""


def worker_transcribe_tail(
    *,
    client: Any,
    raw: bytes,
    language: str | None,
    sample_rate: int,
    timeout: float,
) -> tuple[str, str | None, str | None]:
    """Shared request/result hop for every worker-backed engine.

    ``client``/``language``/``sample_rate`` arrive already resolved by
    the caller (each engine resolves them its own way). Returns
    ``(text, device_info, rejected_reason)``; raises
    :class:`WorkerTranscriptionError` on any failure except a user
    abort, which propagates unwrapped.
    """
    if client.port is None:
        raise WorkerTranscriptionError("worker not connected")
    try:
        future = client.request_samples(raw, sample_rate, language, timeout=timeout)
    except Exception as exc:
        raise WorkerTranscriptionError(f"worker request failed: {exc}") from exc
    if future is None:
        raise WorkerTranscriptionError("worker request refused")
    try:
        result = future.result(timeout=timeout)
    except Exception as exc:
        if isinstance(exc, WorkerAbortedError):
            raise
        raise WorkerTranscriptionError(f"worker transcription failed: {exc}") from exc
    if not isinstance(result, dict) or result.get("error"):
        raise WorkerTranscriptionError(str((result or {}).get("error") or "worker returned an error"))
    device_info = result.get("device_info")
    device_info = device_info if isinstance(device_info, str) and device_info else None
    rejected = result.get("rejected_reason")
    rejected = rejected if isinstance(rejected, str) and rejected else None
    return str(result.get("text") or ""), device_info, rejected


class WorkerBackedAsr:
    """Registry backend that forwards whisper work to the pack worker."""

    # Marker: callers that must distinguish "runs here" from "runs in
    # the worker" check this instead of backend names (E7: one flag).
    worker_backed = True

    def __init__(self, **kwargs: Any) -> None:
        self._kwargs = dict(kwargs)
        # Mirror the engine's live-config handle (manager wiring pins it).
        self.config = kwargs.get("config")
        self._device_info = "pack worker"
        self._loaded = False
        # Mirrors the engine's rejection flag, populated from the worker's
        # response so the pipeline can report the real cause of "".
        self.last_rejection_reason: str | None = None

    @property
    def is_loaded(self) -> bool:
        """True once :meth:`load` succeeds (pack-gated, like the engine)."""
        return self._loaded

    @property
    def device_info(self) -> str:
        """Human-readable backend description for tray/paste lines."""
        return self._device_info

    @property
    def loaded_via(self) -> str:
        """How the model is served (registry/tray surface parity)."""
        return f"worker/{self._kwargs.get('model_size', 'unknown')}"

    def load(self, *, progress_callback: Any | None = None, **kwargs: Any) -> bool:
        """Verify the pack can serve; nothing loads in-process.

        Raises the same ``ModelNotDownloadedError`` the engine path
        raises when there is no model, so the manager's refused-load UX
        is unchanged.
        """
        from voice_typer.server.asr_errors import OfflinePackMissingError
        from voice_typer.server.service import update_check

        if update_check._local_offline_pack_version() is None:
            raise OfflinePackMissingError(
                "The offline pack is not installed. Open Settings to download it.",
                model_size=str(self._kwargs.get("model_size", "")),
                backend="whisper",
            )
        self._loaded = True
        log.info("[WORKER] whisper backend ready (worker-backed, nothing loaded in-process)")
        return True

    def unload(self) -> None:
        """Release the backend (nothing held in-process)."""
        self._loaded = False

    def clear_abort(self) -> None:
        """No local abort token exists; the worker owns abort state."""

    def request_abort(self) -> None:
        """Abort outstanding worker requests for this backend."""
        try:
            get_shared_client().abort_all_outstanding()
        except Exception:
            log.debug("[WORKER] worker abort from shim failed", exc_info=True)

    def transcribe(self, audio: Any, audio_stats: tuple[float, float, float] | None = None) -> str:
        """TranscriberProtocol surface (mic-test, CloudEngine local fallback).

        Same worker hop as :meth:`transcribe_with_fallback`; ``audio_stats``
        is accepted for signature parity and unused (no local decode).
        """
        return self.transcribe_with_fallback(audio)

    def transcribe_with_fallback(self, audio: Any, *args: object, **kwargs: object) -> str:
        """Transcribe via worker in-memory samples; raise when it fails.

        ``WorkerTranscriptionError`` (not silent ``""``) so callers can
        tell "worker down" apart from "no speech": an empty result still
        means silence, exactly like the engine contract.
        """
        import numpy as _np

        try:
            arr = _np.asarray(audio, dtype=_np.float32)
        except Exception as exc:
            raise WorkerTranscriptionError(f"invalid audio array: {exc}") from exc
        total = samples_chunk_count(int(arr.nbytes))
        if total > MAX_SAMPLES_CHUNKS:
            raise WorkerTranscriptionError(f"audio needs {total} chunks (worker cap {MAX_SAMPLES_CHUNKS})")
        try:
            raw = arr.reshape(-1).tobytes()
        except Exception as exc:
            raise WorkerTranscriptionError(f"invalid audio array: {exc}") from exc
        language = kwargs.get("language", self._kwargs.get("language"))
        sample_rate = kwargs.get("sample_rate", WHISPER_SAMPLE_RATE)
        try:
            sample_rate = int(sample_rate)
        except (TypeError, ValueError):
            sample_rate = WHISPER_SAMPLE_RATE
        text, device_info, rejected = worker_transcribe_tail(
            client=get_shared_client(),
            raw=raw,
            language=language,
            sample_rate=sample_rate,
            timeout=_TRANSCRIBE_TIMEOUT_SECONDS,
        )
        if device_info:
            self._device_info = device_info
        # The worker runs the gate in-process; surface its verdict so the
        # dictation pipeline can distinguish a rejected hallucination from
        # genuine silence. Cleared on every call so it cannot go stale.
        self.last_rejection_reason = rejected
        return text
