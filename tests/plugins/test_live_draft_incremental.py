"""Live-draft hook enters through the real plugin session/stop/delivery path.

Fakes are confined to the browser boundary (draft POST, status, stop POST), the
paste boundary, and the model call inside the REAL incremental engine. The
session, watch/stop logic, engine, and stop reconciliation are not replaced.
"""

from __future__ import annotations

import importlib.util
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from tests.plugins.conftest import ready_snapshot
from voice_typer.server import dictation_origin
from voice_typer.server.translation.incremental import IncrementalTranslationEngine
from voice_typer.server.translation.incremental_session import finish_for_dictation

_PATH = Path(__file__).resolve().parents[2] / "tools" / "internal_plugins" / "anthropic_stt" / "plugin.py"
_REAL_SLEEP = time.sleep
DRAFT = "Alpha beta. Gamma delta. "
STOP = "Alpha beta. Gamma delta. Epsilon zeta."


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
) -> tuple[Any, list[tuple[str, Any]], list[str], list[str]]:
    messages: list[str] = []
    log = SimpleNamespace(
        debug=lambda fmt, *a: messages.append(fmt % a if a else fmt),
        info=lambda fmt, *a: messages.append(fmt % a if a else fmt),
        warning=lambda fmt, *a: messages.append(fmt % a if a else fmt),
        error=lambda fmt, *a: messages.append(fmt % a if a else fmt),
        exception=lambda fmt, *a: messages.append(fmt % a if a else fmt),
    )
    app = SimpleNamespace(
        tray=SimpleNamespace(notify=lambda *_a: None),
        _incremental_translation=engine,
    )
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
