"""Tray model-status presentation helpers."""

import json
import logging
from pathlib import Path
from typing import Any

from voice_typer.server.qwen_layout import DEFAULT_QWEN_VARIANT, is_qwen_variant_name

log = logging.getLogger(__name__)

# Availability verdicts are owned by the shared
_hf_env_ensured: bool = False

# Native tray menus are text-only: pystray's ``MenuItem`` has no image
_FAMILY_MENU_GLYPHS: dict[str, str] = {
    "whisper": "✱",
    "parakeet": "◉",
    "qwen": "⊙",
}

# model name → backend, mirroring the ``candidates`` list in
_MODEL_BACKENDS: dict[str, str] = {
    "tiny": "whisper",
    "large-v3": "whisper",
    "large-v3-turbo": "whisper",
    "parakeet": "parakeet",
    "qwen3-1.7b": "qwen",
    "qwen3-0.6b": "qwen",
}


def _menu_label(name: str) -> str:
    """Return the tray submenu label for a model: family glyph + name."""
    glyph = _FAMILY_MENU_GLYPHS.get(_MODEL_BACKENDS.get(name, ""), "")
    return f"{glyph} {name}" if glyph else name


def _title_case_slug(slug: str) -> str:
    """Title-case a hyphenated model id (``large-v3-turbo`` → ``Large V3 Turbo``)."""
    return " ".join(part[:1].upper() + part[1:] for part in slug.split("-") if part)


def describe_device(device: object) -> str:
    """User-facing compute-device word: ``"cuda"`` → ``"GPU"``, ``"cpu"`` → ``"CPU"``.

    End users may not know what CUDA means, so every user-facing
    surface (tray tooltip, engine ``device_info``) uses GPU/CPU while
    ``"cuda"`` stays in backend logs and config values.
    """
    text = str(device or "").strip().lower()
    if text.startswith("cuda"):
        return "GPU"
    if text == "cpu":
        return "CPU"
    return str(device or "")


# Brand names for the cloud providers. The renderer owns UI copy
# (C-I18N-1) and spells these in ``models.providers.<key>.label``; the tray
# composes its own label here for the same reason it does for local model
# families, and ``gemini`` maps to the brand the user sees ("Google"), not to
# the provider key.
_CLOUD_PROVIDER_BRANDS: dict[str, str] = {
    "openai": "OpenAI",
    "groq": "Groq",
    "deepgram": "Deepgram",
    "gemini": "Google",
}


def tooltip_model_label(config) -> str:
    """User-facing ASR model name for the tray tooltip.

    Mirrors the renderer's ``getModelVariantDisplayName`` (family prefix +
    ``display_name`` priority): whisper sizes become ``Whisper Large V3``,
    never the raw ``large-v3`` id. Returns ``""`` when no model applies
    (none selected, unknown backend), so the tooltip shows no segment.
    """
    from voice_typer.server.model_registry import NO_MODEL_SIZE, get_model_metadata

    # The tray names whoever actually serves dictation, never the unused
    # local model. The app-aware probe stays authoritative for plugin callers.
    try:
        from voice_typer.server import internal_plugin_hook

        plugin_name = internal_plugin_hook.plugin_display_name_for(config)
    except Exception:
        plugin_name = ""
    from voice_typer.server.dictation_provider import for_config

    owner = for_config(config, plugin_name=plugin_name)
    if owner.kind in ("plugin", "remote"):
        return owner.name

    backend = getattr(config, "asr_backend", "whisper") or "whisper"
    if backend in ("qwen", "parakeet"):
        # Qwen has two sizes now: label the CONFIGURED variant, falling
        # back to the default entry when ``model_size`` is stale.
        size = getattr(config, "model_size", "") or ""
        meta = get_model_metadata(size)
        if meta is None or meta.backend != backend:
            meta = get_model_metadata(backend)
        if meta is not None:
            return meta.display_name or _title_case_slug(meta.name)
        return _title_case_slug(backend)
    if backend in ("whisper", "distil-whisper"):
        size = getattr(config, "model_size", "") or ""
        if size == NO_MODEL_SIZE:
            return ""
        meta = get_model_metadata(size)
        if meta is None:
            return size
        return meta.display_name or f"Whisper {_title_case_slug(size)}"
    if backend == "cloud":
        provider = (getattr(config, "cloud_provider", "") or "").strip()
        if not provider:
            return ""
        brand = _CLOUD_PROVIDER_BRANDS.get(provider, _title_case_slug(provider))
        model = (getattr(config, "cloud_model", "") or "").strip()
        if not model:
            # No model picked yet: show the provider's documented default
            # rather than a bare brand, matching how the whisper branch falls
            # back to the configured size.
            from voice_typer.server.cloud._defaults import _PROVIDER_DEFAULTS

            model = str(_PROVIDER_DEFAULTS.get(provider, {}).get("model", ""))
        return f"{brand} {_title_case_slug(model)}".strip() if model else brand
    return ""


def more_models_label(localize=None) -> str:
    """Return the label for the trailing "More models..." submenu item."""
    fallback = "More models..."
    if localize is None:
        return fallback
    try:
        text = localize("more_models") or fallback
    except Exception:
        return fallback
    if text == "more_models":
        # Localization table lacks the key (returned the key itself).
        return fallback
    return text


def _ensure_hf_env_once() -> None:
    """run ``asr_setup.ensure_hf_env()`` exactly once per process."""
    global _hf_env_ensured
    if _hf_env_ensured:
        return
    from voice_typer.server.asr_setup import ensure_hf_env

    ensure_hf_env()
    _hf_env_ensured = True


def _check_hf_model_downloaded(
    repo_id: str, config_dir, *, selected_repo_id: str | None = None
) -> bool:
    """Return True if the HuggingFace model ``repo_id`` is FULLY downloaded."""
    from voice_typer.server import model_availability

    return model_availability.is_available(repo_id, config_dir, selected_repo_id=selected_repo_id)


def _check_qwen_model_downloaded(
    config_dir,
    qwen_model_path,
    model_name: str = DEFAULT_QWEN_VARIANT,
    *,
    selected_repo_id: str | None = None,
) -> bool:
    """Return True if ``model_name``'s Qwen weights are on disk.

    A manual ``qwen_model_path`` counts only when its ``config.json``
    reports the same variant; otherwise the shared GGUF probe decides.
    """
    from voice_typer.server import model_availability
    from voice_typer.server.qwen_layout import override_matches_variant, qwen_repo_id

    name = model_name if is_qwen_variant_name(model_name) else DEFAULT_QWEN_VARIANT
    if override_matches_variant(name, qwen_model_path):
        return True
    repo_id = qwen_repo_id(name)
    return repo_id is not None and model_availability.is_available(
        repo_id, config_dir, selected_repo_id=selected_repo_id
    )


def _check_parakeet_model_downloaded(
    config_dir, parakeet_model_path, *, selected_repo_id: str | None = None
) -> bool:
    """Return True if the Parakeet model WEIGHTS are on disk."""
    if isinstance(parakeet_model_path, str) and Path(parakeet_model_path).is_dir():
        return True
    from voice_typer.server import model_availability
    from voice_typer.server.model_registry import get_model_metadata

    meta = get_model_metadata("parakeet")
    if meta is None or not meta.repo_id:
        return False
    return model_availability.is_available(
        meta.repo_id,
        config_dir,
        extra_watch_dirs=[parakeet_model_path] if parakeet_model_path else None,
        selected_repo_id=selected_repo_id,
    )


def is_active_model_downloaded(config) -> bool:
    """Return True if the currently-configured ASR model is on disk."""
    # Guard: only probe against a REAL Config. Test doubles
    from voice_typer.server.config import Config as _ConfigCls

    if not isinstance(config, _ConfigCls):
        return True
    from voice_typer.server.config import _config_dir
    from voice_typer.server.gguf_model_registry import selected_repo_id as configured_selected_repo_id

    config_dir = _config_dir()
    selected_repo = configured_selected_repo_id(config)
    backend = getattr(config, "asr_backend", "whisper") or "whisper"
    from voice_typer.server.model_registry import NO_MODEL_SIZE

    # Qwen / Parakeet are selected via ``asr_backend`` as the family; the
    # Qwen SIZE comes from ``model_size`` (both variants share the backend).
    if backend == "qwen":
        return _check_qwen_model_downloaded(
            config_dir,
            getattr(config, "qwen_model_path", None),
            getattr(config, "model_size", "") or DEFAULT_QWEN_VARIANT,
            selected_repo_id=selected_repo,
        )
    if backend == "parakeet":
        return _check_parakeet_model_downloaded(
            config_dir,
            getattr(config, "parakeet_model_path", None),
            selected_repo_id=selected_repo,
        )
    # Whisper: "No model selected" (``model_size == ""``), there is
    if getattr(config, "model_size", None) == NO_MODEL_SIZE:
        return False
    if backend in ("whisper", "distil-whisper"):
        model_size = getattr(config, "model_size", "") or ""
        from voice_typer.server.model_registry import get_model_metadata

        meta = get_model_metadata(model_size)
        if meta is None:
            # Unknown model size, let the load path surface its own
            return True
        return _check_hf_model_downloaded(meta.repo_id, config_dir, selected_repo_id=selected_repo)
    # cloud / custom / unknown backend, no local model gate.
    return True


def invalidate_model_availability_cache() -> None:
    """Invalidate the cached model availability checks."""
    from voice_typer.server import model_availability

    model_availability.invalidate()


def build_models_submenu_data(
    config_dir_fn,
    controller_change_model_fn,
    *,
    config_provider=None,
) -> list[tuple[str, bool, bool, Any]]:
    """Gather model info for the tray models submenu.

    Returns a list of tuples: (name, is_downloaded, is_active, change_fn)
    """
    # ensure_hf_env() is process-global idempotent; cache it
    _ensure_hf_env_once()

    # prefer the in-memory Config object over a disk read.
    current_model = "tiny"
    cfg: dict = {}
    qwen_model_path: Any = None
    if config_provider is not None:
        # ``model_size == ""`` (NO_MODEL_SIZE) must stay ``""``, the
        current_model = (
            ""
            if getattr(config_provider, "model_size", None) == ""
            else (getattr(config_provider, "model_size", "tiny") or "tiny")
        )
        current_backend = getattr(config_provider, "asr_backend", "whisper") or "whisper"
        qwen_model_path = getattr(config_provider, "qwen_model_path", None)
    else:
        # Read current model from config.json on disk.
        config_path = config_dir_fn() / "config.json"
        try:
            with open(config_path) as f:
                cfg = json.load(f)
            current_model = cfg.get("model_size", "tiny")
        except Exception as exc:
            # Previously a bare ``except Exception: pass`` —
            log.debug(
                "[TRAY] failed to read config.json for tray menu: %s",
                exc,
                exc_info=True,
            )
            cfg = {}
        current_backend = cfg.get("asr_backend", "whisper") if cfg else "whisper"
        qwen_model_path = cfg.get("qwen_model_path") if cfg else None

    # One catalogue drives both the tray and the Models page.
    from voice_typer.server.gguf_model_registry import is_frozen, production_models
    from voice_typer.server.model_registry import MODEL_REGISTRY

    allowed = set(production_models()) if is_frozen() else None
    candidates = [(meta.name, meta.backend, meta.repo_id) for meta in MODEL_REGISTRY.values()]

    results = []
    config_dir = config_dir_fn()

    for name, backend, repo_id in candidates:
        if allowed is not None and name not in allowed:
            continue
        downloaded = False
        if backend == "qwen":
            downloaded = _check_qwen_model_downloaded(config_dir, qwen_model_path, name)
        elif repo_id:
            downloaded = _check_hf_model_downloaded(repo_id, config_dir)
        else:
            downloaded = False

        # A plugin owning dictation means NO local model is active, even when
        # the raw config still carries a model_size (Item 6).
        plugin_owner = bool(getattr(config_provider, "active_plugin_name", "") or "")
        no_model = plugin_owner or current_model == ""
        is_active = not no_model and (
            (name == current_model and current_backend == backend)
            or (name == "parakeet" and current_backend == "parakeet")
        )

        results.append((name, downloaded, is_active, lambda n=name: controller_change_model_fn(n)))

    return results


def build_models_menu_items(
    config_dir_fn,
    controller_change_model_fn,
    wrap_fn,
    open_app_window_fn,
    menu_item_class=None,
    menu_separator=None,
    config_provider=None,
    # localization callable. ``localize("more_models")`` returns
    localize=None,
):
    """#13: Build the full list of pystray MenuItems for the Models submenu."""
    if menu_item_class is None:
        import pystray

        menu_item_class = pystray.MenuItem
    if menu_separator is None:
        import pystray

        menu_separator = pystray.Menu.SEPARATOR

    # prefer the localized label when a localize callable is
    more_models_text = more_models_label(localize)

    items = []
    for name, downloaded, is_active, change_fn in build_models_submenu_data(
        config_dir_fn,
        controller_change_model_fn,
        config_provider=config_provider,
    ):
        if not downloaded:
            continue
        # Native checkmark: pystray's MenuItem ``checked`` parameter
        items.append(
            menu_item_class(
                _menu_label(name),
                wrap_fn(change_fn),
                checked=(lambda _item, _active=is_active: _active),
            )
        )

    items.append(menu_separator)
    items.append(
        menu_item_class(
            more_models_text,
            wrap_fn(open_app_window_fn),
        )
    )
    return items
