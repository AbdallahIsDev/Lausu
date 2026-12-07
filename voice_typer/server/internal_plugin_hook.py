"""Internal-plugin STT seam. Gated behind the owner's developer mode.

Single gated seam: ``install(app)`` wraps the product dictation entry
points (toggle / stop / cancel) so the plugin selected in ``config``
reuses the product hotkey, bubble, sound cues, clipboard and history
paths. Every call falls through to the original product method unless
``internal_plugin_hook.plugins_enabled(app)`` is true (selected plugin +
``config.developer_mode`` + a usable workspace + PLUGINS_ENABLED marker),
so an install nobody unlocked behaves exactly as before.

The selection is resolved on EVERY press, not at install time: the Plugins
UI writes ``active_plugin`` through ``set_config`` and the very next
hotkey uses it, with no restart. The wrappers are only installed when the
developer-only plugin surface is enabled at all
(``internal_surface_enabled``): the owner unlocks it with the in-app key
sequence, and the flag is persisted. The renderer hides the page while the
flag is off, but this module is the boundary that decides - a UI that
forgot to hide cannot make a plugin run.

Why instance-level wrapping: the hotkey backends capture bound methods
at registration time, so patching after ``HotkeyDispatcher.__init__``
(the wiring-only call site in ``app.py``) intercepts every later press,
including remaps, PTT release, ESC cancel and tray/API calls.

Which plugin runs is ``config.active_plugin``; an id with no entry in
``PLUGIN_MODULES`` selects nothing and the local model stays in charge.
"""

from __future__ import annotations

import logging
import os
import threading
from typing import Any

log = logging.getLogger("voice_typer.server.internal_plugin_hook")

ENV_FLAG = "VOICE_TYPER_INTERNAL_PLUGINS"

# Plugin id (as declared in plugin.json) -> the module that owns its session.
# Adding a plugin means adding a manifest directory AND one line here; an
# unknown id deliberately resolves to nothing so the gate fails closed.
PLUGIN_MODULES = {
    "google_stt": "tools.internal_plugins.google_stt.plugin",
    "anthropic_stt": "tools.internal_plugins.anthropic_stt.plugin",
    "chatgpt_stt": "tools.internal_plugins.chatgpt_stt.plugin",
}


def requested_plugin_id(app: Any | None = None) -> str:
    """The plugin the user selected in the Plugins page ("" = local model).

    Read from the running app's config; with no app (a CLI probe, a test)
    the answer is "" so the local model stays in charge.
    """
    config = getattr(app, "config", None)
    return str(getattr(config, "active_plugin", "") or "")


def _developer_mode_on(config: Any | None) -> bool:
    # `is True`, not truthiness: a mock/partial config must fail CLOSED, and a
    # MagicMock attribute is truthy without ever being the persisted boolean.
    return os.environ.get(ENV_FLAG) == "1" or getattr(config, "developer_mode", False) is True


def internal_surface_enabled(config: Any | None = None) -> bool:
    """Whether this install may show the Plugins UI at all.

    This is the VISIBILITY gate, and it is deliberately independent of
    ``active_plugin``: the UI has to be reachable in order to turn a plugin
    on in the first place.

    The discriminator is the owner's ``developer_mode`` flag (persisted, set
    by the in-app key sequence) together with a usable workspace. A packaged
    install ships the plugin source but keeps the flag off until the owner
    unlocks it, so every end user sees the product with no Plugins surface.
    ``VOICE_TYPER_INTERNAL_PLUGINS=1`` stays as a developer escape hatch for
    exercising the surface without the flag.
    """
    if not _developer_mode_on(config):
        return False
    from voice_typer.server.plugins import plugins_dir

    return plugins_dir() is not None


def plugins_enabled(app: Any | None = None) -> bool:
    """Whether a plugin should own dictation right now.

    Fail-closed at every step: no selected plugin means the local model, an
    unknown id has no module, an un-unlocked (or workspace-less) install
    never reaches the import, and the plugin's own gate (PLUGINS_ENABLED
    marker in the workspace) has the final say so that marker stays the
    single switch for "the daemon side is allowed to run".

    The VISIBILITY gate is reused here on purpose. It used to require
    ``VOICE_TYPER_INTERNAL_PLUGINS=1`` on top of everything else, and nothing
    in the repo ever set that variable — so a developer could switch a plugin
    to Active in the UI and still get the local model on every hotkey press.
    Developer mode plus the plugin's own marker are the deliberate opt-ins.
    """
    if requested_plugin_id(app) == "":
        return False
    if not internal_surface_enabled(getattr(app, "config", None)):
        return False
    plugin = _plugin(app)
    return bool(plugin is not None and plugin.plugins_enabled())


def _plugin_for(plugin_id: str) -> Any | None:
    module_path = PLUGIN_MODULES.get(plugin_id)
    if module_path is None:
        return None
    try:
        import importlib
        import sys

        from voice_typer.server.plugins.workspace import plugin_import_root

        # The dotted path is rooted at <root>/tools/internal_plugins, which is
        # the checkout in a dev run and the seeded per-user copy in a packaged
        # one. Both put the SAME module names on sys.path, so a plugin never
        # needs to know which shape it runs in.
        root = plugin_import_root()
        if root is not None:
            entry = str(root)
            if entry not in sys.path:
                sys.path.insert(0, entry)
        return importlib.import_module(module_path)
    except Exception:
        log.warning("[PLUGIN] import failed for %s", plugin_id, exc_info=True)
        return None


def _plugin(app: Any | None = None) -> Any | None:
    return _plugin_for(requested_plugin_id(app))


def _selected_session(app: Any) -> Any | None:
    """The session belonging to the CURRENT selection, or None for local STT."""
    if not plugins_enabled(app):
        return None
    plugin = _plugin(app)
    if plugin is None:
        return None
    return plugin.attach(app)


def _shutdown_plugin_daemon(plugin_id: str) -> None:
    """Best-effort: close the plugin we just switched away from.

    Both plugins drive the SAME Chrome profile, so leaving the old browser
    open would make the next start fail as ``profile-busy``. A plugin without
    the hook (or an already-dead daemon) is not an error.
    """
    plugin = _plugin_for(plugin_id)
    shutdown = getattr(plugin, "shutdown_daemon", None)
    if not callable(shutdown):
        return
    try:
        shutdown()
    except Exception:
        log.debug("[PLUGIN] %s daemon shutdown failed", plugin_id, exc_info=True)


def _session_owns_cycle(session: Any) -> bool:
    """True when ``session`` owns an in-flight cycle (starting or live).

    Strict bool reads: a mock/fake attribute is truthy without ever being
    a live recording, so only real bools (or the strict ``is True`` private
    flags the gate reads) count.
    """
    if session is None:
        return False
    owns = getattr(session, "owns_cycle", None)
    if callable(owns):
        owns = owns()
    if isinstance(owns, bool):
        return owns
    active = getattr(session, "active", None)
    if callable(active):
        active = active()
    if isinstance(active, bool):
        return active
    return getattr(session, "_active", False) is True or getattr(session, "_starting", False) is True


def _tray_state_value(app: Any) -> str:
    state = getattr(getattr(app, "tray", None), "_state", None)
    value = getattr(state, "value", state)
    return value if isinstance(value, str) else ""


def _local_in_flight(app: Any) -> bool:
    """A local cycle is recording or transcribing (mirror of the gate).

    Tray ``loading``/``starting`` are excluded: startup LOADING is a model
    load, not a recording, and must not defer a selection (or notify).
    A local start in flight still reads via ``recorder.recording`` once
    the mic opens, and the gate ignores presses during it either way.
    """
    recorder = getattr(app, "recorder", None)
    if getattr(recorder, "recording", False) is True:
        return True
    return _tray_state_value(app) in ("recording", "transcribing")


def _cycle_in_flight(app: Any) -> bool:
    return _session_owns_cycle(getattr(app, "_internal_plugin_active_session", None)) or _local_in_flight(app)


def _notify_plugin(app: Any, key: str) -> None:
    tray = getattr(app, "tray", None)
    notify = getattr(tray, "notify", None)
    if not callable(notify):
        return
    try:
        from voice_typer.server.branding import APP_NAME
        from voice_typer.server.i18n import t

        notify(APP_NAME, t(key))
    except Exception:
        log.debug("[PLUGIN] engine-change notice failed", exc_info=True)


def _switch_away(app: Any, session: Any, next_id: str) -> None:
    """Abandon whatever the previous selection was doing, without pasting."""
    previous_id = str(getattr(app, "_internal_plugin_active_id", "") or "")
    if session is not None and session.active:
        # Silent loss of a live recording is never acceptable: say so.
        _notify_plugin(app, "notify.internal_plugin.recording_cancelled")
        session.cancel()
    if previous_id and previous_id != next_id:
        _shutdown_plugin_daemon(previous_id)


def plugin_display_name_for(config: Any | None) -> str:
    """Plugin name for a bare ``Config`` (no app needed).

    Used by ``get_config`` and the tray, both of which only hold the config.
    Returns "" when the local model owns dictation, so every caller keeps
    showing the model name in that case.
    """
    plugin_id = str(getattr(config, "active_plugin", "") or "")
    if not plugin_id or not internal_surface_enabled(config):
        return ""
    plugin = _plugin_for(plugin_id)
    if plugin is None or not plugin.plugins_enabled():
        return ""
    return str(getattr(plugin, "DISPLAY_NAME", "") or "")


_DISPLAY_NAMES_BY_MODEL_LABEL: dict[str, str] | None = None


def _plugin_display_names() -> dict[str, str]:
    """Build the label map once per process from the real plugin modules."""
    global _DISPLAY_NAMES_BY_MODEL_LABEL
    if _DISPLAY_NAMES_BY_MODEL_LABEL is None:
        try:
            mapping: dict[str, str] = {}
            for plugin_id in PLUGIN_MODULES:
                plugin = _plugin_for(plugin_id)
                if plugin is None:
                    continue
                label = str(getattr(plugin, "MODEL_LABEL", None) or getattr(plugin, "_MODEL_LABEL", "") or "")
                name = str(getattr(plugin, "DISPLAY_NAME", "") or "")
                if label and name:
                    mapping[label] = name
            _DISPLAY_NAMES_BY_MODEL_LABEL = mapping
        except Exception:
            log.debug("[PLUGIN] display-name map build failed", exc_info=True)
            _DISPLAY_NAMES_BY_MODEL_LABEL = {}
    return _DISPLAY_NAMES_BY_MODEL_LABEL


def plugin_display_name_for_model_label(model_label: object) -> str:
    """Display name for a stored history ``model`` label ("" = no plugin).

    History rows keep the plugin's model label (e.g. ``chatgpt-web``), while
    the sidebar shows ``DISPLAY_NAME`` (``ChatGPT STT``). Resolve through the
    same plugin modules so old rows and a renamed plugin cannot drift. Never
    raises: a probe failure falls back to the renderer's formatter.
    """
    try:
        label = str(model_label or "")
        return _plugin_display_names().get(label, "") if label else ""
    except Exception:
        log.debug("[PLUGIN] display-name lookup failed", exc_info=True)
        return ""


def plugin_display_name(app: Any | None = None) -> str:
    """Name of the plugin that owns dictation ("" = the local model does).

    The sidebar caption and the tray menu show this instead of the local
    model name while a plugin is selected: the model is not what is
    transcribing. Warm-up paths also read it: a non-empty answer means the
    local engine serves no hotkey, so nothing should load it. Never raises —
    a probe failure answers "" so the local path keeps its usual behaviour.
    """
    try:
        if not plugins_enabled(app):
            return ""
        plugin = _plugin(app)
        return str(getattr(plugin, "DISPLAY_NAME", "") or "") if plugin is not None else ""
    except Exception:
        log.debug("[PLUGIN] dictation-owner probe failed", exc_info=True)
        return ""


def reconcile_status(app: Any) -> bool:
    """Make the tray status agree with the engine that actually serves dictation.

    ``LOADING`` is raised once by startup and normally cleared by the local
    model loader. When a plugin or cloud provider owns dictation that loader
    never runs, so the stale loading state would otherwise survive forever.
    The provider decision is shared with startup and the record-start hook.
    """
    tray = getattr(app, "tray", None)
    setter = getattr(tray, "set_state", None)
    if not callable(setter):
        return False
    try:
        from voice_typer.server.dictation_provider import for_app
        from voice_typer.server.i18n import t as _t
        from voice_typer.server.tray_types import AppState

        provider = for_app(app)
        if provider.kind == "plugin":
            setter(AppState.IDLE, _t("state.plugin_serves_dictation", name=provider.name))
            return True
        if provider.kind in ("cloud", "remote"):
            setter(AppState.IDLE, _t("state.ready"))
            return True
        if provider.kind == "none":
            # No engine is a real, actionable error state — same as startup.
            setter(AppState.ERROR, _t("state.model_manager.no_model_selected"))
            return True
    except Exception:
        log.debug("[PLUGIN] status reconcile failed", exc_info=True)
    return False


def _apply_selection(app: Any, plugin_id: str, *, shutdown_empty: bool = False) -> bool:
    """Apply a plugin selection now. Caller guarantees no cycle in flight."""
    app._internal_plugin_pending_selection = None
    previous = str(getattr(app, "_internal_plugin_selected_id", "") or "")
    if previous == plugin_id:
        reconcile_status(app)
        return False
    app._internal_plugin_selected_id = plugin_id
    if previous:
        _deactivate_plugin(previous, shutdown=shutdown_empty and not plugin_id)
        # An inactive ref to the previous plugin is stale once its
        # selection is gone; drop it now instead of on the next press.
        if str(getattr(app, "_internal_plugin_active_id", "") or "") == previous and not _session_owns_cycle(
            getattr(app, "_internal_plugin_active_session", None)
        ):
            app._internal_plugin_active_session = None
            app._internal_plugin_active_id = ""
    result = _activate_plugin(plugin_id, app) if plugin_id else True
    reconcile_status(app)
    return result


def _apply_pending_plugin_selection(app: Any) -> bool:
    """Apply a selection deferred during a recording, at an idle boundary.

    Mirrors the model manager's pending-change pattern: the next user
    press after the cycle ended is the boundary, so no cycle-end callback
    from the plugin session is needed.
    """
    pending = getattr(app, "_internal_plugin_pending_selection", None)
    if not (isinstance(pending, tuple) and len(pending) == 2):
        return False
    plugin_id, shutdown_empty = pending
    if _cycle_in_flight(app):
        return False
    if requested_plugin_id(app) != plugin_id:
        # Config moved on without us (flipped back): drop the stale deferral.
        app._internal_plugin_pending_selection = None
        return False
    log.info("[PLUGIN] applying deferred selection %r", plugin_id or "local")
    return _apply_selection(app, str(plugin_id), shutdown_empty=bool(shutdown_empty))


def sync_selection(app: Any, *, shutdown_empty: bool = False) -> bool:
    """Bring the selected plugin's browser up, or tear the old one down.

    Called when ``active_plugin`` changes and once at startup. A plugin
    switch keeps the shared daemon up (no reconnect cost); leaving plugins
    for a LOCAL model shuts it down, because no plugin needs it any more.

    A selection change made while a dictation cycle is in flight (local
    recording, or a plugin recording under the previous selection) is
    DEFERRED, never applied over the live cycle: deactivating the old
    plugin here would cancel its recording and discard the audio. The
    pending selection applies at the next idle press.
    """
    if not internal_surface_enabled(getattr(app, "config", None)):
        return False
    plugin_id = requested_plugin_id(app)
    previous = str(getattr(app, "_internal_plugin_selected_id", "") or "")
    if previous == plugin_id:
        if getattr(app, "_internal_plugin_pending_selection", None) is not None:
            app._internal_plugin_pending_selection = None
        reconcile_status(app)
        return False
    if _cycle_in_flight(app):
        pending = (plugin_id, bool(shutdown_empty))
        if getattr(app, "_internal_plugin_pending_selection", None) != pending:
            app._internal_plugin_pending_selection = pending
            log.info(
                "[PLUGIN] selection change to %r deferred until the current recording ends",
                plugin_id or "local",
            )
            _notify_plugin(app, "notify.internal_plugin.selection_deferred")
        return False
    return _apply_selection(app, plugin_id, shutdown_empty=shutdown_empty)


def _activate_plugin(plugin_id: str, app: Any) -> bool:
    plugin = _plugin_for(plugin_id)
    activate = getattr(plugin, "activate", None) if plugin is not None else None
    if not callable(activate):
        return False
    try:
        return bool(activate(app))
    except Exception:
        log.warning("[PLUGIN] %s activation failed", plugin_id, exc_info=True)
        return False


def _deactivate_plugin(plugin_id: str, *, shutdown: bool = False) -> None:
    """Stop the plugin we just switched away from.

    A switch keeps the shared daemon alive; only surface teardown shuts it
    down. Restarting it per switch cost ~3 s of extension reconnect.
    """
    plugin = _plugin_for(plugin_id)
    if plugin is None:
        if shutdown:
            _shutdown_plugin_daemon(plugin_id)
        return
    fn = getattr(plugin, "deactivate", None)
    if callable(fn):
        try:
            fn()
        except Exception:
            log.debug("[PLUGIN] %s deactivate failed", plugin_id, exc_info=True)
    if shutdown:
        _shutdown_plugin_daemon(plugin_id)


def teardown(app: Any) -> bool:
    """Close the developer surface: stop the active cycle and its plugin.

    The dictation wrappers stay wrapped (they fall through to the product on
    every press while the gate is closed), so this only has to abandon the
    in-flight session and shut the plugin we were using down.
    """
    session = getattr(app, "_internal_plugin_active_session", None)
    if session is not None:
        if _session_owns_cycle(session):
            _notify_plugin(app, "notify.internal_plugin.recording_cancelled")
        try:
            session.cancel()
        except Exception:
            log.debug("[PLUGIN] cancel on teardown failed", exc_info=True)
    app._internal_plugin_active_session = None
    app._internal_plugin_active_id = ""
    app._internal_plugin_pending_selection = None
    selected = str(getattr(app, "_internal_plugin_selected_id", "") or "")
    app._internal_plugin_selected_id = ""
    if selected:
        _deactivate_plugin(selected, shutdown=True)
    return True


def install(app: Any) -> bool:
    """Wrap the product dictation entry points when the surface is enabled."""
    config = getattr(app, "config", None)
    if _developer_mode_on(config):
        # Unlock-time work, never a normal launch: a packaged install gets
        # its writable workspace here (cheap no-op once seeded), so the
        # owner can switch a plugin on without restarting the app.
        from voice_typer.server.plugins.workspace import ensure_developer_workspace

        ensure_developer_workspace()
    if not internal_surface_enabled(config):
        return False
    # Canonical config wins at startup: project the shared values into the
    # plugin daemons before any browser is launched. Idempotent on every
    # install() call (including an unlock).
    from voice_typer.server.plugins import shared_settings

    shared_settings.sync_all(config)
    if getattr(app, "_internal_plugin_wrapped", False):
        # Already wrapped: a second pass would nest the wrappers and handle
        # one key press twice.
        return False
    orig_toggle = app.toggle_dictation
    orig_stop = app._stop_dictation
    orig_cancel = app._cancel_dictation

    def toggle_dictation() -> None:
        from voice_typer.server import dictation_origin
        from voice_typer.server.dictation_gate import decide_toggle

        # C-START-USER-1: no origin, no start. Activation, relaunch recovery,
        # reconnect and the dev driver's stale commands reach this same entry.
        if not dictation_origin.authorize("internal_plugin_hook.toggle_dictation"):
            return
        # A selection deferred during the last recording applies here, at
        # the idle boundary before this press decides anything.
        _apply_pending_plugin_selection(app)
        session = _selected_session(app)
        previous = getattr(app, "_internal_plugin_active_session", None)
        plugin_id = requested_plugin_id(app) if session is not None else ""
        decided: str | None = None

        # Current owner first: a press while a cycle is in flight stops
        # THAT owner, whatever the selection says now. Honouring only
        # "ignore" here stranded a local recording when a plugin was
        # activated mid-cycle (the gate said "stop", the wrapper started
        # the plugin on top of it).
        if _session_owns_cycle(previous):
            owner_session = previous
        elif _session_owns_cycle(session):
            owner_session = session
        else:
            owner_session = None
        if owner_session is not None:
            verdict = decide_toggle(app)
            if verdict.startswith("ignore"):
                return
            if verdict == "stop":
                owner_session.stop()
                return
            decided = verdict  # cycle ended under us: fall through to start
        elif session is not None and _local_in_flight(app):
            # Local owner while a plugin is selected (selection flipped
            # mid-recording): stop the local cycle, never start on top.
            verdict = decide_toggle(app)
            if verdict.startswith("ignore"):
                return
            if verdict == "stop":
                orig_stop()
                return
            decided = verdict

        if session is None:
            # No plugin selected: the local entry decides ONCE. Deciding here
            # as well made the second call inside PRESS_DEBOUNCE_S an
            # ignore-burst, so every local toggle was swallowed (live evidence
            # 2026-11-27 17:56). Release the old owner first if one existed.
            if previous is not None:
                _switch_away(app, previous, "")
                app._internal_plugin_active_session = None
                app._internal_plugin_active_id = ""
            orig_toggle()
            return
        if decided is None:
            verdict = decide_toggle(app)
            if verdict.startswith("ignore"):
                return
            if verdict == "stop":
                # Another owner is recording (started after the checks
                # above): stop it, never start a second recording.
                if owner_session is not None:
                    owner_session.stop()
                else:
                    orig_stop()
                return
        if previous is not None and session is previous:
            session.toggle()
            return
        # Selection changed since the last press: stop the old owner first so
        # two sessions can never run at once.
        if previous is not None:
            _switch_away(app, previous, plugin_id)
        app._internal_plugin_active_session = session
        app._internal_plugin_active_id = plugin_id
        session.toggle()

    def stop_dictation() -> None:
        # Route to the session that OWNS the in-flight cycle, not to the
        # current selection: switching mid-recording must not orphan it.
        session = getattr(app, "_internal_plugin_active_session", None)
        # Push-to-talk releases the key while the browser/daemon handshake may
        # still be running, so "owns the cycle" includes a start in flight --
        # otherwise the release fell through to the local recorder and the
        # platform kept listening forever.
        owns = getattr(session, "owns_cycle", None) if session is not None else None
        if owns is None and session is not None:
            owns = session.active
        if session is not None and owns:
            session.stop()
        else:
            orig_stop()

    def cancel_dictation() -> None:
        session = getattr(app, "_internal_plugin_active_session", None)
        if session is None or not session.cancel():
            orig_cancel()

    app.toggle_dictation = toggle_dictation
    app._stop_dictation = stop_dictation
    app._cancel_dictation = cancel_dictation
    app._internal_plugin_wrapped = True
    try:
        from voice_typer.server.plugin_dev_driver import start_watcher

        app._dev_command_watcher = start_watcher(app)
    except Exception:
        app._dev_command_watcher = None
        log.debug("[PLUGIN] dev command watcher not started", exc_info=True)
    log.info("[PLUGIN] dictation entry points installed; selection resolved per press")
    # A selection made in a previous run must survive the restart: activating
    # a plugin was the user's decision, and the browser should be up without
    # them having to press the hotkey first. Off-thread so a slow Chrome boot
    # never delays startup.
    threading.Thread(
        target=sync_selection,
        args=(app,),
        name="plugin-startup-sync",
        daemon=True,
    ).start()
    return True
