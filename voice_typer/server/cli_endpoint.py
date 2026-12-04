"""How a bare ``lausu <cmd>`` finds the running app (CLI plan §5.0).

The GUI's bearer token is minted inside the Rust host and never written to
disk, so a standalone CLI process has no discovery path. This module publishes
a second, CLI-scoped one: a small JSON file under the canonical ``run/``
directory naming the loopback port plus an opaque, per-spawn credential that
authorises *only* the ``role=cli`` connection. Nothing here may widen what that
credential can do — the allowlist lives in
:data:`voice_typer.server.ipc.registry._CLI_ALLOWED_COMMANDS` and is enforced
in :meth:`voice_typer.server.ipc.dispatcher.DispatcherMixin._dispatch`.

Trust rules, all of them fail-closed with ``app_not_running`` (exit 3) rather
than a hang or a connect to a stale port:

* the file only exists after the listener bound successfully, so presence
  means "serving";
* the recorded PID must be alive (a ``kill -9`` leaves the file behind);
* the file must be ours: owner-only mode and our own uid on POSIX, the file
  owner's SID on Windows;
* a file we cannot parse or trust is reported internally as ``endpoint_stale``
  and mapped to ``app_not_running`` — the user gets one actionable sentence,
  never a forensic detail about another user's broken install.
"""

from __future__ import annotations

import contextlib
import hmac
import json
import logging
import os
import secrets
import stat
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from voice_typer.server import _paths
from voice_typer.server.platform_utils import is_windows
from voice_typer.server.security.atomic_write import _secure_atomic_write
from voice_typer.server.security.secure_read import _secure_read_text

log = logging.getLogger("voice_typer.server.cli_endpoint")

# The one filename the CLI and the app agree on. Everything else about the
# transport is derived from it, so a rename is a coordinated change (§5.0).
ENDPOINT_FILENAME: str = "cli-endpoint.json"

HOST: str = _paths.LOOPBACK_HOST

# Connection roles the handshake accepts. ``host`` is the pre-existing
# GUI/Tauri bearer path; ``cli`` is this file's credential.
ROLE_HOST: str = "host"
ROLE_CLI: str = "cli"
ALLOWED_ROLES: frozenset[str] = frozenset({ROLE_HOST, ROLE_CLI})

# Attribute the handshake binds on the connection object. Only the server sets
# it, so a command frame can never restate (or forge) its own role.
CONNECTION_ROLE_ATTR: str = "_lausu_role"

PROTOCOL: str = "ws-1"

# 128 bits, hex: the same strength as the host bearer token, but scoped to a
# connection that can only call the CLI allowlist.
CREDENTIAL_BYTES: int = 16

# An endpoint older than this is not this process's: a machine that slept
# through an app crash still must not have its CLI pointed at a dead port.
MAX_ENDPOINT_AGE_S: float = 30 * 24 * 3600.0

# Startup race (§5.0): absence means "not serving yet", not "dead", so the
# first read is retried until this deadline. Bounded on purpose - the long
# wait belongs to the hidden auto-start poll (§5.9), not to discovery.
RESOLVE_WAIT_S: float = 3.0
RESOLVE_POLL_S: float = 0.05

# Any group/other bit makes the file unreadable to us: the credential inside
# is worth exactly nothing to a co-tenant, and everything to an attacker.
_MODE_FORBIDDEN_BITS: int = stat.S_IRWXG | stat.S_IRWXO

# Error codes (§5.1, stable): a stale endpoint is an internal detail that maps
# onto the one message the user can act on.
ENDPOINT_STALE = "endpoint_stale"
APP_NOT_RUNNING = "app_not_running"
ENDPOINT_FORBIDDEN = "endpoint_forbidden"
NOT_RUNNING_MESSAGE = "Lausu is not running. Start it and retry."


class CliEndpointError(RuntimeError):
    """Discovery failed. Carries the §5.1 error code and its exit code."""

    def __init__(self, code: str, message: str, *, exit_code: int = 3) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.exit_code = exit_code

    def to_envelope(self) -> dict[str, Any]:
        """The CLI's failure envelope (§5.1): no other top-level fields."""
        return {"status": "failure", "error": {"code": self.code, "message": self.message}}


# The credential table lives in the app process only: a CLI never sees it, it
# only ever presents the id from the endpoint file. Revoked as a whole when the
# endpoint file is unlinked, so a restart always mints a fresh one.
_cli_credentials: dict[str, dict[str, Any]] = {}
_cli_credentials_lock = threading.Lock()


def endpoint_path() -> Path:
    """``<config_dir>/run/cli-endpoint.json`` (the canonical runtime dir)."""
    return _paths.run_dir() / ENDPOINT_FILENAME


def _pid_alive(pid: int) -> bool:
    """Whether *pid* names a live process; reuses the backend-PID probe."""
    from voice_typer.server import backend_pid

    return backend_pid._is_pid_alive(pid)


def _utc_stamp() -> str:
    """``YYYY-MM-DD HH:MM:SSZ`` - the app's log timestamp shape (§4.2)."""
    return datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%SZ")


def _parse_stamp(value: str) -> float | None:
    """Seconds since epoch for a written_at stamp, ``None`` if unreadable."""
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%SZ").replace(tzinfo=UTC).timestamp()
    except (TypeError, ValueError):
        return None


def issue_cli_credential(*, port: int = 0) -> str:
    """Register a one-shot CLI credential and return its opaque id."""
    credential_id = secrets.token_hex(CREDENTIAL_BYTES)
    with _cli_credentials_lock:
        _cli_credentials[credential_id] = {"port": int(port), "issued_at": time.time()}
    return credential_id


def lookup_cli_credential(credential_id: object) -> dict[str, Any] | None:
    """Return the record for *credential_id*, or ``None``.

    Constant-time scan rather than a dict hit: the value is a secret, and an
    id-keyed dict lookup would let a local timing measurement walk the table.
    """
    if not isinstance(credential_id, str) or not credential_id:
        return None
    with _cli_credentials_lock:
        for candidate, record in _cli_credentials.items():
            if hmac.compare_digest(candidate, credential_id):
                return dict(record)
    return None


def revoke_all_cli_credentials() -> None:
    """Drop every CLI credential (called when the endpoint file goes away)."""
    with _cli_credentials_lock:
        _cli_credentials.clear()


def reset_endpoint_state() -> None:
    """Test seam: forget credentials issued by this process."""
    revoke_all_cli_credentials()


def publish_endpoint(*, port: int, protocol: str = PROTOCOL, credential_id: str | None = None) -> Path | None:
    """Write the endpoint file atomically; ``None`` when it could not be written.

    Publishing must never take the app down: a failed write costs the CLI its
    discovery path and nothing else, so every error is logged and swallowed.
    """
    record = {
        "port": int(port),
        "pid": os.getpid(),
        "credential_id": credential_id or issue_cli_credential(port=int(port)),
        "protocol": protocol,
        "role": ROLE_CLI,
        "written_at": _utc_stamp(),
    }
    path = endpoint_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        # durability=False: this is transient runtime state (same budget as the
        # PID file), and the CLI re-reads it after a restart anyway.
        _secure_atomic_write(path, json.dumps(record), durability=False)
    except Exception:
        log.warning("[CLI-ENDPOINT] could not publish the endpoint file, CLI commands cannot reach this app")
        return None
    return path


def publish_cli_endpoint(port: int, *, protocol: str = PROTOCOL) -> Path | None:
    """Issue this spawn's credential and publish it for *port* (§5.0)."""
    return publish_endpoint(port=port, protocol=protocol)


def clear_endpoint() -> None:
    """Unlink the endpoint file and revoke its credentials (idempotent)."""
    with contextlib.suppress(OSError):
        endpoint_path().unlink()
    revoke_all_cli_credentials()


def owner_allows_read(path: Path) -> bool:
    """Whether *path* may be trusted by this user. POSIX mode/uid, Windows SID.

    Fail-closed by contract: returning ``False`` here is what turns an
    untrustworthy endpoint into ``app_not_running`` instead of a connection to
    somebody else's port.
    """
    if is_windows():
        return _windows_owner_is_current_user(path)
    try:
        info = path.stat()
    except OSError:
        return False
    if info.st_uid != os.geteuid():
        return False
    return not (info.st_mode & _MODE_FORBIDDEN_BITS)


def _windows_owner_is_current_user(path: Path) -> bool:
    """Whether the endpoint file's owner SID is the running user's SID.

    ``_secure_atomic_write`` applies the restrictive DACL through
    :mod:`voice_typer.server.security.win32_dacl`; this is the read-side
    half, and it is the check a multi-user box needs because Windows
    ``st_mode`` carries only the read-only attribute, not the ACL. Any API
    failure returns ``False``: an endpoint we cannot attribute is an endpoint
    we do not connect to.
    """
    if not is_windows():  # pragma: no cover - guarded by the caller
        return True
    try:
        import ctypes
        from ctypes import wintypes

        advapi32 = ctypes.windll.advapi32
        kernel32 = ctypes.windll.kernel32

        TOKEN_QUERY = 0x0008  # noqa: N806
        TokenUser = 0x1  # noqa: N806
        OWNER_SECURITY_INFORMATION = 0x00000001  # noqa: N806
        SE_FILE_OBJECT = 1  # noqa: N806
        GENERIC_READ = 0x80000000  # noqa: N806
        FILE_SHARE_READ_WRITE_DELETE = 0x7  # noqa: N806
        OPEN_EXISTING = 3  # noqa: N806
        INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value  # noqa: N806

        advapi32.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_wchar_p)]
        advapi32.ConvertSidToStringSidW.restype = wintypes.BOOL
        advapi32.GetSecurityInfo.argtypes = [
            wintypes.HANDLE,
            wintypes.DWORD,
            wintypes.DWORD,
            ctypes.POINTER(ctypes.c_void_p),
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_void_p),
        ]
        advapi32.GetSecurityInfo.restype = wintypes.DWORD
        advapi32.GetTokenInformation.argtypes = [
            wintypes.HANDLE,
            ctypes.c_int,
            ctypes.c_void_p,
            wintypes.DWORD,
            ctypes.POINTER(wintypes.DWORD),
        ]
        advapi32.GetTokenInformation.restype = wintypes.BOOL

        def to_sid_string(sid: ctypes.c_void_p) -> str | None:
            text = ctypes.c_wchar_p()
            if not advapi32.ConvertSidToStringSidW(sid, ctypes.byref(text)):
                return None
            try:
                return str(text.value or "")
            finally:
                kernel32.LocalFree(text)

        # 1. The running user's own SID, from the process token.
        process_token = wintypes.HANDLE()
        if not advapi32.OpenProcessToken(kernel32.GetCurrentProcess(), TOKEN_QUERY, ctypes.byref(process_token)):
            return False
        try:
            size = wintypes.DWORD(0)
            # Sizing call: ask for the buffer length, then read it once.
            advapi32.GetTokenInformation(process_token, TokenUser, None, 0, ctypes.byref(size))
            if not size.value:
                return False
            buffer = (ctypes.c_char * size.value)()
            if not advapi32.GetTokenInformation(process_token, TokenUser, buffer, size, ctypes.byref(size)):
                return False
            # TOKEN_USER is {SID_AND_ATTRIBUTES{PSID Sid; DWORD Attributes}}.
            self_sid = ctypes.cast(buffer, ctypes.POINTER(ctypes.c_void_p)).contents
        finally:
            kernel32.CloseHandle(process_token)
        self_sid_text = to_sid_string(ctypes.c_void_p(self_sid.value))
        if not self_sid_text:
            return False

        # 2. The file's owner SID.
        handle = kernel32.CreateFileW(
            str(path),
            GENERIC_READ,
            FILE_SHARE_READ_WRITE_DELETE,
            None,
            OPEN_EXISTING,
            0x80,  # FILE_FLAG_BACKUP_SEMANTICS: open a file for metadata.
            None,
        )
        if handle is None or ctypes.cast(handle, ctypes.c_void_p).value == INVALID_HANDLE_VALUE:
            return False
        try:
            owner_sid = ctypes.c_void_p()
            security_descriptor = ctypes.c_void_p()
            status = advapi32.GetSecurityInfo(
                handle,
                SE_FILE_OBJECT,
                OWNER_SECURITY_INFORMATION,
                ctypes.byref(owner_sid),
                None,
                None,
                None,
                ctypes.byref(security_descriptor),
            )
            if status != 0:
                return False
            try:
                owner_sid_text = to_sid_string(owner_sid)
            finally:
                if security_descriptor:
                    kernel32.LocalFree(security_descriptor)
        finally:
            kernel32.CloseHandle(handle)
        return (
            owner_sid_text is not None and owner_sid_text != "" and hmac.compare_digest(owner_sid_text, self_sid_text)
        )
    except Exception:
        log.debug("[CLI-ENDPOINT] the Windows endpoint ACL check could not run")
        return False


def read_endpoint() -> dict[str, Any] | None:
    """Return the trusted endpoint record, ``None`` when there is none yet.

    Raises :class:`CliEndpointError` (``endpoint_stale``) for a file that
    exists but must not be trusted - unreadable shape, foreign owner, loose
    permissions, foreign protocol, or older than :data:`MAX_ENDPOINT_AGE_S`.
    """
    path = endpoint_path()
    if not path.exists():
        return None
    if not owner_allows_read(path):
        raise CliEndpointError(ENDPOINT_STALE, "endpoint file is not readable by this user")
    try:
        raw = _secure_read_text(path)
        record = json.loads(raw)
    except (OSError, ValueError):
        raise CliEndpointError(ENDPOINT_STALE, "endpoint file is unreadable") from None
    if not isinstance(record, dict):
        raise CliEndpointError(ENDPOINT_STALE, "endpoint file is not an object")
    for field in ("port", "pid", "credential_id", "protocol", "role"):
        if field not in record:
            raise CliEndpointError(ENDPOINT_STALE, f"endpoint file is missing {field}")
    if not isinstance(record["port"], int) or not isinstance(record["pid"], int):
        raise CliEndpointError(ENDPOINT_STALE, "endpoint file has a non-integer port or pid")
    if not isinstance(record["credential_id"], str) or not record["credential_id"]:
        raise CliEndpointError(ENDPOINT_STALE, "endpoint file has no credential")
    if record["protocol"] != PROTOCOL or record["role"] != ROLE_CLI:
        raise CliEndpointError(ENDPOINT_STALE, "endpoint file speaks a different protocol")
    written_at = _parse_stamp(str(record.get("written_at", "")))
    if written_at is None:
        raise CliEndpointError(ENDPOINT_STALE, "endpoint file has no usable timestamp")
    # Only a clearly OLD file is refused; a stamp in the future (the host clock
    # jumped backwards) must not make a live endpoint unreadable.
    if time.time() - written_at > MAX_ENDPOINT_AGE_S:
        raise CliEndpointError(ENDPOINT_STALE, "endpoint file is too old to trust")
    return record


def resolve_cli_endpoint(*, wait_for_startup: bool = True) -> tuple[int, str]:
    """Return ``(port, credential_id)`` for the running app.

    ``wait_for_startup`` bounds the retry window for the startup race (§5.0);
    an endpoint that exists but cannot be trusted is never waited on - that
    process is gone or somebody else's, and retrying only delays the answer.
    """
    deadline = time.monotonic() + (RESOLVE_WAIT_S if wait_for_startup else 0.0)
    while True:
        try:
            record = read_endpoint()
        except CliEndpointError as exc:
            if exc.code == ENDPOINT_STALE:
                raise CliEndpointError(APP_NOT_RUNNING, NOT_RUNNING_MESSAGE, exit_code=3) from None
            raise
        if record is not None:
            if not _pid_alive(int(record["pid"])):
                raise CliEndpointError(APP_NOT_RUNNING, NOT_RUNNING_MESSAGE, exit_code=3)
            return int(record["port"]), str(record["credential_id"])
        if time.monotonic() >= deadline:
            raise CliEndpointError(APP_NOT_RUNNING, NOT_RUNNING_MESSAGE, exit_code=3)
        time.sleep(RESOLVE_POLL_S)


__all__ = [
    "APP_NOT_RUNNING",
    "CONNECTION_ROLE_ATTR",
    "ENDPOINT_FILENAME",
    "ENDPOINT_FORBIDDEN",
    "ENDPOINT_STALE",
    "HOST",
    "NOT_RUNNING_MESSAGE",
    "PROTOCOL",
    "RESOLVE_POLL_S",
    "RESOLVE_WAIT_S",
    "ROLE_CLI",
    "ROLE_HOST",
    "CliEndpointError",
    "clear_endpoint",
    "endpoint_path",
    "issue_cli_credential",
    "lookup_cli_credential",
    "owner_allows_read",
    "publish_cli_endpoint",
    "publish_endpoint",
    "read_endpoint",
    "reset_endpoint_state",
    "revoke_all_cli_credentials",
    "resolve_cli_endpoint",
]
