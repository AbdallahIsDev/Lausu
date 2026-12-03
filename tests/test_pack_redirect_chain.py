"""The pack download must survive GitHub's release-asset redirect.

REAL-ENTRY RULE: every test enters through the shipping fetch/download
function. Only the socket/HTTP boundary is faked (`http.client.HTTPSConnection`
and `socket.getaddrinfo`); the real allowlist, the real redirect handler, the
real SHA-256 verification and the real installer all run.

Live evidence this file was written for (2026-12-01): `github.com/.../releases/
download/offline-pack/pack-manifest.json` answers 302 to
`release-assets.githubusercontent.com`, which `offline_pack/gates.py` did not
allowlist, so the installed app could never fetch its runtime pack.
"""

from __future__ import annotations

import hashlib
import http.client
import io
import json
import socket
import urllib.request
import zipfile
from pathlib import Path

import pytest
from voice_typer.server.service.offline_pack import (
    download as pack_download,
    gates as pack_gates,
    install as pack_install,
)
from voice_typer.server.service.update_check_http import fetch_remote_manifest

GITHUB = "github.com"
CDN = "release-assets.githubusercontent.com"
PACK_URL = f"https://{GITHUB}/AbdallahIsDev/lausu/releases/download/offline-pack/pack-3.zip"
MANIFEST_URL = f"https://{GITHUB}/AbdallahIsDev/lausu/releases/download/offline-pack/pack-manifest.json"
CDN_URL = f"https://{CDN}/github-production-release-asset/1/abc"

_FAKE_PUBLIC_IP = "140.82.121.4"


class _Headers:
    """Case-insensitive ``.get`` over a plain dict (what urllib reads)."""

    def __init__(self, raw: dict[str, str]) -> None:
        self._raw = dict(raw)

    def get(self, name: str, default: str | None = None) -> str | None:
        for key, value in self._raw.items():
            if key.lower() == name.lower():
                return value
        return default


class _FakeResponse:
    """The subset of ``http.client.HTTPResponse`` urllib actually touches."""

    def __init__(self, status: int, body: bytes = b"", headers: dict[str, str] | None = None) -> None:
        self.status = status
        self.code = status
        self.reason = "Found" if status in (301, 302, 303, 307, 308) else ("Not Found" if status == 404 else "OK")
        self._body = io.BytesIO(body)
        self._headers = dict(headers or {})
        self.headers = _Headers(self._headers)
        self.url = ""
        self.msg = self.reason
        self.closed = False

    def read(self, amt: int | None = None) -> bytes:
        return self._body.read() if amt is None else self._body.read(amt)

    def info(self) -> _FakeResponse:
        return self

    def getheaders(self) -> list[tuple[str, str]]:
        return list(self._headers.items())

    def getheader(self, name: str, default: str | None = None) -> str | None:
        for key, value in self._headers.items():
            if key.lower() == name.lower():
                return value
        return default

    def __getitem__(self, name: str) -> str | None:
        return self.getheader(name)

    def __contains__(self, name: object) -> bool:
        return isinstance(name, str) and self.getheader(name) is not None

    def geturl(self) -> str:
        return self.url

    def getcode(self) -> int:
        return self.status

    def close(self) -> None:
        self.closed = True

    def isclosed(self) -> bool:
        return self.closed

    def __enter__(self) -> _FakeResponse:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


class _FakeConnection:
    """One queued response per (host, hop); records what was requested."""

    routes: dict[str, list[_FakeResponse]] = {}
    requested: list[tuple[str, str]] = []
    # Class attributes urllib's HTTPSHandler reads before connecting.
    debuglevel = 0
    _http_vsn = 11
    _http_vsn_str = "HTTP/1.1"
    default_port = 443
    sock = None

    def __init__(self, host: str, timeout: object = None, **kwargs: object) -> None:
        self.host = host
        self._url = "/"

    def request(self, method: str, url: str, body: object = None, headers: object = None, **kw: object) -> None:
        self._url = url
        type(self).requested.append((self.host, url))

    def getresponse(self) -> _FakeResponse:
        queue = type(self).routes.get(self.host)
        assert queue, f"no fake response queued for host {self.host!r} (url {self._url!r})"
        response = queue.pop(0)
        response.url = f"https://{self.host}{self._url}"
        return response

    def close(self) -> None:
        return None

    def set_debuglevel(self, level: object) -> None:
        return None


def _install_transport(monkeypatch: pytest.MonkeyPatch, routes: dict[str, list[_FakeResponse]]) -> None:
    _FakeConnection.routes = {host: list(responses) for host, responses in routes.items()}
    _FakeConnection.requested = []
    monkeypatch.setattr(http.client, "HTTPSConnection", _FakeConnection)
    # Socket boundary only: a stable public address so the DNS-rebinding guard
    # and the peer-IP pin stay real without touching the network.
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda host, *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (_FAKE_PUBLIC_IP, 443))],
    )
    monkeypatch.setattr(
        "voice_typer.server.service.update_check_http.proxy_env",
        lambda: {},
    )
    # build_opener always installs a ProxyHandler from the environment; a
    # developer machine with HTTPS_PROXY set would tunnel the fake connection.
    monkeypatch.setattr(urllib.request, "getproxies", lambda: {})


def _redirect(to: str, code: int = 302) -> _FakeResponse:
    return _FakeResponse(code, b"", {"Location": to})


def _manifest_json(member_sha: str, size: int = 6, version: str = "3") -> dict[str, object]:
    return {
        "version": version,
        "sha256": "0" * 64,
        "files": [{"name": "lausu-worker.exe", "sha256": member_sha, "size": size}],
        "min_proto_version": 1,
    }


def _zip_bytes(members: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, payload in members.items():
            zf.writestr(name, payload)
    return buf.getvalue()


class _Bus:
    def __init__(self) -> None:
        self.events: list[dict] = []

    def publish(self, event: dict) -> None:
        self.events.append(event)

    def types(self) -> list[str]:
        return [event.get("type", "") for event in self.events]

def _fetch_transport(url: str) -> str:
    """The transport ``fetch_remote_manifest`` calls; it raises, the wrapper
    swallows (a fetch failure is a return value, not an exception)."""
    from voice_typer.server.service.update_check_http import _http_get_manifest

    return _http_get_manifest(url)


def test_manifest_fetch_follows_github_to_the_release_cdn(monkeypatch: pytest.MonkeyPatch) -> None:
    """The exact live chain: github.com 302 -> release-assets 200 -> body."""
    body = json.dumps(_manifest_json("a" * 64)).encode()
    _install_transport(
        monkeypatch,
        {
            GITHUB: [_redirect(CDN_URL)],
            CDN: [_FakeResponse(200, body, {"Content-Type": "application/json"})],
        },
    )

    manifest = fetch_remote_manifest(MANIFEST_URL)

    assert manifest is not None
    assert manifest["version"] == "3"
    assert [host for host, _ in _FakeConnection.requested] == [GITHUB, CDN]


def test_pre_fix_allowlist_blocks_the_cdn(monkeypatch: pytest.MonkeyPatch) -> None:
    """Discriminator: with the pre-fix host set the same chain is refused.

    This is the "fails before the fix" half of the pair. It pins the failure
    mode so a future allowlist edit cannot silently reintroduce it.
    """
    body = json.dumps(_manifest_json("a" * 64)).encode()
    _install_transport(
        monkeypatch,
        {GITHUB: [_redirect(CDN_URL)], CDN: [_FakeResponse(200, body)]},
    )
    monkeypatch.setattr(pack_gates, "PACK_REDIRECT_HOSTS", frozenset())

    with pytest.raises(RuntimeError, match="SSRF block on redirect target"):
        _fetch_transport(MANIFEST_URL)
    # And the shipping wrapper turns it into the documented "no manifest".
    assert fetch_remote_manifest(MANIFEST_URL) is None


def test_pack_zip_download_follows_the_chain_and_verifies_sha(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Same redirect, then the real SHA-256 gate decides the download."""
    payload = _zip_bytes({"lausu-worker.exe": b"worker"})
    expected = hashlib.sha256(payload).hexdigest()
    _install_transport(
        monkeypatch,
        {GITHUB: [_redirect(CDN_URL)], CDN: [_FakeResponse(200, payload, {"Content-Length": str(len(payload))})]},
    )
    dest = tmp_path / "pack-3.partial"
    bus = _Bus()

    ok = pack_download.download_offline_pack_with_resume(
        PACK_URL, dest, expected_sha256=expected, version="3", event_bus=bus
    )

    assert ok is True
    assert dest.read_bytes() == payload
    assert "offline_pack_download_completed" in bus.types()


def test_sha_mismatch_after_the_redirect_still_fails_closed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    payload = _zip_bytes({"lausu-worker.exe": b"worker"})
    _install_transport(
        monkeypatch,
        {GITHUB: [_redirect(CDN_URL)], CDN: [_FakeResponse(200, payload, {"Content-Length": str(len(payload))})]},
    )
    dest = tmp_path / "pack-3.partial"
    bus = _Bus()

    ok = pack_download.download_offline_pack_with_resume(
        PACK_URL, dest, expected_sha256="f" * 64, version="3", event_bus=bus
    )

    assert ok is False
    assert not dest.exists(), "a corrupt partial must be deleted, never resumed"
    assert "offline_pack_corrupt" in bus.types()


def test_install_verification_still_runs_after_a_redirected_download(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Per-file SHA-256 is re-checked at install, after the redirect."""
    payload = _zip_bytes({"lausu-worker.exe": b"worker"})
    archive_sha = hashlib.sha256(payload).hexdigest()
    _install_transport(
        monkeypatch,
        {GITHUB: [_redirect(CDN_URL)], CDN: [_FakeResponse(200, payload, {"Content-Length": str(len(payload))})]},
    )
    dest = tmp_path / "pack-3.partial"
    bus = _Bus()
    assert pack_download.download_offline_pack_with_resume(
        PACK_URL, dest, expected_sha256=archive_sha, version="3", event_bus=bus
    )

    # Manifest claims a different member hash: install must refuse and the
    # pack dir must not appear.
    manifest = _manifest_json("b" * 64, size=6)
    installed = pack_install.install_offline_pack(dest, "3", manifest, root=tmp_path, event_bus=bus)

    assert installed is False
    assert not (tmp_path / "3" / "lausu-worker.exe").exists()
    assert "offline_pack_corrupt" in bus.types()


def test_install_accepts_the_redirected_download_when_the_hash_matches(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    payload = _zip_bytes({"lausu-worker.exe": b"worker"})
    archive_sha = hashlib.sha256(payload).hexdigest()
    _install_transport(
        monkeypatch,
        {GITHUB: [_redirect(CDN_URL)], CDN: [_FakeResponse(200, payload, {"Content-Length": str(len(payload))})]},
    )
    dest = tmp_path / "pack-3.partial"
    bus = _Bus()
    assert pack_download.download_offline_pack_with_resume(
        PACK_URL, dest, expected_sha256=archive_sha, version="3", event_bus=bus
    )

    manifest = _manifest_json(hashlib.sha256(b"worker").hexdigest(), size=6)
    assert pack_install.install_offline_pack(dest, "3", manifest, root=tmp_path, event_bus=bus) is True
    assert (tmp_path / "3" / "lausu-worker.exe").read_bytes() == b"worker"


def test_unlisted_redirect_host_is_still_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_transport(monkeypatch, {GITHUB: [_redirect("https://evil.example.com/asset")]})

    with pytest.raises(RuntimeError, match="SSRF block on redirect target"):
        _fetch_transport(MANIFEST_URL)


def test_non_https_redirect_hop_is_still_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_transport(monkeypatch, {GITHUB: [_redirect("http://release-assets.githubusercontent.com/asset")]})

    with pytest.raises(RuntimeError, match="SSRF block on redirect target"):
        _fetch_transport(MANIFEST_URL)


def test_the_cdn_host_is_not_added_to_the_global_allowlist(monkeypatch: pytest.MonkeyPatch) -> None:
    """Scoped, not global: a user-configured cloud endpoint must not gain it."""
    from voice_typer.server.security.url_allowlist import get_url_allowlist

    _install_transport(monkeypatch, {GITHUB: [_redirect(CDN_URL)], CDN: [_FakeResponse(200, b"{}")]})
    pack_gates.assert_offline_pack_url_allowed(PACK_URL)

    assert CDN not in get_url_allowlist()
    with pytest.raises(ValueError, match="not in the trusted allowlist"):
        from voice_typer.server.security.url_allowlist import assert_url_allowed

        assert_url_allowed(f"https://{CDN}/asset", check_dns_rebinding=False)


def test_blocked_redirect_logs_the_host_at_warning(monkeypatch: pytest.MonkeyPatch, caplog) -> None:
    """Release builds keep WARN: the host is the one diagnosable fact."""
    _install_transport(monkeypatch, {GITHUB: [_redirect("https://evil.example.com/asset")]})

    with caplog.at_level("WARNING"), pytest.raises(RuntimeError):
        _fetch_transport(MANIFEST_URL)

    assert any(
        "redirect blocked" in record.message and "evil.example.com" in record.message for record in caplog.records
    ), [record.message for record in caplog.records]


def test_manifest_candidates_are_logged_with_their_outcome(monkeypatch: pytest.MonkeyPatch, caplog) -> None:
    """One INFO line names the winner; the earlier 404 is DEBUG detail."""
    from voice_typer.server.service.update_check_http import fetch_remote_manifest_first_success

    body = json.dumps(_manifest_json("a" * 64)).encode()
    primary = f"https://{GITHUB}/AbdallahIsDev/lausu/releases/latest/download/pack-manifest.json"
    _install_transport(
        monkeypatch,
        {
            GITHUB: [
                _FakeResponse(404, b"not found"),
                _redirect(CDN_URL),
            ],
            CDN: [_FakeResponse(200, body)],
        },
    )

    with caplog.at_level("DEBUG"):
        manifest, url = fetch_remote_manifest_first_success([primary, MANIFEST_URL])

    assert manifest is not None
    assert url == MANIFEST_URL
    attempts = [
        record
        for record in caplog.records
        if "manifest candidate" in record.message
        and not any(outcome in record.message for outcome in ("failed", "resolved"))
    ]
    assert len(attempts) == 2
    assert all(record.levelname == "DEBUG" for record in attempts)
    # The 404 on the first candidate is expected detail, not news.
    first_failure = [
        record for record in caplog.records if "failed" in record.message and "404" in record.message
    ]
    assert first_failure, [record.message for record in caplog.records]
    assert all(record.levelname == "DEBUG" for record in first_failure)
    info = [record for record in caplog.records if record.levelname == "INFO"]
    assert len(info) == 1, [record.message for record in info]
    assert "manifest resolved from" in info[0].message and MANIFEST_URL in info[0].message


def test_all_candidates_failing_promotes_the_detail_to_info(monkeypatch: pytest.MonkeyPatch, caplog) -> None:
    """With no winner the per-candidate failures are the only evidence left."""
    from voice_typer.server.service.update_check_http import fetch_remote_manifest_first_success

    primary = f"https://{GITHUB}/AbdallahIsDev/lausu/releases/latest/download/pack-manifest.json"
    _install_transport(
        monkeypatch,
        {
            GITHUB: [_FakeResponse(404, b"not found"), _FakeResponse(404, b"not found")],
        },
    )

    with caplog.at_level("DEBUG"):
        manifest, url = fetch_remote_manifest_first_success([primary, MANIFEST_URL])

    assert manifest is None
    assert url is None
    promoted = [
        record
        for record in caplog.records
        if record.levelname == "INFO" and "manifest candidate failed" in record.message
    ]
    assert len(promoted) == 2, [record.message for record in caplog.records]
    assert all("404" in record.message for record in promoted)


def test_manifest_body_is_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    """The manifest itself is size-capped; TLS + allowlist are its integrity."""
    _install_transport(
        monkeypatch,
        {GITHUB: [_redirect(CDN_URL)], CDN: [_FakeResponse(200, b"x" * 4096)]},
    )

    from voice_typer.server.service.update_check_http import _http_get_manifest

    # fetch_remote_manifest swallows transport errors by design; the bound is
    # enforced in the transport itself, so assert there.
    with pytest.raises(RuntimeError, match="exceeds max_bytes"):
        _http_get_manifest(MANIFEST_URL, max_bytes=64)

