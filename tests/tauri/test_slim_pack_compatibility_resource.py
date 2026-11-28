"""The slim installer must carry pack-compat metadata next to the DLLs."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "src-tauri" / "tauri.windows-x86_64-slim.conf.json"


def test_slim_config_stages_pack_compatibility_metadata() -> None:
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    resources = config["bundle"]["resources"]
    assert "resources/pack-compatibility.json" in resources
    assert "resources/transcribe-cpp" in resources
    # Dev builds read this resource too; CI overwrites it with derived data.
    assert (ROOT / "src-tauri" / "resources" / "pack-compatibility.json").is_file()
