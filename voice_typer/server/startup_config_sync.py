"""Startup config reconciliation: autostart sync, model reset, onboarding reset.

Split out of ``voice_typer.server.startup_tasks`` (one concern per file);
the facade re-exports every name so existing ``startup_tasks.X`` call
sites and monkeypatch seams keep resolving.
"""

from __future__ import annotations

import logging

from voice_typer.server.providers import AppProtocol

# Logger name stays the facade module's so log routing is unchanged.
log = logging.getLogger("voice_typer.server.startup_tasks")


def sync_autostart(app: AppProtocol) -> dict:
    """Ensure ``config.autostart`` matches the actual platform autostart state.

    returns a result dict ``{"registered": bool, "error": str | None}``
        so the caller (``ConfigApplier.apply_config_side_effects``) can
        propagate the autostart status to the ``set_config`` IPC response.
        The renderer reads ``autostart_status.registered`` /
        ``autostart_status.error`` to surface "Autostart registration
        failed: <reason>" instead of silently failing.

        The dict shape matches :func:`voice_typer.server.server_platform
        .enable_autostart_ex` so the renderer can use the same field names
        whether the status came from a config-change sync or a direct
        ``enable_autostart`` IPC call.

        Note: this function still calls the bool-returning
        ``autostart.enable_autostart`` / ``autostart.disable_autostart``
        (not the rich ``enable_autostart_ex``) so existing tests that
        monkeypatch ``voice_typer.server.server_platform.autostart.enable_autostart``
        continue to take
        effect. The error string is therefore only populated when the
        bool function raises (defensive, the production ``enable_autostart``
        catches exceptions internally and returns False, so ``error`` will
        typically be ``None`` even on failure). A future refactor that
        routes through ``enable_autostart_ex`` directly will populate
        ``error`` with the real failure reason.
    """
    # Import the autostart facade module at call time so tests that
    from voice_typer.server.server_platform import autostart as _autostart

    # One-time per-install cleanup of legacy autostart entries
    try:
        from voice_typer.server.config import _config_dir as _cfg_dir
        from voice_typer.server.server_platform import sweep_legacy_autostart_entries

        _sweep = sweep_legacy_autostart_entries(_cfg_dir())
        if _sweep.get("swept"):
            _removed = _sweep.get("removed", {})
            _total = sum(len(v) for v in _removed.values())
            if _total:
                log.info(
                    "[AUTOSTART] Legacy autostart sweep removed %s duplicate entrys: %s",
                    _total,
                    _removed,
                )
    except Exception:
        log.debug("[AUTOSTART] Legacy autostart sweep failed", exc_info=True)

    # (a): track the post-sync ACTUAL OS-level autostart state so the
    result: dict = {"registered": False, "error": None, "actual_post_sync": False}
    try:
        actual = _autostart.is_autostart_enabled()
        if app.config.autostart and not actual:
            log.info("[CONFIG] Config says autostart=true but it is disabled -- enabling")
            registered = _autostart.enable_autostart()
            # capture the post-enable state. enable_autostart()
            result = {
                "registered": bool(registered),
                "error": None,
                "actual_post_sync": bool(registered),
            }
            log.info(
                "[CONFIG] Autostart sync: enable attempted, registered=%s, post_sync_state=%s",
                result["registered"],
                result["actual_post_sync"],
            )
        elif not app.config.autostart and actual:
            log.info("[CONFIG] Config says autostart=false but it is enabled -- disabling")
            removed = _autostart.disable_autostart()
            # ``registered`` in the result dict reflects "is the
            result = {
                "registered": bool(removed),
                "error": None,
                "actual_post_sync": not bool(removed),
            }
            log.info(
                "[CONFIG] Autostart sync: disable attempted, removed=%s, post_sync_state=%s",
                result["registered"],
                result["actual_post_sync"],
            )
        else:
            # Already in sync, report the current state.
            result = {
                "registered": bool(actual),
                "error": None,
                "actual_post_sync": bool(actual),
            }
            log.info(
                "[CONFIG] Autostart already in sync (config=%s, os=%s)",
                bool(app.config.autostart),
                bool(actual),
            )
    except Exception as e:
        log.warning("[CONFIG] Autostart sync failed: %s", e)
        # (a): on failure we don't know the post-sync OS state, leave
        result = {"registered": False, "error": str(e), "actual_post_sync": False}
    return result


def reconcile_configured_model(app: AppProtocol) -> bool:
    """Clear ``config.model_size`` when the configured ASR model isn't on disk."""
    from voice_typer.server.model_registry import NO_MODEL_SIZE
    from voice_typer.server.tray_models import is_active_model_downloaded

    config = app.config
    # "No model selected" already, nothing to do.
    if getattr(config, "model_size", None) == NO_MODEL_SIZE:
        return False
    backend = getattr(config, "asr_backend", "whisper") or "whisper"
    # Cloud backends have no local model to install, don't touch.
    if backend in ("cloud", "openai", "groq", "deepgram", "gemini", "custom"):
        return False
    # Model IS on disk, nothing to do.
    if is_active_model_downloaded(config):
        return False
    # Configured model is definitively absent, clear it.
    config.model_size = NO_MODEL_SIZE
    try:
        ok = config.save()
    except Exception as e:
        log.warning("[MODEL] failed to persist reconciled model_size: %s", e)
        return False
    if not ok:
        log.warning("[MODEL] failed to persist reconciled model_size (save returned False)")
        return False
    log.info(
        "[MODEL] configured %s model is not installed, cleared model_size to 'no model selected' (NO_MODEL_SIZE)",
        backend,
    )
    return True
