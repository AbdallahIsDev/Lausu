"""Draft-stall watchdog: speech continues but the draft stopped growing.

Real session entry (``PluginSession.start``/``stop``/``cancel``) with fakes
only at the browser/mic boundary: ``_post``/``_status`` fake the bridge, the
bubble's ``is_speaking`` flag fakes the LevelMeter output, and a fake clock
drives every timer. The watch loop is run synchronously to completion, so a
"no notice" outcome is proven by the finished loop having advanced the fake
clock well past the threshold — never by a fixed real-time sleep (C-TEST-16).
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from tests.plugins.conftest import ready_snapshot
from voice_typer.server import dictation_origin, event_bus

_PATH = Path(__file__).resolve().parents[2] / "tools" / "internal_plugins" / "anthropic_stt" / "plugin.py"
_ELAPSED_RE = re.compile(r"elapsed=(\d{2,}):(\d{2})")


@pytest.fixture
def plugin(monkeypatch):
    name = "anthropic_stt_stall_watchdog_under_test"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, _PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class _Log:
    def __init__(self):
        self.records = []

    def _record(self, level, fmt, args, kwargs):
        self.records.append((level, fmt % args if args else fmt))

    def debug(self, fmt, *args, **kwargs):
        self._record("DEBUG", fmt, args, kwargs)

    def info(self, fmt, *args, **kwargs):
        self._record("INFO", fmt, args, kwargs)

    def warning(self, fmt, *args, **kwargs):
        self._record("WARNING", fmt, args, kwargs)

    def error(self, fmt, *args, **kwargs):
        self._record("ERROR", fmt, args, kwargs)

    def exception(self, fmt, *args, **kwargs):
        self._record("ERROR", fmt, args, kwargs)


def _build(plugin, monkeypatch, *, draft_fn, speaking=True):
    """A started-ready session wired to fakes; returns handles for asserts."""
    now = [1000.0]
    monkeypatch.setattr(plugin.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(plugin.time, "sleep", lambda s: now.__setitem__(0, now[0] + s))
    monkeypatch.setattr(plugin, "_PLATFORM_WATCH_GRACE_S", 0.0)
    monkeypatch.setattr(plugin, "_PLATFORM_WATCH_POLL_S", 1.0)

    tray_notes = []
    bubble = SimpleNamespace(is_speaking=speaking)
    app = SimpleNamespace(
        tray=SimpleNamespace(notify=lambda title, msg: tray_notes.append((title, msg))),
        _waveform_bubble=bubble,
    )
    log = _Log()
    session = plugin.PluginSession(app, log=log)

    failures = []
    monkeypatch.setattr(
        event_bus, "publish", lambda ev: failures.append(ev) if ev.get("type") == "plugin_failure" else None
    )

    # Capture the real watch loop, then neutralise the thread start() spawns;
    # each test drives the real loop synchronously instead.
    real_watch = type(session)._watch_platform.__get__(session, type(session))

    calls = []
    deliveries = []

    def post(path, timeout=None):
        calls.append(path)
        if path == "/draft-snapshot":
            return {"text": draft_fn(), "source": "live-selector"}
        if path == "/stop":
            return {"text": "final words here", "duration_s": 12.0, "auto_stopped": False}
        return {}

    # Status mode: recording until the watch budget runs out, then lost, so
    # the real loop always terminates through its browser-lost exit.
    mode = {"limit": None, "seen": 0}

    def status():
        mode["seen"] += 1
        if mode["limit"] is not None and mode["seen"] > mode["limit"]:
            return ready_snapshot(state="no-page", browser="disconnected")
        return ready_snapshot(state="recording", browser="connected")

    class FakeMeter:
        def __init__(self, app):
            pass

        def start(self):
            pass

        def stop(self):
            pass

    monkeypatch.setattr(plugin, "LevelMeter", FakeMeter)
    monkeypatch.setattr(session, "_ensure_daemon", lambda: True)
    monkeypatch.setattr(session, "_ensure_browser", lambda *a, **k: True)
    monkeypatch.setattr(session, "_status", status)
    monkeypatch.setattr(session, "_post", post)
    monkeypatch.setattr(session, "_session_events", lambda *, start: None)
    monkeypatch.setattr(session, "_duck", lambda: None)
    monkeypatch.setattr(session, "_restore_volume", lambda: None)
    monkeypatch.setattr(session, "_deliver", lambda *a, **k: deliveries.append((a, k)))
    monkeypatch.setattr(session, "_watch_platform", lambda: None)
    return SimpleNamespace(
        session=session,
        now=now,
        log=log,
        tray_notes=tray_notes,
        failures=failures,
        calls=calls,
        deliveries=deliveries,
        bubble=bubble,
        mode=mode,
        real_watch=real_watch,
    )


def _stall_notes(h):
    return [msg for _title, msg in h.tray_notes if "stopped transcribing" in msg]


def _start(h):
    h.mode["seen"] = 0
    h.mode["limit"] = None
    with dictation_origin.user_action("hotkey"):
        h.session.start()
    assert h.session.active is True


def _run_watch(h, *, iterations):
    """Run the real watch loop until its lost-browser exit (fake-clock bound)."""
    h.mode["seen"] = 0
    h.mode["limit"] = iterations
    h.real_watch()


def _stall_lines(h):
    return [m for level, m in h.log.records if level == "INFO" and "draft stalled" in m]


def test_stall_with_speech_warns_once_and_never_auto_stops(plugin, monkeypatch):
    h = _build(plugin, monkeypatch, draft_fn=lambda: "hello world", speaking=True)
    _start(h)
    _run_watch(h, iterations=200)  # ~200 s of fake time, threshold is 90 s

    notes = _stall_notes(h)
    assert len(notes) == 1, h.tray_notes
    msg = notes[0]
    assert "Stop now" in msg
    stall_events = [
        ev["data"]["message"] for ev in h.failures if "stopped transcribing" in ev["data"]["message"]
    ]
    assert stall_events == [msg]
    lines = _stall_lines(h)
    assert len(lines) == 1, lines
    assert _ELAPSED_RE.search(lines[0]), lines[0]
    minutes, seconds = _ELAPSED_RE.search(lines[0]).groups()
    assert int(minutes) * 60 + int(seconds) >= 90
    assert "silent_for=" in lines[0]
    # The watchdog only warns: it never stops or cancels the capture itself.
    assert "/stop" not in h.calls
    assert "/cancel" not in h.calls


def test_continued_stall_same_cycle_does_not_warn_twice(plugin, monkeypatch):
    h = _build(plugin, monkeypatch, draft_fn=lambda: "hello world", speaking=True)
    _start(h)
    _run_watch(h, iterations=400)
    assert len(_stall_notes(h)) == 1
    assert len(_stall_lines(h)) == 1


def test_draft_keeps_changing_never_warns_and_logs_elapsed(plugin, monkeypatch):
    count = [0]

    def growing():
        count[0] += 1
        return " ".join(["word"] * count[0])

    h = _build(plugin, monkeypatch, draft_fn=growing, speaking=True)
    _start(h)
    _run_watch(h, iterations=90)

    assert _stall_notes(h) == []
    assert _stall_lines(h) == []
    read_lines = [m for _level, m in h.log.records if "draft snapshot read" in m]
    assert read_lines, "growing draft must produce snapshot read lines"
    assert all(_ELAPSED_RE.search(m) for m in read_lines), read_lines
    elapsed = [
        int(m_) * 60 + int(s_) for m_, s_ in (_ELAPSED_RE.search(m).groups() for m in read_lines)
    ]
    assert max(elapsed) >= 30, read_lines


def test_no_speech_no_warning_during_a_quiet_pause(plugin, monkeypatch):
    h = _build(plugin, monkeypatch, draft_fn=lambda: "hello world", speaking=False)
    _start(h)
    _run_watch(h, iterations=200)
    assert _stall_notes(h) == []
    assert _stall_lines(h) == []


def test_new_cycle_resets_the_one_warning(plugin, monkeypatch):
    h = _build(plugin, monkeypatch, draft_fn=lambda: "hello world", speaking=True)
    _start(h)
    _run_watch(h, iterations=200)
    assert len(_stall_notes(h)) == 1

    _start(h)  # second cycle on the same session object
    _run_watch(h, iterations=200)
    assert len(_stall_notes(h)) == 2  # one per cycle, never two in one cycle
    assert len(_stall_lines(h)) == 2


def test_cancel_before_threshold_never_warns(plugin, monkeypatch):
    h = _build(plugin, monkeypatch, draft_fn=lambda: "hello world", speaking=True)
    _start(h)
    assert h.session.cancel() is True
    h.real_watch()  # loop sees the ended cycle and exits without warning
    assert _stall_notes(h) == []
    assert _stall_lines(h) == []


def test_stop_before_threshold_never_warns(plugin, monkeypatch):
    h = _build(plugin, monkeypatch, draft_fn=lambda: "hello world", speaking=True)
    _start(h)
    assert h.session.stop() is True
    h.real_watch()
    assert _stall_notes(h) == []
    assert _stall_lines(h) == []
