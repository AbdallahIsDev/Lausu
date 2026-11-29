"""Map a stored history model label to the owning plugin's display name."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from voice_typer.server import internal_plugin_hook as hook

_PLUGINS = {
    "google_stt": SimpleNamespace(MODEL_LABEL="google-stt-web", DISPLAY_NAME="Google STT"),
    "anthropic_stt": SimpleNamespace(MODEL_LABEL="anthropic-stt-web", DISPLAY_NAME="Claude STT"),
    "chatgpt_stt": SimpleNamespace(MODEL_LABEL="chatgpt-web", DISPLAY_NAME="ChatGPT STT"),
}


@pytest.fixture
def _plugins(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(hook, "_plugin_for", lambda plugin_id: _PLUGINS.get(plugin_id))


@pytest.mark.parametrize(
    ("label", "expected"),
    [
        ("chatgpt-web", "ChatGPT STT"),
        ("anthropic-stt-web", "Claude STT"),
        ("google-stt-web", "Google STT"),
    ],
)
def test_plugin_label_matches_sidebar_display_name(_plugins: None, label: str, expected: str) -> None:
    assert hook.plugin_display_name_for_model_label(label) == expected


@pytest.mark.parametrize("label", ["", "tiny", "whisper-large-v3", None])
def test_local_and_unknown_labels_have_no_plugin_display_name(_plugins: None, label: object) -> None:
    assert hook.plugin_display_name_for_model_label(label) == ""


def test_probe_failure_fails_open(monkeypatch: pytest.MonkeyPatch) -> None:
    def _boom(_plugin_id: str) -> object:
        raise RuntimeError("plugin import root unavailable")

    monkeypatch.setattr(hook, "_plugin_for", _boom)
    assert hook.plugin_display_name_for_model_label("chatgpt-web") == ""
