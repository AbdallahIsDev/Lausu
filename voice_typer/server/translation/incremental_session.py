"""Wire one incremental-translation engine to one dictation cycle.

The engine itself (``incremental.py``) knows nothing about the app: it takes a
clock and a translate function. This module is the only place that decides
whether a dictation gets an engine at all, and it holds the app-side handle the
partial-transcript source and the plugin bridge call.

Everything here is best-effort: a failure to build or feed the engine must
never disturb recording, transcription or the stop path.
"""

from __future__ import annotations

import logging
import threading
from typing import Any

from voice_typer.server.translation import lifecycle as _lifecycle
from voice_typer.server.translation.incremental import (
    STABILITY_S_LOCAL_ASR,
    STABILITY_S_PLUGIN,
    IncrementalResult,
    IncrementalTranslationEngine,
)

log = logging.getLogger(__name__)

# Attribute the rest of the host reads (partial source, plugin bridge, stop).
ENGINE_ATTR = "_incremental_translation"
_STATE_ATTR = "_incremental_translation_state"


def _provider_kind(app: Any) -> str:
    try:
        from voice_typer.server.dictation_provider import for_app

        return str(for_app(app).kind)
    except Exception:
        log.debug("[TRANSLATE] incremental provider probe failed", exc_info=True)
        return "local"


def _local_asr_active(app: Any) -> bool:
    """True when this dictation's audio is transcribed locally."""
    return _provider_kind(app) == "local"


def _runtime_key(config: Any) -> str:
    model = str(getattr(config, "translation_model", "") or "")
    gpu = "gpu" if bool(getattr(config, "translation_gpu_enabled", True)) else "cpu"
    return f"{model}:{gpu}"


def _inert_reason(app: Any, config: Any) -> str | None:
    """Why this dictation gets no speculative work, or None to enable it."""
    if not bool(getattr(config, "incremental_translation_enabled", False)):
        return "setting off"
    if not bool(getattr(config, "translation_enabled", False)):
        return "translation off"
    target = str(getattr(config, "translation_target_language", "") or "")
    spoken = str(getattr(config, "language", "") or "")
    if target and spoken and target == spoken:
        return "same language"
    if not _lifecycle.is_applicable(config):
        return "not applicable"
    # CPU translation next to local ASR would fight for the same cores; the
    # plugin and cloud-ASR paths have no local ASR to starve.
    if not bool(getattr(config, "translation_gpu_enabled", True)) and _local_asr_active(app):
        return "cpu-contention"
    return None


def start_for_dictation(app: Any) -> IncrementalTranslationEngine | None:
    """Build the per-dictation engine, or None when the feature is off."""
    config = getattr(app, "config", None)
    if config is None:
        return None
    try:
        reason = _inert_reason(app, config)
        if reason is not None:
            log.info("[TRANSLATE] incremental off: %s", reason)
            return None
        from voice_typer.server.translation.service import get_service

        target = str(getattr(config, "translation_target_language", "") or "")
        provider = _provider_kind(app)
        stability = STABILITY_S_LOCAL_ASR if provider == "local" else STABILITY_S_PLUGIN
        service = get_service(config)

        def _translate_chunk(text: str, cancel_event: threading.Event) -> str:
            # Single call site for the speculative request (see
            # TranslationService.translate_chunk).
            return service.translate_chunk(text, target, cancel_event=cancel_event)

        engine = IncrementalTranslationEngine(
            translate_fn=_translate_chunk,
            target=target,
            runtime_key=_runtime_key(config),
            glossary=str(getattr(config, "translation_glossary", "") or ""),
            stability_s=stability,
            path=provider,
        )
        engine.log_start("enabled")
        # The load the stop path would do anyway is kicked off now, so the
        # first chunk does not pay for it (requirement 2k: no memory-guard
        # change, same shared loader).
        _lifecycle.kick_translation_load(config)
        setattr(app, ENGINE_ATTR, engine)
        setattr(app, _STATE_ATTR, {"target": target, "provider": provider})
        return engine
    except Exception:
        log.debug("[TRANSLATE] incremental start failed; continuing without it", exc_info=True)
        setattr(app, ENGINE_ATTR, None)
        return None


def note_snapshot(app: Any, text: str) -> None:
    """Feed a source snapshot from any path (local partials, plugin draft)."""
    engine = getattr(app, ENGINE_ATTR, None)
    if engine is None or not text:
        return
    try:
        engine.observe(text)
    except Exception:
        log.debug("[TRANSLATE] incremental observe failed", exc_info=True)


def finish_for_dictation(app: Any, final_text: str) -> IncrementalResult | None:
    """Reconcile against the authoritative final text and clear the handle."""
    # Annotated: getattr returns Any, and an untyped local would make the
    # return type Any (mypy no-any-return, round 13a).
    engine: IncrementalTranslationEngine | None = getattr(app, ENGINE_ATTR, None)
    if engine is None:
        return None
    try:
        result = engine.finalize(final_text)
        engine.log_summary()
        return result
    except Exception:
        log.debug("[TRANSLATE] incremental finalize failed; normal path", exc_info=True)
        return None
    finally:
        _clear(app)


def cancel_for_dictation(app: Any) -> None:
    """Abandon speculative work (user cancel, shutdown, setting changed)."""
    engine = getattr(app, ENGINE_ATTR, None)
    if engine is None:
        return
    try:
        engine.cancel()
        engine.log_summary()
    except Exception:
        log.debug("[TRANSLATE] incremental cancel failed", exc_info=True)
    finally:
        _clear(app)


def _clear(app: Any) -> None:
    try:
        engine = getattr(app, ENGINE_ATTR, None)
        if engine is not None:
            engine.cancel()
    finally:
        setattr(app, ENGINE_ATTR, None)
        setattr(app, _STATE_ATTR, None)


__all__ = [
    "ENGINE_ATTR",
    "cancel_for_dictation",
    "finish_for_dictation",
    "note_snapshot",
    "start_for_dictation",
]
