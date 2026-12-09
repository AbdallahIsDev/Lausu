"""Shared transcription delivery for the internal STT plugins.

Separator and first-letter case are DELIVERY concerns only: both go to the
clipboard copy and the paste keystroke, so text dictated into a field that
already has content reads correctly. History, crash recovery,
``_last_transcription`` and ``transcription_final`` keep the decoded text
byte-identical (C-TRANS-2). Sharing this helper keeps that split from drifting
between plugins.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any

from voice_typer.server.dictation_pipeline.translation_steps import (
    clear_last_stop_status,
    last_stop_status,
    translate_for_dictation_step,
)


@dataclass(frozen=True)
class DeliveryCounts:
    """Character counts at each delivery stage, for unambiguous logs."""

    asr_chars: int
    output_chars: int
    paste_chars: int
    translated: bool
    # True only when the history insert was enqueued successfully. The
    # session's status stamp fallback must never touch a row when the
    # insert failed (any newer matching row would be somebody else's).
    history_stored: bool = False
    # The status carried by the INSERT itself. When set, the session's
    # post-hoc stamp fallback must not run at all: a foreign identical
    # row inserted afterwards would otherwise look like the sole
    # candidate and take the stamp.
    translation_status: str | None = None


def deliver_transcription(
    app: Any,
    text: str,
    duration: float,
    model_label: str,
    log: logging.Logger,
    target_snapshot: Any = None,
    method: str | None = None,
) -> DeliveryCounts:
    """Paste the padded text, store the decoded text, publish the events."""
    asr_text = text
    # Per-phase timings: delivery was seen taking 0.3s on one dictation and
    # 2.9-3.6s on others with identical text. One DEBUG line splits the four
    # phases so the next slow report is diagnosable from the log alone
    # (C-LOG-6); the INFO outcome line in session.py stays the durable record.
    t0 = time.perf_counter()
    # ADR-0030 Stage B runs in the sidecar process for EVERY dictation
    # provider. Chrome-profile STT plugins bypass DictationPipeline, so this
    # is their translation call site. The final text drives clipboard, paste,
    # history, crash recovery and events; the raw ASR text is kept only in
    # ``original_text`` for review / future evaluation.
    original_text: str | None = None
    translation_status: str | None = None
    clear_last_stop_status()
    try:
        config = getattr(app, "config", None)
        if config is not None and bool(getattr(config, "translation_enabled", False)):
            translated = translate_for_dictation_step(app, text)
            if translated != text:
                original_text = text
                text = translated
    except Exception:
        log.exception("[PLUGIN] translation failed; delivering original text")
    # The stop outcome recorded by the translation step rides the INSERT
    # itself, so the row is stamped atomically: no post-hoc newest-match
    # guess can ever land on a concurrent or identical row.
    recorded = last_stop_status()
    if recorded in ("translated", "failed", "not-applicable"):
        translation_status = recorded
    else:
        _cfg = getattr(app, "config", None)
        if _cfg is not None and not bool(getattr(_cfg, "translation_enabled", False)):
            translation_status = "not-applicable"
    t_translate = time.perf_counter()
    paste_text = text
    try:
        from voice_typer.server.clipboard_target_safety import delivery_text_for_target

        if target_snapshot is not None:
            paste_text = delivery_text_for_target(
                text,
                auto_capitalize=getattr(app.config, "auto_capitalize", True),
                prefix_context=target_snapshot.prefix_context,
            )
        else:
            paste_text = delivery_text_for_target(
                text,
                auto_capitalize=getattr(app.config, "auto_capitalize", True),
            )
    except Exception:
        log.debug("[PLUGIN] caret context unavailable, pasting without formatting", exc_info=True)
    t_caret = time.perf_counter()
    try:
        snapshot = app.clipboard.copy(paste_text)
        paste_seq = app.clipboard._clipboard_seq
        if target_snapshot is not None:
            from voice_typer.server.clipboard_target_safety import call_clipboard_paste

            call_clipboard_paste(
                app.clipboard,
                target_snapshot,
                snapshot=snapshot,
                pasted_text=paste_text,
                pasted_seq=paste_seq,
            )
        else:
            app.clipboard.paste(snapshot=snapshot, pasted_text=paste_text, pasted_seq=paste_seq)
    except Exception:
        log.exception("[PLUGIN] paste failed; text stays in clipboard")
    t_paste = time.perf_counter()
    history_stored = False
    try:
        row_id = app.history_db.add_transcription(
            text,
            duration=duration,
            model=model_label,
            device=getattr(app.config, "device", ""),
            language=getattr(app.config, "language", ""),
            kind="dictation",
            method=method,
            # No plugin-side timing signal reaches this helper today, so
            # processing_seconds stays NULL rather than being fabricated.
            original_text=original_text,
            translation_status=translation_status,
        )
        history_stored = bool(isinstance(row_id, int) and not isinstance(row_id, bool) and row_id > 0)
        if row_id <= 0:
            log.error("[PLUGIN] history add returned %s", row_id)
        app._last_transcription = text
        from voice_typer.server import event_bus

        event_bus.publish({"type": "transcription_final", "data": {"text": text[:200]}})
        event_bus.publish({"type": "history_changed"})
    except Exception:
        log.exception("[PLUGIN] history store failed")
    t_history = time.perf_counter()
    log.debug(
        "[PLUGIN] delivery phases: translate_ms=%.0f caret_ms=%.0f copy_paste_ms=%.0f history_ms=%.0f total_ms=%.0f",
        (t_translate - t0) * 1000,
        (t_caret - t_translate) * 1000,
        (t_paste - t_caret) * 1000,
        (t_history - t_paste) * 1000,
        (t_history - t0) * 1000,
    )
    return DeliveryCounts(
        asr_chars=len(asr_text),
        output_chars=len(text),
        paste_chars=len(paste_text),
        translated=original_text is not None,
        history_stored=history_stored,
        translation_status=translation_status,
    )
