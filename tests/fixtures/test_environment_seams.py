"""Pin the hermetic OS-boundary seams through real production entry points."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.fixtures.environment_seams import (
    FAKE_FREE_BYTES,
    HOSTILE_FREE_BYTES,
    hostile_enabled,
    patch_free_disk_space,
)

_MIB = 1024 * 1024


def test_disk_seam_is_visible_to_pack_gate(tmp_path: Path, request: pytest.FixtureRequest) -> None:
    """The real pack gate reads the fake free-space value, not C:'s."""
    from voice_typer.server.service.offline_pack.gates import check_offline_pack_disk_space

    if hostile_enabled(request.config):
        with pytest.raises(RuntimeError, match="runtime pack"):
            check_offline_pack_disk_space(tmp_path / "pack")
    else:
        check_offline_pack_disk_space(tmp_path / "pack", required_mb=FAKE_FREE_BYTES // _MIB)


def test_low_disk_helper_drives_the_real_gate(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """A test that explicitly asks for low disk sees the production refusal."""
    from voice_typer.server.service.offline_pack.gates import check_offline_pack_disk_space

    patch_free_disk_space(monkeypatch, free_bytes=HOSTILE_FREE_BYTES)
    with pytest.raises(RuntimeError, match="runtime pack"):
        check_offline_pack_disk_space(tmp_path / "pack")


def test_pack_root_seam_is_used_by_discovery(tmp_path: Path) -> None:
    """Pack version discovery never sees the owner's installed pack."""
    from voice_typer.server.service import offline_pack, update_check

    seams_dir = tmp_path.parent / f"{tmp_path.name}-seams"
    assert offline_pack._default_offline_pack_root() == seams_dir / "runtime-pack"
    assert update_check._local_offline_pack_version() is None


def test_native_runtime_seam_is_used_by_readiness(tmp_path: Path, request: pytest.FixtureRequest) -> None:
    """Native-library discovery resolves to the tmp layout."""
    from voice_typer.server.local_asr_readiness import resolve_native_runtime_dir

    seams_dir = tmp_path.parent / f"{tmp_path.name}-seams"
    expected = None if hostile_enabled(request.config) else seams_dir / "test-native-runtime"
    assert resolve_native_runtime_dir() == expected
