"""§10.1: tests for the GitHub Releases publisher (``publish_pack_release.py``)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

# Ensure ``scripts/release`` is importable.
_SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from release.backends import api as api_backend, gh as gh_backend  # noqa: E402
from voice_typer.server import branding  # noqa: E402

from release import (  # noqa: E402
    publish_pack_release as pub,  # type: ignore[import-not-found]  # noqa: E402
    publisher as publisher_mod,  # noqa: E402
)


@pytest.fixture
def fake_assets(tmp_path: Path) -> dict[str, Path]:
    """Create fake asset files for testing."""
    files: dict[str, Path] = {}
    for name, content in [
        ("lausu-slim-core-1.2.3-x86_64-pc-windows-msvc.exe", b"fake-nsis-installer"),
        ("lausu-runtime-pack-3-x86_64-pc-windows-msvc.zip", b"fake-pack-zip"),
        (
            "pack-manifest.json",
            json.dumps(
                {
                    "version": "1.2.3",
                    "sha256": "a" * 64,
                    "files": [{"name": "worker.exe", "sha256": "b" * 64, "size": 1024}],
                    "min_proto_version": 1,
                }
            ).encode("utf-8"),
        ),
    ]:
        p = tmp_path / name
        p.write_bytes(content)
        files[name] = p
    return files


@pytest.fixture
def fake_runner_success():
    """A fake subprocess runner that simulates ``gh`` success."""
    calls: list[list[str]] = []

    def runner(cmd, **kwargs):
        calls.append(cmd)
        # Distinguish create vs upload vs view.
        if "view" in cmd:
            # ``gh release view --json url --jq .url`` returns the URL
            if "--jq" in cmd:
                return subprocess.CompletedProcess(
                    cmd, 0, stdout="https://github.com/owner/repo/releases/tag/v1.2.3", stderr=""
                )
            if "--json" in cmd:
                return subprocess.CompletedProcess(
                    cmd, 0, stdout=json.dumps({"url": "https://github.com/owner/repo/releases/tag/v1.2.3"}), stderr=""
                )
            return subprocess.CompletedProcess(cmd, 0, stdout="release exists", stderr="")
        if "create" in cmd:
            return subprocess.CompletedProcess(cmd, 0, stdout="created", stderr="")
        if "upload" in cmd:
            return subprocess.CompletedProcess(cmd, 0, stdout="uploaded", stderr="")
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    return runner, calls


@pytest.fixture
def fake_runner_release_exists():
    """A fake runner where the release already exists (``gh release view`` succeeds)."""
    calls: list[list[str]] = []

    def runner(cmd, **kwargs):
        calls.append(cmd)
        if "view" in cmd and "--jq" in cmd:
            return subprocess.CompletedProcess(
                cmd, 0, stdout="https://github.com/owner/repo/releases/tag/v1.2.3", stderr=""
            )
        if "view" in cmd and "--json" in cmd:
            return subprocess.CompletedProcess(
                cmd, 0, stdout=json.dumps({"url": "https://github.com/owner/repo/releases/tag/v1.2.3"}), stderr=""
            )
        if "view" in cmd:
            return subprocess.CompletedProcess(cmd, 0, stdout="release exists", stderr="")
        if "upload" in cmd:
            return subprocess.CompletedProcess(cmd, 0, stdout="uploaded", stderr="")
        return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="unexpected command")

    return runner, calls


class TestValidateAssets:
    """``validate_assets``, rejects missing / empty / directory assets."""

    def test_valid_assets_pass(self, fake_assets: dict[str, Path]):
        errors = pub.validate_assets(list(fake_assets.values()))
        assert errors == []

    def test_missing_asset_rejected(self, tmp_path: Path):
        errors = pub.validate_assets([tmp_path / "nonexistent.exe"])
        assert len(errors) == 1
        assert "not found" in errors[0]

    def test_empty_asset_rejected(self, tmp_path: Path):
        empty = tmp_path / "empty.zip"
        empty.write_bytes(b"")
        errors = pub.validate_assets([empty])
        assert len(errors) == 1
        assert "empty" in errors[0]

    def test_directory_asset_rejected(self, tmp_path: Path):
        errors = pub.validate_assets([tmp_path])
        assert len(errors) == 1
        assert "directory" in errors[0]

    def test_multiple_errors_returned(self, tmp_path: Path):
        missing = tmp_path / "missing.exe"
        empty = tmp_path / "empty.zip"
        empty.write_bytes(b"")
        errors = pub.validate_assets([missing, empty, tmp_path])
        assert len(errors) == 3


class TestGhCommandConstruction:
    """``build_gh_create_command`` + ``build_gh_upload_command``."""

    def test_create_command_includes_tag_and_repo(self):
        cmd = pub.build_gh_create_command(
            "v1.2.3",
            repo="owner/repo",
            notes="release notes",
            notes_file=None,
            draft=False,
            prerelease=False,
            target=None,
            title=None,
        )
        assert cmd[0] == "gh"
        assert cmd[1] == "release"
        assert cmd[2] == "create"
        assert "v1.2.3" in cmd
        assert "--repo" in cmd
        assert "owner/repo" in cmd
        assert "--notes" in cmd
        assert "release notes" in cmd

    def test_create_command_draft_and_prerelease_flags(self):
        cmd = pub.build_gh_create_command(
            "v1.2.3",
            repo="owner/repo",
            notes=None,
            notes_file=None,
            draft=True,
            prerelease=True,
            target=None,
            title=None,
        )
        assert "--draft" in cmd
        assert "--prerelease" in cmd
        # No notes → empty string notes (prevents GitHub auto-generating).
        assert "--notes" in cmd
        assert "" in cmd

    def test_create_command_notes_file_overrides_notes(self):
        notes_file = Path("/tmp/notes.md")
        cmd = pub.build_gh_create_command(
            "v1.2.3",
            repo="owner/repo",
            notes="ignored",
            notes_file=notes_file,
            draft=False,
            prerelease=False,
            target=None,
            title=None,
        )
        assert "--notes-file" in cmd
        assert str(notes_file) in cmd
        # ``--notes`` should NOT be present when ``--notes-file`` is used.
        assert "--notes " not in " ".join(cmd)  # avoid matching ``--notes-file``

    def test_create_command_target_commitish(self):
        cmd = pub.build_gh_create_command(
            "v1.2.3",
            repo="owner/repo",
            notes=None,
            notes_file=None,
            draft=False,
            prerelease=False,
            target="main",
            title=None,
        )
        assert "--target" in cmd
        assert "main" in cmd

    def test_upload_command_includes_assets_and_clobber(self, fake_assets: dict[str, Path]):
        assets = list(fake_assets.values())
        cmd = pub.build_gh_upload_command("v1.2.3", assets, repo="owner/repo")
        assert cmd[0] == "gh"
        assert "upload" in cmd
        assert "v1.2.3" in cmd
        assert "--repo" in cmd
        assert "owner/repo" in cmd
        assert "--clobber" in cmd
        # Every asset path is in the command.
        for asset in assets:
            assert str(asset) in cmd

    def test_upload_command_clobber_can_be_disabled(self, fake_assets: dict[str, Path]):
        assets = list(fake_assets.values())
        cmd = pub.build_gh_upload_command("v1.2.3", assets, repo="owner/repo", clobber=False)
        assert "--clobber" not in cmd


class TestGhReleaseExists:
    """``gh_release_exists`` + ``gh_release_url``."""

    def test_exists_returns_true_on_exit_zero(self):
        def runner(cmd, **kw):
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        assert pub.gh_release_exists("v1.2.3", repo="owner/repo", runner=runner) is True

    def test_exists_returns_false_on_nonzero(self):
        def runner(cmd, **kw):
            return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="not found")

        assert pub.gh_release_exists("v1.2.3", repo="owner/repo", runner=runner) is False

    def test_release_url_returns_url_on_success(self):
        """``gh_release_url`` uses ``--jq '.url'`` so ``gh`` returns the URL"""

        def runner(cmd, **kw):
            return subprocess.CompletedProcess(
                cmd,
                0,
                stdout="https://github.com/owner/repo/releases/tag/v1.2.3",
                stderr="",
            )

        url = pub.gh_release_url("v1.2.3", repo="owner/repo", runner=runner)
        assert url == "https://github.com/owner/repo/releases/tag/v1.2.3"

    def test_release_url_returns_none_on_failure(self):
        def runner(cmd, **kw):
            return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="not found")

        url = pub.gh_release_url("v1.2.3", repo="owner/repo", runner=runner)
        assert url is None

    def test_release_url_returns_none_on_empty_stdout(self):
        def runner(cmd, **kw):
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        url = pub.gh_release_url("v1.2.3", repo="owner/repo", runner=runner)
        assert url is None


class TestPublishReleaseGhBackend:
    """``publish_release`` with the ``gh`` backend."""

    def test_successful_publish_uploads_all_assets(
        self,
        fake_assets: dict[str, Path],
        fake_runner_success,
    ):
        runner, calls = fake_runner_success
        assets = list(fake_assets.values())
        result = pub.publish_release(
            tag="v1.2.3",
            assets=assets,
            repo="owner/repo",
            backend="gh",
            runner=runner,
        )
        assert result.success is True
        assert result.backend == "gh"
        assert set(result.uploaded) == set(fake_assets.keys())
        assert result.release_url == "https://github.com/owner/repo/releases/tag/v1.2.3"

    def test_idempotent_rerun_skips_create(
        self,
        fake_assets: dict[str, Path],
        fake_runner_release_exists,
    ):
        """When the release already exists, ``gh release create`` is NOT called."""
        runner, calls = fake_runner_release_exists
        assets = list(fake_assets.values())
        result = pub.publish_release(
            tag="v1.2.3",
            assets=assets,
            repo="owner/repo",
            backend="gh",
            runner=runner,
        )
        assert result.success is True
        # Verify no ``create`` command was issued.
        create_cmds = [c for c in calls if "create" in c]
        assert create_cmds == [], f"gh release create should NOT be called when release exists; got {create_cmds}"
        # Verify the upload command WAS issued.
        upload_cmds = [c for c in calls if "upload" in c]
        assert len(upload_cmds) == 1

    def test_create_failure_returns_error(
        self,
        fake_assets: dict[str, Path],
    ):
        """When ``gh release create`` fails, the result has ``success=False``."""

        def runner(cmd, **kw):
            if "view" in cmd:
                return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="not found")
            if "create" in cmd:
                return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="create failed")
            return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="unexpected")

        result = pub.publish_release(
            tag="v1.2.3",
            assets=list(fake_assets.values()),
            repo="owner/repo",
            backend="gh",
            runner=runner,
        )
        assert result.success is False
        assert any("create failed" in e for e in result.errors)

    def test_upload_failure_returns_error(
        self,
        fake_assets: dict[str, Path],
    ):
        """When ``gh release upload`` fails, the result has ``success=False``."""

        def runner(cmd, **kw):
            if "view" in cmd and "--jq" in cmd:
                return subprocess.CompletedProcess(
                    cmd, 0, stdout="https://github.com/owner/repo/releases/tag/v1.2.3", stderr=""
                )
            if "view" in cmd:
                return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
            if "create" in cmd:
                return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
            if "upload" in cmd:
                return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="upload failed")
            return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="unexpected")

        result = pub.publish_release(
            tag="v1.2.3",
            assets=list(fake_assets.values()),
            repo="owner/repo",
            backend="gh",
            runner=runner,
        )
        assert result.success is False
        assert any("upload failed" in e for e in result.errors)


class TestPublishReleaseApiBackend:
    """``publish_release`` with the GitHub REST API backend."""

    def test_missing_token_returns_error(self, fake_assets: dict[str, Path], monkeypatch):
        """Without a token, the API backend returns a clear error."""
        monkeypatch.delenv("GH_TOKEN", raising=False)
        monkeypatch.delenv("GITHUB_TOKEN", raising=False)
        result = pub.publish_release(
            tag="v1.2.3",
            assets=list(fake_assets.values()),
            repo="owner/repo",
            backend="api",
            token=None,
        )
        assert result.success is False
        assert any("token" in e.lower() for e in result.errors)

    def test_token_from_env_var(self, fake_assets: dict[str, Path], monkeypatch):
        """``GH_TOKEN`` env var is used when ``token=None``."""
        monkeypatch.setenv("GH_TOKEN", "fake-token-123")
        # Mock the API request to return success.
        with (
            patch.object(api_backend, "_api_request"),
            patch.object(api_backend, "api_create_release") as mock_create,
            patch.object(api_backend, "api_upload_asset") as mock_upload,
        ):
            mock_create.return_value = (
                "https://github.com/owner/repo/releases/tag/v1.2.3",
                "https://uploads.github.com/repos/owner/repo/releases/123/assets",
            )
            mock_upload.return_value = (True, None)
            result = pub.publish_release(
                tag="v1.2.3",
                assets=list(fake_assets.values()),
                repo="owner/repo",
                backend="api",
            )
        assert result.success is True
        assert result.backend == "api"
        assert result.release_url == "https://github.com/owner/repo/releases/tag/v1.2.3"

    def test_upload_failure_recorded(self, fake_assets: dict[str, Path], monkeypatch):
        """A per-asset upload failure is recorded in ``result.errors``."""
        monkeypatch.setenv("GH_TOKEN", "fake-token-123")
        with (
            patch.object(api_backend, "api_create_release") as mock_create,
            patch.object(api_backend, "api_upload_asset") as mock_upload,
        ):
            mock_create.return_value = (
                "https://github.com/owner/repo/releases/tag/v1.2.3",
                "https://uploads.github.com/repos/owner/repo/releases/123/assets",
            )
            # First asset succeeds, second fails.
            mock_upload.side_effect = [(True, None), (False, "simulated upload failure")]
            result = pub.publish_release(
                tag="v1.2.3",
                assets=list(fake_assets.values())[:2],
                repo="owner/repo",
                backend="api",
            )
        assert result.success is False
        assert any("simulated upload failure" in e for e in result.errors)
        assert len(result.uploaded) == 1


class TestBackendAutoSelection:
    """When ``backend=None``, the backend is auto-selected."""

    def test_gh_selected_when_gh_available(self, fake_assets: dict[str, Path], monkeypatch):
        """When ``shutil.which('gh')`` finds the binary, ``gh`` is selected."""
        monkeypatch.setattr(pub.shutil, "which", lambda name: "/usr/bin/gh")
        # Patch the gh backend to avoid actually running ``gh``.
        with patch.object(publisher_mod, "_publish_via_gh") as mock_gh:
            mock_gh.return_value = pub.PublishResult(success=True, tag="v1.2.3", backend="gh")
            result = pub.publish_release(
                tag="v1.2.3",
                assets=list(fake_assets.values()),
                repo="owner/repo",
                backend=None,
            )
        assert result.backend == "gh"
        mock_gh.assert_called_once()

    def test_api_selected_when_gh_unavailable(self, fake_assets: dict[str, Path], monkeypatch):
        """When ``shutil.which('gh')`` returns None, ``api`` is selected."""
        monkeypatch.setattr(pub.shutil, "which", lambda name: None)
        monkeypatch.setenv("GH_TOKEN", "fake-token-123")
        with patch.object(publisher_mod, "_publish_via_api") as mock_api:
            mock_api.return_value = pub.PublishResult(success=True, tag="v1.2.3", backend="api")
            result = pub.publish_release(
                tag="v1.2.3",
                assets=list(fake_assets.values()),
                repo="owner/repo",
                backend=None,
            )
        assert result.backend == "api"
        mock_api.assert_called_once()


class TestAssetNameBuilders:
    """The publisher's asset-name reference is DERIVED from the canonical"""

    def test_slim_core_builder_matches_canonical_naming(self):
        builder = pub.ASSET_NAME_BUILDERS["slim_core"]
        assert builder("1.2.3", "x86_64-pc-windows-msvc") == "lausu-slim-core-1.2.3-x86_64-pc-windows-msvc.exe"
        assert builder("1.2.3", "aarch64-apple-darwin") == "lausu-slim-core-1.2.3-aarch64-apple-darwin"

    def test_runtime_pack_builder_matches_canonical_naming(self):
        builder = pub.ASSET_NAME_BUILDERS["runtime_pack"]
        assert builder("3", "x86_64-pc-windows-msvc") == "lausu-runtime-pack-3-x86_64-pc-windows-msvc.zip"
        assert builder("3", "aarch64-unknown-linux-gnu") == "lausu-runtime-pack-3-aarch64-unknown-linux-gnu.zip"

    def test_pack_manifest_builder_is_not_versioned(self):
        """The manifest is NOT versioned: ``releases/latest/download/pack-manifest.json``"""
        assert pub.ASSET_NAME_BUILDERS["pack_manifest"]() == "pack-manifest.json"

    def test_full_offline_builder_matches_canonical_naming(self):
        builder = pub.ASSET_NAME_BUILDERS["full_offline"]
        assert builder("1.2.3", "x86_64-pc-windows-msvc") == "lausu-full-offline-1.2.3-x86_64-pc-windows-msvc.exe"

    def test_builders_are_imported_from_the_canonical_module(self):
        """The builders must BE the canonical functions (imported, not"""
        from scripts.build import artifact_names

        assert pub.ASSET_NAME_BUILDERS["slim_core"] is artifact_names.slim_core_installer_name
        assert pub.ASSET_NAME_BUILDERS["runtime_pack"] is artifact_names.runtime_pack_name
        assert pub.ASSET_NAME_BUILDERS["pack_manifest"] is artifact_names.pack_manifest_name
        assert pub.ASSET_NAME_BUILDERS["full_offline"] is artifact_names.full_offline_installer_name


class TestDefaults:
    """Default values are pinned (changing them breaks the URL contract)."""

    def test_default_repo(self):
        # Derived from branding.APP_REPO (single source of truth) — see
        # publish_pack_release.DEFAULT_REPO. The literal below is a guard
        # against a silent slug change breaking every published pack URL.
        assert pub.DEFAULT_REPO == "AbdallahIsDev/lausu"
        assert pub.DEFAULT_REPO == branding.APP_REPO

    def test_default_gh_cli(self):
        assert pub.DEFAULT_GH_CLI == "gh"


class TestCli:
    """The CLI entry point (``main``)."""

    def test_no_assets_returns_usage_error(self, capsys, tmp_path: Path):
        """No assets → exit code 2 (usage error)."""
        exit_code = pub.main(["--tag", "v1.2.3"])
        assert exit_code == 2

    def test_notes_and_notes_file_mutually_exclusive(
        self,
        fake_assets: dict[str, Path],
        tmp_path: Path,
        capsys,
    ):
        """``--notes`` and ``--notes-file`` together → exit code 2."""
        notes_file = tmp_path / "notes.md"
        notes_file.write_text("release notes")
        exit_code = pub.main(
            [
                "--tag",
                "v1.2.3",
                "--pack-onefile",
                str(fake_assets["lausu-runtime-pack-3-x86_64-pc-windows-msvc.zip"]),
                "--notes",
                "some notes",
                "--notes-file",
                str(notes_file),
                "--backend",
                "gh",
            ]
        )
        assert exit_code == 2

    def test_json_output_format(
        self,
        fake_assets: dict[str, Path],
        capsys,
        fake_runner_success,
    ):
        """``--json`` prints the result as JSON for CI parsing."""
        runner, _ = fake_runner_success
        # Patch ``run_gh`` to use the fake runner.
        with patch.object(gh_backend, "run_gh", side_effect=runner):
            exit_code = pub.main(
                [
                    "--tag",
                    "v1.2.3",
                    "--pack-onefile",
                    str(fake_assets["lausu-runtime-pack-3-x86_64-pc-windows-msvc.zip"]),
                    "--pack-manifest",
                    str(fake_assets["pack-manifest.json"]),
                    "--repo",
                    "owner/repo",
                    "--backend",
                    "gh",
                    "--json",
                ]
            )
        assert exit_code == 0
        captured = capsys.readouterr()
        result = json.loads(captured.out)
        assert result["success"] is True
        assert result["tag"] == "v1.2.3"
        assert result["backend"] == "gh"
        assert "uploaded" in result

    def test_missing_asset_fails(
        self,
        tmp_path: Path,
        capsys,
    ):
        """A missing asset path → exit code 1 (failure)."""
        exit_code = pub.main(
            [
                "--tag",
                "v1.2.3",
                "--pack-onefile",
                str(tmp_path / "nonexistent.zip"),
                "--backend",
                "gh",
            ]
        )
        assert exit_code == 1


class TestIdempotency:
    """Re-running the publisher with the same tag is safe (idempotent)."""

    def test_clobber_flag_default_true(self, fake_assets: dict[str, Path]):
        """The default upload command includes ``--clobber`` so re-runs replace"""
        assets = list(fake_assets.values())
        cmd = pub.build_gh_upload_command("v1.2.3", assets, repo="owner/repo")
        assert "--clobber" in cmd, "default upload command must include --clobber for idempotent re-runs"

    def test_existing_release_does_not_fail_publish(
        self,
        fake_assets: dict[str, Path],
        fake_runner_release_exists,
    ):
        """When the release already exists, the publish succeeds (skips create)."""
        runner, _ = fake_runner_release_exists
        result = pub.publish_release(
            tag="v1.2.3",
            assets=list(fake_assets.values()),
            repo="owner/repo",
            backend="gh",
            runner=runner,
        )
        assert result.success is True


class TestPublishResultDataclass:
    """``PublishResult`` is a serializable dataclass (for ``--json`` output)."""

    def test_to_dict_via_asdict(self):
        """``dataclasses.asdict`` produces a JSON-serializable dict."""
        from dataclasses import asdict

        result = pub.PublishResult(
            success=True,
            tag="v1.2.3",
            release_url="https://github.com/owner/repo/releases/tag/v1.2.3",
            uploaded=["lausu-runtime-pack-3-x86_64-pc-windows-msvc.zip"],
            backend="gh",
        )
        d = asdict(result)
        assert d["success"] is True
        assert d["tag"] == "v1.2.3"
        # Must be JSON-serializable (for the CLI ``--json`` flag).
        json.dumps(d)

    def test_default_empty_lists(self):
        """``uploaded`` / ``skipped`` / ``errors`` default to empty lists."""
        result = pub.PublishResult(success=True, tag="v1.2.3")
        assert result.uploaded == []
        assert result.skipped == []
        assert result.errors == []


class TestEmittedManifestSchemaRoundTrip:
    """The pack asset pair the publisher uploads must be accepted by the
    client-side ``OfflinePackManifest`` validator (E7: one schema).

    The manifest is produced by ``scripts/release/build_pack_manifest.py``
    (see tests/test_pack_manifest_builder.py); this pins the end-to-end
    publisher-side invariant that a manifest shipped through
    ``--pack-manifest`` round-trips through ``load_offline_pack_manifest``.
    """

    def test_publisher_manifest_asset_passes_load_offline_pack_manifest(self, tmp_path: Path):
        import zipfile

        from voice_typer.server.service.offline_pack import load_offline_pack_manifest

        from release import build_pack_manifest as bpm

        worker = "lausu-worker-x86_64-pc-windows-msvc.exe"
        zip_path = tmp_path / "lausu-runtime-pack-3-x86_64-pc-windows-msvc.zip"
        with zipfile.ZipFile(zip_path, "w") as zf:
            zf.writestr(worker, b"worker-bytes")

        manifest = bpm.build_pack_manifest(zip_path, version="3")
        manifest_path = bpm.write_pack_manifest(manifest, tmp_path / "pack-manifest.json")

        # The publisher only uploads paths; the schema gate is the client's.
        assert pub.validate_assets([zip_path, manifest_path]) == []
        loaded = load_offline_pack_manifest(manifest_path)
        assert loaded is not None, "publisher-emitted pack-manifest.json failed client validation"
        assert loaded["version"] == "3"
        assert loaded["sha256"] == manifest["sha256"]


class TestPublisherModuleSplit:
    """Facade is a pure re-export layer over the split modules."""

    def test_facade_reexports_are_the_source_module_objects(self):
        from release.backends import api as api_backend, gh as gh_backend

        from release import cli as cli_mod, publisher as publisher_mod, result as result_mod

        assert pub.PublishResult is result_mod.PublishResult
        assert pub.publish_release is publisher_mod.publish_release
        assert pub.validate_assets is publisher_mod.validate_assets
        assert pub.main is cli_mod.main
        assert pub._build_arg_parser is cli_mod._build_arg_parser
        assert pub.run_gh is gh_backend.run_gh
        assert pub.build_gh_create_command is gh_backend.build_gh_create_command
        assert pub.build_gh_upload_command is gh_backend.build_gh_upload_command
        assert pub.gh_release_exists is gh_backend.gh_release_exists
        assert pub.gh_release_url is gh_backend.gh_release_url
        assert pub._publish_via_gh is gh_backend._publish_via_gh
        assert pub._api_request is api_backend._api_request
        assert pub.api_create_release is api_backend.api_create_release
        assert pub.api_upload_asset is api_backend.api_upload_asset
        assert pub._publish_via_api is api_backend._publish_via_api
        assert pub.DEFAULT_REPO is result_mod.DEFAULT_REPO
        assert pub.DEFAULT_GH_CLI is result_mod.DEFAULT_GH_CLI

    def test_gh_backend_upload_command_semantics_unchanged(self, fake_assets: dict[str, Path]):
        from release.backends import gh as gh_backend

        cmd = gh_backend.build_gh_upload_command("v1.2.3", list(fake_assets.values()), repo="owner/repo")
        assert cmd[:4] == ["gh", "release", "upload", "v1.2.3"]
        assert "--clobber" in cmd
        assert "owner/repo" in cmd
        for asset in fake_assets.values():
            assert str(asset) in cmd

    def test_gh_backend_publish_uploads_assets_with_fake_runner(
        self,
        fake_assets: dict[str, Path],
        fake_runner_success,
    ):
        from release.backends import gh as gh_backend

        runner, calls = fake_runner_success
        result = gh_backend._publish_via_gh(
            "v1.2.3",
            list(fake_assets.values()),
            repo="owner/repo",
            notes=None,
            notes_file=None,
            draft=False,
            prerelease=False,
            target=None,
            title=None,
            gh_cli="gh",
            runner=runner,
        )
        assert result.success is True
        assert result.backend == "gh"
        assert set(result.uploaded) == set(fake_assets)
        assert any("upload" in c for c in calls)

    def test_api_backend_upload_semantics_unchanged(self, fake_assets: dict[str, Path]):
        from release.backends import api as api_backend

        upload_url = "https://uploads.github.com/repos/owner/repo/releases/123/assets"
        with patch.object(api_backend, "_api_request", return_value=(201, b"{}")) as mock_req:
            ok, err = api_backend.api_upload_asset(upload_url, list(fake_assets.values())[0], token="t")
        assert ok is True
        assert err is None
        assert mock_req.call_count == 1
        call = mock_req.call_args
        assert call.args[0] == "POST"
        assert call.kwargs["content_type"] == "application/octet-stream"
        assert call.kwargs["body"] == list(fake_assets.values())[0].read_bytes()

    def test_api_backend_publish_uploads_assets(self, fake_assets: dict[str, Path]):
        from release.backends import api as api_backend

        with (
            patch.object(api_backend, "api_create_release") as mock_create,
            patch.object(api_backend, "api_upload_asset") as mock_upload,
        ):
            mock_create.return_value = (
                "https://github.com/owner/repo/releases/tag/v1.2.3",
                "https://uploads.github.com/repos/owner/repo/releases/123/assets",
            )
            mock_upload.side_effect = [(True, None)] * len(fake_assets)
            result = api_backend._publish_via_api(
                "v1.2.3",
                list(fake_assets.values()),
                repo="owner/repo",
                notes=None,
                draft=False,
                prerelease=False,
                target=None,
                title=None,
                token="fake",
            )
        assert result.success is True
        assert result.backend == "api"
        assert set(result.uploaded) == set(fake_assets)
        assert mock_upload.call_count == len(fake_assets)


class TestPublishHardening:
    """Rolling/versioned publish must survive drafts, races and re-runs."""

    @staticmethod
    def _runner(
        calls: list[list[str]],
        *,
        visible: bool,
        draft: bool,
        upload_failures: int,
        create_error: str | None = None,
    ):
        state = {"visible": visible, "draft": draft, "upload_failures": upload_failures}

        def runner(cmd, **_kw):
            calls.append(list(cmd))
            if cmd[:3] == ["gh", "release", "view"]:
                if not state["visible"]:
                    return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="release not found")
                if "--json" in cmd or "--jq" in cmd:
                    payload = {
                        "url": "https://github.com/owner/repo/releases/tag/v1.2.3",
                        "isDraft": state["draft"],
                        "isPrerelease": True,
                    }
                    if "--jq" in cmd:
                        return subprocess.CompletedProcess(cmd, 0, stdout=payload["url"], stderr="")
                    return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(payload), stderr="")
                return subprocess.CompletedProcess(cmd, 0, stdout="release exists", stderr="")
            if cmd[:3] == ["gh", "release", "create"]:
                if create_error:
                    return subprocess.CompletedProcess(cmd, 1, stdout="", stderr=create_error)
                state["visible"] = True
                state["draft"] = False
                return subprocess.CompletedProcess(cmd, 0, stdout="created", stderr="")
            if cmd[:3] == ["gh", "release", "edit"]:
                state["draft"] = "--draft=true" in cmd
                state["visible"] = True
                return subprocess.CompletedProcess(cmd, 0, stdout="edited", stderr="")
            if cmd[:3] == ["gh", "release", "upload"]:
                if state["upload_failures"]:
                    state["upload_failures"] -= 1
                    return subprocess.CompletedProcess(
                        cmd,
                        1,
                        stdout="",
                        stderr="HTTP 404: Not Found (https://uploads.github.com/repos/owner/repo/releases/1/assets)",
                    )
                return subprocess.CompletedProcess(cmd, 0, stdout="uploaded", stderr="")
            return subprocess.CompletedProcess(cmd, 1, stdout="", stderr=f"unexpected: {cmd}")

        return runner

    def _publish(self, runner, assets, monkeypatch, *, prerelease=True):
        monkeypatch.setattr(gh_backend, "_sleep", lambda *_args: None)
        return pub.publish_release(
            tag="offline-pack",
            assets=assets,
            repo="owner/repo",
            backend="gh",
            runner=runner,
            prerelease=prerelease,
        )

    def test_upload_race_after_create_retries_with_fresh_lookup(self, fake_assets, monkeypatch):
        """A just-created release is not immediately selectable by tag (404)."""
        calls: list[list[str]] = []
        runner = self._runner(calls, visible=False, draft=False, upload_failures=1)
        result = self._publish(runner, [fake_assets["pack-manifest.json"]], monkeypatch)
        assert result.success is True, result.errors
        uploads = [c for c in calls if c[:3] == ["gh", "release", "upload"]]
        views = [c for c in calls if c[:3] == ["gh", "release", "view"]]
        assert len(uploads) == 2
        assert len(views) >= 3, "each upload attempt must re-resolve the release by tag"
        assert not any("delete" in c for c in calls)

    def test_existing_draft_is_published_in_place(self, fake_assets, monkeypatch):
        """A draft left by an earlier attempt is edited, never deleted/recreated."""
        calls: list[list[str]] = []
        runner = self._runner(calls, visible=True, draft=True, upload_failures=0)
        result = self._publish(runner, [fake_assets["pack-manifest.json"]], monkeypatch)
        assert result.success is True, result.errors
        edits = [c for c in calls if c[:3] == ["gh", "release", "edit"]]
        assert edits and "--draft=false" in edits[0]
        assert "--prerelease" in edits[0]
        assert not any(c[:3] == ["gh", "release", "create"] for c in calls)
        assert not any("delete" in c for c in calls)

    def test_existing_release_with_assets_replaces_them(self, fake_assets, monkeypatch):
        calls: list[list[str]] = []
        runner = self._runner(calls, visible=True, draft=False, upload_failures=0)
        result = self._publish(runner, [fake_assets["pack-manifest.json"]], monkeypatch)
        assert result.success is True, result.errors
        upload = [c for c in calls if c[:3] == ["gh", "release", "upload"]][0]
        assert "--clobber" in upload
        assert not any(c[:3] == ["gh", "release", "create"] for c in calls)

    def test_tag_without_release_but_create_says_exists(self, fake_assets, monkeypatch):
        """A tag whose release is briefly invisible must still converge."""
        calls: list[list[str]] = []
        runner = self._runner(
            calls,
            visible=False,
            draft=False,
            upload_failures=0,
            create_error="HTTP 422: Validation Failed (already_exists)",
        )
        result = self._publish(runner, [fake_assets["pack-manifest.json"]], monkeypatch)
        assert result.success is True, result.errors
        assert any(c[:3] == ["gh", "release", "edit"] for c in calls)
        assert not any("delete" in c for c in calls)

    def test_duplicate_asset_is_uploaded_once(self, fake_assets, monkeypatch):
        """The rolling step used to pass pack-manifest.json twice."""
        calls: list[list[str]] = []
        runner = self._runner(calls, visible=True, draft=False, upload_failures=0)
        asset = fake_assets["pack-manifest.json"]
        result = self._publish(runner, [asset, asset], monkeypatch)
        assert result.success is True, result.errors
        assert result.uploaded.count("pack-manifest.json") == 1
        assert result.skipped.count("pack-manifest.json") == 1
        upload = [c for c in calls if c[:3] == ["gh", "release", "upload"]][0]
        assert upload.count(str(asset)) == 1

    def test_non_not_found_upload_error_fails_fast(self, fake_assets, monkeypatch):
        calls: list[list[str]] = []

        def runner(cmd, **_kw):
            calls.append(list(cmd))
            if cmd[:3] == ["gh", "release", "view"]:
                return subprocess.CompletedProcess(cmd, 0, stdout="release exists", stderr="")
            if cmd[:3] == ["gh", "release", "upload"]:
                return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="permission denied")
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        result = self._publish(runner, [fake_assets["pack-manifest.json"]], monkeypatch)
        assert result.success is False
        assert any("permission denied" in e for e in result.errors)
        assert len([c for c in calls if c[:3] == ["gh", "release", "upload"]]) == 1
