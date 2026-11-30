"""Real-path fixtures for the CLI connection layer (cli-plan §5.0).

The sidecar WS server under test is the PRODUCTION one
(:func:`voice_typer.server.sidecar_ws.run`), bound on loopback in a
background thread with the endpoint file published to a temp config dir.
Only the app + service boundary is faked, so endpoint discovery, the
role-tagged handshake, the CLI allowlist and the handler all run for real.
"""

from __future__ import annotations

import contextlib
import json
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("websockets")

# 64-hex host bearer token, matching the shape the Rust host mints.
HOST_TOKEN = "a" * 64
_BIND_TIMEOUT_S = 6.0


@dataclass
class LiveSidecar:
    """Handle on a running sidecar: fake app/service + the endpoint file."""

    server: Any
    app: Any
    service: Any
    config_dir: Path
    host_token: str

    @property
    def endpoint_path(self) -> Path:
        from voice_typer.server._paths import run_dir

        return run_dir() / "cli-endpoint.json"

    def endpoint_record(self) -> dict:
        return json.loads(self.endpoint_path.read_text(encoding="utf-8"))

    def call_as_cli(self, command: str, data: dict | None = None) -> dict:
        """Send *command* over the real CLI transport (role=cli)."""
        from voice_typer.server.cli_transport import call_command

        return call_command(command, data)

    def stop_server(self) -> None:
        """Run the production shutdown path (endpoint file must go with it)."""
        done = threading.Event()

        def _stop() -> None:
            try:
                self.server.stop()
            finally:
                done.set()

        threading.Thread(target=_stop, daemon=True).start()
        assert done.wait(20.0), "server.stop() did not finish in 20s"

    def raw_cli_exchange(self, frames: list[dict], *, expect_ids: tuple[int, ...]) -> dict[int, dict]:
        """One CLI-authed connection carrying *frames*; responses keyed by id.

        Proves the connection itself survives (a refusal that closed the
        socket would make the second response never arrive).
        """
        from voice_typer.server import cli_endpoint
        from websockets.sync.client import connect

        record = self.endpoint_record()
        uri = f"ws://{cli_endpoint.HOST}:{record['port']}"
        by_id: dict[int, dict] = {}
        with connect(uri, open_timeout=5, close_timeout=2) as ws:
            ws.send(json.dumps({"type": "auth", "credential_id": record["credential_id"], "role": "cli"}))
            for frame in frames:
                ws.send(json.dumps(frame))
            deadline = time.monotonic() + 10.0
            while len(by_id) < len(expect_ids) and time.monotonic() < deadline:
                try:
                    raw = ws.recv(timeout=0.5)
                except TimeoutError:
                    break
                frame = json.loads(raw)
                if frame.get("id") in expect_ids:
                    by_id[frame["id"]] = frame
        missing = [i for i in expect_ids if i not in by_id]
        assert not missing, f"no answer for id(s) {missing} on one CLI connection: {by_id}"
        return by_id

    def send_raw_frames(self, frames: list[dict]) -> list[dict]:
        """Open a raw WS client, send *frames*, return every frame received.

        Used to prove the handshake refuses shapes the CLI must not be able
        to send (role spoofing, missing credential) without a hang.
        """
        import json as _json

        from websockets.sync.client import connect

        port = self.endpoint_record()["port"]
        received: list[dict] = []
        with connect(f"ws://127.0.0.1:{port}", open_timeout=5, close_timeout=2) as ws:
            for frame in frames:
                ws.send(_json.dumps(frame))
            deadline = time.monotonic() + 5.0
            while time.monotonic() < deadline:
                try:
                    raw = ws.recv(timeout=0.4)
                except TimeoutError:
                    break
                except Exception as exc:  # connection closed by the server
                    received.append({"type": "_closed", "detail": type(exc).__name__})
                    break
                received.append(json.loads(raw))
        return received


def _wait_for(predicate: Callable[[], bool], timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.02)
    return False


@pytest.fixture
def live_sidecar(monkeypatch, tmp_config_dir: Path, request) -> Iterator[LiveSidecar]:
    """Run the production sidecar WS server against fakes; yield a handle."""
    from voice_typer.server import cli_endpoint, sidecar_ws

    from tests.fixtures.ipc_test_helpers import make_ipc_server_with_fakes

    tmp_path = tmp_config_dir
    monkeypatch.setenv("VOICE_TYPER_IPC_TOKEN", HOST_TOKEN)
    monkeypatch.delenv("VOICE_TYPER_PARENT_PID", raising=False)
    monkeypatch.delenv("VOICE_TYPER_INTERNAL_PLUGINS", raising=False)
    cli_endpoint.reset_endpoint_state()
    request.addfinalizer(cli_endpoint.reset_endpoint_state)

    server, fake_app, fake_service = make_ipc_server_with_fakes()
    # Every authenticated connection is pushed a ``state_changed`` snapshot
    # built from ``tray._state``; on a MagicMock that is not JSON serializable
    # and the writer drops the frame mid-handshake.
    fake_app.tray._state = "idle"
    fake_app.tray._message = ""
    # The gate must read as closed for a plain fake config: MagicMock
    # attributes are truthy, and the gate fails CLOSED on ``is True``.
    fake_app.config.developer_mode = False

    thread = threading.Thread(target=sidecar_ws.run, args=(server,), daemon=True)
    thread.start()
    endpoint_ready = _wait_for(lambda: (tmp_path / "run" / "cli-endpoint.json").exists(), _BIND_TIMEOUT_S)
    if not endpoint_ready:
        _stop_sidecar(server, thread)
        pytest.fail("the live sidecar never published the CLI endpoint file")
    yield LiveSidecar(
        server=server,
        app=fake_app,
        service=fake_service,
        config_dir=tmp_path,
        host_token=HOST_TOKEN,
    )
    _stop_sidecar(server, thread)


def _stop_sidecar(server: Any, thread: threading.Thread) -> None:
    """Stop the WS loop and join the serving thread (bounded, never hangs)."""
    loop = getattr(server, "_ws_loop", None)
    if loop is not None:
        # The loop may already be closed by the fixture's own teardown.
        with contextlib.suppress(RuntimeError):
            loop.call_soon_threadsafe(loop.stop)
    thread.join(timeout=5.0)


@pytest.fixture
def ipc_server():
    """A real ``IPCServer`` on fakes, for the gate + budget unit tests.

    Same construction the handler tests use: the production class, with fakes
    only at the app / service boundary.
    """
    from tests.fixtures.ipc_test_helpers import make_ipc_server_with_fakes

    server, fake_app, _service = make_ipc_server_with_fakes()
    fake_app.tray._state = "idle"
    fake_app.tray._message = ""
    fake_app.config.developer_mode = False
    fake_app._ipc_server = server
    return server


@pytest.fixture
def endpoint_dir(tmp_config_dir: Path, request) -> Path:
    """A config dir with NO live server: for stale/missing endpoint tests."""
    from voice_typer.server import cli_endpoint

    cli_endpoint.reset_endpoint_state()
    request.addfinalizer(cli_endpoint.reset_endpoint_state)
    run = tmp_config_dir / "run"
    run.mkdir(parents=True, exist_ok=True)
    return run
