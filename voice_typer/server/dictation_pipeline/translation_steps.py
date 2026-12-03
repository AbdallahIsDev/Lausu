"""Dictation-pipeline step that runs ADR-0021 Stage B.

Translation is deliberately a separate stage after the empty check and before
cleanup so Stage A text is what the translator sees (never a pasted backend
translation) and an empty transcript never starts the text model.

Incremental translation (opt-in, default OFF) hands this step a reusable prefix
at stop: the unchanged chunks that were translated while the user was still
speaking. Only the tail goes through the ordinary path, and if the tail falls
back to the original text the whole result falls back — a stale translation is
never spliced onto untranslated source.
"""

from __future__ import annotations

import logging
from typing import Any

from voice_typer.server.translation import lifecycle as _lifecycle

log = logging.getLogger(__name__)


class _TranslationStepMixin:
    """Hosts ``_translate`` for the composed :class:`DictationPipeline`."""

    _app: Any

    def _translate(self, text: str) -> str:
        app = getattr(self, "_app", None)
        config = getattr(app, "config", None)
        if config is None or not bool(getattr(config, "translation_enabled", False)):
            self._drop_incremental(app)
            return text
        # One shared wait for the optional kind; no warm thread here.
        if _lifecycle.is_applicable(config) and not _lifecycle.ensure_translation_loaded(
            config, timeout_s=_lifecycle.TRANSLATION_LOAD_WAIT_S
        ):
            log.warning("[TRANSLATE] load wait failed; keeping original text")
            from voice_typer.server.translation.service import notify_translation_failure

            notify_translation_failure(app)
            self._drop_incremental(app)
            return text
        from voice_typer.server.translation.incremental_session import finish_for_dictation

        # Reconcile once: the final text is authoritative, and the engine is
        # cleared even when it has nothing to reuse.
        incremental = finish_for_dictation(app, text)
        try:
            from voice_typer.server.translation.service import translate_text

            target = str(getattr(config, "translation_target_language", "") or "")
            spoken = str(getattr(config, "language", "") or "")
            if incremental is None:
                return translate_text(text, config, target, spoken, app=app)
            tail = incremental.tail_source
            if not tail.strip():
                # The whole final text matched what was translated while
                # speaking: nothing left to send.
                return incremental.prefix_translation
            tail_translation = translate_text(tail, config, target, spoken, app=app)
            if tail_translation == tail:
                # The ordinary path kept the original (failure, same
                # language, empty answer). Never join it to a stale prefix.
                log.info("[TRANSLATE] incremental tail fell back; keeping original text")
                return text
            from voice_typer.server.translation.chunking import boundary_separator

            return (
                incremental.prefix_translation
                + boundary_separator(incremental.prefix_source, tail)
                + tail_translation
            )
        except Exception:
            # Translation is an enhancement; a broken model never blocks paste.
            log.exception("[TRANSLATE] stage failed; keeping untranslated text")
            return text

    @staticmethod
    def _drop_incremental(app: Any) -> None:
        try:
            from voice_typer.server.translation.incremental_session import cancel_for_dictation

            cancel_for_dictation(app)
        except Exception:
            log.debug("[TRANSLATE] incremental cleanup failed", exc_info=True)
