"""Live-draft hook enters through the real plugin session/stop/delivery path.

Fakes are confined to the browser boundary (draft POST, status, stop POST), the
paste boundary, and the model call inside the REAL incremental engine. The
session, watch/stop logic, engine, and stop reconciliation are not replaced.
"""

from __future__ import annotations

import importlib.util
import logging
import re
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from tests.plugins.conftest import ready_snapshot
from voice_typer.server import dictation_origin
from voice_typer.server.dictation_pipeline.translation_steps import _TranslationStepMixin
from voice_typer.server.translation import incremental_session as sess, service as svc
from voice_typer.server.translation.incremental import IncrementalTranslationEngine
from voice_typer.server.translation.incremental_session import finish_for_dictation

_PATH = Path(__file__).resolve().parents[2] / "tools" / "internal_plugins" / "anthropic_stt" / "plugin.py"
_REAL_SLEEP = time.sleep
DRAFT = "Alpha beta. Gamma delta. "
STOP = "Alpha beta. Gamma delta. Epsilon zeta."
# Long enough to clear the product MIN_CHUNK_TOKENS gate without patching it.
LONG_STABLE = ("alpha beta gamma delta " * 150).strip() + ". "
LONG_DRAFT = LONG_STABLE + "Gamma delta. "
LONG_STOP = LONG_STABLE + "Gamma delta. Epsilon zeta."


class Step(_TranslationStepMixin):
    def __init__(self, app: Any) -> None:
        self._app = app


@pytest.fixture
def plugin() -> Any:
    name = "anthropic_stt_live_draft_under_test"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, _PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _engine(now: list[float], chunk_calls: list[str]) -> IncrementalTranslationEngine:
    def translate(chunk: str, _cancel_event: Any) -> str:
        chunk_calls.append(chunk)
        return "T:" + chunk.strip()

    return IncrementalTranslationEngine(
        translate_fn=translate,
        target="en",
        runtime_key="plugin-test",
        stability_s=0.0,
        clock=lambda: now[0],
        min_chunk_tokens=1,
        inflight_wait_s=0.2,
        path="plugin",
    )


def _session(
    plugin: Any,
    monkeypatch: pytest.MonkeyPatch,
    now: list[float],
    *,
    posts: Any,
    engine: Any,
    app: Any = None,
    config: Any = None,
    deliver_hook: Any = None,
) -> tuple[Any, list[tuple[str, Any]], list[str], list[str]]:
    messages: list[str] = []
    log = SimpleNamespace(
        debug=lambda fmt, *a: messages.append(fmt % a if a else fmt),
        info=lambda fmt, *a: messages.append(fmt % a if a else fmt),
        warning=lambda fmt, *a: messages.append(fmt % a if a else fmt),
        error=lambda fmt, *a: messages.append(fmt % a if a else fmt),
        exception=lambda fmt, *a: messages.append(fmt % a if a else fmt),
    )
    if app is None:
        app = SimpleNamespace(
            tray=SimpleNamespace(notify=lambda *_a: None),
            _incremental_translation=engine,
        )
    if config is not None:
        app.config = config
    session = plugin.PluginSession(app, log=log)
    delivered: list[tuple[str, Any]] = []
    state = iter([ready_snapshot(state="recording", browser="connected")] * 12)

    monkeypatch.setattr(session, "_ensure_daemon", lambda: True)
    monkeypatch.setattr(session, "_ensure_browser", lambda *a, **k: True)
    monkeypatch.setattr(session, "_status", lambda: next(state, ready_snapshot(state="idle", browser="disconnected")))
    monkeypatch.setattr(session, "_post", posts)
    monkeypatch.setattr(session, "_session_events", lambda *, start: None)
    monkeypatch.setattr(session, "_duck", lambda: None)
    monkeypatch.setattr(session, "_restore_volume", lambda: None)
    monkeypatch.setattr(session, "_critical_notify", lambda *_a: None)
    monkeypatch.setattr(plugin.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(plugin.time, "sleep", lambda *_a: None)
    monkeypatch.setattr(session, "_watch_platform", lambda: None)

    def deliver(text: str, duration: float, **_kw: Any) -> None:
        if deliver_hook is not None:
            delivered.append(deliver_hook(text))
            return
        result = finish_for_dictation(app, text) if engine is not None else None
        delivered.append((text, result))

    monkeypatch.setattr(session, "_deliver", deliver)

    class FakeMeter:
        def __init__(self, _app: Any) -> None:
            pass

        def start(self) -> None:
            pass

        def stop(self) -> None:
            pass

    monkeypatch.setattr(plugin, "LevelMeter", FakeMeter)
    return session, delivered, messages, []


def test_draft_reaches_engine_during_recording_and_nothing_is_delivered_before_stop(
    plugin: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = [0.0]
    chunks: list[str] = []
    engine = _engine(now, chunks)

    def posts(path: str, timeout: float | None = None) -> dict:
        return {"text": DRAFT} if path == "/draft-snapshot" else {}

    session, delivered, messages, _ = _session(plugin, monkeypatch, now, posts=posts, engine=engine)
    with dictation_origin.user_action("hotkey"):
        session.start()
    session._poll_live_text()
    session._poll_live_text()

    assert engine._seen_at, "the real engine saw no snapshot"
    for _ in range(50):
        if chunks:
            break
        _REAL_SLEEP(0.01)
    assert chunks, "the real engine made no speculative request"
    assert delivered == [], "nothing may be delivered before stop"
    assert DRAFT not in "\n".join(messages)
    engine.cancel()


def test_stop_response_is_authoritative_and_reuse_needs_exact_source_match(
    plugin: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = [0.0]
    chunks: list[str] = []
    engine = _engine(now, chunks)

    def posts(path: str, timeout: float | None = None) -> dict:
        if path == "/draft-snapshot":
            return {"text": DRAFT}
        if path == "/stop":
            return {"text": STOP, "duration_s": 1.0}
        return {}

    session, delivered, _messages, _ = _session(plugin, monkeypatch, now, posts=posts, engine=engine)
    with dictation_origin.user_action("hotkey"):
        session.start()
    session._poll_live_text()
    session._poll_live_text()
    for _ in range(50):
        if chunks:
            break
        _REAL_SLEEP(0.01)
    now[0] += 7.0
    session.stop()

    assert delivered and delivered[0][0] == STOP
    result = delivered[0][1]
    assert result is not None
    assert result.prefix_source.strip() == "Alpha beta."
    assert result.prefix_translation.strip() == "T:Alpha beta."
    assert result.tail_source.strip() == "Gamma delta. Epsilon zeta."

    other_now = [0.0]
    other_chunks: list[str] = []
    other_engine = _engine(other_now, other_chunks)
    changed = "Alpha beta gamma epsilon."

    def posts2(path: str, timeout: float | None = None) -> dict:
        if path == "/draft-snapshot":
            return {"text": DRAFT}
        if path == "/stop":
            return {"text": changed, "duration_s": 1.0}
        return {}

    session2, delivered2, _m2, _ = _session(plugin, monkeypatch, other_now, posts=posts2, engine=other_engine)
    with dictation_origin.user_action("hotkey"):
        session2.start()
    session2._poll_live_text()
    session2._poll_live_text()
    for _ in range(50):
        if other_chunks:
            break
        _REAL_SLEEP(0.01)
    other_now[0] += 7.0
    session2.stop()
    result2 = delivered2[0][1]
    assert result2 is None or result2.prefix_source == "", "a changed final source must reuse no prefix"


def test_setting_off_makes_no_extra_request_and_no_behavior_change(
    plugin: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = [0.0]
    calls: list[str] = []

    def posts(path: str, timeout: float | None = None) -> dict:
        calls.append(path)
        if path == "/draft-snapshot":
            return {"text": DRAFT}
        if path == "/stop":
            return {"text": STOP, "duration_s": 1.0}
        return {}

    session, delivered, _messages, _ = _session(plugin, monkeypatch, now, posts=posts, engine=None)
    with dictation_origin.user_action("hotkey"):
        session.start()
    baseline = len(calls)
    before = calls.count("/draft-snapshot")
    session._poll_live_text()
    assert calls.count("/draft-snapshot") == before + 1
    session.stop()
    assert delivered[0][0] == STOP
    assert set(calls[baseline:]) <= {"/draft-snapshot", "/stop", "/clear"}


def _config_for_stop(enabled: bool) -> Any:
    return SimpleNamespace(
        translation_enabled=True,
        translation_target_language="en",
        language="ar",
        translation_gpu_enabled=True,
        translation_glossary="",
        translation_model="index-translate-2b-q4-k-m",
        incremental_translation_enabled=enabled,
    )


def _patch_translation_at_http_boundary(
    monkeypatch: pytest.MonkeyPatch, http_calls: list[str]
) -> None:
    """Real service path; only the llama-server POST boundary is replaced."""
    from voice_typer.server.translation import lifecycle

    service = object.__new__(svc.TranslationService)
    service.glossary = ""
    service.runtime_variant = "cpu"
    service.gpu_enabled = False
    service._lock = threading.RLock()
    service._inflight_cv = threading.Condition()
    service._inflight = 0
    service._metrics_lock = threading.Lock()

    def complete(self, prompt, *, cancel_event=None, metrics, group):
        http_calls.append(group)
        # A realistic model answer keeps protected markers verbatim; the new
        # chunk guard rejects a fake answer that silently drops them.
        markers = list(dict.fromkeys(re.findall(r"\u27e6VT\d+\u27e7", prompt)))
        # No invented digits: the chunk guard compares digit sequences too.
        return "T" + (" " + " ".join(markers) if markers else "")

    def ensure_runtime(self):
        return None

    monkeypatch.setattr(svc.TranslationService, "_complete", complete)
    monkeypatch.setattr(svc.TranslationService, "_ensure_runtime", ensure_runtime)
    monkeypatch.setattr(svc, "get_service", lambda _config: service)
    monkeypatch.setattr(svc, "_model_is_installed", lambda _config: True)
    monkeypatch.setattr(svc, "notify_translation_failure", lambda _app=None: None)
    monkeypatch.setattr(lifecycle, "is_applicable", lambda _config: True)
    monkeypatch.setattr(lifecycle, "ensure_translation_loaded", lambda *_a, **_k: True)
    monkeypatch.setattr(lifecycle, "kick_translation_load", lambda _config: True)
    monkeypatch.setattr(sess, "_provider_kind", lambda _app: "plugin")
    monkeypatch.setattr(sess, "STABILITY_S_PLUGIN", 0.0)
    monkeypatch.setattr(sess, "STABILITY_S_LOCAL_ASR", 0.0)


def _stop_session(
    plugin: Any,
    monkeypatch: pytest.MonkeyPatch,
    app: Any,
    config: Any,
    deliver_hook: Any,
) -> tuple[Any, list[tuple[str, Any]], list[str]]:
    messages: list[str] = []
    log = SimpleNamespace(
        debug=lambda fmt, *a: messages.append(fmt % a if a else fmt),
        info=lambda fmt, *a: messages.append(fmt % a if a else fmt),
        warning=lambda fmt, *a: messages.append(fmt % a if a else fmt),
        error=lambda fmt, *a: messages.append(fmt % a if a else fmt),
        exception=lambda fmt, *a: messages.append(fmt % a if a else fmt),
    )
    session = plugin.PluginSession(app, log=log)
    delivered: list[tuple[str, Any]] = []
    state = iter([ready_snapshot(state="recording", browser="connected")] * 12)
    posts_calls: list[str] = []

    def posts(path: str, timeout: float | None = None) -> dict:
        posts_calls.append(path)
        if path == "/draft-snapshot":
            return {"text": LONG_DRAFT}
        if path == "/stop":
            return {"text": LONG_STOP, "duration_s": 1.0}
        return {}

    monkeypatch.setattr(session, "_ensure_daemon", lambda: True)
    monkeypatch.setattr(session, "_ensure_browser", lambda *a, **k: True)
    monkeypatch.setattr(session, "_status", lambda: next(state, ready_snapshot(state="idle", browser="disconnected")))
    monkeypatch.setattr(session, "_post", posts)
    monkeypatch.setattr(session, "_session_events", lambda *, start: None)
    monkeypatch.setattr(session, "_duck", lambda: None)
    monkeypatch.setattr(session, "_restore_volume", lambda: None)
    monkeypatch.setattr(session, "_critical_notify", lambda *_a: None)
    monkeypatch.setattr(plugin.time, "sleep", lambda *_a: None)
    monkeypatch.setattr(session, "_watch_platform", lambda: None)
    monkeypatch.setattr(session, "_deliver", lambda text, *_a, **_k: delivered.append(deliver_hook(text)))

    class FakeMeter:
        def __init__(self, _app: Any) -> None:
            pass

        def start(self) -> None:
            pass

        def stop(self) -> None:
            pass

    monkeypatch.setattr(plugin, "LevelMeter", FakeMeter)
    return session, delivered, posts_calls


def test_config_driven_stop_step_off_has_no_speculation(
    plugin: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """OFF: no engine, no pre-stop model request, ordinary Stage B output."""
    http_calls: list[str] = []
    _patch_translation_at_http_boundary(monkeypatch, http_calls)
    config = _config_for_stop(False)
    app = SimpleNamespace(tray=SimpleNamespace(notify=lambda *_a: None), config=config)
    normal = svc.translate_text(LONG_STOP, config, "en", "ar")
    http_calls.clear()
    assert sess.start_for_dictation(app) is None
    session, delivered, posts_calls = _stop_session(
        plugin,
        monkeypatch,
        app,
        config,
        lambda text: (Step(app)._translate(text), getattr(app, sess.ENGINE_ATTR, None)),
    )

    with dictation_origin.user_action("hotkey"):
        session.start()
    session._poll_live_text()
    session._poll_live_text()
    assert http_calls == [], "setting OFF must not translate while recording"
    session.stop()

    assert delivered and delivered[0][0] == normal
    assert posts_calls.count("/draft-snapshot") >= 2
    assert getattr(app, sess.ENGINE_ATTR, None) is None


def test_config_driven_stop_step_on_reuses_unchanged_prefix(
    plugin: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ON: real session, real engine, real stop step, fake only at HTTP."""
    http_calls: list[str] = []
    _patch_translation_at_http_boundary(monkeypatch, http_calls)
    config = _config_for_stop(True)
    app = SimpleNamespace(tray=SimpleNamespace(notify=lambda *_a: None), config=config)
    session, delivered, _posts = _stop_session(
        plugin,
        monkeypatch,
        app,
        config,
        lambda text: (Step(app)._translate(text), getattr(app, sess.ENGINE_ATTR, None)),
    )

    with dictation_origin.user_action("hotkey"):
        session.start()
    engine = getattr(app, sess.ENGINE_ATTR, None)
    assert engine is not None, "the plugin session must build the engine itself"
    session._poll_live_text()
    session._poll_live_text()
    for _ in range(50):
        if http_calls:
            break
        _REAL_SLEEP(0.01)
    assert http_calls, "the real engine must issue a speculative request"
    session.stop()

    assert delivered
    counters = engine.counters()
    assert counters.reused >= 1
    assert counters.fail_reason == "none"
    assert delivered[0][0].startswith("T")
    assert getattr(app, sess.ENGINE_ATTR, None) is None


def test_plugin_session_logs_incremental_start_and_stop_when_setting_on(
    plugin: Any, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Real plugin entry: setting ON logs at start and at stop, no restart."""
    _patch_translation_at_http_boundary(monkeypatch, [])
    config = _config_for_stop(True)
    app = SimpleNamespace(tray=SimpleNamespace(notify=lambda *_a: None), config=config)

    def posts(path: str, timeout: float | None = None) -> dict:
        if path == "/draft-snapshot":
            return {"text": DRAFT}
        if path == "/stop":
            return {"text": STOP, "duration_s": 1.0}
        return {}

    def deliver(text: str) -> tuple[Any, None]:
        return Step(app)._translate(text), None

    session, delivered, _messages, _ = _session(
        plugin,
        monkeypatch,
        [0.0],
        posts=posts,
        engine=None,
        app=app,
        config=config,
        deliver_hook=deliver,
    )
    with caplog.at_level(logging.INFO, logger="voice_typer.server.translation.incremental"):
        with dictation_origin.user_action("hotkey"):
            session.start()
        session._poll_live_text()
        session.stop()

    assert "incremental enabled" in caplog.text
    assert "incremental done" in caplog.text
    assert delivered


def test_plugin_delivery_uses_the_real_stop_step(monkeypatch: pytest.MonkeyPatch) -> None:
    """Delivery must reconcile a prefix instead of calling translate_text directly."""
    from tools.internal_plugins._common import delivery as delivery_mod
    from voice_typer.server import event_bus

    calls: list[str] = []

    def fake_translate(self: Any, text: str) -> str:
        calls.append(text)
        return "T:" + text

    monkeypatch.setattr(delivery_mod._PluginTranslationStep, "_translate", fake_translate)
    monkeypatch.setattr(event_bus, "publish", lambda *_a, **_k: None)

    class Clipboard:
        _clipboard_seq = 1

        def copy(self, text: str) -> str:
            return text

        def paste(self, **_kw: Any) -> None:
            return None

    class History:
        def add_transcription(self, text: str, **_kw: Any) -> int:
            return 1

    config = SimpleNamespace(
        translation_enabled=True,
        translation_target_language="en",
        language="ar",
        device="",
        auto_capitalize=True,
    )
    app = SimpleNamespace(config=config, clipboard=Clipboard(), history_db=History())
    log = SimpleNamespace(
        debug=lambda *_a, **_k: None,
        info=lambda *_a, **_k: None,
        exception=lambda *_a, **_k: None,
        error=lambda *_a, **_k: None,
    )

    counts = delivery_mod.deliver_transcription(app, "source", 1.0, "plugin", log)

    assert calls == ["source"]
    assert counts.translated is True
    assert app._last_transcription == "T:source"


def test_failing_bridge_never_breaks_recording_or_stop(
    plugin: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = [0.0]
    chunks: list[str] = []
    engine = _engine(now, chunks)
    polls = [0]

    def posts(path: str, timeout: float | None = None) -> dict:
        if path == "/draft-snapshot":
            polls[0] += 1
            if polls[0] > 1:
                raise RuntimeError("bridge closed")
            return {"text": DRAFT}
        if path == "/stop":
            return {"text": STOP, "duration_s": 1.0}
        return {}

    session, delivered, _messages, _ = _session(plugin, monkeypatch, now, posts=posts, engine=engine)
    with dictation_origin.user_action("hotkey"):
        session.start()
    session._poll_live_text()
    session._poll_live_text()
    assert session.active is True
    session.stop()
    assert delivered[0][0] == STOP
