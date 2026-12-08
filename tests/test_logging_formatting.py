"""Regression tests for terminal log formatting."""

from __future__ import annotations

import ast
import logging
import sys
from pathlib import Path
from unittest.mock import MagicMock

# Mock heavy imports that require a display / hardware so the test can
for _mod in (
    "sounddevice",
    "pynput",
    "pynput.keyboard",
    "pystray",
    "pyperclip",
):
    if _mod not in sys.modules:
        sys.modules[_mod] = MagicMock()

from voice_typer.server.log import _TOPIC_COLOR, _ColorFormatter  # noqa: E402

_LOG_METHODS = {"debug", "info", "warning", "error", "exception", "critical"}


def _log_format_literals(module_path: Path) -> list[tuple[int, str]]:
    tree = ast.parse(module_path.read_text(encoding="utf-8"))
    literals: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if not isinstance(node.func, ast.Attribute):
            continue
        if node.func.attr not in _LOG_METHODS or not node.args:
            continue
        first_arg = node.args[0]
        if isinstance(first_arg, ast.Constant) and isinstance(first_arg.value, str):
            literals.append((first_arg.lineno, first_arg.value))
    return literals


def test_server_log_format_strings_are_cp1252_safe() -> None:
    """Windows cp1252 consoles must not drop server log lines."""
    server_dir = Path(__file__).parents[1] / "voice_typer" / "server"
    offenders: list[str] = []
    for module_path in server_dir.rglob("*.py"):
        for lineno, literal in _log_format_literals(module_path):
            try:
                literal.encode("cp1252")
            except UnicodeEncodeError as exc:
                offenders.append(f"{module_path.relative_to(server_dir)}:{lineno}: {exc}")

    assert offenders == []


def test_audio_log_topics_have_color_entries() -> None:
    """Known audio-path topics should render with explicit topic color."""
    expected = {
        "AUDIO_QUALITY": "38;5;215",
        "VOLUME": "38;5;111",
        "VAD": "38;5;245",
        "TTS": "38;5;213",
    }

    for topic, color_code in expected.items():
        assert _TOPIC_COLOR.get(topic) == color_code

        record = logging.LogRecord(
            name="voice_typer",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg=f"[{topic}] sample",
            args=(),
            exc_info=None,
        )
        formatted = _ColorFormatter().format(record)
        assert f"\033[{color_code}m" in formatted


def test_lifecycle_topics_have_color_entries() -> None:
    """`[LIFECYCLE]` and `[WORKER-LIFE]` must not render uncoloured."""
    expected = {
        "LIFECYCLE": "38;5;135",
        "WORKER-LIFE": "38;5;74",
    }
    for topic, color_code in expected.items():
        assert _TOPIC_COLOR.get(topic) == color_code
        record = logging.LogRecord(
            name="voice_typer",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg=f"[{topic}] sample",
            args=(),
            exc_info=None,
        )
        formatted = _ColorFormatter().format(record)
        assert f"\033[{color_code}m[{topic}] sample\033[0m" in formatted


def test_memory_topic_has_color_entry() -> None:
    """`[MEMORY]` preload-budget lines must render in their custom colour."""
    color_code = _TOPIC_COLOR.get("MEMORY")
    assert color_code == "38;5;201"
    record = logging.LogRecord(
        name="voice_typer",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="[MEMORY] translation preload: deferred (insufficient memory, free=4.0 GB, needed=5.0 GB)",
        args=(),
        exc_info=None,
    )
    formatted = _ColorFormatter().format(record)
    assert f"\033[{color_code}m[MEMORY]" in formatted


def test_audit_topics_have_color_entries() -> None:
    """Tags found emitting uncoloured in the 2026-12-05 audit get entries."""
    expected = {
        "GGUF": "38;5;45",
        "CUDA": "38;5;82",
        "READINESS": "38;5;159",
        "NOTICE": "38;5;186",
        "PROVIDER": "38;5;117",
        "CLI-ENDPOINT": "38;5;108",
        "worker_path": "38;5;173",
    }
    for topic, color_code in expected.items():
        assert _TOPIC_COLOR.get(topic) == color_code
        record = logging.LogRecord(
            name="voice_typer",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg=f"[{topic}] sample",
            args=(),
            exc_info=None,
        )
        formatted = _ColorFormatter().format(record)
        assert f"\033[{color_code}m[{topic}] sample\033[0m" in formatted


def test_dictation_gate_topic_has_color_entry() -> None:
    color_code = _TOPIC_COLOR["DICTATION-GATE"]
    assert color_code == "38;5;114"
    record = logging.LogRecord(
        name="voice_typer",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="[DICTATION-GATE] ignore-burst (generation=1)",
        args=(),
        exc_info=None,
    )
    formatted = _ColorFormatter().format(record)
    assert f"\033[{color_code}m" in formatted
    assert "ignore-burst (generation=1)" in formatted


def test_timeout_utils_topic_has_color_entry() -> None:
    """`[TIMEOUT-UTILS]` must not fall back to the uncoloured terminal body."""
    color_code = _TOPIC_COLOR["TIMEOUT-UTILS"]
    assert color_code == "38;5;102"

    # INFO and DEBUG take the topic-colour path; WARNING is full-line yellow.
    for level in (logging.INFO, logging.DEBUG):
        record = logging.LogRecord(
            name="voice_typer",
            level=level,
            pathname=__file__,
            lineno=1,
            msg="[TIMEOUT-UTILS] join_leaked_workers: sample",
            args=(),
            exc_info=None,
        )
        formatted = _ColorFormatter().format(record)
        assert f"\033[{color_code}m" in formatted


# ── Topic-colour families ──────────────────────────────────────────────
# One colour per feature family: labels may share a colour only when
# they belong to the same family (e.g. HOTKEY + NATIVE-HOTKEY). A new
# topic must be classified here, in exactly one family, before it can
# ship; recolouring a label into another family's colour fails below.
_TOPIC_FAMILIES: dict[str, set[str]] = {
    "model-engine": {
        "PARAKEET", "QWEN", "MODEL", "ASR_REGISTRY", "ASR_SETUP", "DPDFNET",
        "GTCRN", "HIGHPASS", "NOISE-SUPPRESS", "NOTCH", "QWEN-ONNX",
        "LOCAL_ONNX", "NOISE-GATE", "GGUF",
    },
    "gpu": {"CUDA-PROBE", "CUDA-DLL", "GPU", "DEVICE", "CUDA"},
    "hotkey": {
        "HOTKEY", "HOTKEY FIRED", "HOTKEY FALLBACK", "HOTKEY BLOCKED",
        "HOTKEY-WAYLAND", "KEYBOARD_OWNERSHIP", "NATIVE-HOTKEY", "SHORTCUTS",
    },
    "recording": {"RECORDING", "RECORDER", "VAD"},
    "mic-audio": {
        "AUDIO_QUALITY", "MIC", "MIC-WATCHER", "MIC-WATCHER-CA", "MIC-GUARD",
        "LEVEL-MON", "AUDIO-CHAIN", "AUDIO-MIC", "AUDIO-PROC", "XRUN",
        "AUDIO", "MIC-VOLUME", "MIC-VOLUME-LINUX", "MIC-VOLUME-MAC",
        "MIC-VOLUME-WIN", "SOUND",
    },
    "volume": {"VOLUME", "VOLUME-LINUX", "VOLUME-MAC", "VOLUME-WIN"},
    "perf": {"PERF", "PIPELINE-PERF"},
    "security": {
        "SECURITY", "REDACT-DEFENSE", "DISPATCH-ALLOWLIST", "PERMISSION",
        "CREDENTIAL", "CREDENTIAL_STORE",
    },
    "crash": {"CRASH", "CRASH-BUF", "FATAL", "VOLUME-CRASH"},
    "shutdown": {"SHUTDOWN", "QUIT", "RESTART", "UNINSTALL", "EXIT-SHUTDOWN"},
    "dictation": {"DICTATION", "DICTATION-GATE", "CANCEL", "PAUSE"},
    "translation": {"TRANSLATE"},
    "transcribe-delivery": {
        "TRANSCRIBE", "CLIPBOARD", "CLIPBOARD-AUDIT", "CLIPBOARD-SNAPSHOT",
        "REPASTE", "UNDO", "STREAMING",
    },
    "tts": {"TTS"},
    "llm": {"LLM_POLISH", "AI_ENHANCE", "CHAT"},
    "startup-process": {
        "STARTUP", "INIT", "START", "PREWARM", "MAIN", "SUPERVISOR",
        "KILL-TREE", "AUTOSTART", "SETUP", "LAUNCHER", "DEV", "MIGRATE",
        "PROC-CHAIN",
    },
    "worker": {
        "WORKER", "WORKER-DEV", "WORKER-INIT", "WORKER-PATH", "WORKER-LIFE",
        "worker_path", "READINESS",
    },
    "ws-transport": {
        "WS", "WS-AUTH", "WS-READER", "WS-WRITER", "SIDECAR-WS",
        "SIDECAR-DEV", "SIDECAR-ENV", "HEARTBEAT", "dispatch", "event_bus",
        "IPC", "RENDERER-WATCHDOG", "TCP",
    },
    "cloud-provider": {"CLOUD", "PROVIDER", "PROVIDERS", "URL-Allowlist"},
    "media-download": {
        "MEDIA", "DOWNLOAD", "UPDATE", "YTDLP", "SEGDL", "INSTALLER",
        "PACK", "SCREENSHOT", "CONTAINER", "RELEASE",
    },
    "plugin": {"PLUGIN", "PLUGINS"},
    "bubble": {"BUBBLE"},
    "history": {"HISTORY", "HISTORY_DB"},
    "config": {
        "CONFIG", "CONFIG-SANITIZER", "CONFIG-EDITOR", "ENV", "PERSISTED_JSON",
    },
    "tray-window": {"TRAY", "WINDOW", "WINDOW_BUTTONS", "window-guard"},
    "platform": {"WIN32", "PLATFORM", "BUNDLE-ID", "AUMID", "NATIVE-BINARY", "POWER"},
    "ui": {
        "WAVEFORM", "ONBOARDING", "THEME-ICON", "DIALOG", "FOCUS", "A11Y",
        "LOCALE", "NOTICE",
    },
    "data": {
        "DISK", "RESOURCE", "USAGE", "TEMPLATE", "TEMPLATES", "VOCAB",
        "VOCAB_AUTO", "MEMORY",
    },
    "runtime": {
        "SESSION", "TASK", "CLEANUP", "ATEXIT", "SIGNAL", "STUCK-RECOVERY",
        "RECOVERY", "HOST-EVENTS", "THREAD-REGISTRY", "LOG", "LOG-SETUP",
        "PIPELINE", "STATE", "paths", "process", "rate-limit",
        "TIMEOUT-UTILS", "TIMER", "APP", "SERVICE",
    },
    "lifecycle": {"LIFECYCLE"},
    "cli": {"CLI", "CLI-ENDPOINT"},
}


def test_topic_colours_are_unique_per_family() -> None:
    """Different feature families must never share a topic colour."""
    classified: dict[str, str] = {}
    for family, labels in _TOPIC_FAMILIES.items():
        for label in labels:
            assert label not in classified, f"{label} classified twice"
            classified[label] = family
    assert set(classified) == set(_TOPIC_COLOR), (
        f"unclassified topics: {sorted(set(_TOPIC_COLOR) - set(classified))}; "
        f"stale classifications: {sorted(set(classified) - set(_TOPIC_COLOR))}"
    )
    colour_families: dict[str, set[str]] = {}
    for label, colour in _TOPIC_COLOR.items():
        colour_families.setdefault(colour, set()).add(classified[label])
    collisions = {c: fams for c, fams in colour_families.items() if len(fams) > 1}
    assert not collisions, f"colours shared across families: {collisions}"


def test_topic_colours_never_use_level_colours() -> None:
    """WARN/ERROR/DIM and the JS INFO level colour stay reserved."""
    reserved = {"38;5;196", "38;5;226", "38;5;242", "38;5;39"}
    offenders = {label: c for label, c in _TOPIC_COLOR.items() if c in reserved}
    assert not offenders, f"topics using reserved level colours: {offenders}"


def test_js_palette_matches_python_topic_colours() -> None:
    """`log-colors.mjs` topic exports must equal the Python table."""
    import re

    mjs = (
        Path(__file__).parents[1]
        / "voice_typer/client/scripts/log-colors.mjs"
    ).read_text(encoding="utf-8")
    for export, topic in (("BUBBLE_CLR", "BUBBLE"), ("TRANSLATE_CLR", "TRANSLATE")):
        match = re.search(rf'export const {export} = esc\("([^"]+)"\)', mjs)
        assert match is not None, f"{export} not found in log-colors.mjs"
        assert match.group(1) == _TOPIC_COLOR[topic], (
            f"{export}={match.group(1)} drifted from Python {topic}={_TOPIC_COLOR[topic]}"
        )
