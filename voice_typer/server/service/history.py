"""History domain mixin for LausuService."""

import logging

from voice_typer.server.service._base import ServiceMixinBase

log = logging.getLogger(__name__)


class HistoryMixin(ServiceMixinBase):
    """History-domain service methods."""

    def get_history(
        self,
        limit: int = 50,
        offset: int = 0,
        *,
        before_timestamp: str | None = None,
        before_id: int | None = None,
        start_ts: str | None = None,
        end_ts: str | None = None,
    ) -> list[dict]:
        """Return recent transcriptions."""
        # Forward window bounds only when present: the no-bounds call
        # stays byte-identical (exact-arg assertions pin it).
        window_kwargs: dict = {}
        if start_ts is not None or end_ts is not None:
            window_kwargs = {"start_ts": start_ts, "end_ts": end_ts}
        return self._app.history_db.get_recent(
            limit,
            offset,
            raise_on_error=True,
            before_timestamp=before_timestamp,
            before_id=before_id,
            **window_kwargs,
        )

    def search_history(
        self,
        query: str,
        limit: int = 50,
        offset: int = 0,
        *,
        before_timestamp: str | None = None,
        before_id: int | None = None,
    ) -> list[dict]:
        """Search transcriptions by text."""
        return self._app.history_db.search(
            query,
            limit,
            offset,
            raise_on_error=True,
            before_timestamp=before_timestamp,
            before_id=before_id,
        )

    def get_today_stats(self) -> dict[str, object]:
        """Return today's transcription statistics.

        raise_on_error=True: see ``get_history``.
        """
        return self._app.history_db.get_today_stats(raise_on_error=True)

    def delete_history(self, rec_id: int) -> bool:
        """Delete a history record by ID.

        raise_on_error=True: see ``get_history``.
        """
        ok = self._app.history_db.delete(rec_id, raise_on_error=True)
        # Sidecar screenshot files linked to this entry go with it.
        try:
            from voice_typer.server.screenshots import store as _shots

            _shots.delete_screenshots_for_history_id(int(rec_id))
        except Exception:
            log.debug("[SERVICE] screenshot sidecar cleanup skipped", exc_info=True)
        return ok

    def restore_history(self, record: dict) -> int:
        """Re-insert a previously-deleted history record.

        Returns the new row id (or -1 on failure, the renderer
        """
        if not isinstance(record, dict):
            raise ValueError("record must be a dict")
        # Require at least a non-empty text field, restoring an empty
        if not str(record.get("text", "")).strip():
            raise ValueError("record.text must be a non-empty string")
        return self._app.history_db.restore(record, raise_on_error=True)

    def clear_history(self) -> bool:
        """Clear all history records.

        raise_on_error=True: see ``get_history``.
        """
        ok = self._app.history_db.clear_all(raise_on_error=True)
        try:
            from voice_typer.server.screenshots import store as _shots

            _shots.delete_all_screenshots()
        except Exception:
            log.debug("[SERVICE] screenshot bulk cleanup skipped", exc_info=True)
        return ok

    def toggle_favorite(self, rec_id: int) -> bool:
        """Toggle favorite status of a history record.

        raise_on_error=True: see ``get_history``.
        """
        return self._app.history_db.toggle_favorite(rec_id, raise_on_error=True)

    def get_favorites(
        self,
        limit: int = 50,
        offset: int = 0,
        *,
        before_timestamp: str | None = None,
        before_id: int | None = None,
    ) -> list[dict]:
        """Return favorited transcriptions."""
        return self._app.history_db.get_favorites(
            limit,
            offset,
            raise_on_error=True,
            before_timestamp=before_timestamp,
            before_id=before_id,
        )

    def get_history_count(self) -> int:
        """Return the total number of transcription rows."""
        return self._app.history_db.get_history_count(raise_on_error=True)

    def get_transcription_text(self, transcription_id: int) -> dict:
        """Return the FULL text of a single transcription row."""
        return self._app.history_db.get_transcription_text(transcription_id, raise_on_error=True)

    def retry_translation(self, rec_id: int) -> bool:
        """Queue one bounded self-heal translation retry for a history row.

        Returns False when a retry for that row is already pending. The
        retry never runs while recording and never re-pastes. Legacy ``''``
        rows are retryable too (their stored text is the source). A manual
        retry also queues the bounded auto pass for other failed rows; the
        manually claimed row is skipped there.
        """
        from voice_typer.server.translation.self_heal import schedule_auto_retry, schedule_retry

        # Strict id: a bool is a toggle, not a number, and a float would
        # truncate onto a neighbour row. Anything outside the signed
        # 64-bit id space (or <= 0) is refused before any queueing.
        if isinstance(rec_id, bool) or not isinstance(rec_id, int):
            return False
        if rec_id <= 0 or rec_id > 2**63 - 1:
            return False
        scheduled = schedule_retry(self._app, rec_id)
        try:
            schedule_auto_retry(self._app)
        except Exception:
            log.debug("[SERVICE] translation auto-retry schedule failed", exc_info=True)
        return scheduled
