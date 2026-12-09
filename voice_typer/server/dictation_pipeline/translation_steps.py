"""Dictation-pipeline step that runs ADR-0021 Stage B.

Translation is deliberately a separate stage after the empty check and before
cleanup so Stage A text is what the translator sees (never a pasted backend
translation) and an empty transcript never starts the text model.

Incremental translation (opt-in, default OFF) hands this step a reusable prefix
at stop: the unchanged chunks that were translated while the user was still
speaking. Only the tail goes through the ordinary path, and if the tail falls
back to the original text the whole result falls back — a stale translation is
never spliced onto untranslated source.

Stop outcome: every exit records one history status — ``translated``,
``failed`` (translation was needed but did not happen) or ``not-applicable``
(off / same language) — on the pipeline (``_translation_status``, consumed by
the storage step) and in a thread-local the plugin delivery path reads after
``deliver_transcription`` returns.
"""

from __future__ import annotations

import logging
import sys
import threading
from typing import Any

from voice_typer.server.translation import lifecycle as _lifecycle, service as _translation_service

log = logging.getLogger(__name__)

# The production ``translate_text`` seam, captured at import. Suites that fake
# translation replace that one attribute; calls through the fake keep the
# legacy shape and derive their outcome from the returned text.
_ORIGINAL_TRANSLATE_TEXT = _translation_service.translate_text

_stop_status_local = threading.local()

_STATUS_FOR_OUTCOME = {
    "translated": "translated",
    "unchanged": "not-applicable",
    "fallback": "failed",
    "runtime_down": "failed",
}


def _record_stop_status(status: str) -> None:
    _stop_status_local.status = status


def clear_last_stop_status() -> None:
    """Forget the last recorded stop status on this thread."""
    _stop_status_local.status = None


def last_stop_status() -> str | None:
    """The stop status recorded on this thread, without clearing it."""
    status = getattr(_stop_status_local, "status", None)
    return status if isinstance(status, str) and status else None


def take_last_stop_status() -> str | None:
    """Read and clear the stop status recorded on this thread."""
    status = last_stop_status()
    clear_last_stop_status()
    return status


def _status_for_outcome(outcome: str) -> str:
    return _STATUS_FOR_OUTCOME.get(outcome, "failed")


def _derive_outcome(text: str, result: str, target: str, spoken: str, svc_mod: Any) -> str:
    """Outcome for a legacy ``translate_text`` fake/seam (text-only return)."""
    if result != text:
        return "translated"
    needs = getattr(svc_mod, "needs_translation", None)
    try:
        if callable(needs) and needs(text, target, spoken):
            return "fallback"
    except Exception:
        log.debug("[TRANSLATE] needs_translation probe failed", exc_info=True)
    return "unchanged"


def _service_module() -> Any:
    """Resolve the service module at call time (suites swap it in sys.modules)."""
    module = sys.modules.get("voice_typer.server.translation.service")
    if module is not None:
        return module
    return _translation_service


def _translate_once(
    text: str,
    config: Any,
    target: str,
    spoken: str,
    app: Any,
    *,
    service: Any = None,
) -> tuple[str, str]:
    """One whole-text translation returning ``(result, outcome)``.

    Production goes through ``translate_text_outcome`` so success is an
    explicit signal. A replaced ``translate_text`` seam (test fakes) keeps
    being called with its historical arguments and its outcome is derived.
    """
    svc_mod = _service_module()
    fake = getattr(svc_mod, "translate_text", None)
    if fake is not None and fake is not _ORIGINAL_TRANSLATE_TEXT:
        if service is not None:
            result = fake(text, config, target, spoken, app=app, service=service)
        else:
            result = fake(text, config, target, spoken, app=app)
        return result, _derive_outcome(text, result, target, spoken, svc_mod)
    outcome_fn = getattr(svc_mod, "translate_text_outcome", None)
    if outcome_fn is None:
        if fake is None:
            return text, "fallback"
        result = fake(text, config, target, spoken, app=app)
        return result, _derive_outcome(text, result, target, spoken, svc_mod)
    outcome: tuple[str, str]
    if service is not None:
        outcome = outcome_fn(text, config, target, spoken, app=app, service=service)
    else:
        outcome = outcome_fn(text, config, target, spoken, app=app)
    return outcome


class _TranslationStepMixin:
    """Hosts ``_translate`` for the composed :class:`DictationPipeline`."""

    _app: Any
    # Consumed (and cleared) by the storage step for the history row.
    _translation_status: str | None = None

    def _finish_status(self, status: str, result: str) -> str:
        self._translation_status = status
        _record_stop_status(status)
        return result

    def _translate(self, text: str) -> str:
        app = getattr(self, "_app", None)
        config = getattr(app, "config", None)
        self._translation_status = None
        # One snapshot for the whole step: enabled/target/spoken are read once
        # at entry, so a settings switch during this call cannot make the
        # tail and the whole-text rerun disagree about the target. The
        # finish gate below compares this same live-at-stop config against
        # the spec captured when the dictation started.
        translation_enabled = bool(getattr(config, "translation_enabled", False)) if config is not None else False
        target = str(getattr(config, "translation_target_language", "") or "") if config is not None else ""
        spoken = str(getattr(config, "language", "") or "") if config is not None else ""
        if config is None or not translation_enabled:
            self._drop_incremental(app, "translation_off")
            return self._finish_status("not-applicable", text)
        # One shared wait for the optional kind; no warm thread here.
        if _lifecycle.is_applicable(config) and not _lifecycle.ensure_translation_loaded(
            config, timeout_s=_lifecycle.TRANSLATION_LOAD_WAIT_S
        ):
            log.warning("[TRANSLATE] load wait failed; keeping original text")
            from voice_typer.server.translation.service import notify_translation_failure

            notify_translation_failure(app)
            self._drop_incremental(app, "runtime_not_ready")
            return self._finish_status("failed", text)
        from voice_typer.server.translation.incremental_session import finish_for_dictation

        # Reconcile once: the final text is authoritative, and the engine is
        # cleared even when it has nothing to reuse.
        incremental = finish_for_dictation(app, text)
        try:
            if incremental is None:
                result, outcome = _translate_once(text, config, target, spoken, app)
                return self._finish_status(_status_for_outcome(outcome), result)
            tail = incremental.tail_source
            if not tail.strip():
                # The whole final text matched what was translated while
                # speaking. join_translations re-attaches the exact source
                # separators, so the delivered whitespace is the same the
                # normal one-call path would produce (pinned by a test).
                return self._finish_status("translated", incremental.prefix_translation)
            from voice_typer.server.translation.service import translate_text_outcome

            # SUCCESS IS AN EXPLICIT SIGNAL. Text equality is not a failure
            # signal: a number, a URL, "OK", a proper noun or an English
            # sentence inside Arabic dictation can legitimately translate to
            # itself. Treating that as failure delivered the WHOLE dictation
            # untranslated (round 13b).
            # ONE captured service for the tail and any whole-text rerun: a
            # model/glossary switch between the two calls must not splice
            # two translators into one dictation.
            service = self._capture_service(config)
            tail_translation, outcome = translate_text_outcome(
                tail, config, target, spoken, app=app, notify=False, service=service
            )
            if outcome == "runtime_down":
                # The runtime itself is down: the tail already paid one full
                # startup attempt. A whole-text re-run would pay it again, so
                # skip it and surface the SAME single notice here.
                from voice_typer.server.translation.service import notify_translation_failure

                log.info("[TRANSLATE] incremental tail runtime down; keeping original text")
                notify_translation_failure(app)
                return self._finish_status("failed", text)
            if outcome == "fallback":
                # A model failure on the tail: re-run the whole text through
                # the normal path, which owns the single user-visible notice.
                # The tail call above was silent (notify=False), so a later
                # success cannot leave a false failure toast behind.
                log.info("[TRANSLATE] incremental tail failed; using normal path")
                result, rerun_outcome = _translate_once(text, config, target, spoken, app, service=service)
                return self._finish_status(_status_for_outcome(rerun_outcome), result)
            from voice_typer.server.translation.chunking import boundary_separator

            return self._finish_status(
                "translated",
                incremental.prefix_translation
                + boundary_separator(incremental.prefix_source, tail)
                + tail_translation,
            )
        except Exception:
            # Translation is an enhancement; a broken model never blocks paste.
            log.exception("[TRANSLATE] stage failed; keeping untranslated text")
            return self._finish_status("failed", text)

    @staticmethod
    def _capture_service(config: Any) -> Any:
        """The one service for this step's tail + rerun, or None to let the
        entry points resolve (and gracefully refuse) their own."""
        try:
            from voice_typer.server.translation.service import get_service

            return get_service(config)
        except Exception:
            log.debug("[TRANSLATE] captured service unavailable; entry points resolve their own", exc_info=True)
            return None

    @staticmethod
    def _drop_incremental(app: Any, reason: str = "cancelled") -> None:
        try:
            from voice_typer.server.translation.incremental_session import cancel_for_dictation

            cancel_for_dictation(app, reason)
        except Exception:
            log.debug("[TRANSLATE] incremental cleanup failed", exc_info=True)


class DictationTranslationStep(_TranslationStepMixin):
    """Public stop-step entry for callers outside :class:`DictationPipeline`."""

    def __init__(self, app: Any) -> None:
        self._app = app


def translate_for_dictation_step(app: Any, text: str) -> str:
    """Run Stage B once, preserving the old path when incremental is off."""
    config = getattr(app, "config", None)
    if config is None or not bool(getattr(config, "translation_enabled", False)):
        _record_stop_status("not-applicable")
        return text
    if not bool(getattr(config, "incremental_translation_enabled", False)):
        from voice_typer.server.translation.incremental_session import ENGINE_ATTR, cancel_for_dictation

        # A setting changed mid-cycle still needs its engine abandoned.
        if getattr(app, ENGINE_ATTR, None) is not None:
            cancel_for_dictation(app, "setting_off")
        result, outcome = _translate_once(
            text,
            config,
            str(getattr(config, "translation_target_language", "") or ""),
            str(getattr(config, "language", "") or ""),
            app,
        )
        _record_stop_status(_status_for_outcome(outcome))
        return result
    return DictationTranslationStep(app)._translate(text)


def translate_for_dictation_step_outcome(app: Any, text: str) -> tuple[str, str]:
    """Run Stage B once, returning ``(text, status)`` for the history row.

    ``status`` is one of ``translated`` / ``failed`` / ``not-applicable``.
    """
    clear_last_stop_status()
    result = translate_for_dictation_step(app, text)
    status = take_last_stop_status()
    if status is None:
        config = getattr(app, "config", None)
        if config is None or not bool(getattr(config, "translation_enabled", False)):
            status = "not-applicable"
        elif result != text:
            status = "translated"
        else:
            status = "failed"
    return result, status
