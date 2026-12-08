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
from voice_typer.server.translation.chunking import estimate_tokens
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
_REASON_ATTR = "_incremental_stop_reason"
_LOGGED_ATTR = "_incremental_inert_logged"

# The ONLY reasons allowed on the stop line. Fixed vocabulary, no free text:
# the next round greps these to decide whether the engine was even alive.
INERT_REASONS = frozenset(
    {
        "setting_off",
        "translation_off",
        "same_language",
        "cloud_one_shot",
        "cpu_local_asr",
        "no_stable_sentences",
        "single_sentence",
        "model_unavailable",
        "runtime_not_ready",
        "failed",
        "cancelled",
        "config_changed",
    }
)


def log_inert_stop(app: Any, reason: str | None = None) -> None:
    """One INFO line at stop when the engine produced nothing to reuse."""
    if not reason:
        reason = str(getattr(app, _REASON_ATTR, "") or "")
    if reason not in INERT_REASONS or getattr(app, _LOGGED_ATTR, False):
        return
    setattr(app, _LOGGED_ATTR, True)
    # Default-off is the steady state: DEBUG, not two INFO lines per dictation.
    if reason == "setting_off":
        log.debug("[TRANSLATE] incremental inert: reason=%s", reason)
    else:
        log.info("[TRANSLATE] incremental inert: reason=%s", reason)


def _provider_kind(app: Any) -> str:
    try:
        from voice_typer.server.dictation_provider import for_app

        return str(for_app(app).kind)
    except Exception:
        log.debug("[TRANSLATE] incremental provider probe failed", exc_info=True)
        return "local"


def _runtime_key(config: Any) -> str:
    model = str(getattr(config, "translation_model", "") or "")
    # GPU is automatic (no user setting): the key distinguishes nothing.
    return f"{model}:gpu"


def _inert_reason(app: Any, config: Any) -> str | None:
    """Why this dictation gets no speculative work, or None to enable it."""
    if not bool(getattr(config, "incremental_translation_enabled", False)):
        return "setting_off"
    if not bool(getattr(config, "translation_enabled", False)):
        return "translation_off"
    target = str(getattr(config, "translation_target_language", "") or "")
    spoken = str(getattr(config, "language", "") or "")
    if target and spoken and target == spoken:
        return "same_language"
    provider = _provider_kind(app)
    # One-shot STT (cloud/remote) has no live source text: the engine is inert.
    if provider in {"cloud", "remote"}:
        return "cloud_one_shot"
    if not _lifecycle.is_applicable(config):
        # Model not installed / unsupported runtime / no Stage A source:
        # translation itself is unavailable, not merely still loading.
        return "model_unavailable"
    return None


def start_for_dictation(app: Any) -> IncrementalTranslationEngine | None:
    """Build the per-dictation engine, or None when the feature is off."""
    config = getattr(app, "config", None)
    setattr(app, _LOGGED_ATTR, False)
    setattr(app, _REASON_ATTR, None)
    if config is None:
        return None
    try:
        reason = _inert_reason(app, config)
        if reason is not None:
            setattr(app, _REASON_ATTR, reason)
            if reason == "setting_off":
                log.debug("[TRANSLATE] incremental off: %s", reason)
            else:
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

        def _remaining_s(chunk: str) -> float:
            # Zero means "no honest estimate": the stop path will not wait.
            rate = getattr(service, "last_gen_tok_s", None)
            if not isinstance(rate, (int, float)) or rate <= 0:
                return 0.0
            return float(estimate_tokens(chunk)) / float(rate)

        glossary = str(getattr(config, "translation_glossary", "") or "")
        runtime_key = _runtime_key(config)
        engine = IncrementalTranslationEngine(
            translate_fn=_translate_chunk,
            target=target,
            runtime_key=runtime_key,
            glossary=glossary,
            stability_s=stability,
            remaining_s_fn=_remaining_s,
            path=provider,
        )
        engine.log_start("enabled")
        # The load the stop path would do anyway is kicked off now, so the
        # first chunk does not pay for it (requirement 2k: no memory-guard
        # change, same shared loader).
        _lifecycle.kick_translation_load(config)
        setattr(app, ENGINE_ATTR, engine)
        # Start-captured spec: finish compares the live config against these
        # so a mid-cycle switch drops the prefix instead of splicing it.
        setattr(
            app,
            _STATE_ATTR,
            {"target": target, "provider": provider, "glossary": glossary, "runtime_key": runtime_key},
        )
        return engine
    except Exception:
        log.debug("[TRANSLATE] incremental start failed; continuing without it", exc_info=True)
        setattr(app, ENGINE_ATTR, None)
        setattr(app, _REASON_ATTR, "runtime_not_ready")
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


def _stale_reason(app: Any, engine: IncrementalTranslationEngine) -> str | None:
    """Why the prefix captured at start no longer matches the live config.

    A mid-cycle switch of target language, glossary or translation model
    changes what the tail would be translated with, so reusing the prefix
    (built under the old spec) would splice two translators into one
    dictation. Turning the incremental setting off mid-cycle likewise drops
    the prefix; the ordinary whole-text path then applies the live config.
    Manual engines without a captured state fall back to the engine's own
    target/glossary and skip the runtime check.
    """
    config = getattr(app, "config", None)
    if config is None:
        return None
    if not bool(getattr(config, "incremental_translation_enabled", False)):
        return "setting_off"
    state = getattr(app, _STATE_ATTR, None)
    state = state if isinstance(state, dict) else {}
    captured_target = state.get("target", getattr(engine, "_target", None))
    if captured_target is not None and str(
        getattr(config, "translation_target_language", "") or ""
    ) != str(captured_target):
        return "config_changed"
    captured_glossary = state.get("glossary", getattr(engine, "_glossary", None))
    if captured_glossary is not None and str(getattr(config, "translation_glossary", "") or "") != str(
        captured_glossary
    ):
        return "config_changed"
    captured_runtime = state.get("runtime_key")
    if captured_runtime is not None and _runtime_key(config) != str(captured_runtime):
        return "config_changed"
    return None


def finish_for_dictation(app: Any, final_text: str) -> IncrementalResult | None:
    """Reconcile against the authoritative final text and clear the handle."""
    # Annotated: getattr returns Any, and an untyped local would make the
    # return type Any (mypy no-any-return, round 13a).
    engine: IncrementalTranslationEngine | None = getattr(app, ENGINE_ATTR, None)
    if engine is None:
        log_inert_stop(app)
        return None
    cancelled = False
    try:
        stale = _stale_reason(app, engine)
        if stale is not None:
            try:
                engine.cancel()
                cancelled = True
                engine.log_summary()
            except Exception:
                log.debug("[TRANSLATE] incremental stale-prefix drop failed", exc_info=True)
            log_inert_stop(app, stale)
            return None
        result = engine.finalize(final_text)
        engine.log_summary()
        if result is None:
            log_inert_stop(app, engine.no_chunk_reason(final_text))
        return result
    except Exception:
        log.debug("[TRANSLATE] incremental finalize failed; normal path", exc_info=True)
        return None
    finally:
        if not cancelled:
            try:
                engine.cancel()
            except Exception:
                log.debug("[TRANSLATE] incremental stop cleanup failed", exc_info=True)
        _clear(app)


def _engine_failed(engine: Any) -> bool:
    """Whether speculation died on a chunk failure (its reason wins at stop)."""
    counters = getattr(engine, "counters", None)
    try:
        value = counters() if callable(counters) else None
    except Exception:
        return False
    if value is not None and getattr(value, "fail_reason", "none") not in (None, "none"):
        return True
    return bool(getattr(engine, "_speculation_failed", False) or getattr(engine, "_failed", False))


def cancel_for_dictation(app: Any, reason: str = "cancelled") -> None:
    """Abandon speculative work (user cancel, shutdown, setting changed)."""
    engine = getattr(app, ENGINE_ATTR, None)
    if engine is None:
        log_inert_stop(app, reason)
        return
    # One accurate stop line: when the engine already died on a chunk, a
    # later "runtime_not_ready" drop reason must not overwrite it (the
    # 2026-12-08 18:49 inert line blamed the runtime for a protected-span
    # failure). Early config decisions keep their own accurate reason.
    early = {"setting_off", "translation_off", "same_language", "cloud_one_shot", "config_changed", "cancelled"}
    effective = "failed" if reason not in early and _engine_failed(engine) else reason
    try:
        engine.cancel()
        engine.log_summary()
    except Exception:
        log.debug("[TRANSLATE] incremental cancel failed", exc_info=True)
    finally:
        log_inert_stop(app, effective)
        _clear(app)


def _clear(app: Any) -> None:
    """Clear the handle; callers cancel the engine exactly once before this."""
    setattr(app, ENGINE_ATTR, None)
    setattr(app, _STATE_ATTR, None)


__all__ = [
    "ENGINE_ATTR",
    "INERT_REASONS",
    "cancel_for_dictation",
    "log_inert_stop",
    "finish_for_dictation",
    "note_snapshot",
    "start_for_dictation",
]
