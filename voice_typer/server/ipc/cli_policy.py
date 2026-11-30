"""Per-role FIELD policy for the ``lausu`` credential (docs/cli-plan.md §5.0, §6.5).

The command allowlist in :mod:`voice_typer.server.ipc.registry` decides *which*
handlers a CLI connection may call. This module decides *which data* may travel
in and out of those handlers, because a few allowlisted commands are wide enough
to carry anything: ``set_config`` can write every field in
``IPC_CONFIG_ALLOWLIST``, and ``get_config`` returns every declared config field.

Threat model, three lines:

* the attacker is a **same-user local process** that read ``run/cli-endpoint.json``
  (owner-only DACL / ``0600``) and speaks the WebSocket protocol by hand;
* the exposure is **loopback only** - the credential never leaves the machine and
  the endpoint is per-spawn, so nothing here is a remote attack surface;
* what such a process must NOT get is what the CLI itself is never offered:
  the plugin gate, secrets, provider endpoints and trust decisions. A client-side
  filter would not do, because that client is the thing being bypassed.

Every function here is pure and reads the app's live gate state on each call:
toggling the gate must change what the *next* CLI command sees, so no value here
may be cached (owner B).
"""

from __future__ import annotations

from typing import Any

# --------------------------------------------------------------------------- writes

# §6.5, gate closed: `settings get/set` accepts exactly these seven keys. The
# same list is the SERVER-side write allowlist for role=cli, because the
# client-side filter is bypassable by definition (see the threat model above).
CLI_SETTINGS_WRITABLE_KEYS: frozenset[str] = frozenset(
    {
        "autostart",
        "fast_startup",
        "show_notifications",
        "model_idle_unload_minutes",
        "translation_enabled",
        "translation_target_language",
        "microphone",
    }
)

# §6.5, gate open: the two shared plugin settings join the writable set.
CLI_GATE_OPEN_SETTINGS_KEYS: frozenset[str] = frozenset({"plugin_visible", "plugin_notify"})

# Never writable from a CLI connection in EITHER gate state: the gate itself and
# which plugin owns dictation are the GUI secret sequence's to change (§2.1 B).
CLI_NEVER_WRITABLE_KEYS: frozenset[str] = frozenset({"developer_mode", "active_plugin"})

# --------------------------------------------------------------------------- reads

# Extras a CLI read may return even though the CLI may not write them: the
# current-value half of `models current`, `translation status` and
# `tts current`. A new CLI command that needs another config key adds it here,
# and the guard test below rejects any addition that is a secret, a provider
# endpoint, a trust decision, or a plugin field.
CLI_CONFIG_READ_ONLY_KEYS: frozenset[str] = frozenset(
    {
        "asr_backend",
        "device",
        "language",
        "model_size",
        "translation_model",
        "translation_glossary",
        "translation_gpu_enabled",
        "tts_enabled",
        "tts_engine",
        "tts_voice",
        "tts_language",
    }
)

# Plugin / internal-surface fields a closed gate hides from a CLI read. The
# renderer keeps seeing all of them (this filter is per-role, never global).
CLI_GATE_HIDDEN_FIELDS: frozenset[str] = frozenset(
    {
        "developer_mode",
        "active_plugin",
        "active_plugin_name",
        "internal_plugins_enabled",
        "plugin_visible",
        "plugin_notify",
        # Which runtime really served the audio: while the gate is closed this
        # can name a plugin engine, and §5.10 only exempts stored History labels.
        "loaded_via",
    }
)

# Reads whose response is a config snapshot, so the key filter applies.
_CONFIG_SHAPED_READS: frozenset[str] = frozenset({"get_config", "get_defaults"})

# Reads that can carry a plugin/internal field in a nested or computed value.
# For these the filter is the same deny-by-name drop, applied to the top level
# of `data` and to every dict inside it (history rows, queue entries).
_FILTERED_READS: frozenset[str] = frozenset(
    {
        "get_status",
        "get_model_status",
        "get_download_queue",
        "get_history",
        "get_history_count",
        "search_history",
    }
)

# Anything that is never a legitimate CLI answer, by key name. Matching is on the
# exact name so `model_size` cannot be swallowed by a substring rule.
CLI_NEVER_VISIBLE_KEYS: frozenset[str] = frozenset(
    {
        "keyring_status",
        "trusted_extra_hosts",
        "cloud_api_url",
        "llm_api_url",
        "tts_api_url",
        "openrouter_base_url",
        "ollama_base_url",
        "lmstudio_base_url",
        "local_onnx_model_dir",
        "config_dir",
        "secrets_migrated",
        "last_load_warnings",
        "hotkey",
        "repaste_hotkey",
        "onboarding_completed",
        "asr_provider",
        "tts_provider",
        "asr_provider_consent",
        "tts_provider_consent",
        "asr_provider_fallback",
        "tts_provider_fallback",
        "llm_polish",
        "llm_polish_consent",
        "cloud_provider",
    }
)

# The guard test in tests/cli/test_cli_field_policy.py audits
# CLI_CONFIG_READ_ONLY_KEYS: a key added there must not be a credential, a
# provider endpoint, a trust decision or a plugin field, so the list stays an
# auditable grant rather than an escape hatch.

# Key-name families that are secrets or endpoints by construction. Prefix rules
# are needed here because provider keys are a growing list (`*_api_key`).
# Provider families: every one of them owns a key, a base URL and a consent
# flag in the config schema, and none of that is a CLI setting.
_SECRET_KEY_PREFIXES: tuple[str, ...] = (
    "cloud_",
    "llm_",
    "openrouter_",
    "ollama_",
    "lmstudio_",
    "custom_tts_",
    "groq_",
    "deepgram_",
    "gemini_",
)
_SECRET_KEY_SUFFIXES: tuple[str, ...] = (
    "_api_key",
    "_api_url",
    "_base_url",
    "_model_id",
    "_provider_consent",
    "_provider_fallback",
    "_consent",
)


# ----------------------------------------------------------------------------- api
def gate_is_open(app: Any) -> bool:
    """The app's plugin gate as it stands RIGHT NOW (never cached)."""
    try:
        from voice_typer.server import internal_plugin_hook

        return bool(internal_plugin_hook.internal_surface_enabled(getattr(app, "config", None)))
    except Exception:
        # Fail closed: a gate that cannot be read is a closed gate.
        return False


def cli_writable_config_keys(app: Any) -> frozenset[str]:
    """The config keys a CLI connection may write through ``set_config`` (§6.5)."""
    keys = set(CLI_SETTINGS_WRITABLE_KEYS)
    if gate_is_open(app):
        keys |= CLI_GATE_OPEN_SETTINGS_KEYS
    return frozenset(keys) - CLI_NEVER_WRITABLE_KEYS


def cli_visible_config_keys(app: Any) -> frozenset[str]:
    """The config keys a CLI connection may READ back from ``get_config``."""
    keys = set(cli_writable_config_keys(app)) | set(CLI_CONFIG_READ_ONLY_KEYS)
    if not gate_is_open(app):
        keys -= CLI_GATE_HIDDEN_FIELDS
    return frozenset(keys)


def narrow_config_update(app: Any, data: Any) -> tuple[Any, list[str]]:
    """Split a ``set_config`` payload into (allowed, dropped).

    Dropped keys are the ones a CLI connection may not write. They are reported
    by the caller in the same ``rejected`` list an unknown key lands in, so the
    response is indistinguishable from sending a key that does not exist - which
    is what §6.5 requires for a plugin key while the gate is closed.
    """
    if not isinstance(data, dict):
        return data, []
    allowed_keys = cli_writable_config_keys(app)
    kept: dict[str, Any] = {}
    dropped: list[str] = []
    for key, value in data.items():
        if isinstance(key, str) and key in allowed_keys:
            kept[key] = value
        else:
            dropped.append(str(key))
    return kept, dropped


def _never_visible(key: object, gate_open: bool) -> bool:
    """Whether a field name must not appear in a CLI response at all.

    Three exact rules, in the order they are cheap to audit: an explicit name,
    a provider-family prefix, a credential-shaped suffix. A name has to be
    *matched*, never merely contain a word, so ``model_size`` or
    ``translation_model`` stay visible.
    """
    if not isinstance(key, str):
        # A non-string key cannot name a field, so no rule here can apply to it;
        # dropping it would just lose data (e.g. a day-indexed stats map).
        return False
    if key in CLI_NEVER_VISIBLE_KEYS:
        return True
    if not gate_open and key in CLI_GATE_HIDDEN_FIELDS:
        return True
    if key.startswith(_SECRET_KEY_PREFIXES):
        return True
    return key.endswith(_SECRET_KEY_SUFFIXES)


def _project(value: Any, gate_open: bool, visible: frozenset[str] | None) -> Any:
    """Drop invisible keys from one response value, recursively by container.

    ``visible`` is the allowlist for config-shaped responses; for the other
    reads it is ``None``, which means "deny by name, keep everything else" -
    those handlers expose fields the CLI needs that no allowlist should have to
    re-enumerate per release.
    """
    if isinstance(value, dict):
        out: dict[Any, Any] = {}
        for key, item in value.items():
            if _never_visible(key, gate_open):
                continue
            if visible is not None and key not in visible:
                continue
            out[key] = _project(item, gate_open, None)
        return out
    if isinstance(value, list):
        return [_project(item, gate_open, None) for item in value]
    return value


def merge_rejections(result: Any, kept: Any, dropped: list[str]) -> Any:
    """Report the refused keys the way an unknown key is reported.

    ``set_config`` answers a payload that contained a key ``IPC_CONFIG_ALLOWLIST``
    does not know with ``{"accepted": [...], "rejected": ["bogus"]}`` - no error,
    no hint. Dropping a CLI-forbidden key into that same ``rejected`` list is what
    makes the two indistinguishable (§6.5), which a distinct error code would not.
    Only an ``ack`` is rewritten: a payload that failed type validation is already
    answered by the ordinary error envelope, exactly as it is for the renderer.
    """
    if not dropped or not isinstance(result, dict) or result.get("type") != "ack":
        return result
    data = result.get("data")
    payload: dict[str, Any] = dict(data) if isinstance(data, dict) else {}
    accepted = list(payload.get("accepted", list(kept) if isinstance(kept, dict) else []))
    already_rejected = list(payload.get("rejected", []))
    payload["accepted"] = accepted
    payload["rejected"] = already_rejected + [k for k in dropped if k not in already_rejected]
    out: dict[str, Any] = dict(result)
    out["data"] = payload
    return out


def project_response(cmd_key: str, result: Any, app: Any) -> Any:
    """Filter one handler response for a CLI connection.

    Returns *result* unchanged (same object) when the command needs no
    filtering, so the common path stays allocation-free.
    """
    if cmd_key not in _CONFIG_SHAPED_READS and cmd_key not in _FILTERED_READS:
        return result
    if not isinstance(result, dict):
        return result
    data = result.get("data")
    # ``get_history`` answers with the row list itself, so a list is a real shape
    # here as well as a dict; anything else (a string, None) is not a container
    # the projection can say anything useful about, so it is left alone.
    if not isinstance(data, (dict, list)):
        return result
    gate_open = gate_is_open(app)
    visible = cli_visible_config_keys(app) if cmd_key in _CONFIG_SHAPED_READS else None
    projected = _project(data, gate_open, visible)
    if projected == data:
        return result
    out: dict[str, Any] = dict(result)
    out["data"] = projected
    return out


__all__ = [
    "CLI_CONFIG_READ_ONLY_KEYS",
    "CLI_GATE_HIDDEN_FIELDS",
    "CLI_GATE_OPEN_SETTINGS_KEYS",
    "CLI_NEVER_VISIBLE_KEYS",
    "CLI_NEVER_WRITABLE_KEYS",
    "CLI_SETTINGS_WRITABLE_KEYS",
    "cli_visible_config_keys",
    "cli_writable_config_keys",
    "gate_is_open",
    "merge_rejections",
    "narrow_config_update",
    "project_response",
]
