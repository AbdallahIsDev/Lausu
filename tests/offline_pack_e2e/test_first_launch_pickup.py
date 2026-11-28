"""C2 real-entry E2E: pack pickup, relay and failure matrix in one lifetime.

Everything below enters through the same functions production uses
(``check_offline_pack_update`` → downloader → installer → host-style
``worker_started`` relay). Fakes live only at the HTTP and process boundaries;
the pack bytes are real zips built by the shipped manifest builder.
"""

from __future__ import annotations

import json
import socket
from pathlib import Path

import pytest
from voice_typer.server import worker_relay
from voice_typer.server.service import offline_pack, update_check
from voice_typer.server.service.offline_pack import local_dev
from voice_typer.server.worker_client import get_shared_client

from tests.fixtures.environment_seams import patch_pack_root
from tests.offline_pack_e2e.fixtures import (
    MANIFEST_NAME,
    RecordingBus,
    build_pack,
    corrupt_archive,
)
from tests.offline_pack_e2e.pack_server import LoopbackPackServer


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture
def pack_root(tmp_path: Path, monkeypatch):
    root = patch_pack_root(monkeypatch, tmp_path)
    monkeypatch.setenv(local_dev.ENV_LOCAL_PACK_DEV_SERVER, "1")
    monkeypatch.setattr(offline_pack, "note_pack_verified", lambda *a, **k: False)
    worker_relay.reset_worker_port()
    get_shared_client().close()
    offline_pack.reset_ready_for_tests()
    return root


def _serve(tmp_path: Path, version: str, *, payload: bytes | None = None, manifest: dict | None = None):
    zip_bytes, built_manifest, _worker = build_pack(tmp_path, version, tag=version)
    files = {
        MANIFEST_NAME: json.dumps(manifest or built_manifest).encode("utf-8"),
        f"pack-{version}.zip": payload if payload is not None else zip_bytes,
    }
    return LoopbackPackServer(files).start()


def _check(server: LoopbackPackServer, root: Path, bus: RecordingBus) -> dict:
    return update_check.check_offline_pack_update(
        None,
        bus,
        manifest_url=server.url(MANIFEST_NAME),
        root=root,
        trigger_download=True,
    )


def _wait(bus: RecordingBus) -> dict | None:
    return bus.wait_for(
        {"offline_pack_verified", "offline_pack_corrupt", "offline_pack_download_failed"},
        timeout_s=15.0,
    )


def test_bootstrap_then_n_to_n1_pickup_without_restart(tmp_path: Path, pack_root: Path, monkeypatch) -> None:
    v1 = _serve(tmp_path, "1")
    bus = RecordingBus()
    try:
        _check(v1, pack_root, bus)
        assert _wait(bus)["type"] == "offline_pack_verified"
        assert update_check._local_offline_pack_version(root=pack_root) == "1"
    finally:
        v1.stop()

    # Same process, same host: a second pack lands while it is running.
    v2 = _serve(tmp_path, "2")
    bus2 = RecordingBus()
    try:
        _check(v2, pack_root, bus2)
        assert _wait(bus2)["type"] == "offline_pack_verified"
        assert update_check._local_offline_pack_version(root=pack_root) == "2"

        # Host-style relay of the newly spawned worker. The relay is the one
        # place that feeds the sidecar's shared client and readiness event.
        port = _free_port()
        # The relay publishes on the process event bus; point that seam at
        # the recording bus so the E2E can observe the real fan-out.
        monkeypatch.setattr(worker_relay, "_event_bus_mod", bus2)
        assert worker_relay.handle_host_frame(
            {
                "type": "worker_started",
                "data": {"pid": 4242, "version": "2", "port": port},
                "id": 1,
            }
        )
        assert worker_relay.get_worker_port() == port
        assert get_shared_client().port == port
        ready = bus2.of_type("offline_pack_ready")
        assert ready and ready[-1]["data"]["version"] == "2"
    finally:
        v2.stop()


def test_failed_second_install_keeps_previous_pack_usable(tmp_path: Path, pack_root: Path) -> None:
    v1 = _serve(tmp_path, "1")
    bus = RecordingBus()
    try:
        _check(v1, pack_root, bus)
        assert _wait(bus)["type"] == "offline_pack_verified"
    finally:
        v1.stop()

    zip_bytes, manifest, _ = build_pack(tmp_path, "2", tag="2")
    broken = LoopbackPackServer(
        {
            MANIFEST_NAME: json.dumps(manifest).encode("utf-8"),
            "pack-2.zip": corrupt_archive(zip_bytes),
        }
    ).start()
    bus2 = RecordingBus()
    try:
        _check(broken, pack_root, bus2)
        assert _wait(bus2)["type"] == "offline_pack_corrupt"
        assert update_check._local_offline_pack_version(root=pack_root) == "1"
    finally:
        broken.stop()


def test_hash_mismatch_never_installs(tmp_path: Path, pack_root: Path) -> None:
    zip_bytes, _manifest, _ = build_pack(tmp_path, "3", tag="3")
    bad_manifest = {
        "version": "3",
        "sha256": "0" * 64,
        "files": [],
        "min_proto_version": 0,
    }
    bad_manifest["files"] = _manifest["files"]
    server = LoopbackPackServer(
        {
            MANIFEST_NAME: json.dumps(bad_manifest).encode("utf-8"),
            "pack-3.zip": zip_bytes,
        }
    ).start()
    bus = RecordingBus()
    try:
        _check(server, pack_root, bus)
        assert _wait(bus)["type"] == "offline_pack_corrupt"
        assert update_check._local_offline_pack_version(root=pack_root) is None
    finally:
        server.stop()


def test_offline_first_launch_recovers_on_retry(tmp_path: Path, pack_root: Path) -> None:
    server = _serve(tmp_path, "4")
    url = server.url(MANIFEST_NAME)
    server.stop()  # network down at first launch
    bus = RecordingBus()
    result = update_check.check_offline_pack_update(None, bus, manifest_url=url, root=pack_root, trigger_download=True)
    assert result["reason"] == "fetch_failed"
    assert bus.of_type("offline_pack_download_failed")

    server = _serve(tmp_path, "4")  # network returns, same process
    bus2 = RecordingBus()
    try:
        update_check.check_offline_pack_update(
            None, bus2, manifest_url=server.url(MANIFEST_NAME), root=pack_root, trigger_download=True
        )
        assert _wait(bus2)["type"] == "offline_pack_verified"
    finally:
        server.stop()


def test_manifest_404_is_benign(tmp_path: Path, pack_root: Path) -> None:
    server = LoopbackPackServer({}).start()
    bus = RecordingBus()
    try:
        result = update_check.check_offline_pack_update(
            None, bus, manifest_url=server.url("missing.json"), root=pack_root
        )
        # A non-default URL with no manifest reports fetch_failed; the
        # DEFAULT candidates 404 path is exercised by test_update_check_urls.
        assert result["success"] is False or result["reason"] == "fetch_failed"
        assert bus.of_type("offline_pack_download_started") == []
    finally:
        server.stop()


def test_disk_full_refuses_before_any_download(tmp_path: Path, pack_root: Path, monkeypatch) -> None:
    def _no_space(_path: Path) -> None:
        raise RuntimeError("disk full")

    monkeypatch.setattr(offline_pack, "check_offline_pack_disk_space", _no_space)
    server = _serve(tmp_path, "5")
    bus = RecordingBus()
    try:
        _check(server, pack_root, bus)
        failure = bus.wait_for({"offline_pack_download_failed"}, timeout_s=15.0)
        assert failure is not None and failure["data"]["reason"] == "disk_full"
        assert bus.of_type("offline_pack_download_started") == []
    finally:
        server.stop()


def test_cdn_redirect_host_is_allowlisted() -> None:
    """GitHub Releases redirects to objects.githubusercontent.com (C-DATA-1)."""
    offline_pack.assert_offline_pack_url_allowed(
        "https://objects.githubusercontent.com/owner/repo/releases/download/pack-1.zip"
    )
