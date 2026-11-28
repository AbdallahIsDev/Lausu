"""Cancelling a pack transfer enters through the real check + IPC handler."""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from types import SimpleNamespace

from voice_typer.server.service import update_check

from .fixtures import RecordingBus, build_pack


def _wait(predicate, timeout_s: float = 10.0) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.02)
    raise AssertionError("condition never became true before the deadline")


def test_ipc_cancel_stops_transfer_and_deletes_partial(tmp_path: Path) -> None:
    zip_bytes, manifest, _ = build_pack(tmp_path, "1")
    root = tmp_path / "pack-root"
    bus = RecordingBus()
    started = threading.Event()
    resume = threading.Event()

    def fake_http_get(url: str, *, offset: int = 0, max_bytes: int = 0) -> object:
        if url.endswith("pack-manifest.json"):
            return json.dumps(manifest)
        assert url.endswith("pack-1.zip")
        assert offset == 0

        def iter_chunks(chunk_bytes: int):
            yield zip_bytes[:16]
            started.set()
            assert resume.wait(10), "cancel never released the chunk iterator"
            yield zip_bytes[16:]

        return {
            "status": 200,
            "content_length": len(zip_bytes),
            "iter_chunks": iter_chunks,
        }

    manifest_url = "https://github.com/owner/repo/releases/download/offline-pack/pack-manifest.json"
    result = update_check.check_offline_pack_update(
        None, bus, manifest_url=manifest_url, root=root, http_get=fake_http_get
    )
    assert result["download_triggered"] is True
    assert started.wait(10), "download never reached its second chunk"

    app = SimpleNamespace(event_bus=bus)
    ack = update_check.handle_cancel_offline_pack_update_ipc(app, None)
    assert ack["cancelled"] is True
    resume.set()

    failed = bus.wait_for({"offline_pack_download_failed"}, timeout_s=10)
    assert failed is not None
    assert failed["data"]["reason"] == "cancelled"
    _wait(lambda: "1" not in update_check._ACTIVE_PACK_DOWNLOADS)
    partial = root / "1" / "pack-1.zip.part"
    assert not partial.exists() or not any(root.rglob("*.part"))
