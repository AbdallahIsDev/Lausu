"""Bounded self-heal for history rows whose Stage B translation failed.

One row at a time, on a daemon thread, only when no dictation is live:
ensure the shared runtime once, translate the stored original (or the
stored text when no original was kept), rewrite the row in place, and
publish the existing ``history_changed`` refresh. Never re-pastes, never
runs while recording, and one cancel event per row ends cleanly at exit.
"""

from __future__ import annotations

import atexit
import logging
import threading
from typing import Any

log = logging.getLogger(__name__)

_lock = threading.Lock()
_pending: dict[int, threading.Event] = {}


def _is_recording(app: Any) -> bool:
    """Best-effort live-dictation probe across the app's busy surfaces."""
    busyness = getattr(app, "_busyness", None)
    is_busy = getattr(busyness, "is_busy", None)
    if callable(is_busy):
        try:
            if is_busy():
                return True
        except Exception:
            log.debug("[TRANSLATE] self-heal busy probe failed", exc_info=True)
    flag = getattr(app, "_is_recording", None)
    if callable(flag):
        try:
            return bool(flag())
        except Exception:
            return False
    if isinstance(flag, bool):
        return flag
    try:
        from voice_typer.server.translation.incremental_session import ENGINE_ATTR

        return getattr(app, ENGINE_ATTR, None) is not None
    except Exception:
        return False


def _mark_failed(db: Any, row_id: int) -> None:
    try:
        db.update_transcription_translation(row_id, status="failed")
    except Exception:
        log.debug("[TRANSLATE] self-heal status write failed row=%d", row_id, exc_info=True)


def retry_row(app: Any, row_id: int, *, cancel_event: threading.Event | None = None) -> str:
    """Translate one failed row now. Returns a fixed outcome word, no text."""
    config = getattr(app, "config", None)
    db = getattr(app, "history_db", None)
    if config is None or db is None:
        return "unavailable"
    if cancel_event is not None and cancel_event.is_set():
        return "cancelled"
    if _is_recording(app):
        return "deferred"
    try:
        full = db.get_transcription_text(row_id)
    except Exception:
        log.debug("[TRANSLATE] self-heal row read failed row=%d", row_id, exc_info=True)
        return "unavailable"
    if not full or not str(full.get("text") or ""):
        return "missing"
    if full.get("translation_status") == "translated":
        return "not-applicable"
    source = str(full.get("original_text") or full.get("text") or "")
    if not source.strip():
        return "missing"
    from voice_typer.server.translation import lifecycle

    if not lifecycle.is_applicable(config):
        return "unavailable"
    if cancel_event is not None and cancel_event.is_set():
        return "cancelled"
    if not lifecycle.ensure_translation_loaded(config, timeout_s=lifecycle.TRANSLATION_LOAD_WAIT_S):
        _mark_failed(db, row_id)
        log.info("[TRANSLATE] self-heal row=%d failed outcome=runtime_down", row_id)
        return "failed"
    if _is_recording(app):
        return "deferred"
    if cancel_event is not None and cancel_event.is_set():
        return "cancelled"
    from voice_typer.server.translation.service import TranslationCancelledError, translate_text_outcome

    target = str(getattr(config, "translation_target_language", "") or "")
    spoken = str(getattr(config, "language", "") or "")
    try:
        result, outcome = translate_text_outcome(
            source, config, target, spoken, app=app, notify=False, cancel_event=cancel_event
        )
    except TranslationCancelledError:
        return "cancelled"
    except Exception:
        log.debug("[TRANSLATE] self-heal translate raised row=%d", row_id, exc_info=True)
        _mark_failed(db, row_id)
        log.info("[TRANSLATE] self-heal row=%d failed outcome=error", row_id)
        return "failed"
    if outcome == "translated" and result.strip():
        if db.update_transcription_translation(row_id, text=result, status="translated"):
            try:
                from voice_typer.server import event_bus

                event_bus.publish({"type": "history_changed", "data": {"reason": "translation_self_heal"}})
            except Exception:
                log.debug("[TRANSLATE] self-heal history_changed publish failed", exc_info=True)
            log.info("[TRANSLATE] self-heal row=%d done chars=%d", row_id, len(result))
            return "translated"
        log.info("[TRANSLATE] self-heal row=%d failed outcome=update_refused", row_id)
        return "failed"
    _mark_failed(db, row_id)
    log.info("[TRANSLATE] self-heal row=%d failed outcome=%s", row_id, outcome or "fallback")
    return "failed"


def schedule_retry(app: Any, row_id: int) -> bool:
    """Queue one bounded retry on a daemon thread. False if already pending."""
    with _lock:
        if row_id in _pending:
            return False
        cancel_event = threading.Event()
        _pending[row_id] = cancel_event

    def _run() -> None:
        try:
            retry_row(app, row_id, cancel_event=cancel_event)
        except Exception:
            log.debug("[TRANSLATE] self-heal worker failed row=%d", row_id, exc_info=True)
        finally:
            with _lock:
                _pending.pop(row_id, None)

    thread = threading.Thread(target=_run, name="TranslationSelfHeal", daemon=True)
    thread.start()
    return True


def cancel_all() -> None:
    """Cancel every queued retry (app exit)."""
    with _lock:
        events = list(_pending.values())
    for event in events:
        event.set()


atexit.register(cancel_all)
