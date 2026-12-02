"""Plugin hotkey start: stage timings reach the log; model loads stay off-thread.

The owner's 2026-12-02 cycle had an unexplained 4.4 s between "page ready"
and "recording started". The daemon already measures the browser-side click
but only writes it into its own stdout file; this pins the bridge surfacing
that number plus the silent baseline draft read into lausu.log.
"""

from __future__ import annotations

import importlib.util
import logging
import sys
import threading
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest
from tests.plugins.conftest import ready_snapshot
from tools.internal_plugins._common.bridge import session as bridge_session
from voice_typer.server import dictation_gate, dictation_origin, model_lifecycle as ml
from voice_typer.server.model_lifecycle import CallablePolicy, idle, loading, registry

_PLUGIN_PATH = (
    __import__("pathlib").Path(__file__).resolve().parents[2]
    / "tools"
    / "internal_plugins"
    / "anthropic_stt"
    / "plugin.py"
)


@pytest.fixture
def plugin(monkeypatch: pytest.MonkeyPatch) -> Any:
    name = "anthropic_stt_start_timing_under_test"
    if name in sys.modules:
        module = sys.modules[name]
    else:
        spec = importlib.util.spec_from_file_location(name, _PLUGIN_PATH)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    monkeypatch.setattr(module, "ensure_daemon", lambda: True)
    return module


@pytest.fixture(autouse=True)
def isolated_lifecycle(monkeypatch: pytest.MonkeyPatch) -> Any:
    saved = {kind: registry.get(kind) for kind in registry.kinds()}
    registry._reset_for_tests()
    idle._reset_for_tests()
    loading._reset_for_tests()
    yield
    loading._reset_for_tests()
    idle._reset_for_tests()
    registry._reset_for_tests()
    for kind, policy in saved.items():
        registry.register(kind, policy)


class _LogCapture(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.messages.append(record.getMessage())


def _make_session(plugin: Any, monkeypatch: pytest.MonkeyPatch) -> tuple[Any, _LogCapture, list[str]]:
    capture = _LogCapture()
    logger = logging.getLogger("test.plugin.start.timing")
    logger.handlers[:] = [capture]
    logger.setLevel(logging.DEBUG)
    logger.propagate = False
    session = plugin.PluginSession(MagicMock(), log=logger)
    monkeypatch.setattr(session, "_ensure_daemon", lambda: True)
    monkeypatch.setattr(session, "_ensure_browser", lambda timeout=None, **_k: True)
    monkeypatch.setattr(session, "_watch_platform", lambda: None)
    monkeypatch.setattr(session, "_session_events", lambda *, start: None)
    monkeypatch.setattr(session, "_duck", lambda: None)
    monkeypatch.setattr(session, "_restore_volume", lambda: None)
    monkeypatch.setattr(session, "_notify", lambda *_a: None)

    class FakeMeter:
        def __init__(self, app: Any) -> None:
            pass

        def start(self) -> None:
            pass

        def stop(self) -> None:
            pass

    monkeypatch.setattr(plugin, "LevelMeter", FakeMeter)
    monkeypatch.setattr(session, "_status", lambda: ready_snapshot())

    posts: list[str] = []

    def _post(path: str, timeout: float | None = None) -> dict:
        posts.append(path)
        if path == "/start":
            return {"ok": True, "logs": ["timing: start-ack=321ms"]}
        return {}

    monkeypatch.setattr(session, "_post", _post)
    monkeypatch.setattr(bridge_session.time, "sleep", lambda *_a: None)
    return session, capture, posts


class TestPluginStartTiming:
    def test_baseline_and_click_ack_are_logged_before_recording(
        self, plugin: Any, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        session, capture, posts = _make_session(plugin, monkeypatch)

        session.start()

        assert session.active is True
        assert posts[-1] == "/start"
        timing = [
            m
            for m in capture.messages
            if "cycle=#1" in m and ("baseline draft snapshot" in m or "mic click acknowledged" in m)
        ]
        assert len(timing) == 2, capture.messages
        assert "baseline draft snapshot" in timing[0], timing
        assert "start-ack=321ms" in timing[1], timing
        assert any("recording started (cycle=#1" in m for m in capture.messages)
        assert capture.messages.index(timing[0]) < capture.messages.index(timing[1])
        assert capture.messages.index(timing[1]) < next(
            i for i, m in enumerate(capture.messages) if "recording started (cycle=#1" in m
        )

    def test_a_slow_translation_load_does_not_delay_plugin_start(
        self, plugin: Any, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        loading_started = threading.Event()
        release = threading.Event()
        finished = threading.Event()

        def _slow_load(_config: Any) -> bool:
            loading_started.set()
            release.wait(5.0)
            finished.set()
            return True

        ml.register(
            "translation",
            CallablePolicy(
                name="translation",
                applicable_fn=lambda _cfg: True,
                is_loaded_fn=lambda _cfg: False,
                load_fn=_slow_load,
            ),
        )
        app = SimpleNamespace(config=SimpleNamespace(model_idle_unload_minutes=0))
        with dictation_origin.user_action("hotkey"):
            assert dictation_gate.decide_toggle(app) == "start"

        session, _capture, _posts = _make_session(plugin, monkeypatch)
        session.start()

        # The recording is live while the translator is still loading on its
        # own daemon thread. No join, lock or await connects the two paths.
        assert session.active is True
        assert loading_started.wait(5.0)
        assert not finished.is_set()
        release.set()
        assert finished.wait(5.0)
