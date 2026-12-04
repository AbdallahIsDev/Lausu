"""CLI endpoint discovery — publish, parse, and the stale/permission rules.

Plan §5.0 (Phase -1). The endpoint file is the only thing that lets a bare
``lausu <cmd>`` find the running app; every failure mode here must resolve to
``app_not_running``/exit 3 rather than a hang or a connect to a dead port.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
from pathlib import Path

import pytest
from voice_typer.server import cli_endpoint
from voice_typer.server.cli_endpoint import CliEndpointError

pytestmark = pytest.mark.skipif(os.name != "posix", reason="POSIX permission bits under test")

RECORD_KEYS = {"port", "pid", "credential_id", "protocol", "role", "written_at"}


def _write_record(endpoint_dir: Path, record: dict, *, mode: int = 0o600) -> Path:
    path = endpoint_dir / "cli-endpoint.json"
    path.write_text(json.dumps(record), encoding="utf-8")
    path.chmod(mode)
    return path


def _live_record(**overrides) -> dict:
    record = {
        "port": 52341,
        "pid": os.getpid(),
        "credential_id": "c" * 32,
        "protocol": "ws-1",
        "role": "cli",
        "written_at": "2026-11-29 10:00:00Z",
    }
    record.update(overrides)
    return record


def _set_uid(path: Path, uid: int) -> None:
    try:
        os.chown(path, uid, os.getgid())
    except PermissionError:
        pytest.skip("the sandbox cannot reassign file ownership")


class TestPublish:
    def test_publish_then_resolve_returns_port_and_credential(self, endpoint_dir):
        cli_endpoint.publish_endpoint(port=41234, protocol="ws-1")
        port, credential_id = cli_endpoint.resolve_cli_endpoint()
        assert port == 41234
        assert credential_id

    def test_record_matches_the_documented_shape(self, endpoint_dir):
        path = cli_endpoint.publish_endpoint(port=41234, protocol="ws-1")
        record = json.loads(path.read_text(encoding="utf-8"))
        assert set(record) == RECORD_KEYS
        assert record["port"] == 41234
        assert record["pid"] == os.getpid()
        assert record["protocol"] == "ws-1"
        assert record["role"] == "cli"
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}Z", record["written_at"])

    def test_endpoint_file_is_owner_only(self, endpoint_dir):
        path = cli_endpoint.publish_endpoint(port=1, protocol="ws-1")
        assert path.stat().st_mode & 0o777 == 0o600

    def test_publish_creates_the_run_directory(self, endpoint_dir):
        # A config dir with no run/ yet is normal on a fresh install.
        os.rmdir(endpoint_dir)
        path = cli_endpoint.publish_endpoint(port=2, protocol="ws-1")
        assert path.parent.name == "run"
        assert cli_endpoint.resolve_cli_endpoint()[0] == 2

    def test_publish_never_writes_the_host_bearer_token(self, endpoint_dir, monkeypatch):
        # The endpoint file is world-path-readable by design of the attack:
        # it must never carry the GUI's bearer token.
        secret = "b" * 64
        monkeypatch.setenv("VOICE_TYPER_IPC_TOKEN", secret)
        path = cli_endpoint.publish_endpoint(port=3, protocol="ws-1")
        assert secret not in path.read_text(encoding="utf-8")
        assert secret not in json.dumps(json.loads(path.read_text(encoding="utf-8")))

    def test_publish_failure_leaves_no_temp_file_and_is_not_fatal(self, endpoint_dir, monkeypatch):
        # The publish path must never take the app down with it.
        def boom(*args, **kwargs):
            raise OSError("disk on fire")

        monkeypatch.setattr(cli_endpoint, "_secure_atomic_write", boom)
        assert cli_endpoint.publish_endpoint(port=4, protocol="ws-1") is None
        assert not list(endpoint_dir.glob("*.tmp*"))

    def test_clear_is_idempotent(self, endpoint_dir):
        cli_endpoint.publish_endpoint(port=5, protocol="ws-1")
        cli_endpoint.clear_endpoint()
        cli_endpoint.clear_endpoint()
        assert not (endpoint_dir / "cli-endpoint.json").exists()


class TestReadAndValidate:
    def test_missing_file_reads_absent(self, endpoint_dir):
        assert cli_endpoint.read_endpoint() is None

    def test_unparseable_file_is_refused_as_stale(self, endpoint_dir):
        (endpoint_dir / "cli-endpoint.json").write_text("{not json", encoding="utf-8")
        with pytest.raises(CliEndpointError) as excinfo:
            cli_endpoint.read_endpoint()
        assert excinfo.value.code == "endpoint_stale"

    def test_partial_write_is_refused_as_stale(self, endpoint_dir):
        record = _live_record()
        (endpoint_dir / "cli-endpoint.json").write_text(json.dumps(record)[:40], encoding="utf-8")
        with pytest.raises(CliEndpointError) as excinfo:
            cli_endpoint.read_endpoint()
        assert excinfo.value.code == "endpoint_stale"

    @pytest.mark.parametrize(
        "field",
        ["port", "pid", "credential_id", "protocol", "role"],
    )
    def test_missing_required_field_is_refused_as_stale(self, endpoint_dir, field):
        record = _live_record()
        del record[field]
        _write_record(endpoint_dir, record)
        with pytest.raises(CliEndpointError) as excinfo:
            cli_endpoint.read_endpoint()
        assert excinfo.value.code == "endpoint_stale"

    def test_non_int_port_is_refused_as_stale(self, endpoint_dir):
        _write_record(endpoint_dir, _live_record(port="52341"))
        with pytest.raises(CliEndpointError) as excinfo:
            cli_endpoint.read_endpoint()
        assert excinfo.value.code == "endpoint_stale"

    def test_wrong_protocol_is_refused_as_stale(self, endpoint_dir):
        _write_record(endpoint_dir, _live_record(protocol="ws-99"))
        with pytest.raises(CliEndpointError) as excinfo:
            cli_endpoint.read_endpoint()
        assert excinfo.value.code == "endpoint_stale"

    def test_endpoint_written_before_the_process_died_is_refused(self, endpoint_dir, monkeypatch):
        # A kill -9 leaves the file and a dead pid: the ONLY signal we have.
        monkeypatch.setattr(cli_endpoint, "_pid_alive", lambda pid: False)
        with pytest.raises(CliEndpointError) as excinfo:
            cli_endpoint.resolve_cli_endpoint()
        assert excinfo.value.code == "app_not_running"
        assert excinfo.value.exit_code == 3

    def test_endpoint_older_than_the_max_age_is_refused(self, endpoint_dir):
        stale_at = time.strftime("%Y-%m-%d %H:%M:%SZ", time.gmtime(time.time() - cli_endpoint.MAX_ENDPOINT_AGE_S - 10))
        _write_record(endpoint_dir, _live_record(written_at=stale_at))
        with pytest.raises(CliEndpointError) as excinfo:
            cli_endpoint.read_endpoint()
        assert excinfo.value.code == "endpoint_stale"

    def test_future_clock_skew_is_tolerated(self, endpoint_dir):
        # A host clock jump backwards must not make a live endpoint unreadable.
        future = time.strftime("%Y-%m-%d %H:%M:%SZ", time.gmtime(time.time() + 3600))
        _write_record(endpoint_dir, _live_record(written_at=future))
        assert cli_endpoint.read_endpoint()["port"] == 52341


class TestFilePermissionsAndOwnership:
    def test_writable_by_group_or_other_is_refused(self, endpoint_dir):
        # A world-readable endpoint leaks the CLI credential to any local user.
        _write_record(endpoint_dir, _live_record(), mode=0o644)
        with pytest.raises(CliEndpointError) as excinfo:
            cli_endpoint.read_endpoint()
        assert excinfo.value.code == "endpoint_stale"
        with pytest.raises(CliEndpointError) as excinfo:
            cli_endpoint.resolve_cli_endpoint()
        assert excinfo.value.code == "app_not_running"

    def test_group_writable_is_refused(self, endpoint_dir):
        _write_record(endpoint_dir, _live_record(), mode=0o660)
        with pytest.raises(CliEndpointError) as excinfo:
            cli_endpoint.read_endpoint()
        assert excinfo.value.code == "endpoint_stale"

    @pytest.mark.skipif(
        getattr(os, "getuid", lambda: -1)() != 0, reason="reassigning ownership needs root"
    )
    def test_endpoint_owned_by_another_user_is_refused(self, endpoint_dir):
        # Multi-user box: a foreign endpoint file must never be trusted.
        path = _write_record(endpoint_dir, _live_record())
        for uid in (65534, 0):
            if uid == os.getuid():
                continue
            _set_uid(path, uid)
            if path.stat().st_uid == os.getuid():
                pytest.skip("could not move the file to another uid")
            with pytest.raises(CliEndpointError) as excinfo:
                cli_endpoint.read_endpoint()
            assert excinfo.value.code == "endpoint_stale"
            _set_uid(path, os.getuid())

    def test_our_own_uid_is_accepted(self, endpoint_dir):
        _write_record(endpoint_dir, _live_record())
        assert cli_endpoint.read_endpoint()["port"] == 52341


class TestStartupRaceIsBounded:
    def test_resolve_waits_for_the_endpoint_to_appear(self, endpoint_dir):
        # The CLI's first call can land while the app is still binding.
        def publish_later():
            time.sleep(0.6)
            _write_record(endpoint_dir, _live_record(port=44444))

        thread = threading.Thread(target=publish_later, daemon=True)
        thread.start()
        try:
            port, _credential = cli_endpoint.resolve_cli_endpoint()
            assert port == 44444
        finally:
            thread.join(timeout=5.0)

    def test_resolve_gives_up_after_the_retry_window(self, endpoint_dir, monkeypatch):
        monkeypatch.setattr(cli_endpoint, "RESOLVE_WAIT_S", 0.4)
        monkeypatch.setattr(cli_endpoint, "RESOLVE_POLL_S", 0.05)
        started = time.monotonic()
        with pytest.raises(CliEndpointError) as excinfo:
            cli_endpoint.resolve_cli_endpoint()
        waited = time.monotonic() - started
        assert excinfo.value.code == "app_not_running"
        assert 0.2 < waited < 3.0, f"startup-race wait was not bounded: {waited:.2f}s"

    def test_resolve_does_not_wait_when_told_not_to(self, endpoint_dir, monkeypatch):
        monkeypatch.setattr(cli_endpoint, "RESOLVE_WAIT_S", 30.0)
        started = time.monotonic()
        with pytest.raises(CliEndpointError) as excinfo:
            cli_endpoint.resolve_cli_endpoint(wait_for_startup=False)
        assert time.monotonic() - started < 1.0
        assert excinfo.value.code == "app_not_running"


class TestCredentialIssue:
    def test_credentials_are_distinct_and_opaque(self, endpoint_dir):
        first = cli_endpoint.issue_cli_credential()
        second = cli_endpoint.issue_cli_credential()
        assert first != second
        assert len(first) >= 32
        assert re.fullmatch(r"[0-9a-f]+", first)

    def test_lookup_resolves_an_issued_credential(self, endpoint_dir):
        credential_id = cli_endpoint.issue_cli_credential(port=40000)
        record = cli_endpoint.lookup_cli_credential(credential_id)
        assert record is not None
        assert record["port"] == 40000

    def test_unknown_and_empty_credentials_lookup_as_none(self, endpoint_dir):
        assert cli_endpoint.lookup_cli_credential("0" * 32) is None
        assert cli_endpoint.lookup_cli_credential("") is None

    def test_credentials_are_revoked_on_shutdown(self, endpoint_dir):
        credential_id = cli_endpoint.issue_cli_credential(port=40001)
        cli_endpoint.publish_endpoint(port=40001, protocol="ws-1", credential_id=credential_id)
        cli_endpoint.clear_endpoint()
        assert cli_endpoint.lookup_cli_credential(credential_id) is None
