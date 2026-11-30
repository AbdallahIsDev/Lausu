"""Local Index-Translate Q4 text translation service.

One llama-server process is kept alive and reused for every dictation cycle.
The runtime is the small Vulkan-capable llama.cpp binary (about 39 MB) rather
than the 1.5 GB CUDA bundle; on a compatible GPU the driver already provides
Vulkan, so there is no first-run download and no popup.

Failures are deliberately non-fatal: a broken translation setup must never
block or corrupt dictation. The original text is returned and the error is
logged with the runtime log tail available in the translation work dir.
"""

from __future__ import annotations

import atexit
import contextlib
import json
import logging
import re
import threading
import weakref
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from voice_typer.server import i18n
from voice_typer.server._paths import config_dir
from voice_typer.server.branding import APP_NAME
from voice_typer.server.translation import paths as translation_paths
from voice_typer.server.translation.catalogue import (
    TRANSLATION_TARGETS,
    normalize_language_code,
    resolve_spec,
)
from voice_typer.server.translation.chat_template import CHAT_TEMPLATE
from voice_typer.server.translation.chunking import (
    CONTEXT_TOKENS,
    MAX_OUTPUT_TOKENS,
    SAFE_INPUT_TOKENS,
    estimate_tokens,
    group_chunks,
    join_translations,
)
from voice_typer.server.translation.preservation import protect_spans, restore_spans
from voice_typer.server.translation.prompt import build_user_prompt, needs_translation
from voice_typer.server.tts.runtime_server import RuntimeServer, RuntimeSpec

log = logging.getLogger(__name__)

_ALIAS = "lausu-translate"
_REQUEST_TIMEOUT_S = 120.0
# A truncated answer is retried at half the input budget, at most this many
# times. 2176 -> 1088 -> 544 -> 272 input tokens; a group that still hits the
# output cap after that is a real failure, not something to deliver cut off.
_MAX_TRUNCATION_RETRIES = 3
_MIN_RETRY_INPUT_TOKENS = 256
# A 2B local model can latch onto the marker-preservation suffix and answer
# with the marker list instead of translating. Treat that as a failed decode.
_SUSPICIOUS_OUTPUT_PHRASES = (
    "bracketed markers",
    "preserve these exact tokens",
    "here are the elements",
)
_MARKERS_ONLY_RE = re.compile(r"^(?:\s|\d|[.,:;]|⟦VT\d+⟧)+$")


def _plausible_translation(result: str) -> bool:
    """Cheap sanity check before a model answer becomes a delivered dictation.

    Length ratios are NOT used: a terse but correct translation is legitimate,
    and test doubles / real short answers would be rejected. The failure mode
    observed in history row 587 has a distinct signature: the model echoes the
    marker-preservation instruction or returns only the protected numbers.
    """
    stripped = result.strip()
    if not stripped or _MARKERS_ONLY_RE.match(stripped):
        return False
    lowered = stripped.lower()
    return not any(phrase in lowered for phrase in _SUSPICIOUS_OUTPUT_PHRASES)


class TranslationError(RuntimeError):
    """Raised when the translation runtime or model cannot be used."""


class TranslationOutputTruncatedError(TranslationError):
    """The model stopped at ``max_tokens``; the answer is incomplete.

    llama.cpp signals this as ``finish_reason: "length"`` on
    ``/v1/chat/completions``. The partial text is never acceptable as a final
    translation: the caller must split the input and translate again.
    """


class TranslationCancelledError(RuntimeError):
    """Raised when an explicit caller cancel token fires; never a failure."""


# One user-facing notice per process while translation stays broken. The text
# is still delivered verbatim, so a repeating toast on every dictation would
# be noise. A later success clears the flag so a new failure is reported.
_translation_failed_notified = False
_translation_model_missing_notified = False
_translation_failed_lock = threading.Lock()
# Weak handle to the app, set by translate_text so service-level failures can
# reach the standalone tray without an app reference on the service itself.
_app_ref: Any = None


def _bind_app(app: Any | None) -> None:
    global _app_ref
    if app is None:
        return
    try:
        _app_ref = weakref.proxy(app)
    except TypeError:
        # Test doubles / non-weakrefable objects: the event still surfaces the
        # failure; only the standalone tray fallback is unavailable.
        _app_ref = app


def _publish_notice(message: str, app: Any | None) -> None:
    """Publish one localized notice through the shared catalogue event."""
    with contextlib.suppress(Exception):
        from voice_typer.server import event_bus

        event_bus.publish(
            {
                "type": "notification",
                "data": {
                    "title": APP_NAME,
                    "message": message,
                    "duration_ms": 0,
                    "critical": False,
                },
            }
        )
    if app is not None:
        with contextlib.suppress(Exception):
            from voice_typer.server.tray_types import is_tauri_sidecar

            if not is_tauri_sidecar():
                app.tray.notify(APP_NAME, message)


def notify_translation_failure(app: Any | None = None) -> None:
    """Surface one generic-failure notice per broken episode; never raise."""
    global _translation_failed_notified
    with _translation_failed_lock:
        if _translation_failed_notified:
            return
        _translation_failed_notified = True
    _publish_notice(i18n.t("notify.dictation_pipeline.translation_failed"), app)


def _notify_translation_model_missing(app: Any | None = None) -> None:
    """Missing GGUF: one actionable notice, never a raw error or a download."""
    global _translation_model_missing_notified
    with _translation_failed_lock:
        if _translation_model_missing_notified:
            return
        _translation_model_missing_notified = True
    _publish_notice(i18n.t("notify.dictation_pipeline.translation_model_missing"), app)


def _model_is_installed(config: Any) -> bool:
    """Use the same resolver the service uses, so tests patch one seam."""
    try:
        resolve_model_path(config)
        return True
    except TranslationError:
        return False


def note_use() -> None:
    """Record a successful POST with the shared model lifecycle."""
    from voice_typer.server.translation.lifecycle import note_use as shared_note_use

    shared_note_use()


def work_dir() -> Path:
    """Dedicated dir for the chat template, runtime log and bundled models."""
    return config_dir() / "translation"


def resolve_runtime_path(config: Any) -> Path:
    """Resolve the bundled llama-server (installer dirs; dev env escape hatch)."""
    path = translation_paths.resolve_runtime_path(config)
    if path is None:
        raise TranslationError(
            f"translation runtime not installed; bundle {translation_paths.RUNTIME_BASENAME} "
            f"with the app or set {translation_paths.RUNTIME_ENV}"
        )
    return path


def resolve_model_path(config: Any) -> Path:
    """Resolve the Q4 GGUF from the shared HF cache (never an Ollama blob)."""
    spec = resolve_spec(str(getattr(config, "translation_model", "") or ""))
    path = translation_paths.resolve_model_path(spec, config)
    if path is None:
        raise TranslationError(
            f"{spec.label} not installed; download {spec.repo_id} / {spec.filename} "
            f"into the HuggingFace hub cache or set {translation_paths.MODEL_ENV}"
        )
    return path


def _write_template(path: Path) -> None:
    """Write the embedded template with LF newlines, only when it changes."""
    try:
        if path.read_text(encoding="utf-8") == CHAT_TEMPLATE:
            return
    except OSError:
        pass
    path.parent.mkdir(parents=True, exist_ok=True)
    # Jinja accepts CRLF, but a stable LF file keeps the runtime log diffable.
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(CHAT_TEMPLATE)


class TranslationService:
    """Owns one llama-server subprocess and answers greedy translation calls."""

    def __init__(self, config: Any) -> None:
        self.config = config
        self.spec = resolve_spec(str(getattr(config, "translation_model", "") or ""))
        self._runtime_candidates = translation_paths.resolve_runtime_candidates(config)
        if not self._runtime_candidates:
            raise TranslationError(
                f"translation runtime not installed; bundle {translation_paths.RUNTIME_BASENAME} "
                f"in the runtime pack or set {translation_paths.RUNTIME_ENV}"
            )
        first = self._runtime_candidates[0]
        self.runtime_path = first.path
        self.runtime_variant = first.variant
        self.model_path = resolve_model_path(config)
        # A CPU-only build cannot serve -ngl 99; the effective mode follows
        # the binary actually selected, never the requested setting (C-UI-15).
        self._gpu_requested = bool(getattr(config, "translation_gpu_enabled", True))
        self.gpu_enabled = self._gpu_requested and first.variant != "cpu"
        self.glossary = str(getattr(config, "translation_glossary", "") or "")
        self._runtime: RuntimeServer | None = None
        # One model process with one request slot: serialize the HTTP calls and
        # any stop() against them. Without this, a set_config mid-request could
        # kill the runtime under urlopen, or stop() could miss a runtime that a
        # concurrent thread had not yet assigned to self._runtime (process leak).
        self._lock = threading.RLock()

    def _spec(self) -> RuntimeSpec:
        root = work_dir()
        root.mkdir(parents=True, exist_ok=True)
        template_path = root / "index_translate_chat_template.jinja"
        _write_template(template_path)
        argv = [
            str(self.runtime_path),
            "-m",
            str(self.model_path),
            "--port",
            "{port}",
            "-c",
            str(CONTEXT_TOKENS),
            "--jinja",
            "--chat-template-file",
            str(template_path),
            "--temp",
            "0",
            "-s",
            "0",
            "--reasoning",
            "off",
            "--alias",
            _ALIAS,
        ]
        if self.gpu_enabled:
            argv.extend(["-ngl", "99", "-fa", "on"])
        else:
            argv.extend(["-ngl", "0"])
        return RuntimeSpec(name="translation", argv=argv, log_path=root / "llama-server.log", log_tag="TRANSLATE")

    def _ensure_runtime(self) -> RuntimeServer:
        with self._lock:
            runtime = self._runtime
            if runtime is not None and runtime.running:
                return runtime
            last_exc: Exception | None = None
            for candidate in self._runtime_candidates:
                self.runtime_path = candidate.path
                self.runtime_variant = candidate.variant
                # A CPU build must never receive GPU-only flags.
                self.gpu_enabled = self._gpu_requested and candidate.variant != "cpu"
                try:
                    runtime = RuntimeServer.start(self._spec(), timeout_s=180.0)
                    self._runtime = runtime
                    return runtime
                except Exception as exc:
                    last_exc = exc
                    log.warning(
                        "[TRANSLATE] runtime variant %s failed (%s); trying next installed variant",
                        candidate.variant,
                        exc,
                    )
            if last_exc is not None:
                raise last_exc
            raise TranslationError("no translation runtime variant could be started")

    def _complete(self, prompt: str, *, cancel_event: threading.Event | None = None) -> str:
        # Hold the lock for the whole request, not just runtime start, so a
        # concurrent stop() (config change / shutdown) cannot tear down the
        # process while a POST is in flight.
        with self._lock:
            if cancel_event is None:
                return self._complete_locked(prompt)
            return self._complete_locked(prompt, cancel_event=cancel_event)

    def _complete_locked(self, prompt: str, *, cancel_event: threading.Event | None = None) -> str:
        if cancel_event is not None and cancel_event.is_set():
            raise TranslationCancelledError("translation cancelled before request")
        runtime = self._ensure_runtime()
        payload = {
            "model": _ALIAS,
            "messages": [
                {
                    "role": "system",
                    "content": "You are a translation engine. Output only the translation, never an explanation.",
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": 0,
            "seed": 0,
            "cache_prompt": False,
            "reasoning_effort": "none",
            "chat_template_kwargs": {"enable_thinking": False},
            "max_tokens": MAX_OUTPUT_TOKENS,
            "stream": False,
        }
        request = Request(
            f"{runtime.base_url}/v1/chat/completions",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=_REQUEST_TIMEOUT_S) as response:  # noqa: S310 - loopback
                body = json.loads(response.read().decode("utf-8"))
            if cancel_event is not None and cancel_event.is_set():
                raise TranslationCancelledError("translation cancelled while waiting for the model")
        except TimeoutError as exc:
            raise TranslationError(f"translation did not answer within {_REQUEST_TIMEOUT_S:.0f}s") from exc
        except HTTPError as exc:
            raise TranslationError(f"translation service returned HTTP {exc.code}") from exc
        except (URLError, OSError, ValueError) as exc:
            raise TranslationError(f"translation request failed: {exc}") from exc
        try:
            choice = body["choices"][0]
            content = choice["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise TranslationError("translation response had no message content") from exc
        if not isinstance(content, str):
            raise TranslationError("translation response content was not text")
        finish_reason = choice.get("finish_reason")
        usage = body.get("usage") or {}
        output_tokens = usage.get("output_tokens") if isinstance(usage, dict) else None
        # finish_reason is authoritative. The usage fallback covers older
        # llama.cpp builds that omit it; a complete answer that happens to use
        # exactly max_tokens is NOT treated as truncated.
        truncated = finish_reason == "length" or (finish_reason is None and output_tokens == MAX_OUTPUT_TOKENS)
        if truncated:
            raise TranslationOutputTruncatedError(
                f"translation output hit the {MAX_OUTPUT_TOKENS}-token cap (finish_reason={finish_reason!r})"
            )
        note_use()
        return content.strip()

    def ensure_runtime(self) -> None:
        """Start (or reuse) the single model process without translating."""
        self._ensure_runtime()

    def runtime_running(self) -> bool:
        """Whether this service still owns a live llama-server process."""
        runtime = self._runtime
        return runtime is not None and runtime.running

    def is_busy(self) -> bool:
        """Whether a POST or runtime start currently holds the request lock."""
        if not self._lock.acquire(blocking=False):
            return True
        self._lock.release()
        return False

    def _retry_smaller(
        self,
        group: str,
        spans: list[tuple[str, str]],
        target: str,
        cancel_event: threading.Event | None,
        max_tokens: int,
        depth: int,
        reason: str,
    ) -> str:
        """Split a rejected group at sentence boundaries and translate again."""
        if depth >= _MAX_TRUNCATION_RETRIES:
            raise TranslationError(f"{reason} after {depth} retries (input budget {max_tokens} tokens)")
        next_budget = max(_MIN_RETRY_INPUT_TOKENS, max_tokens // 2)
        sub_groups = group_chunks(group, next_budget)
        log.warning(
            "[TRANSLATE] %s for %d chars; splitting into %d groups (retry %d/%d, input budget %d tokens)",
            reason,
            len(group),
            len(sub_groups),
            depth + 1,
            _MAX_TRUNCATION_RETRIES,
            next_budget,
        )
        results = [
            self._translate_group(sub, spans, target, cancel_event, next_budget, depth + 1) for sub in sub_groups
        ]
        return join_translations(sub_groups, results)

    def _translate_group(
        self,
        group: str,
        spans: list[tuple[str, str]],
        target: str,
        cancel_event: threading.Event | None,
        max_tokens: int,
        depth: int = 0,
    ) -> str:
        """Translate one group; retry with smaller groups on a bad model answer.

        Group chunking bounds the INPUT. Two model failures are handled here:
        ``finish_reason == "length"`` (truncated answer) and a degenerate
        answer that echoes the marker-preservation instruction instead of
        translating. Neither is ever delivered as a final dictation.
        """
        if cancel_event is not None and cancel_event.is_set():
            raise TranslationCancelledError("translation cancelled before group")
        group_spans = [(marker, original) for marker, original in spans if marker in group]
        prompt = build_user_prompt(group, target, self.glossary, tuple(marker for marker, _ in group_spans))
        try:
            translated = self._complete(prompt, cancel_event=cancel_event)
        except TranslationOutputTruncatedError:
            return self._retry_smaller(group, spans, target, cancel_event, max_tokens, depth, "output cap hit")
        if cancel_event is not None and cancel_event.is_set():
            raise TranslationCancelledError("translation cancelled after a group answered")
        if not translated:
            raise TranslationError("translation chunk response was empty")
        if not _plausible_translation(translated):
            return self._retry_smaller(
                group, spans, target, cancel_event, max_tokens, depth, "implausible model output"
            )
        return restore_spans(translated, group_spans)

    def _translate_groups(
        self,
        protected: str,
        spans: list[tuple[str, str]],
        target: str,
        cancel_event: threading.Event | None,
        max_tokens: int,
    ) -> str:
        """Translate over-long text as groups through the one loaded runtime."""
        groups = group_chunks(protected, max_tokens)
        results = [self._translate_group(group, spans, target, cancel_event, max_tokens) for group in groups]
        return join_translations(groups, results)

    def translate(
        self,
        text: str,
        target_code: str,
        *,
        cancel_event: threading.Event | None = None,
    ) -> str:
        """Translate one Stage A text; returns the source unchanged on error.

        Short text takes one call exactly as before. Only text that would
        exceed the model context is grouped; a failure in any group keeps the
        whole original text and raises one notice. Cancellation is not a
        failure.
        """
        global _translation_failed_notified
        if cancel_event is not None and cancel_event.is_set():
            raise TranslationCancelledError("translation cancelled before start")
        target = normalize_language_code(target_code)
        if not target or not text.strip():
            return text
        protected, spans = protect_spans(text)
        budget = SAFE_INPUT_TOKENS
        try:
            if estimate_tokens(protected) <= budget:
                # One call for short text, but still retry with smaller groups
                # if the model stops at the OUTPUT cap (long Arabic -> English).
                result = self._translate_group(protected, spans, target, cancel_event, budget)
            else:
                result = self._translate_groups(protected, spans, target, cancel_event, budget)
        except TranslationCancelledError:
            raise
        except TranslationError as exc:
            log.warning("[TRANSLATE] %s; keeping original text", exc)
            notify_translation_failure(_app_ref)
            return text
        except Exception:
            log.exception("[TRANSLATE] unexpected failure; keeping original text")
            notify_translation_failure(_app_ref)
            return text
        with _translation_failed_lock:
            _translation_failed_notified = False
            _translation_model_missing_notified = False
        return result

    def translate_batch(
        self,
        texts: list[str],
        target_code: str,
        *,
        cancel_event: threading.Event | None = None,
    ) -> list[str]:
        """Translate several already-decided texts through one loaded runtime.

        This is an opt-in helper for callers that own chunking (e.g. the
        benchmark). The dictation path keeps short text in one call and only
        groups text that would exceed the context; it never uses this method.
        """
        if cancel_event is not None and cancel_event.is_set():
            raise TranslationCancelledError("batch cancelled before start")
        return [self.translate(text, target_code, cancel_event=cancel_event) for text in texts]

    def stop(self) -> None:
        """Stop the owned runtime; safe to call twice.

        Waits for any in-flight request: terminating the process mid-POST would
        turn a healthy translation into a spurious failure.
        """
        with self._lock:
            runtime = self._runtime
            if runtime is not None:
                runtime.stop()
                self._runtime = None


_SERVICE: TranslationService | None = None
_SERVICE_KEY: tuple[object, ...] | None = None
_SERVICE_LOCK = threading.Lock()


def _service_key(config: Any) -> tuple[object, ...]:
    """The GPU flag is part of the key: a toggle retires the old process."""
    return (
        str(getattr(config, "translation_model", "") or ""),
        str(getattr(config, "translation_model_path", "") or ""),
        str(getattr(config, "translation_runtime_path", "") or ""),
        bool(getattr(config, "translation_gpu_enabled", True)),
        str(getattr(config, "translation_glossary", "") or ""),
    )


def get_service(config: Any) -> TranslationService:
    """Return the cached service, replacing it when translation settings change."""
    global _SERVICE, _SERVICE_KEY
    key = _service_key(config)
    with _SERVICE_LOCK:
        if _SERVICE is None or key != _SERVICE_KEY:
            if _SERVICE is not None:
                _SERVICE.stop()
            _SERVICE = TranslationService(config)
            _SERVICE_KEY = key
        return _SERVICE


def is_loaded(config: Any) -> bool:
    """True only when the cached runtime is live for THESE exact settings."""
    with _SERVICE_LOCK:
        return _SERVICE is not None and _service_key(config) == _SERVICE_KEY and _SERVICE.runtime_running()


def service_is_busy() -> bool:
    """True while a POST or runtime start holds the service request lock."""
    with _SERVICE_LOCK:
        service = _SERVICE
    return service is not None and service.is_busy()


def stop_cached_service() -> None:
    """Unload the runtime, keeping the service and its settings key intact."""
    with _SERVICE_LOCK:
        if _SERVICE is not None:
            _SERVICE.stop()


def prewarm(config: Any) -> bool:
    """Explicit best-effort load via the shared lifecycle; never downloads."""
    from voice_typer.server import model_lifecycle
    from voice_typer.server.translation import lifecycle

    if not bool(getattr(config, "translation_enabled", False)) or not _model_is_installed(config):
        return False
    lifecycle.register()
    policy = model_lifecycle.get(lifecycle.KIND)
    if policy is None:
        return False
    try:
        return bool(policy.is_loaded(config) or policy.load(config))
    except Exception:
        log.warning("[TRANSLATE] explicit load failed; Stage B stays lazy", exc_info=True)
        return False


def translate_text(
    text: str,
    config: Any,
    target_code: str,
    spoken_code: str = "",
    app: Any | None = None,
    *,
    cancel_event: threading.Event | None = None,
) -> str:
    """Entry point used by the dictation pipeline's TranslationStage.

    ``app`` is optional and only used to surface a standalone-mode failure
    toast; the translation decision itself never depends on it.
    """
    _bind_app(app)
    if cancel_event is not None and cancel_event.is_set():
        raise TranslationCancelledError("translation cancelled before start")
    target = normalize_language_code(target_code)
    spoken = normalize_language_code(spoken_code or str(getattr(config, "language", "") or ""))
    if not bool(getattr(config, "translation_enabled", False)):
        return text
    if target and target not in TRANSLATION_TARGETS:
        log.warning("[TRANSLATE] unsupported target %r; keeping original text", target)
        notify_translation_failure(app)
        return text
    if not needs_translation(text, target, spoken):
        return text
    spec = resolve_spec(str(getattr(config, "translation_model", "") or ""))
    if not _model_is_installed(config):
        # Fast refusal: no service construction, no process start, no download.
        # The original text is always kept and the user gets one actionable
        # notice instead of a raw TranslationError. No notice when Stage B
        # would have been skipped anyway (same language / empty text).
        log.warning("[TRANSLATE] %s not installed; keeping original text", spec.label)
        _notify_translation_model_missing(app)
        return text
    try:
        return get_service(config).translate(text, target, cancel_event=cancel_event)
    except TranslationCancelledError:
        raise
    except TranslationError as exc:
        log.warning("[TRANSLATE] %s; keeping original text", exc)
        notify_translation_failure(app)
        return text
    except Exception:
        log.exception("[TRANSLATE] unexpected failure; keeping original text")
        notify_translation_failure(app)
        return text


def shutdown() -> None:
    """Stop the cached runtime at process exit."""
    global _SERVICE, _SERVICE_KEY, _translation_failed_notified, _translation_model_missing_notified
    with _SERVICE_LOCK:
        if _SERVICE is not None:
            _SERVICE.stop()
        _SERVICE = None
        _SERVICE_KEY = None
    with _translation_failed_lock:
        _translation_failed_notified = False
        _translation_model_missing_notified = False


atexit.register(shutdown)
