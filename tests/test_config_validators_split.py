"""W1-SA6: regression tests for the ``config_validators`` package split."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

import pytest
import voice_typer.server.config_validators as cv
from voice_typer.server.config_validators import (
    IPC_CONFIG_ALLOWLIST,
    allowlist as _al,
    entry_points as _ep,
    validate_config,
    validate_config_update,
)
from voice_typer.server.gguf_model_registry import LEGACY_REPO_ID_KEYS as _LEGACY_IDS


def _legacy_id(key: str) -> str:
    """Old repo ids live in the one migration map; never duplicate them here."""
    return next(repo for repo, mapped in _LEGACY_IDS.items() if mapped == key)


# see AGENTS.md §6.3 / CONTRIBUTING.md §6.3 (SEC-002).
_PRE_SPLIT_ALLOWLIST_KEYS: frozenset[str] = frozenset(
    {
        "ai_enhancement_enabled",
        "asr_backend",
        "audio_preset",
        "audio_quality_warnings",
        "auto_capitalize",
        "auto_punctuate",
        "auto_punctuation",
        "autostart",
        "beam_size",
        "best_of",
        "whisper_beam_size",
        "bubble_behavior",
        "bubble_click_to_toggle",
        "bubble_draggable",
        "bubble_mic_button",
        "bubble_position",
        "bubble_scale",
        "bubble_show_on_startup",
        "bubble_show_recording_timer",
        "bubble_x",
        "bubble_y",
        "clipboard_restore_delay_ms",
        "clipboard_history_exclude",
        "clipboard_save_restore",
        "cloud_api_key",
        "cloud_api_url",
        "cloud_deepgram_consent",
        "cloud_gemini_consent",
        "cloud_groq_consent",
        "cloud_model",
        "cloud_openai_consent",
        "condition_on_previous_text",
        "crash_recovery_enabled",
        "custom_theme",
        "deepgram_api_key",
        "device",
        "esc_cancel_enabled",
        "fast_startup",
        "fix_grammar_basics",
        "groq_api_key",
        "history_enabled",
        "history_max_entries",
        "history_retention_count",
        "history_retention_days",
        "hotkey",
        "huggingface_consent",
        "incremental_translation_enabled",
        "language",
        "llm_api_key",
        "llm_api_url",
        "llm_model",
        "llm_polish",
        "llm_polish_consent",
        "llm_preset",
        "log_transcriptions",
        "linux_window_buttons",
        "max_recording_time_seconds",
        "media_url_consent",
        "microphone",
        "model_idle_unload_minutes",
        "model_size",
        "noise_filter_compressor",
        "noise_filter_compressor_attack_ms",
        "noise_filter_compressor_output_gain_db",
        "noise_filter_compressor_ratio",
        "noise_filter_compressor_release_ms",
        "noise_filter_compressor_threshold_db",
        "noise_filter_eq",
        "noise_filter_eq_high_db",
        "noise_filter_eq_low_db",
        "noise_filter_eq_mid_db",
        "noise_filter_gate",
        "noise_filter_gate_attack_ms",
        "noise_filter_gate_adaptive",
        "noise_filter_gate_close_threshold_db",
        "noise_filter_gate_hold_ms",
        "noise_filter_gate_open_threshold_db",
        "noise_filter_gate_release_ms",
        "noise_filter_highpass",
        "noise_filter_highpass_cutoff_hz",
        "noise_filter_limiter",
        "noise_filter_limiter_ceiling_db",
        "noise_filter_limiter_release_ms",
        "noise_filter_notch",
        "noise_filter_notch_frequency_hz",
        "noise_suppression_method",
        "onboarding_completed",
        "openai_api_key",
        "paste_on_stop",
        "pre_roll_buffer_seconds",
        "recording_channels",
        "recording_mode",
        "repaste_hotkey",
        "show_notifications",
        "silence_warning_seconds",
        "sound_feedback_enabled",
        "stop_on_silence_seconds",
        "streaming_chunk_seconds",
        "streaming_left_overlap_seconds",
        "streaming_min_first_chunk_seconds",
        "streaming_right_guard_seconds",
        "streaming_silence_threshold",
        "streaming_step_seconds",
        "templates_enabled",
        "test_duration_seconds",
        "text_cleanup_enabled",
        "text_size",
        "theme_mode",
        "theme_preset",
        "translation_enabled",
        "translation_glossary",
        "translation_gpu_enabled",
        "translation_model",
        "translation_model_path",
        "translation_runtime_path",
        "translation_target_language",
        "trusted_extra_hosts",
        "use_silero_vad",
        "vad_auto_calibrate",
        "vad_filter_enabled",
        "vad_silence_threshold",
        "vad_speech_threshold",
        "vocabulary_auto_apply_threshold",
        "vocabulary_auto_confidence_threshold",
        "vocabulary_automation_enabled",
        "vocabulary_enabled",
        "voice_biometric_consent",
        "volume_duck_enabled",
        "volume_duck_fade_ms",
        "volume_duck_level",
        "volume_duck_smart_poll_interval_ms",
        "warn_password_paste",
        "waveform_bubble",
        # Added 2026-10-04 (Plugins page). Slug-validated; "" = local model.
        "active_plugin",
        # Shared plugin settings (2026-11-21): canonical in the main
        # config.json, bool-validated, no secret and no endpoint. They
        # replace the removed per-plugin settings write command.
        "plugin_visible",
        "plugin_notify",
        # Added by a separate in-flight change (hallucination filter).
        "hallucination_filter_mode",
        # Added 2026-10-07 (one-shot screenshot beta flags; bool-validated).
        "screenshot_beta_enabled",
        "screenshot_consent",
        # Added 2026-10-11 (Gemini cloud-ASR provider). Reviewed: mirrors
        "gemini_api_key",
        # Added 2026-10-12 (cloud ASR promoted to a first-class backend).
        # Reviewed: `cloud_provider` names which provider the `"cloud"`
        # backend talks to. Enum-validated against the four provider keys
        # plus "" (the schema default = no provider selected), NOT a secret
        # (`_VALIDATOR_API_KEY` deliberately does not apply), and it grants no
        # new egress: the endpoint still comes from the server-side
        # `cloud._defaults._PROVIDER_DEFAULTS` table, so a renderer cannot
        # point a stored key at an arbitrary host.
        "cloud_provider",
        # Added 2026-10-16 (Microphone page "Save as preset"). List-validated
        # by `_make_custom_presets_validator`; a preset is a bounded bag of
        # the SAME filter fields already allowlisted individually, so it
        # grants no new capability.
        "custom_presets",
        # Added 2026-10-16 (which saved preset is active). Optional slug,
        # `None` = no preset; `_make_optional_str_validator(max_len=64)`.
        "active_custom_preset",
        # Added 2026-10-16 (Listen Live preview-tap volume, S1). Float
        # clamped to [0.0, 1.0]; controls ONLY the renderer's monitor gain
        # node — the capture gain and the level meter are untouched, so it
        # cannot move the mic or the speakers.
        "live_listen_level",
        # Added 2026-10-16 (mic guard master toggle, S5). Bool-validated;
        # gates the watcher that keeps the OS capture knob at 100%. The
        # write it performs is always to the fixed 100% target, never to a
        # renderer-supplied value, so the toggle cannot be used as a
        # general device-write primitive.
        "mic_guard_enabled",
        # Added 2026-11-02 (provider layer, WP1/WP2). Reviewed per key group
        # below in TestAllowlistSnapshot.test_allowlist_size_unchanged.
        "asr_provider",
        "asr_model_id",
        "asr_provider_consent",
        "asr_provider_fallback",
        "llm_provider",
        "llm_model_id",
        "llm_provider_consent",
        "llm_provider_fallback",
        "tts_provider",
        "tts_model_id",
        "tts_voice_id",
        "tts_provider_consent",
        "tts_provider_fallback",
        "tts_enabled",
        "tts_engine",
        "tts_voice",
        "tts_language",
        "tts_api_url",
        "custom_tts_api_key",
        "ollama_base_url",
        "ollama_api_key",
        "lmstudio_base_url",
        "lmstudio_api_key",
        "openrouter_base_url",
        "openrouter_api_key",
        "local_onnx_model_dir",
        "local_onnx_model_id",
        # Added 2026-11-03 (voice conversation, Chat page). `chat_history_turns`
        # is an int clamped to 1..32 — it only shortens the replay window the
        # manager builds, so it cannot change a model, an endpoint or a
        # credential. `chat_system_prompt` is a plain text string capped at
        # 2000 chars; it is prepended to the LLM messages as a `system` role
        # and never interpreted as a URL, header, path or shell fragment.
        # Neither key can redirect an endpoint or leak a secret.
        "chat_history_turns",
        "chat_system_prompt",
        # Added 2026-11-13 (owner unlock for the hidden Plugins surface).
        # Bool-validated. It reveals the renderer's Plugins page only: the
        # backend still requires a selected plugin, a usable workspace and
        # the plugin's own PLUGINS_ENABLED marker before a plugin may run,
        # and the flag carries no secret and addresses no device/endpoint.
        "developer_mode",
    }
)


class TestDevModelConfigRejection:
    """SEC-002: frozen builds cannot select a dev-only or empty model."""

    def test_frozen_rejects_dev_empty_and_unknown_model_sizes(self) -> None:
        monkeypatch = pytest.MonkeyPatch()
        try:
            monkeypatch.setattr(_al, "_is_frozen", lambda: True)
            for value in ("tiny", "", _legacy_id("tiny"), "not-a-model"):
                validated, errors = validate_config_update({"model_size": value})
                assert validated == {}, value
                assert any("not available in this build" in error for error in errors), value
            validated, errors = validate_config_update({"model_size": "large-v3-turbo"})
            assert validated == {"model_size": "large-v3-turbo"}
            assert errors == []
        finally:
            monkeypatch.undo()


class TestAllowlistSnapshot:
    """SEC-002 byte-for-byte parity for ``IPC_CONFIG_ALLOWLIST``."""

    def test_allowlist_size_unchanged(self) -> None:
        """The allowlist must still contain exactly 175 keys."""
        assert len(IPC_CONFIG_ALLOWLIST) == 175, (
            f"IPC_CONFIG_ALLOWLIST size drifted: expected 175, got {len(IPC_CONFIG_ALLOWLIST)}. "
            "SEC-002 contract (AGENTS.md §6.3), adding/removing keys is a "
            "security-sensitive change that must be reviewed explicitly. "
            "Latest growth 174 → 175 (2026-12-04): `incremental_translation_enabled`, "
            "the opt-in switch for the hidden background translator (ADR-0021 / "
            "C-TRANS-1). It is bool-validated, defaults OFF, reaches no device, "
            "endpoint or secret, and only gates local translation work before "
            "the stop boundary. "
            "Prior shrink 176 → 174 (2026-11-27): `translation_warm_on_record` "
            "and `translation_idle_unload_seconds` were removed with the "
            "translator-specific warm/idle system they drove. Residency now "
            "comes from the shared model lifecycle; old config.json keys are "
            "dropped on load. Neither key addressed a device, endpoint or secret. "
            "Prior growth 172 → 174 (2026-11-21): `plugin_visible` and "
            "`plugin_notify`, the two shared settings for the unified plugin "
            "system. Both are bool-validated and carry no secret, endpoint or "
            "path; they replace the removed `set_plugin_setting` IPC command so "
            "all plugin configuration lives in the canonical app config. "
            "Prior shrink 173 → 172 (2026-11-20): `tray_left_click_action` was "
            "removed with the setting itself — left-click always opens the app "
            "on every OS. The enum carried no secret and addressed no device or endpoint. "
            "Prior shrink 174 → 173 (2026-11-20): `streaming_transcription` was "
            "removed with the setting itself — streaming is fixed ON on every "
            "platform (only the developer VOICE_TYPER_STREAMING=0 kill-switch "
            "remains). The bool carried no secret and addressed no device or endpoint. "
            "Prior growth 167 → 174 (2026-11-19): seven `translation_*` keys "
            "for ADR-0021 Stage B. They reach only a loopback llama-server and "
            "local file paths; the default leaves translation OFF, and the "
            "model/target enums reject unknown IDs. "
            "Latest growth 166 → 167 (2026-11-18): `clipboard_history_exclude`, "
            "a bool that only selects whether the dictated text is tagged as "
            "excluded from the OS clipboard history (Win+V). It reaches no "
            "device, endpoint or secret, and the default keeps dictations OUT "
            "of the history — the user must opt in to have them recorded. "
            "Latest shrink 167 → 166 (2026-11-16): `sound_volume` was removed "
            "with the setting itself — the recording cues are fixed at 30% "
            "because a loud cue leaks into the microphone and makes volume "
            "ducking treat it as background playback. The key had no consumer "
            "left, so nothing addressable or secret left the allowlist. "
            "Latest growth 166 → 167 (2026-11-13): `developer_mode`, a "
            "bool-validated owner unlock for the hidden internal Plugins "
            "surface. It cannot run a plugin by itself — the backend also "
            "needs a selected plugin, a usable workspace and the plugin's "
            "PLUGINS_ENABLED marker — carries no secret, and addresses no "
            "device or endpoint. "
            "Latest shrink 168 → 166 (2026-11-06): `unsafe_paste_on_unknown_focus` "
            "and `warn_elevated_paste` were removed; neither had a runtime "
            "consumer (unknown focus already pastes, and elevated targets are "
            "hard-blocked by `clipboard/safety.py`), so both switches were dead. "
            "Latest growth 166 → 168 (2026-11-03, voice conversation): "
            "`chat_history_turns` (int, clamped 1..32 — bounds the replay "
            "window only) and `chat_system_prompt` (str, ≤2000 chars — plain "
            "text prepended as a `system` message). Neither can redirect an "
            "endpoint (no URL field, no provider field) and neither can leak "
            "a secret (the prompt is user-authored text sent to the provider "
            "the user already selected; it is never read back into a "
            "credential field, and SEC-003 redaction still applies to logs). "
            "Latest growth 165 → 166: `tts_enabled`, a bool that only skips "
            "startup warm-up (it cannot start, stop or address a device; the "
            "engine it gates must already be installed and selected). "
            "Latest reviewed growth: 139 → 165, the provider layer "
            "(WP1/WP2). Three groups. (1) Per-domain selection: "
            "`asr_provider`/`asr_model_id`, `llm_provider`/`llm_model_id`, "
            "`tts_provider`/`tts_model_id`/`tts_voice_id` are enum- and "
            "length-capped-string validated (`_provider_id_validator`, "
            "`_VALIDATOR_LLM_MODEL`), so a renderer can name a registered "
            "provider or a bounded model id but cannot inject a URL, a "
            "header, or a path. (2) Consent + fallback per domain: the three "
            "`*_provider_consent` flags are bool-validated and only ever "
            "GATE egress that `cross_field` already gates; the three "
            "`*_provider_fallback` values are enum ('off' or 'local'), so "
            "they cannot create a remote→remote chain. (3) Endpoint/key "
            "material for the new providers: `ollama_base_url`, "
            "`lmstudio_base_url`, `openrouter_base_url`, `tts_api_url` all go "
            "through `_VALIDATOR_API_URL` (scheme + host allowlist, no "
            "userinfo, no fragment), and `ollama_api_key`, "
            "`lmstudio_api_key`, `openrouter_api_key`, `custom_tts_api_key` "
            "through `_VALIDATOR_API_KEY` (non-empty bounded token, never "
            "logged). `local_onnx_model_dir` is a path-validated model "
            "directory (no execution, read-only load); `local_onnx_model_id` "
            "is a slug. `tts_engine`/`tts_voice`/`tts_language` were already "
            "Config fields with server-side validators and are allowlisted "
            "now so the Speech block can write them through `set_config` "
            "instead of a bespoke command. None of the 26 can redirect an "
            "existing key to an arbitrary host or carry a secret out: the "
            "key fields are write-only outbound (SEC-003 redaction) and the "
            "URL fields are checked against the same host policy as "
            "`llm_api_url`. "
            "Prior 137 → 139 growth: `live_listen_level` + "
            "`mic_guard_enabled` (Listen Live preview-tap volume, float "
            "clamped [0,1], and the mic-guard master toggle, bool; neither "
            "can address the capture device or the speakers with a "
            "renderer-supplied value). "
            "Prior 135 → 137 growth (unpinned by this test until now): "
            "`custom_presets` + `active_custom_preset` (Microphone page "
            "saved presets; list- and slug-validated). "
            "Prior 134 → 135 growth: `cloud_provider` (cloud ASR "
            "became a first-class `asr_backend` value, so the renderer needs "
            "to say WHICH provider is active; enum-validated, not a secret, "
            "and it cannot redirect the endpoint). "
            "Prior 132 → 134 growth: `gemini_api_key` + "
            "`cloud_gemini_consent` (Gemini cloud-ASR provider; the key uses "
            "the same `_VALIDATOR_API_KEY` as the openai/groq/deepgram keys and "
            "the consent flag the same `_bool_validator` as the other "
            "`cloud_*_consent` flags; `credential_store._schema` maps provider "
            "'gemini' to this field and `cross_field._CLOUD_CONSENT_FIELD_NAMES` "
            "covers the flag). "
            "Prior 130 → 132 growth: `screenshot_beta_enabled` + "
            "`screenshot_consent` (one-shot screenshot beta flags; bool-validated). "
            "Prior 129 → 130 growth: `active_plugin` "
            "(Plugins page activation switch; slug-validated, empty = local model). "
            "Prior 128 → 129 growth: `hallucination_filter_mode` (separate in-flight change)."
        )

    def test_allowlist_keys_match_frozen_snapshot(self) -> None:
        """pre-split snapshot. Any addition/removal is a SECURITY"""
        actual = frozenset(IPC_CONFIG_ALLOWLIST.keys())
        missing = _PRE_SPLIT_ALLOWLIST_KEYS - actual
        extra = actual - _PRE_SPLIT_ALLOWLIST_KEYS
        assert not missing, (
            f"IPC_CONFIG_ALLOWLIST is missing keys present in the pre-split snapshot: {sorted(missing)}. "
            "SEC-002 allowlist shrunk during the split, non-negotiable regression."
        )
        assert not extra, (
            f"IPC_CONFIG_ALLOWLIST has extra keys not present in the pre-split snapshot: {sorted(extra)}. "
            "SEC-002 allowlist grew during the split, must be reviewed explicitly."
        )

    def test_allowlist_is_same_object_as_submodule(self) -> None:
        """The package-level ``IPC_CONFIG_ALLOWLIST`` must be the SAME"""
        assert cv.IPC_CONFIG_ALLOWLIST is _al.IPC_CONFIG_ALLOWLIST, (
            "cv.IPC_CONFIG_ALLOWLIST must be the same object as "
            "config_validators.allowlist.IPC_CONFIG_ALLOWLIST, the "
            "package shim must re-export, not copy."
        )

    def test_validators_are_same_object_as_submodule(self) -> None:
        """allowlist must be the SAME object the new ``allowlist``"""
        for cv_name in (
            "_VALIDATOR_HOTKEY",
            "_VALIDATOR_LANGUAGE",
            "_VALIDATOR_API_KEY",
            "_VALIDATOR_API_URL",
            "_VALIDATOR_LLM_API_URL",
            "_VALIDATOR_LLM_MODEL",
            "_VALIDATOR_REPASTE_HOTKEY",
            "_VALIDATOR_MICROPHONE",
            "_VALIDATOR_PUSH_TO_TALK_HOTKEY",
            "_VALIDATOR_CLOUD_MODEL",
            "_VALIDATOR_TRUSTED_HOSTS",
        ):
            assert getattr(cv, cv_name) is getattr(_al, cv_name), (
                f"cv.{cv_name} must be the same object as allowlist.{cv_name}, "
                "the package shim must re-export, not copy."
            )

    def test_constants_are_same_object_as_submodule(self) -> None:
        """Every supporting constant re-exported through the package"""
        for cv_name in (
            "ALLOWED_USER_MODELS",
            "NOISE_SUPPRESSION_METHODS",
            "MAX_RECORDING_TIME_SECONDS_DEFAULT",
            "MAX_RECORDING_TIME_SECONDS_MIN",
            "MAX_RECORDING_TIME_SECONDS_MAX",
            "STREAMING_LEFT_OVERLAP_SECONDS_MIN",
            "STREAMING_RIGHT_GUARD_SECONDS_MIN",
        ):
            assert getattr(cv, cv_name) is getattr(_al, cv_name), (
                f"cv.{cv_name} must be the same object as allowlist.{cv_name}, "
                "the package shim must re-export, not copy."
            )


class TestReExportShim:
    """``__init__.py`` is now a re-export shim, every name in"""

    def test_all_symbols_resolve(self) -> None:
        """the package namespace. The pre-split monolith defined these"""
        missing = [name for name in cv.__all__ if not hasattr(cv, name)]
        assert not missing, (
            f"cv.__all__ lists symbols that are NOT re-exported by the shim: {missing}. "
            "Existing callers cannot import them, backward-compat regression."
        )

    def test_sys_alias_preserved(self) -> None:
        """``tests/test_hotkey_validation.py`` mutate"""
        import sys

        assert cv._sys is sys, (
            "cv._sys must be the sys module, tests in "
            "tests/test_hotkey_validation.py mutate cv._sys.platform to "
            "fake the OS for the reserved-hotkey denylist."
        )

    def test_log_attribute_present(self) -> None:
        """``logging.getLogger(\"voice_typer.server.config_validators\")``"""
        import logging

        assert isinstance(cv.log, logging.Logger), "cv.log must be a logging.Logger (re-exported from entry_points)."
        assert cv.log.name == "voice_typer.server.config_validators", (
            f"cv.log.name must be 'voice_typer.server.config_validators', got {cv.log.name!r}"
        )


class TestEntryPointIdentity:
    """SAME function objects the new ``entry_points`` submodule defines."""

    def test_validate_config_is_entry_points_function(self) -> None:
        assert cv.validate_config is _ep.validate_config
        assert validate_config is _ep.validate_config

    def test_validate_config_update_is_entry_points_function(self) -> None:
        assert cv.validate_config_update is _ep.validate_config_update
        assert validate_config_update is _ep.validate_config_update

    def test_entry_point_module_path(self) -> None:
        assert validate_config.__module__ == "voice_typer.server.config_validators.entry_points"
        assert validate_config_update.__module__ == "voice_typer.server.config_validators.entry_points"


class TestMonkeyPatchSurface:
    """The entry-point functions must look up the cross-field helpers"""

    def test_validate_config_sees_patched_cross_field_helper(self) -> None:
        """A patch on the package-level"""
        cfg = SimpleNamespace(
            hotkey="<caps_lock>",
            repaste_hotkey="<f6>",
        )
        captured: dict = {}

        def _capture(field_values):
            captured["field_values"] = field_values
            return ["PATCHED-CROSS-FIELD-ERROR"]

        with patch(
            "voice_typer.server.config_validators._check_cross_field_hotkey_conflicts",
            side_effect=_capture,
        ):
            errors = validate_config(cfg)

        assert "field_values" in captured, (
            "_check_cross_field_hotkey_conflicts was not invoked via the "
            "package namespace, the entry-point function is binding the "
            "helper at module load time (lazy-import pattern is broken)."
        )
        assert "PATCHED-CROSS-FIELD-ERROR" in errors, (
            "The patched cross-field helper's return value did not propagate "
            "through validate_config, the entry-point function is bypassing "
            "the package-namespace lookup."
        )

    def test_validate_config_update_sees_patched_cross_field_helper(self) -> None:
        """Same monkeypatch surface for ``validate_config_update``."""
        captured: dict = {}

        def _capture(field_values):
            captured["field_values"] = field_values
            return ["PATCHED-CROSS-FIELD-ERROR"]

        with patch(
            "voice_typer.server.config_validators._check_cross_field_hotkey_conflicts",
            side_effect=_capture,
        ):
            _validated, errors = validate_config_update({"hotkey": "<caps_lock>"})

        assert "field_values" in captured, (
            "_check_cross_field_hotkey_conflicts was not invoked via the "
            "package namespace in validate_config_update, lazy-import "
            "pattern is broken."
        )
        assert "PATCHED-CROSS-FIELD-ERROR" in errors, (
            "The patched cross-field helper's return value did not propagate "
            "through validate_config_update, the entry-point function is "
            "bypassing the package-namespace lookup."
        )

    def test_validate_config_sees_patched_cloud_helper(self) -> None:
        """The cloud/LLM consistency check helper must also be patched"""
        captured: dict = {}

        def _capture(cloud_values):
            captured["cloud_values"] = cloud_values
            return ["PATCHED-CLOUD-ERROR"]

        with patch(
            "voice_typer.server.config_validators._check_cross_field_cloud_config",
            side_effect=_capture,
        ):
            errors = validate_config(SimpleNamespace())

        assert "cloud_values" in captured, (
            "_check_cross_field_cloud_config was not invoked via the package "
            "namespace in validate_config, lazy-import pattern is broken."
        )
        assert "PATCHED-CLOUD-ERROR" in errors


class TestSplitCompleteness:
    """two entry-point functions may remain in ``__init__.py``."""

    def test_init_py_is_shim_only(self) -> None:
        """``__init__.py`` must NOT contain the ``IPC_CONFIG_ALLOWLIST``"""
        from pathlib import Path

        init_path = Path(cv.__file__) if hasattr(cv, "__file__") and cv.__file__ else None
        assert init_path is not None and init_path.exists(), (
            "voice_typer.server.config_validators must be a real package with a discoverable __init__.py path."
        )
        source = init_path.read_text(encoding="utf-8")
        # The allowlist body is the long dict literal whose first entry
        assert '"hotkey": (str, _VALIDATOR_HOTKEY)' not in source, (
            "IPC_CONFIG_ALLOWLIST dict body still present in __init__.py, "
            "the split is incomplete (E15 debt removal). Move the body to "
            "voice_typer/server/config_validators/allowlist.py and replace "
            "with a re-export."
        )
        # Likewise the ``def validate_config_update`` body must NOT
        assert "def validate_config_update(" not in source, (
            "validate_config_update function body still present in __init__.py, "
            "the split is incomplete (E15 debt removal). Move the body to "
            "voice_typer/server/config_validators/entry_points.py and "
            "replace with a re-export."
        )
        assert "def validate_config(" not in source, (
            "validate_config function body still present in __init__.py, "
            "the split is incomplete (E15 debt removal). Move the body to "
            "voice_typer/server/config_validators/entry_points.py and "
            "replace with a re-export."
        )

    def test_no_circular_import(self) -> None:
        """Importing the package must succeed without raising"""
        import importlib

        # Both new submodules must be importable on their own (no
        al_fresh = importlib.import_module("voice_typer.server.config_validators.allowlist")
        ep_fresh = importlib.import_module("voice_typer.server.config_validators.entry_points")
        assert al_fresh is _al
        assert ep_fresh is _ep
        # And the package-level re-exports still point at the same
        assert cv.IPC_CONFIG_ALLOWLIST is _al.IPC_CONFIG_ALLOWLIST
        assert cv.validate_config is _ep.validate_config
        assert cv.validate_config_update is _ep.validate_config_update

    @pytest.mark.parametrize(
        "submodule",
        ["allowlist", "entry_points"],
    )
    def test_submodule_importable_directly(self, submodule: str) -> None:
        """Callers can import the new submodules directly:"""
        import importlib

        mod = importlib.import_module(f"voice_typer.server.config_validators.{submodule}")
        assert mod is not None
