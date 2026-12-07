"""JSON export/import of the template list.

The string-level transfer format (what the export file and the clipboard
round-trip) as opposed to the on-disk persistence in ``templates``.
"""

import json
import logging

from voice_typer.server._lazy_import import lazy_module

log = logging.getLogger(__name__)

# Lazy proxy: ``templates`` imports this module, so a direct import would be circular.
_tmpl = lazy_module("voice_typer.server.templates")


class TemplateTransferMixin:
    """Export/import the template list as JSON text.

    Host contract (provided by ``TemplateManager``): ``_templates``,
    ``_lock``, ``_rebuild_indexes()``, ``_save()``.
    """

    def export_json(self) -> str:
        """Export templates as a JSON string.

        snapshot ``_templates`` under the lock before
        serializing so a concurrent CRUD mutation can't produce a
        half-serialized JSON (e.g. ``json.dumps`` observing a list
        mid-``pop``).
        """
        with self._lock:
            snapshot = list(self._templates)
        return json.dumps({"templates": snapshot}, indent=2, ensure_ascii=False)
