"""Model deletion, stale-selection recovery, and local archive import."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

from voice_typer.server._secrets import redact_secret, redact_url
from voice_typer.server.i18n import t as _t
from voice_typer.server.model_registry import NO_MODEL_SIZE, ModelMetadata
from voice_typer.server.service._helpers import _find_symlink_in_tree

log = logging.getLogger(__name__)


class DeleteImportMixin:
    if TYPE_CHECKING:
        # Methods provided by StatusMixin at runtime in the assembled
        # ModelMixin (mixin.py).
        def _compute_model_status(self) -> dict[str, object]: ...

        def _invalidate_model_status_cache(self) -> None: ...

    def _invalidate_tray_model_cache(self, context: str) -> None:
        """Best-effort tray-submenu cache invalidation shared by delete/import."""
        try:
            from voice_typer.server.tray_models import (
                invalidate_model_availability_cache,
            )

            invalidate_model_availability_cache()
        except Exception:
            log.debug(
                "[SERVICE] %s: invalidate_model_availability_cache failed",
                context,
                exc_info=True,
            )

    def delete_model(self, model_name: str) -> dict[str, object]:
        """Delete a downloaded model from the HuggingFace cache.

        Returns ``{"success": bool, "message": str}``.
        """
        import shutil

        from voice_typer.server.config import _config_dir
        from voice_typer.server.model_availability import snapshot_search_dirs
        from voice_typer.server.model_registry import get_model_metadata
        from voice_typer.server.translation.catalogue import TRANSLATION_MODEL_ID

        if model_name == TRANSLATION_MODEL_ID:
            return self._delete_translation_model()

        # Resolve repo_id from MODEL_REGISTRY so all registered
        meta = get_model_metadata(model_name)
        if meta is None or meta.backend not in ("whisper", "distil-whisper", "parakeet", "qwen"):
            log.warning("[SERVICE] delete_model: unknown model '%s'", model_name)
            return {
                "success": False,
                "reason": "unknown_model",
                "message": _t("notify.model.delete.unknown_model", model=model_name),
            }
        repo_id = meta.repo_id

        # Compute whether ``model_name`` is the configured active model.
        current_backend = getattr(self._app.config, "asr_backend", "whisper")
        current_model = getattr(self._app.config, "model_size", "tiny")
        # Whisper and distil-whisper share one loader, so either name counts.
        _whisper_family = ("whisper", "distil-whisper")
        backend_matches = current_backend == meta.backend or (
            current_backend in _whisper_family and meta.backend in _whisper_family
        )
        is_active = model_name == current_model and backend_matches

        model_dirs = [d for d in snapshot_search_dirs(_config_dir(), repo_id) if d.exists()]
        if not model_dirs:
            # The model is NOT on disk. If it's ALSO the configured active
            if is_active:
                return self._clear_stale_active_model(model_name)
            log.info(
                "[SERVICE] delete_model: '%s' is not downloaded, nothing to delete",
                model_name,
            )
            return {
                "success": False,
                "reason": "not_downloaded",
                "message": _t("notify.model.delete.not_downloaded", model=model_name),
            }

        # IN-USE GUARD: a deferred flip leaves config naming the NEW model
        # while the OLD engine is still loaded and serving the in-flight
        # dictation. Deleting that old model by plain rmtree would hit the
        # mmap lock (or silently unlink under a live engine); deleting the
        # pending target would break the deferred load still owed.
        refusal = self._delete_in_use_refusal(model_name, meta.backend, current_model)
        if refusal is not None:
            return refusal

        # ACTIVE-DELETE: the configured model CAN be deleted. Unload the
        if is_active:
            return self._delete_active_model(model_name, repo_id, model_dirs[0], current_backend)

        try:
            for model_dir in model_dirs:
                shutil.rmtree(model_dir)
            log.info(
                "[SERVICE] Model '%s' deleted (repo=%s)",
                model_name,
                repo_id,
            )
            # Invalidate the tray models submenu cache so the next
            self._invalidate_tray_model_cache("delete_model")
            # On-disk model state changed, force the next status recompute.
            self._invalidate_model_status_cache()
            # Success: omit ``message`` so the renderer falls back to
            return {
                "success": True,
                "reason": "deleted",
            }
        except Exception as exc:
            log.warning("[SERVICE] delete_model failed: %s", exc)
            return {"success": False, "message": redact_secret(redact_url(str(exc)))}

    def _delete_translation_model(self) -> dict[str, object]:
        """Remove the translator GGUF from the HF cache, never a dev override."""
        import shutil

        from voice_typer.server.translation.catalogue import INDEX_TRANSLATE_Q4
        from voice_typer.server.translation.paths import hub_search_dirs

        dirs = [d for d in hub_search_dirs(INDEX_TRANSLATE_Q4) if d.is_dir()]
        if not dirs:
            return {
                "success": False,
                "reason": "not_downloaded",
                "message": _t("notify.model.delete.not_downloaded", model=INDEX_TRANSLATE_Q4.label),
            }
        try:
            from voice_typer.server.translation.service import shutdown as stop_translation

            stop_translation()
        except Exception:
            log.debug("[SERVICE] translation runtime stop before delete failed", exc_info=True)
        try:
            for directory in dirs:
                shutil.rmtree(directory)
        except Exception as exc:
            log.warning("[SERVICE] translation model delete failed: %s", exc)
            return {"success": False, "message": redact_secret(redact_url(str(exc)))}
        self._invalidate_model_status_cache()
        self._invalidate_tray_model_cache("delete_translation_model")
        log.info("[SERVICE] Translation model '%s' deleted", INDEX_TRANSLATE_Q4.label)
        return {"success": True, "reason": "deleted"}

    def _clear_stale_active_model(self, model_name: str) -> dict[str, object]:
        """Clear a stale active-model selection whose files are missing from disk."""
        updates, replacement = self._reassign_selection_away_from(model_name, context="stale")
        if updates:
            if updates.get("model_size") == NO_MODEL_SIZE:
                message = _t(
                    "notify.model.delete.stale_cleared_no_model",
                    model=model_name,
                )
                reason = "stale_cleared_no_model"
            else:
                message = _t(
                    "notify.model.delete.stale_cleared_switched",
                    model=model_name,
                    replacement=updates["model_size"],
                )
                reason = "stale_cleared_switched"
        else:
            message = _t(
                "notify.model.delete.stale_nothing_to_delete",
                model=model_name,
            )
            reason = "stale_nothing_to_delete"
        log.info("[SERVICE] delete_model: %s", message)
        result: dict[str, object] = {"success": True, "reason": reason}
        if updates:
            # The selection actually changed: surface the localized notice
            # once via the renderer's existing success-snack path.
            result["message"] = message
        return result

    def _reassign_selection_away_from(
        self, exclude_name: str, context: str
    ) -> tuple[dict[str, str], ModelMetadata | None]:
        """Move the active selection off ``exclude_name`` (shared core)."""
        updates: dict[str, str] = {}
        # Deliberate choice: switch to an installed production model when one
        # exists; otherwise clear the selection into the no-model state.
        replacement = self._pick_downloaded_fallback_model(exclude_name)
        if replacement is not None:
            # ``_pick_downloaded_fallback_model`` never returns a distil
            if replacement.backend == "whisper":
                updates = {"asr_backend": "whisper", "model_size": replacement.name}
            else:
                updates = {"asr_backend": replacement.backend, "model_size": replacement.name}
        else:
            # NO downloaded model exists to fall back to, enter the
            updates = {"model_size": NO_MODEL_SIZE}
        try:
            # canonical config-mutation path (SEC-002 allowlisted keys,
            self._config_applier.apply_config(updates)
            if replacement is not None:
                log.info(
                    "[SERVICE] delete_model: %s model '%s' cleared, switched to '%s'",
                    context,
                    exclude_name,
                    replacement.name,
                )
            else:
                log.info(
                    "[SERVICE] delete_model: %s model '%s' cleared, "
                    "no other model is downloaded, entering 'no model selected' state",
                    context,
                    exclude_name,
                )
        except Exception as exc:
            # Best-effort: ``apply_config`` rolls the in-memory config
            log.warning(
                "[SERVICE] delete_model: cleared %s selection for '%s' but failed to persist config %s: %s",
                context,
                exclude_name,
                updates,
                exc,
            )
            updates = {}
        if updates:
            try:
                from voice_typer.server import event_bus

                event_bus.publish({"type": "config_changed", "data": updates})
            except Exception:
                log.debug("[SERVICE] delete_model: config_changed push failed", exc_info=True)
        self._invalidate_model_status_cache()
        if updates.get("model_size") == NO_MODEL_SIZE:
            # Landing in the genuine no-model state with no engine
            try:
                from voice_typer.server.i18n import t as _t
                from voice_typer.server.tray_types import AppState as _AppState

                self._app.tray.set_state(
                    _AppState.ERROR,
                    _t("state.model_manager.no_model_selected"),
                )
            except Exception:
                log.debug(
                    "[SERVICE] delete_model: no-model tray update failed (non-fatal)",
                    exc_info=True,
                )
        return updates, replacement

    def _dictation_in_flight(self) -> bool:
        """Recorder live, or the app busy event clear (dictation running)."""
        recorder = getattr(self._app, "recorder", None)
        busy_event = getattr(self._app, "_busy_event", None)
        in_flight = getattr(recorder, "recording", False) is True
        if not in_flight and busy_event is not None:
            try:
                in_flight = not bool(busy_event.is_set())
            except Exception:
                in_flight = False
        return in_flight

    @staticmethod
    def _backend_family_matches(left: str, right: str) -> bool:
        if left == right:
            return True
        family = ("whisper", "distil-whisper")
        return left in family and right in family

    def _delete_in_use_refusal(
        self, model_name: str, target_backend: str, current_model: str
    ) -> dict[str, object] | None:
        """Refuse deleting a model still in use after a deferred flip.

        Standalone checks (no serving-engine capture needed): the pending
        change target itself, a loaded registry backend for the target's
        backend family, or the registry-active backend — each while a
        dictation (or the deferred flip it caused) is engaged. Strict
        type reads keep mock-shaped models/registries from matching.
        """
        models = getattr(self._app, "models", None)
        if models is None:
            return None
        pending_model = getattr(models, "_pending_model_change", None)
        pending_model = pending_model if isinstance(pending_model, str) and pending_model else None
        pending_backend = getattr(models, "_pending_backend_change", None)
        pending_backend = pending_backend if isinstance(pending_backend, str) and pending_backend else None

        def _refuse() -> dict[str, object]:
            log.info(
                "[SERVICE] delete_model: refusing delete of '%s' while dictation is in flight",
                model_name,
            )
            return {
                "success": False,
                "reason": "dictation_in_flight",
                "message": _t("notify.model.delete.active_refused_recording"),
            }

        if pending_model is not None and pending_model == model_name:
            return _refuse()
        if pending_backend is not None and pending_backend == target_backend and model_name == current_model:
            return _refuse()
        if not self._dictation_in_flight() and pending_model is None and pending_backend is None:
            return None

        registry = getattr(models, "_registry", None) or getattr(models, "registry", None)
        if registry is None:
            return None
        names = getattr(registry, "available_backends", None)
        if callable(names):
            names = names()
        if isinstance(names, (list, tuple, set)):
            get_backend = getattr(registry, "get", None)
            for name in names:
                if not isinstance(name, str) or not self._backend_family_matches(name, target_backend):
                    continue
                backend = get_backend(name) if callable(get_backend) else None
                if backend is not None and getattr(backend, "is_loaded", False) is True:
                    return _refuse()
        active_name = getattr(registry, "active_name", None)
        if isinstance(active_name, str) and active_name and self._backend_family_matches(active_name, target_backend):
            return _refuse()
        return None

    def _delete_active_model(self, model_name: str, repo_id: str, model_dir, current_backend: str) -> dict[str, object]:
        """Delete the CONFIGURED model (ACTIVE-DELETE)."""
        import shutil

        if self._dictation_in_flight():
            log.info(
                "[SERVICE] delete_model: refusing active delete of '%s' while dictation is in flight",
                model_name,
            )
            return {
                "success": False,
                "reason": "dictation_in_flight",
                "message": _t("notify.model.delete.active_refused_recording"),
            }
        try:
            self._app.models.unload_backend_for_delete(current_backend)
        except Exception as exc:
            log.warning(
                "[SERVICE] delete_model: unload of active '%s' failed: %s",
                model_name,
                exc,
            )
            return {
                "success": False,
                "reason": "unload_failed",
                "message": _t("notify.model.delete.unload_failed", model=model_name),
            }
        updates, replacement = self._reassign_selection_away_from(model_name, context="active-delete")
        try:
            from voice_typer.server.config import _config_dir
            from voice_typer.server.model_availability import snapshot_search_dirs

            for model_dir in snapshot_search_dirs(_config_dir(), repo_id):
                if model_dir.exists():
                    shutil.rmtree(model_dir)
            log.info(
                "[SERVICE] Model '%s' deleted (repo=%s)",
                model_name,
                repo_id,
            )
            self._invalidate_tray_model_cache("delete_model")
            self._invalidate_model_status_cache()
            if updates:
                if updates.get("model_size") == NO_MODEL_SIZE:
                    message = f"Deleted model '{model_name}', no model selected. Pick a model on the Models page."
                    reason = "deleted_no_model"
                else:
                    message = f"Deleted model '{model_name}', switched to '{updates['model_size']}'."
                    reason = "deleted_switched"
            else:
                # Selection switch did not persist (logged above), the
                message = f"Deleted model '{model_name}'."
                reason = "deleted"
            log.info("[SERVICE] delete_model: %s", message)
            # Success: omit ``message`` so the renderer falls back to
            return {"success": True, "reason": reason}
        except Exception as exc:
            log.warning("[SERVICE] delete_model failed: %s", exc)
            return {"success": False, "message": redact_secret(redact_url(str(exc)))}

    def _pick_downloaded_fallback_model(self, exclude_name: str) -> ModelMetadata | None:
        """Return metadata for the first downloaded model other than ``exclude_name``."""
        from voice_typer.server.model_registry import MODEL_REGISTRY

        status = self._compute_model_status()
        for name, meta in MODEL_REGISTRY.items():
            if name == exclude_name or meta.backend == "distil-whisper":
                continue
            entry = status.get(name)
            if isinstance(entry, dict) and bool(entry.get("downloaded")):
                return meta
        return None

    @staticmethod
    def _has_gguf_snapshot(model_dir: str, model_key: str) -> bool:
        """Only a registered GGUF snapshot is an importable model cache."""
        from voice_typer.server.gguf_model_registry import resolve_gguf_spec

        try:
            spec = resolve_gguf_spec(model_key)
        except KeyError:
            return False
        snapshots = Path(model_dir) / "snapshots"
        try:
            return any((snapshot / spec.filename).is_file() for snapshot in snapshots.iterdir() if snapshot.is_dir())
        except OSError:
            return False

    def import_model(self, dir_path: str) -> dict:
        """Scan a directory for HuggingFace model cache folders and import

        Returns:
        """
        import os
        import shutil

        from voice_typer.server.model_availability import shared_hub_dir
        from voice_typer.server.model_registry import MODEL_REGISTRY

        cache_dir = shared_hub_dir()
        cache_dir.mkdir(parents=True, exist_ok=True)

        found_models: list[str] = []
        imported_models: list[str] = []
        errors: list[dict] = []

        # Build a reverse mapping: ``models--Org--RepoName`` → model name
        dir_to_model: dict[str, str] = {}
        for model_name, meta in MODEL_REGISTRY.items():
            expected = f"models--{meta.repo_id.replace('/', '--')}"
            dir_to_model[expected] = model_name

        # Collect candidate model-cache dirs (selected dir + one level deep).
        candidates: list[tuple[str, str]] = []  # (full_path, dir_name)

        # Check if the selected directory itself is a model cache dir
        base_name = os.path.basename(dir_path)
        if base_name in dir_to_model and self._has_gguf_snapshot(dir_path, dir_to_model[base_name]):
            candidates.append((dir_path, base_name))

        # Scan one level deep for model cache subdirectories
        try:
            for entry in os.listdir(dir_path):
                entry_path = os.path.join(dir_path, entry)
                if (
                    os.path.isdir(entry_path)
                    and entry in dir_to_model
                    and self._has_gguf_snapshot(entry_path, dir_to_model[entry])
                ):
                    candidates.append((entry_path, entry))
        except PermissionError:
            return {
                "success": False,
                "imported": [],
                "found": [],
                "errors": [{"model": "", "error": f"Permission denied reading {dir_path}"}],
            }

        # Import each candidate
        for src_path, dir_name in candidates:
            model_name = dir_to_model[dir_name]
            found_models.append(model_name)
            dest = cache_dir / dir_name
            try:
                # refuse to import a model cache that contains
                symlink = _find_symlink_in_tree(src_path)
                if symlink is not None:
                    log.warning(
                        "[SERVICE] import_model: refusing to import %s, "
                        "symlink detected at %s (symlinks are not allowed "
                        "in imported model cache dirs)",
                        model_name,
                        symlink,
                    )
                    errors.append(
                        {
                            "model": model_name,
                            "error": (
                                f"Refusing to import model containing a symlink "
                                f"({symlink}). Symlinks are not permitted in "
                                f"imported model cache directories."
                            ),
                        }
                    )
                    continue
                if dest.exists():
                    shutil.rmtree(dest)
                # symlinks=False as defense-in-depth.  The explicit
                shutil.copytree(src_path, dest, symlinks=False)
                imported_models.append(model_name)
            except Exception as exc:
                # redact str(exc) before appending to per-model
                redacted = redact_secret(redact_url(str(exc)))
                log.warning(
                    "[SERVICE] import_model: per-model import failed for '%s': %s",
                    model_name,
                    redacted,
                )
                errors.append({"model": model_name, "error": redacted})

        # Invalidate the tray models cache so the next right-click
        if imported_models:
            self._invalidate_tray_model_cache("import_model")

        if imported_models:
            log.info(
                "[SERVICE] Model import: %d found, %d imported, %d errors",
                len(found_models),
                len(imported_models),
                len(errors),
            )
        elif found_models:
            log.warning(
                "[SERVICE] Model import: %d found, 0 imported, %d errors, all imports failed",
                len(found_models),
                len(errors),
            )

        return {
            "success": True,
            "imported": imported_models,
            "found": found_models,
            "errors": errors,
        }
