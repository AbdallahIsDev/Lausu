"""IPC command registry — single source of truth for dispatch tables.

- ``_COMMAND_REGISTRY``: ``{command: handler_method}`` for ``IPCServer._dispatch``.
- ``_READONLY_COMMANDS``: pure-read handlers bypass ``_dispatch_lock`` (WS/stdin
  still consult this; not TCP-only).
- ``_INSTANT_CONTROL_COMMANDS``: pause/resume/cancel bypass the lock (single
  atomic flag writes, no I/O).
- ``_SELF_SERIALIZED_COMMANDS``: long-running handlers that bypass the lock
  because they carry their own serialization (service single-flight +
  FIFO queue + per-download cancel events + transfer gate).
- ``_PYTHON_ONLY_COMMANDS``: host-only commands absent from the Rust renderer
  allowlist (``shutdown``, ``tray_click``). ``heartbeat`` / ``relaunch_ack`` are
  also host-dispatched; see ``tests/test_ipc_command_parity.py``.

Parity contract: CONTRIBUTING.md §6.4 — Python registry and Rust
``allowed_commands()`` stay in lockstep. History + pinned counts:
docs/code-notes/ipc.md#command-registry-contracts.
"""

from __future__ import annotations

# Registry history: removed/restored command notes live in

# Pure-read commands: dispatcher bypasses ``_dispatch_lock`` so a long-running
# mutating handler (model download, vocabulary save) cannot block status / list
# polls from another connection. Membership requires that the handler and every
# call it makes is free of shared-state mutation and persistence; the membership
# audit (every ``get_*`` command must be classified here or as a documented
# mutator) lives in ``tests/test_readonly_commands_audit.py``.
_READONLY_COMMANDS: frozenset[str] = frozenset(
    {
        "get_status",
        "get_config",
        "get_model_catalog",
        "heartbeat",
        # Audited pure reads: each delegates to a service getter only.
        "get_defaults",
        "get_history",
        "get_history_count",
        "get_today_stats",
        "get_favorites",
        "get_transcription_text",
        "get_microphones",
        "get_microphone_volume",
        "get_plugins",
        "get_volume_backend_status",
        "get_model_status",
        "get_prewarm_status",
        "get_vocabulary",
        "get_correction_usage",
        "get_templates",
        "get_download_queue",
        "microphone_test_get_level",
        "microphone_test_status",
        "onboarding_is_first_run",
        "onboarding_get_microphones",
        "onboarding_get_model_options",
        "onboarding_get_hotkey_presets",
        "onboarding_check_permissions",
        "screenshot_get_status",
        # TTS engine/pack inventory (Models page rows); filesystem probe only.
        "tts_status",
        # Chat page reattach snapshot (messages/busy/phase read only).
        "chat_state",
        # Provider registry + catalogues: config/cache reads only.
        "provider_list",
        "provider_models",
        # GPU stack snapshot: OS/DLL probes only, no persistence.
        "get_gpu_capability",
        # CLI plan §5.0: the plugin-gate snapshot. Env flag + a plugins_dir()
        # probe + reads of already-computed app state; no write, no load.
        "cli_gate_state",
    }
)

# Instant download-control: also bypass dispatch lock. Mutation is a single
# atomic flag write under the download locks: no network/disk I/O,
# idempotent, never starts a long operation.
_INSTANT_CONTROL_COMMANDS: frozenset[str] = frozenset(
    {
        "pause_model_download",
        "resume_model_download",
        "cancel_model_download",
        # One atomic flag write on the install job's cancel event.
        "cancel_cuda_download",
        # One atomic flag write on the pack transfer's cancel event.
        "cancel_offline_pack_download",
    }
)

# Self-serialized long-running commands: bypass ``_dispatch_lock`` because
# holding it for a multi-GB transfer wedges every later command behind the
# give-up budget (a duplicate/retry ``download_model`` then fails with a
# spurious ``server.busy`` while the real transfer is still running).
# Safety case (NOT instant: this set owns real I/O):
# - ``ModelMixin.download_model`` single-flights gateable transfers: a
#   second concurrent request is enqueued (FIFO) or answered
#   ``download_already_active``, never a second live transfer.
# - Pause/cancel/resume already bypass and act on the same per-download
#   events + transfer gate; they never needed this lock.
# - Queue-drain threads already invoke ``service.download_model`` with no
#   dispatch lock held, so the lock never actually serialized this path.
# Membership requires the handler's own concurrency guards; do NOT add
# commands that rely on the dispatch lock for correctness.
_SELF_SERIALIZED_COMMANDS: frozenset[str] = frozenset(
    {
        "download_model",
        # CudaInstallService single-flights the job: a second start returns the
        # live snapshot instead of opening a second transfer.
        "start_cuda_download",
    }
)

# Host-only commands: registered here, never invoked by the renderer
_PYTHON_ONLY_COMMANDS: frozenset[str] = frozenset({"shutdown", "tray_click", "bubble_host_hidden"})

# The commands a ``role=cli`` connection may call (docs/cli-plan.md §5.0).
#
# Why this table exists at all: the Rust ``allowed_commands()`` set gates the
# RENDERER only - the host's own ``dispatch_inner`` path bypasses it, so a raw
# loopback WebSocket client would reach every handler in the registry. The CLI
# credential is therefore narrowed here, on the server side, in front of
# handler lookup (:meth:`DispatcherMixin._dispatch`).
#
# Membership rule: a command joins this set only when it cannot open a
# microphone, start a dictation cycle (C-START-USER-1), destroy user data, or
# move the app process - and never the plugin gate (§2.1 owner B: no CLI
# command, flag or setting may reveal or hide it). ``toggle_dictation`` is the
# deliberate exclusion that proves the rule: it starts AND stops, so the CLI
# gets ``commit_dictation`` instead, which can only commit a live cycle.
#
# What this table does NOT do: bound the FIELDS a CLI frame may carry. Two of
# the commands below (``set_config``, and the reads ``get_config`` /
# ``get_status`` / ``get_history`` / ...) are wide enough to carry any config key
# or any status field, so they are narrowed separately by
# :mod:`voice_typer.server.ipc.cli_policy` on the same role, in the same place.
# A command-level allowlist alone would let a CLI frame write ``developer_mode``
# straight through ``set_config`` (docs/cli-plan.md §6.5).
#
# These names are NOT in the Rust renderer allowlist; that delta is pinned by
# ``CLI_ONLY_COMMANDS`` in ``tests/test_ipc_command_parity.py`` and
# ``tests/test_security_doc_command_count.py``, and documented in
# ``docs/ipc-reference.md``.
_CLI_ALLOWED_COMMANDS: frozenset[str] = frozenset(
    {
        # app status / dictation status.
        "get_status",
        "cli_gate_state",
        # dictation stop / cancel: commit and force-cancel only, never a toggle.
        "commit_dictation",
        "force_cancel_transcription",
        # translation + settings writes; the key allowlist is enforced here, in
        # cli_policy.narrow_config_update - never only in the CLI process.
        "get_config",
        "set_config",
        "get_defaults",
        # history reads; diff/export are computed CLI-side from these.
        "get_history",
        "get_history_count",
        "get_transcription_text",
        "search_history",
        "get_favorites",
        "cli_retranslate",
        # analytics.
        "get_today_stats",
        "get_correction_usage",
        "get_model_status",
        # dictionary + snippets.
        "get_vocabulary",
        "save_vocabulary",
        "test_vocabulary_correction",
        "get_templates",
        "save_templates",
        # models: catalogue/status reads plus the download job controls.
        "get_model_catalog",
        "get_download_queue",
        "download_model",
        "pause_model_download",
        "resume_model_download",
        "cancel_model_download",
        "import_model",
        "delete_model",
        # text-to-speech.
        "tts_status",
        "tts_prepare",
        "tts_delete",
        "tts_speak",
        "tts_stop",
        # microphone: enumeration + gain read. Select/current are config writes.
        "get_microphones",
        "get_microphone_volume",
        # media ingest jobs.
        "media_transcribe_start",
        "media_transcribe_status",
        "media_transcribe_cancel",
    }
)

# Maps IPC command name → handler method on IPCServer. Count pinned at 115
_COMMAND_REGISTRY: dict[str, str] = {
    "get_status": "_handle_get_status",
    "toggle_dictation": "_handle_toggle_dictation",
    "undo_last": "_handle_undo_last",
    "repaste_last": "_handle_repaste_last",
    "get_config": "_handle_get_config",
    "get_defaults": "_handle_get_defaults",
    "set_config": "_handle_set_config",
    "get_history": "_handle_get_history",
    "get_today_stats": "_handle_get_today_stats",
    "delete_history": "_handle_delete_history",
    "restore_history": "_handle_restore_history",
    "clear_history": "_handle_clear_history",
    "toggle_favorite": "_handle_toggle_favorite",
    "retry_translation": "_handle_retry_translation",
    "get_favorites": "_handle_get_favorites",
    "search_history": "_handle_search_history",
    "get_history_count": "_handle_get_history_count",
    "get_transcription_text": "_handle_get_transcription_text",
    "get_microphones": "_handle_get_microphones",
    # Mic guard (S5): capture-gain read + the explicit [Back to 100%] write.
    # ``get_microphone_volume`` is classified pure-read above; the two
    # writes stay behind ``_dispatch_lock`` (real device I/O).
    "get_microphone_volume": "_handle_get_microphone_volume",
    "set_microphone_volume": "_handle_set_microphone_volume",
    # S1 [Lower to 75%] offer — the only user-pressed speaker-knob write.
    "set_output_volume": "_handle_set_output_volume",
    # Plugins page: installed-plugin discovery (read-only). Shared settings
    # are ordinary app config fields written through `set_config`.
    "get_plugins": "_handle_get_plugins",
    "get_volume_backend_status": "_handle_get_volume_backend_status",
    "get_model_status": "_handle_get_model_status",
    # About-page Cache Status card (worker warm phase; not subprocess spawn).
    "get_prewarm_status": "_handle_get_prewarm_status",
    "open_prewarm_log": "_handle_open_prewarm_log",
    "open_data_folder": "_handle_open_data_folder",
    "open_mic_settings": "_handle_open_mic_settings",
    "run_prewarm": "_handle_run_prewarm",
    "get_vocabulary": "_handle_get_vocabulary",
    "save_vocabulary": "_handle_save_vocabulary",
    "get_correction_usage": "_handle_get_correction_usage",
    "test_vocabulary_correction": "_handle_test_vocabulary_correction",
    "get_templates": "_handle_get_templates",
    "save_templates": "_handle_save_templates",
    "restart_app": "_handle_restart_app",
    "quit_app": "_handle_quit_app",
    # Host cooperative shutdown (service.quit, not app.quit).
    "shutdown": "_handle_shutdown",
    "onboarding_is_first_run": "_handle_onboarding_is_first_run",
    "onboarding_start": "_handle_onboarding_start",
    "onboarding_next_step": "_handle_onboarding_next_step",
    "onboarding_prev_step": "_handle_onboarding_prev_step",
    "onboarding_set_microphone": "_handle_onboarding_set_microphone",
    "onboarding_set_hotkey": "_handle_onboarding_set_hotkey",
    "onboarding_set_model": "_handle_onboarding_set_model",
    "onboarding_set_backend": "_handle_onboarding_set_backend",
    "onboarding_skip": "_handle_onboarding_skip",
    "onboarding_apply": "_handle_onboarding_apply",
    "onboarding_get_microphones": "_handle_onboarding_get_microphones",
    "onboarding_get_model_options": "_handle_onboarding_get_model_options",
    "onboarding_get_hotkey_presets": "_handle_onboarding_get_hotkey_presets",
    "onboarding_check_permissions": "_handle_onboarding_check_permissions",
    "onboarding_reset": "_handle_onboarding_reset",
    "microphone_test_start": "_handle_microphone_test_start",
    "microphone_test_stop": "_handle_microphone_test_stop",
    "microphone_test_read_audio": "_handle_microphone_test_read_audio",
    "microphone_test_cancel": "_handle_microphone_test_cancel",
    "microphone_test_get_level": "_handle_microphone_test_get_level",
    "microphone_test_status": "_handle_microphone_test_status",
    "level_monitor_start": "_handle_level_monitor_start",
    "level_monitor_stop": "_handle_level_monitor_stop",
    # Listen Live through the sidecar chain (frames are ``live_preview_audio``
    # push events; this command only flips the stream).
    "live_preview": "_handle_live_preview",
    "import_model": "_handle_import_model",
    "download_model": "_handle_download_model",
    "cancel_model_download": "_handle_cancel_model_download",
    "pause_model_download": "_handle_pause_model_download",
    "resume_model_download": "_handle_resume_model_download",
    "get_model_catalog": "_handle_get_model_catalog",
    "get_download_queue": "_handle_get_download_queue",
    "delete_model": "_handle_delete_model",
    "set_tray_locale": "_handle_set_tray_locale",
    # macOS Accessibility: reset stale TCC entry + reopen System Settings.
    "reset_macos_accessibility": "_handle_reset_macos_accessibility",
    # macOS Accessibility grant probe (Settings → Troubleshooting); Rust allowlist lockstep.
    "check_accessibility": "_handle_check_accessibility",
    "reset_linux_permissions": "_handle_reset_linux_permissions",
    # Cloud Test Connection probe — network stays out of the renderer path (C-DATA-1).
    "test_cloud_connection": "_handle_test_cloud_connection",
    "add_trusted_endpoint": "_handle_add_trusted_endpoint",
    "set_esc_cancel_paused": "_handle_set_esc_cancel_paused",
    "force_cancel_transcription": "_handle_force_cancel_transcription",
    # Host-alive heartbeat (ADR-0018 watchdog); not renderer-facing.
    "heartbeat": "_handle_heartbeat",
    # PERF-005: host ack so restart_app can wait on an event, not a sleep.
    "relaunch_ack": "_handle_relaunch_ack",
    # Host tray click dispatch; unknown ids → unknown_tray_item.
    "tray_click": "_handle_tray_click",
    # Host reports an out-of-band bubble hide (dismiss / renderer cleanup)
    # so the coordinator can reconcile its mirror with the real window.
    "bubble_host_hidden": "_handle_bubble_host_hidden",
    # Master plan §7.4 offline worker request; push pair is event_bus (not a command).
    "transcribe_offline": "_handle_transcribe_offline",
    "check_offline_pack_update": "_handle_check_offline_pack_update",
    "cancel_offline_pack_download": "_handle_cancel_offline_pack_download",
    # ADR-0023 universal media-to-text (URL ladder + local files implemented;
    # PO token / playlists / live capture remain Phase 2).
    "media_transcribe_start": "_handle_media_transcribe_start",
    "media_transcribe_cancel": "_handle_media_transcribe_cancel",
    "media_transcribe_status": "_handle_media_transcribe_status",
    "screenshot_capture": "_handle_screenshot_capture",
    "screenshot_clear_cycle": "_handle_screenshot_clear_cycle",
    "screenshot_get_status": "_handle_screenshot_get_status",
    "screenshot_set_consent": "_handle_screenshot_set_consent",
    # Local text-to-speech (Audio8 + MagpieTTS) — Models page engine rows.
    "tts_status": "_handle_tts_status",
    "tts_prepare": "_handle_tts_prepare",
    "tts_delete": "_handle_tts_delete",
    "tts_speak": "_handle_tts_speak",
    # Stops the clip the icon-only Test control is playing (no payload).
    "tts_stop": "_handle_tts_stop",
    # Model providers: registry/catalogue reads, key management, and the
    # per-domain (asr / tts / llm) selection write.
    "provider_list": "_handle_provider_list",
    "provider_models": "_handle_provider_models",
    "provider_test": "_handle_provider_test",
    "provider_set_key": "_handle_provider_set_key",
    "provider_clear_key": "_handle_provider_clear_key",
    "provider_set_domain": "_handle_provider_set_domain",
    # Voice conversation (push-to-talk STT → LLM → TTS).
    "chat_listen_start": "_handle_chat_listen_start",
    "chat_listen_stop": "_handle_chat_listen_stop",
    "chat_state": "_handle_chat_state",
    "chat_reset": "_handle_chat_reset",
    # User-level CUDA stack (device switch flow): capability read, install job,
    # its cancel control, and the activation-failure acknowledgement.
    "get_gpu_capability": "_handle_get_gpu_capability",
    "start_cuda_download": "_handle_start_cuda_download",
    "cancel_cuda_download": "_handle_cancel_cuda_download",
    "ack_cuda_activation": "_handle_ack_cuda_activation",
    # CLI plan §5.0 (Phase -1): the app-side half of the `lausu` commands.
    # CLI-only by design - the renderer never calls them, so they stay out of
    # the Rust allowlist and inside ``_CLI_ALLOWED_COMMANDS`` above.
    "cli_gate_state": "_handle_cli_gate_state",
    "commit_dictation": "_handle_commit_dictation",
    "cli_retranslate": "_handle_cli_retranslate",
}


__all__ = [
    "_CLI_ALLOWED_COMMANDS",
    "_COMMAND_REGISTRY",
    "_PYTHON_ONLY_COMMANDS",
    "_READONLY_COMMANDS",
]
