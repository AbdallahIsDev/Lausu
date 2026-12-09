"""Bounded self-heal for history rows whose Stage B translation failed.

One row at a time, on a daemon thread, only when no dictation is live:
ensure the shared runtime once, translate the stored original (or the
stored text when no original was kept), rewrite the row in place, and
publish the existing ``history_changed`` refresh. Never re-pastes, never
runs while recording, and one cancel event per row ends cleanly at exit.

The bounded auto pass (``schedule_auto_retry``/``run_auto_retry``) retries
``failed`` rows only, newest first, at most five per trigger, at most once
per row per app run, and never while dictation is live.
"""

from __future__ import annotations

import atexit
import logging
import threading
from typing import Any

log = logging.getLogger(__name__)

_lock = threading.Lock()
_pending: dict[int, threading.Event] = {}

AUTO_RETRY_LIMIT = 5

# Idle delay before the auto pass runs: scheduled during late startup
# (startup_tasks.load_microphones) or after a manual retry, then waited
# out off-thread. 45 s lets startup finish and the first user dictations
# settle before a background pass may start the ~1.8 GB translator
# runtime, and stays inside the 30-60 s band.
AUTO_RETRY_DELAY_S = 45.0

_auto_lock = threading.Lock()
_auto_attempted: set[int] = set()
_auto_running = False
_auto_cancel: threading.Event | None = None


def _is_recording(app: Any) -> bool:
    """True while any dictation cycle is live, from the app's canonical signals.

    Local: ``_busyness.is_busy()`` (``_busyness.py:95``, a pipeline cycle in
    flight) and ``recorder.recording`` / tray recording|transcribing via
    ``internal_plugin_hook._local_in_flight`` (``internal_plugin_hook.py:194``).
    Plugin: the active session's ``owns_cycle`` (``session.py:660``) via
    ``internal_plugin_hook._cycle_in_flight`` (``internal_plugin_hook.py:208``).
    Strict ``is True`` reads only: a truthy fake/``MagicMock`` attribute is
    not a live recording.
    """
    busyness = getattr(app, "_busyness", None)
    is_busy = getattr(busyness, "is_busy", None)
    if callable(is_busy):
        try:
            if is_busy() is True:
                return True
        except Exception:
            log.debug("[TRANSLATE] self-heal busy probe failed", exc_info=True)
    try:
        from voice_typer.server.internal_plugin_hook import _cycle_in_flight

        if _cycle_in_flight(app) is True:
            return True
    except Exception:
        log.debug("[TRANSLATE] self-heal cycle probe failed", exc_info=True)
        recorder = getattr(app, "recorder", None)
        if getattr(recorder, "recording", False) is True:
            return True
        event = getattr(recorder, "_recording_event", None)
        is_set = getattr(event, "is_set", None)
        if callable(is_set):
            try:
                return is_set() is True
            except Exception:
                return False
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
    if full.get("translation_status") in ("translated", "not-applicable"):
        # Already settled rows are never rewritten by a retry: a
        # not-applicable verdict (off / same language at insert time)
        # is a final outcome, not a failure to heal.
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


def _failed_ids(db: Any, limit: int = AUTO_RETRY_LIMIT) -> list[int]:
    """Newest-first ids of ``failed`` rows only (legacy ``''`` is never listed)."""
    fn = getattr(db, "get_failed_translation_ids", None)
    if callable(fn):
        try:
            ids = fn(limit)
        except Exception:
            log.debug("[TRANSLATE] self-heal failed-id query failed", exc_info=True)
            return []
        if isinstance(ids, list):
            return [int(i) for i in ids if isinstance(i, int) and not isinstance(i, bool)]
    # Fallback for history doubles without the dedicated query: page the
    # public list surface and keep its newest failed rows.
    get_recent = getattr(db, "get_recent", None)
    if not callable(get_recent):
        return []
    found: list[int] = []
    offset = 0
    while len(found) < limit and offset < 500:
        try:
            page = get_recent(limit=100, offset=offset)
        except Exception:
            log.debug("[TRANSLATE] self-heal failed-id scan failed", exc_info=True)
            break
        if not isinstance(page, list) or not page:
            break
        for row in page:
            if isinstance(row, dict) and row.get("translation_status") == "failed":
                row_id = row.get("id")
                if isinstance(row_id, int) and not isinstance(row_id, bool):
                    found.append(row_id)
                    if len(found) >= limit:
                        break
        if len(page) < 100:
            break
        offset += 100
    return found


def _mark_attempted(row_id: int) -> None:
    with _auto_lock:
        _auto_attempted.add(row_id)


def _auto_memory_allows(config: Any) -> bool:
    """Memory guard for the AUTO pass only (a manual retry is user-asked).

    An already-loaded runtime costs nothing to reuse, so it always
    allows. Otherwise the shared lifecycle guard decides: the load is
    refused unless free RAM covers the translator's ~1.8 GB private
    estimate plus headroom (``model_lifecycle.memory.memory_fits`` on
    the registered ``translation`` policy). Any read failure fails
    closed. A refusal skips THIS trigger only: no row is marked
    attempted, so a later trigger may still heal once RAM frees up.
    """
    from voice_typer.server.translation import lifecycle

    is_loaded = getattr(lifecycle, "_is_loaded", None)
    if callable(is_loaded):
        try:
            if is_loaded(config) is True:
                return True
        except Exception:
            log.debug("[TRANSLATE] self-heal loaded probe failed", exc_info=True)
    try:
        lifecycle.register()
        from voice_typer.server import model_lifecycle

        policy = model_lifecycle.get(lifecycle.KIND)
        if policy is None:
            return False
        return bool(model_lifecycle.memory_fits(policy))
    except Exception:
        log.debug("[TRANSLATE] self-heal memory guard failed", exc_info=True)
        return False


def run_auto_retry(app: Any, cancel_event: threading.Event | None = None) -> list[tuple[int, str]]:
    """One bounded auto pass, synchronously. Returns ``(row_id, outcome)`` pairs.

    Waits for the shared runtime via the existing ensure signal (no fresh
    load is forced when there is nothing to do), then retries each row
    sequentially. Deferred/unavailable outcomes are not marked attempted,
    so a later trigger in the same run may still heal the row.
    """
    config = getattr(app, "config", None)
    db = getattr(app, "history_db", None)
    if config is None or db is None:
        log.info("[TRANSLATE] self-heal auto unavailable outcome=no_config_or_db")
        return []
    if cancel_event is not None and cancel_event.is_set():
        return []
    if _is_recording(app):
        log.info("[TRANSLATE] self-heal auto deferred outcome=dictation_live")
        return []
    from voice_typer.server.translation import lifecycle

    if not lifecycle.is_applicable(config):
        log.info("[TRANSLATE] self-heal auto unavailable outcome=not_applicable")
        return []
    ids = _failed_ids(db)
    with _auto_lock:
        todo = [row_id for row_id in ids if row_id not in _auto_attempted]
    if not todo:
        return []
    if cancel_event is not None and cancel_event.is_set():
        return []
    if not _auto_memory_allows(config):
        log.info("[TRANSLATE] self-heal auto skipped outcome=low_memory")
        return []
    if not lifecycle.ensure_translation_loaded(config, timeout_s=lifecycle.TRANSLATION_LOAD_WAIT_S):
        log.info("[TRANSLATE] self-heal auto failed outcome=runtime_down rows=%d", len(todo))
        return []
    results: list[tuple[int, str]] = []
    for row_id in todo[:AUTO_RETRY_LIMIT]:
        if cancel_event is not None and cancel_event.is_set():
            break
        if _is_recording(app):
            log.info("[TRANSLATE] self-heal row=%d deferred outcome=dictation_live", row_id)
            break
        with _lock:
            claimed = row_id in _pending
        if claimed:
            _mark_attempted(row_id)
            results.append((row_id, "claimed-manual"))
            continue
        outcome = retry_row(app, row_id, cancel_event=cancel_event)
        if outcome == "deferred":
            log.info("[TRANSLATE] self-heal row=%d deferred outcome=dictation_live", row_id)
            break
        if outcome in ("translated", "failed", "not-applicable", "missing"):
            _mark_attempted(row_id)
        if outcome not in ("translated", "failed"):
            log.info("[TRANSLATE] self-heal row=%d outcome=%s", row_id, outcome)
        results.append((row_id, outcome))
        if outcome == "unavailable":
            break
    return results


def _auto_delay_elapsed(cancel_event: threading.Event) -> bool:
    """Wait out the idle delay; False when cancelled during the wait."""
    return not cancel_event.wait(timeout=AUTO_RETRY_DELAY_S)


def schedule_auto_retry(app: Any) -> bool:
    """Queue one bounded auto pass on a daemon thread. False if one is running."""
    global _auto_running, _auto_cancel
    config = getattr(app, "config", None)
    if config is None or not bool(getattr(config, "translation_enabled", False)):
        return False
    if getattr(app, "history_db", None) is None:
        return False
    with _auto_lock:
        if _auto_running:
            return False
        _auto_running = True
        cancel_event = threading.Event()
        _auto_cancel = cancel_event

    def _run() -> None:
        global _auto_running, _auto_cancel
        try:
            # Idle delay (AUTO_RETRY_DELAY_S): the pass never competes
            # with startup or an immediately following manual retry.
            # A cancel during the wait ends the pass before it starts.
            if not _auto_delay_elapsed(cancel_event):
                return
            run_auto_retry(app, cancel_event=cancel_event)
        except Exception:
            log.debug("[TRANSLATE] self-heal auto worker failed", exc_info=True)
        finally:
            with _auto_lock:
                _auto_running = False
                _auto_cancel = None

    thread = threading.Thread(target=_run, name="TranslationSelfHealAuto", daemon=True)
    thread.start()
    return True


def cancel_all() -> None:
    """Cancel every queued retry (app exit)."""
    with _lock:
        events = list(_pending.values())
    for event in events:
        event.set()
    with _auto_lock:
        auto_event = _auto_cancel
    if auto_event is not None:
        auto_event.set()


atexit.register(cancel_all)
