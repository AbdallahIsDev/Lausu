#!/usr/bin/env python3
"""Cheap pre-flight for the python-build-standalone freeze environment.

Run BEFORE the multi-hour Nuitka compile. It imports every dependency the
Windows freeze commands ask Nuitka to include and verifies the native
RNNoise DLL actually exists, so a missing install fails in seconds with a
clear message instead of after two hours of C compilation.

Naming source: the `--include-package` / `--include-data-file` flags in
``scripts/build/build_sidecar_windows.sh`` and
``scripts/build/build_worker_windows.sh``.
"""

from __future__ import annotations

import importlib
import importlib.util
import sys
from pathlib import Path

# Third-party modules named in the Nuitka include flags, plus the app entry
# points the two freeze commands compile.
REQUIRED_MODULES = (
    "onnxruntime",
    "numpy",
    "scipy",
    "websockets",
    "Crypto",
    "yt_dlp",
    "yt_dlp_ejs",
    "sounddevice",
    "soundfile",
    "nuitka",
    "zstandard",
    "ordered_set",
)

# The sidecar includes this exact file. pyrnnoise ships it at this path on
# Windows (verified in the installed 0.4.3 wheel).
RNNOISE_DLL = "rnnoise.dll"


def _rnnoise_dll_path() -> Path | None:
    try:
        spec = importlib.util.find_spec("pyrnnoise")
    except (ImportError, ValueError, AttributeError):
        return None
    if spec is None or not spec.submodule_search_locations:
        return None
    for location in spec.submodule_search_locations:
        candidate = Path(location) / RNNOISE_DLL
        if candidate.is_file():
            return candidate
    return None


def main() -> int:
    failures: list[str] = []
    for name in REQUIRED_MODULES:
        try:
            importlib.import_module(name)
        except Exception as exc:  # noqa: BLE001 - report every missing dep in one pass
            failures.append(f"missing import {name}: {type(exc).__name__}: {exc}")

    dll = _rnnoise_dll_path()
    if dll is None:
        failures.append(f"pyrnnoise native library {RNNOISE_DLL} not found in the pyrnnoise package directory")
    else:
        print(f"[PREFLIGHT] RNNoise library: {dll}")

    for app_module in ("voice_typer", "voice_typer.worker", "voice_typer.server.ipc_server"):
        try:
            found = importlib.util.find_spec(app_module)
        except (ImportError, ValueError, AttributeError) as exc:
            failures.append(f"missing app module {app_module}: {exc}")
            continue
        if found is None:
            failures.append(f"missing app module {app_module}")

    if failures:
        print("[PREFLIGHT] build environment is NOT ready:", file=sys.stderr)
        for failure in failures:
            print(f"  - {failure}", file=sys.stderr)
        return 1
    print(f"[PREFLIGHT] build environment ready ({sys.version.split()[0]}, {len(REQUIRED_MODULES)} imports)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
