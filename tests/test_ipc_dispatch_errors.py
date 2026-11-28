"""Payload contract for the instant pack-download cancel command."""

from __future__ import annotations

from voice_typer.server.ipc import registry, validation


def test_cancel_pack_download_is_payload_free_instant_control() -> None:
    """ADR-0020 §16 addendum: no payload, no dispatch lock, one flag write."""
    command = "cancel_offline_pack_download"
    assert registry._COMMAND_REGISTRY[command] == "_handle_cancel_offline_pack_download"
    assert command in registry._INSTANT_CONTROL_COMMANDS

    validated, error = validation._validate_dict_payload({}, {})
    assert error is None
    assert validated == {}

    invalid, error = validation._validate_dict_payload(["not", "an", "object"], {})
    assert invalid is None
    assert error is not None
    assert error["data"]["code"] == validation.ErrorCodes.INVALID_PAYLOAD
