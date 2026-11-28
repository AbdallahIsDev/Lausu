"""Canonical storage locations for the translation model and its runtime.

Both assets follow the app's existing HF-hub / installer-bundle architecture:

* the GGUF lives in the SHARED HuggingFace hub cache
  (``~/.cache/huggingface/hub``), addressed by its repo id — never inside an
  Ollama blob dir and never in a developer scratch directory;
* ``llama-server`` is an installer-bundled binary found via the same shipped
  directory search the ffmpeg sidecar uses (exe-adjacent, ``resources/``,
  parent chain, onefile extraction), with the writable app-data dir as the
  last fallback.

Dev overrides (``LAUSU_TRANSLATION_MODEL`` / ``LAUSU_TRANSLATION_RUNTIME``)
stay as escape hatches for local experiments but are NOT the default path.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import NamedTuple

from voice_typer.server._paths import config_dir
from voice_typer.server.model_availability import app_hub_dir, shared_hub_dir
from voice_typer.server.platform_utils import is_windows
from voice_typer.server.translation.catalogue import TranslationModelSpec

MODEL_ENV = "LAUSU_TRANSLATION_MODEL"
RUNTIME_ENV = "LAUSU_TRANSLATION_RUNTIME"

RUNTIME_BASENAME = "llama-server.exe" if is_windows() else "llama-server"

# A pack may carry both GPU and CPU builds. Vulkan wins when present; the
# CPU build is the fallback on machines without a Vulkan loader.
RUNTIME_VARIANT_VULKAN = "vulkan"
RUNTIME_VARIANT_CPU = "cpu"
RUNTIME_VARIANTS = (RUNTIME_VARIANT_VULKAN, RUNTIME_VARIANT_CPU)


class RuntimeCandidate(NamedTuple):
    """One runnable llama-server binary + the GPU mode it needs."""

    path: Path
    variant: str


def _snapshot_leaf(repo_id: str) -> str:
    return f"models--{repo_id.replace('/', '--')}"


def hub_search_dirs(spec: TranslationModelSpec) -> list[Path]:
    """HF hub roots to search, shared cache first, app-local legacy second."""
    leaf = _snapshot_leaf(spec.repo_id)
    return [shared_hub_dir() / leaf, app_hub_dir(config_dir()) / leaf]


def _candidate_files(root: Path, filename: str) -> list[Path]:
    """Both HF snapshot layouts: ``snapshots/<rev>/<file>`` and flat blobs."""
    out: list[Path] = []
    snapshots = root / "snapshots"
    if snapshots.is_dir():
        out.extend(sorted(snapshots.glob(f"*/{filename}")))
    flat = root / filename
    if flat.is_file():
        out.append(flat)
    return [p for p in out if p.is_file()]


def resolve_model_path(spec: TranslationModelSpec, config: object) -> Path | None:
    """Resolve the GGUF from HF cache; explicit dev overrides win.

    Order: config path → env override → shared HF hub → app-local hub legacy.
    Never returns a path into an Ollama blob directory by default.
    """
    configured = str(getattr(config, "translation_model_path", "") or "")
    for raw in (configured, os.environ.get(MODEL_ENV, "")):
        if not raw:
            continue
        path = Path(raw).expanduser()
        if path.is_dir():
            candidate = path / spec.filename
            if candidate.is_file():
                return candidate
        elif path.is_file():
            return path

    for root in hub_search_dirs(spec):
        candidates = _candidate_files(root, spec.filename)
        if candidates:
            return candidates[0]
    return None


def model_is_available(spec: TranslationModelSpec, config: object | None = None) -> bool:
    """True when the GGUF is on disk in the HF cache (or explicit override)."""
    cfg = config if config is not None else _default_config()
    return resolve_model_path(spec, cfg) is not None


def _default_config() -> object:
    from voice_typer.server.config import Config

    return Config.load()


def installed_pack_translation_dirs() -> list[Path]:
    """Translation dir of the active installed runtime pack, if it has one.

    The pack root and the version scan come from the SAME code the downloader
    and status use (single source of truth). A legacy worker-only manifest
    has no ``components.translation`` and yields no path: the app must never
    claim a runtime the pack does not carry.
    """
    try:
        from voice_typer.server.service import offline_pack, update_check
    except Exception:
        return []
    try:
        version = update_check._local_offline_pack_version()
        if not version:
            return []
        pack_dir = offline_pack.offline_pack_dir_for_version(version)
        manifest = offline_pack.load_offline_pack_manifest(offline_pack.offline_pack_manifest_path(version))
        if manifest is None or "translation" not in (manifest.get("components") or {}):
            return []
        return [pack_dir / "translation"]
    except Exception:
        return []


def runtime_search_dirs() -> list[Path]:
    """Shipped dirs → installed pack → writable app-data fallback."""
    from voice_typer.server.media_ingest.ffmpeg_binaries import _shipped_dirs

    dirs = list(_shipped_dirs())
    dirs.extend(installed_pack_translation_dirs())
    dirs.append(config_dir() / "translation")
    seen: set[str] = set()
    unique: list[Path] = []
    for d in dirs:
        key = str(d).lower() if is_windows() else str(d)
        if key not in seen:
            seen.add(key)
            unique.append(d)
    return unique


def resolve_runtime_candidates(config: object) -> list[RuntimeCandidate]:
    """All runnable binaries in priority order (Vulkan before CPU)."""
    candidates: list[RuntimeCandidate] = []
    configured = str(getattr(config, "translation_runtime_path", "") or "")
    for raw in (configured, os.environ.get(RUNTIME_ENV, "")):
        if not raw:
            continue
        path = Path(raw).expanduser()
        flat = path if path.is_file() else (path / RUNTIME_BASENAME if path.is_dir() else None)
        if flat is not None and flat.is_file() and flat not in [c.path for c in candidates]:
            candidates.append(RuntimeCandidate(flat, "auto"))

    for directory in runtime_search_dirs():
        flat = directory / RUNTIME_BASENAME
        if flat.is_file():
            candidates.append(RuntimeCandidate(flat, "auto"))
        for variant in RUNTIME_VARIANTS:
            variant_exe = directory / variant / RUNTIME_BASENAME
            if variant_exe.is_file():
                candidates.append(RuntimeCandidate(variant_exe, variant))
    # De-duplicate by path, preserving first-seen (highest-priority) variant.
    seen: set[Path] = set()
    unique: list[RuntimeCandidate] = []
    for candidate in candidates:
        if candidate.path in seen:
            continue
        seen.add(candidate.path)
        unique.append(candidate)
    return unique


def resolve_runtime_path(config: object) -> Path | None:
    """Resolve llama-server from config, env, shipped dirs, pack, app data."""
    candidates = resolve_runtime_candidates(config)
    return candidates[0].path if candidates else None
