"""Single authoritative answer to "is model X fully on disk?"."""

from __future__ import annotations

import logging
import os
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)


# repo snapshot dir leaf for an HF repo id.
def _snapshot_dir_name(repo_id: str) -> str:
    return f"models--{repo_id.replace('/', '--')}"


def shared_hub_dir() -> Path:
    """Shared HuggingFace hub dir (library-resolved, honoring env)."""
    try:
        from huggingface_hub import constants as _hf_constants

        return Path(_hf_constants.HF_HUB_CACHE)
    except Exception:
        return Path.home() / ".cache" / "huggingface" / "hub"


def app_hub_dir(config_dir: Path | str) -> Path:
    """Legacy app-local hub dir (read-only fallback, never written)."""
    return Path(config_dir) / "huggingface" / "hub"


def snapshot_search_dirs(config_dir: Path | str, repo_id: str) -> list[Path]:
    """Snapshot dirs to search, shared first then app-local fallback."""
    leaf = _snapshot_dir_name(repo_id)
    return [shared_hub_dir() / leaf, app_hub_dir(config_dir) / leaf]


def snapshot_dir(config_dir: Path | str, repo_id: str) -> Path:
    """Canonical HF snapshot dir every consumer resolves identically."""
    return app_hub_dir(config_dir) / _snapshot_dir_name(repo_id)


# Stored per key: (verdict, fingerprint, monotonic timestamp).
_store: dict[tuple[str, str, tuple[str, ...]], tuple[bool, tuple[Any, ...], float]] = {}
_LOCK = threading.Lock()

# Only the selected model gets an INFO line; other found models are DEBUG.
# Both are once-per-process because this probe runs on every status refresh.
_READY_LOGGED: set[str] = set()
_DEBUG_LOGGED: set[str] = set()


def _log_model_found_once(
    repo_id: str, config_dir: Path | str, selected_repo_id: str | None = None
) -> None:
    """Log the selected model once at INFO, other found models at DEBUG."""
    selected = repo_id == selected_repo_id
    key_set = _READY_LOGGED if selected else _DEBUG_LOGGED
    with _LOCK:
        if repo_id in key_set:
            return
        key_set.add(repo_id)
    try:
        name = repo_id
        path: Path | None = None
        size = -1
        from voice_typer.server.gguf_model_registry import gguf_spec_for_repo_id

        spec = gguf_spec_for_repo_id(repo_id)
        if spec is not None:
            from voice_typer.server.gguf_download import resolve_gguf_model_path

            name = spec.filename
            path = resolve_gguf_model_path(spec.model_key)
            size = spec.size_bytes
        if path is None:
            for candidate in snapshot_search_dirs(config_dir, repo_id):
                if candidate.is_dir():
                    path = candidate
                    break
        if size < 0 and path is not None:
            try:
                size = path.stat().st_size if path.is_file() else -1
            except OSError:
                size = -1
        if selected:
            log.info("[MODEL] ready on disk: %s (%d MB)", name, max(0, size) // 1_000_000)
        else:
            log.debug("[MODEL] on disk: %s", name)
    except Exception:  # noqa: BLE001 - logging must never break availability
        log.debug("[MODEL] found-on-disk log failed for %s", repo_id, exc_info=True)

# Single-flight guard: at startup the tray menu build and the Models
_IN_FLIGHT: dict[tuple[str, str, tuple[str, ...]], threading.Event] = {}

# Bound on waiting for an in-flight probe owned by another thread. Real
_IN_FLIGHT_WAIT_S = 30.0

# Override hook for the in-flight-download check (tests replace it;
_download_active_impl: Callable[[], bool] | None = None


def _download_in_flight() -> bool:
    """True while any gateable model download is running (see module doc)."""
    global _download_active_impl
    fn = _download_active_impl
    if fn is None:
        try:
            from voice_typer.server.asr_setup import is_download_active
        except Exception:
            return False
        fn = is_download_active
        _download_active_impl = fn
    try:
        return bool(fn())
    except Exception:
        return False


def _default_probe(repo_id: str) -> bool:
    """The loader's own local-only snapshot probe (kept lazy so this"""
    from voice_typer.server.transcription_download import (
        is_model_snapshot_complete,
    )

    return is_model_snapshot_complete(repo_id)


def _fingerprint(watch_dirs: list[Path]) -> tuple[Any, ...]:
    parts: list[Any] = []
    for d in watch_dirs:
        try:
            st = os.stat(d)
            parts.append((str(d), st.st_mtime_ns))
        except OSError:
            parts.append((str(d), None))
    return tuple(parts)


def is_available(
    repo_id: str,
    config_dir: Path | str,
    *,
    extra_watch_dirs: list[Path | str] | None = None,
    probe: Callable[[str], bool] | None = None,
    selected_repo_id: str | None = None,
) -> bool:
    """Authoritative "is this repo fully on disk?" verdict."""
    cfg = Path(config_dir)
    watch = snapshot_search_dirs(cfg, repo_id)
    for extra in extra_watch_dirs or []:
        watch.append(Path(extra))
    key = (repo_id, str(cfg), tuple(str(d) for d in watch))
    check_probe = probe if probe is not None else _default_probe

    # Join-or-own loop: serve a fresh verdict, join an in-flight probe
    event: threading.Event | None = None
    for _ in range(3):
        cached_verdict: bool | None = None
        with _LOCK:
            entry = _store.get(key)
            if entry is not None and not _download_in_flight():
                verdict, fingerprint, _ts = entry
                # Fingerprint equality is the whole freshness contract: a
                # download or delete changes a watched dir's mtime, and an
                # explicit invalidate() covers everything else. No time-based
                # re-probe (Item 4: no per-model noise on unrelated actions).
                if fingerprint == _fingerprint(watch):
                    cached_verdict = verdict
            if cached_verdict is None:
                event = _IN_FLIGHT.get(key)
                if event is None:
                    event = threading.Event()
                    _IN_FLIGHT[key] = event
                    break
        if cached_verdict is not None:
            if cached_verdict:
                # Selection may have changed since this positive result was
                # cached; classify the log outside the cache lock.
                _log_model_found_once(repo_id, cfg, selected_repo_id)
            return cached_verdict
        # Another thread owns the probe for this key: wait for its
        event.wait(timeout=_IN_FLIGHT_WAIT_S)
    else:
        event = None
    try:
        verdict = bool(check_probe(repo_id))
    except Exception:
        with _LOCK:
            if event is not None and _IN_FLIGHT.get(key) is event:
                del _IN_FLIGHT[key]
                event.set()
        raise
    fingerprint = _fingerprint(watch)
    with _LOCK:
        _store[key] = (verdict, fingerprint, time.monotonic())
        if event is not None and _IN_FLIGHT.get(key) is event:
            del _IN_FLIGHT[key]
            event.set()
    if verdict:
        # Outside the lock: _log_model_found_once takes it itself.
        _log_model_found_once(repo_id, cfg, selected_repo_id)
    return verdict


def invalidate(repo_id: str | None = None, config_dir: Path | str | None = None) -> None:
    """Drop cached verdicts (all, or one repo)."""
    with _LOCK:
        if repo_id is None:
            _store.clear()
            _READY_LOGGED.clear()
            _DEBUG_LOGGED.clear()
            return
        drop = [key for key in _store if key[0] == repo_id and (config_dir is None or key[1] == str(Path(config_dir)))]
        for key in drop:
            del _store[key]
        if config_dir is None:
            _READY_LOGGED.discard(repo_id)
            _DEBUG_LOGGED.discard(repo_id)


def _store_snapshot_for_test() -> dict:
    """Return a shallow copy of the store (tests assert sharing)."""
    with _LOCK:
        return dict(_store)
