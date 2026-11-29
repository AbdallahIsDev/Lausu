#!/usr/bin/env python3
"""Post-build verification gate for the Windows Tauri bundle (CI round 10).

Runs after ``cargo tauri build`` in ``tauri-windows-build`` and is also fully
runnable locally (no network, no new dependencies):

    python scripts/verify_windows_bundle.py --self-test
    python scripts/verify_windows_bundle.py --target x86_64-pc-windows-msvc \
        --sidecar <frozen exe> --wav tests/fixtures/test_440hz_1s_16k.wav \
        --nsis <installer> --msi <msi> --summary "$GITHUB_STEP_SUMMARY"

Hard gates (always fail the job):
  * bundle declares + ships ffmpeg, never ffprobe;
  * THIRD_PARTY_NOTICES.md is declared as a resource and present on disk;
  * frozen-sidecar self-check (frozen build, no PATH fallback, bundled ffmpeg,
    16000 decoded samples, RNNoise, no dev-only model in the catalogue);
   * the staged transcribe.cpp native bundle (every pinned DLL + contract.json,
     no GPL-named DLL and no stub marker in that directory).

The GPL gate runs after the frozen self-check and scans both the exe bytes
(blind to compressed onefile payloads) and, authoritatively, DLL file names
under the pinned Nuitka onefile extraction dir. Nuitka creates that dir, not
this script, so it is left in place.

Single SOFT gate -- ``ENFORCE_NO_GPL_DLLS`` (workflow env / repo variable,
default ``'0'``): with '0' a WARNING table of libx264*/libx265*/avcodec*
sightings is printed and exit is 0 (the gate stays advisory until a clean
frozen build proves the flag can be flipped);
with '1' any sighting is a hard failure. No other gate in this script is soft.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import NamedTuple

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.build.assemble_runtime_pack import is_stub_worker  # noqa: E402
from scripts.build.check_pack_compatibility import (  # noqa: E402
    compare_manifest_to_metadata,
    placeholder_problems,
)

DEFAULT_TARGET = "x86_64-pc-windows-msvc"
FFMPEG_EXE = f"ffmpeg-{DEFAULT_TARGET}.exe"
FFPROBE_EXE = f"ffprobe-{DEFAULT_TARGET}.exe"
NOTICES_REL = "docs/THIRD_PARTY_NOTICES.md"
NOTICES_CONFIG_ENTRY = "../docs/THIRD_PARTY_NOTICES.md"
WINDOWS_X64_CONFIGS = (
    "tauri.windows-x86_64.conf.json",
    "tauri.windows-x86_64-slim.conf.json",
)
# Explicit, single switch. Case-insensitive: DLL names on Windows are not
# case-sensitive and Nuitka may embed mixed-case paths in the onefile.
GPL_PATTERNS = ("libx264", "libx265", "avcodec")
_GPL_RE = re.compile("|".join(re.escape(p) for p in GPL_PATTERNS), re.IGNORECASE)
# The bytes of a onefile are compressed, so the string scan above is blind to
# the payload. These filename patterns run against the extraction dir instead.
GPL_DLL_GLOBS = ("avcodec*.dll", "libx264*.dll", "libx265*.dll")
# Retired media runtime's DLL-bundle directory, assembled here so the gate
# keeps one neutral source of truth for that signature.
_LEGACY_MEDIA_DIR_PARTS = ("av", "libs")
LEGACY_MEDIA_DIR = ".".join(_LEGACY_MEDIA_DIR_PARTS)
_LEGACY_MEDIA_DIR_RE = re.compile(re.escape(LEGACY_MEDIA_DIR), re.IGNORECASE)
ONEFILE_SPEC_RE = re.compile(r"--onefile-tempdir-spec=[\"']([^\"'\n]+)[\"']")
PRODUCT_NAME_RE = re.compile(r"--product-name=[\"']?([^\"'\s]+)")
ONEFILE_EXTRACT_DIR_ENV = "LAUSU_ONEFILE_EXTRACT_DIR"
WORKER_ONEFILE_EXTRACT_DIR_ENV = "LAUSU_WORKER_ONEFILE_EXTRACT_DIR"
TRANSCRIBE_MANIFEST = REPO_ROOT / "scripts" / "transcribe-cpp-win64.json"
TRANSCRIBE_REL_DIR = "resources/transcribe-cpp"
TRANSCRIBE_STUB_MARKER = b"STUB_NOT_FOR_RELEASE"
NO_DEV_MODEL_MARKER = "SELFCHECK: PASS no-dev-models"
FREEZE_SCRIPT = REPO_ROOT / "scripts" / "build" / "build_sidecar_windows.sh"
WORKER_FREEZE_SCRIPT = REPO_ROOT / "scripts" / "build" / "build_worker_windows.sh"


class ExtractionHit(NamedTuple):
    """One DLL found by name in the onefile extraction dir."""

    path: Path
    reason: str


class BundleVerificationError(RuntimeError):
    """A hard gate failed."""


def _bundle_roots(target: str) -> list[Path]:
    """All locations Tauri/Nuitka stage a Windows x64 payload into."""
    base = REPO_ROOT / "src-tauri"
    return [
        base / "bin",
        base / "target" / target / "release",
        base / "target" / target / "release" / "bundle",
        base / "target" / target / "release" / "resources",
        base / "target" / "release",
        base / "target" / "release" / "bundle",
        base / "target" / "release" / "resources",
    ]


def _find_files(roots: list[Path], predicate) -> list[Path]:
    found: list[Path] = []
    for root in roots:
        if not root.is_dir():
            continue
        for path in root.rglob("*"):
            try:
                if path.is_file() and predicate(path):
                    found.append(path)
            except OSError:
                continue
    # Deterministic output; de-dupe on resolved path.
    return sorted(set(found), key=lambda p: str(p.resolve()))


def check_bundle_contents(target: str) -> list[str]:
    """a. ffmpeg shipped, no ffprobe, notices declared AND present. Hard gate."""
    problems: list[str] = []
    roots = _bundle_roots(target)

    # Config declarations (both full + slim x64 configs).
    for cfg_name in WINDOWS_X64_CONFIGS:
        cfg_path = REPO_ROOT / "src-tauri" / cfg_name
        if not cfg_path.is_file():
            problems.append(f"missing tauri config: {cfg_name}")
            continue
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        bundle = cfg.get("bundle", {})
        external = bundle.get("externalBin", [])
        resources = bundle.get("resources", [])
        if "bin/ffmpeg" not in external:
            problems.append(f"{cfg_name}: externalBin missing bin/ffmpeg ({external!r})")
        if any("ffprobe" in str(entry) for entry in external):
            problems.append(f"{cfg_name}: ffprobe must NOT be an externalBin ({external!r})")
        if NOTICES_CONFIG_ENTRY not in [str(entry) for entry in resources]:
            problems.append(f"{cfg_name}: bundle.resources missing {NOTICES_CONFIG_ENTRY!r} ({resources!r})")

    # On-disk payload.
    ffmpeg_files = _find_files(roots, lambda p: p.name.lower().startswith("ffmpeg") and p.suffix.lower() == ".exe")
    ffprobe_files = _find_files(roots, lambda p: p.name.lower().startswith("ffprobe") and p.suffix.lower() == ".exe")
    if not ffmpeg_files:
        problems.append(f"no ffmpeg exe found under bundle roots: {[str(r) for r in roots]}")
    if ffprobe_files:
        problems.append(f"ffprobe must not ship; found: {[str(p) for p in ffprobe_files]}")

    notices = REPO_ROOT / NOTICES_REL
    if not notices.is_file():
        problems.append(f"THIRD_PARTY_NOTICES.md missing at {notices}")
    staged_notices = _find_files(roots, lambda p: p.name == "THIRD_PARTY_NOTICES.md")
    if not staged_notices:
        problems.append("THIRD_PARTY_NOTICES.md not staged into any bundle resource dir")

    if problems:
        raise BundleVerificationError("bundle contents:\n  - " + "\n  - ".join(problems))
    return [
        f"ffmpeg exe present: {ffmpeg_files[0]}",
        "ffprobe absent (duration probing uses ffmpeg stderr)",
        f"THIRD_PARTY_NOTICES.md declared + staged ({len(staged_notices)} copy/copies)",
    ]


def transcribe_cpp_required_files() -> tuple[str, ...]:
    """Read the pinned install_names; the fetch script and this gate share it."""
    if not TRANSCRIBE_MANIFEST.is_file():
        raise BundleVerificationError(f"transcribe.cpp manifest missing: {TRANSCRIBE_MANIFEST}")
    try:
        data = json.loads(TRANSCRIBE_MANIFEST.read_text(encoding="utf-8"))
        names = tuple(data["install_names"])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise BundleVerificationError(f"transcribe.cpp manifest unreadable: {exc}") from exc
    if not names or any(not isinstance(name, str) for name in names):
        raise BundleVerificationError("transcribe.cpp manifest has no valid install_names")
    # The fetch script copies contract.json separately from the release asset.
    return (*names, "contract.json")


def transcribe_cpp_candidates(target: str, roots: list[Path] | None = None) -> list[Path]:
    """Every place a staged bundle may hold the native transcribe.cpp payload."""
    roots = roots if roots is not None else _bundle_roots(target)
    found: list[Path] = []
    for root in roots:
        for candidate in (Path(root) / TRANSCRIBE_REL_DIR, Path(root) / "transcribe-cpp"):
            resolved = candidate.resolve()
            if resolved not in found:
                found.append(resolved)
    return found


def _is_gpl_dll_name(name: str) -> bool:
    lowered = name.lower()
    return any(fnmatch.fnmatchcase(lowered, pattern) for pattern in GPL_DLL_GLOBS)


def _has_stub_marker(path: Path) -> bool:
    """Stream a staged file looking for the generator's do-not-release marker."""
    overlap = len(TRANSCRIBE_STUB_MARKER) - 1
    tail = b""
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            if TRANSCRIBE_STUB_MARKER in tail + chunk:
                return True
            tail = chunk[-overlap:]
    return False


def check_transcribe_cpp_bundle(
    target: str,
    roots: list[Path] | None = None,
) -> list[str]:
    """Hard gate: the native runner DLLs + contract.json are staged and clean."""
    required = transcribe_cpp_required_files()
    candidates = transcribe_cpp_candidates(target, roots)
    missing_by_dir: dict[str, list[str]] = {}
    complete: Path | None = None
    for candidate in candidates:
        if not candidate.is_dir():
            continue
        on_disk = {path.name for path in candidate.iterdir() if path.is_file()}
        missing = sorted(set(required) - on_disk)
        if missing:
            missing_by_dir[str(candidate)] = missing
        else:
            complete = candidate
            break
    if complete is None:
        detail = "; ".join(f"{path}: missing {names}" for path, names in missing_by_dir.items())
        raise BundleVerificationError(
            "transcribe.cpp native bundle not staged under "
            f"'{TRANSCRIBE_REL_DIR}' (required: {', '.join(required)}). {detail}"
        )
    for path in sorted(complete.iterdir()):
        if path.is_file() and _has_stub_marker(path):
            raise BundleVerificationError(
                f"stub marker {TRANSCRIBE_STUB_MARKER.decode()} in staged "
                f"transcribe.cpp file {path.name}; a placeholder must never ship"
            )
    gpl = sorted({path.name for path in complete.iterdir() if path.is_file() and _is_gpl_dll_name(path.name)})
    if gpl:
        raise BundleVerificationError(f"GPL-named DLLs in transcribe.cpp bundle: {', '.join(gpl)}")
    return [
        f"transcribe.cpp native bundle complete at {complete} ({len(required)} pinned files)",
        "transcribe.cpp bundle has no avcodec*/libx264*/libx265* DLLs",
        "transcribe.cpp bundle has no stub placeholder marker",
    ]


def check_pack_compatibility_bundle(manifest_path: Path, metadata_path: Path) -> list[str]:
    """Hard gate: the installer's derived metadata must equal the published pack.

    The committed ``src-tauri/resources/pack-compatibility.json`` is a DEV
    PLACEHOLDER (empty ``manifest_sha256`` + a ``_comment`` that says so). The
    Windows workflow derives the real file from the published manifest before
    bundling, so a placeholder reaching this gate means the derive step did not
    run or did not land: fail closed instead of shipping a range nobody
    published.
    """
    try:
        manifest_bytes = Path(manifest_path).read_bytes()
        metadata = json.loads(Path(metadata_path).read_text(encoding="utf-8"))
        placeholder = placeholder_problems(metadata)
        problems = placeholder or compare_manifest_to_metadata(manifest_bytes, metadata)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        raise BundleVerificationError(f"pack compatibility inputs unreadable: {exc}") from exc
    if problems:
        raise BundleVerificationError("pack compatibility mismatch:\n  - " + "\n  - ".join(problems))
    return [
        f"pack compatibility metadata matches published manifest "
        f"(app={metadata['app_version']}, pack={metadata['pack_version']})",
        f"installer metadata is manifest-derived (manifest_sha256={metadata['manifest_sha256'][:12]}...)",
    ]


def check_staged_pack_compatibility(staged_path: Path, source_path: Path) -> list[str]:
    """The bundle's staged resource must be the derived copy, byte for byte.

    The workflow copies the derived file into ``target/<triple>/release/resources``
    (and the flat ``target/release/resources`` fallback) before bundling. A gate
    that only inspects ``src-tauri/resources`` cannot catch a stale or
    placeholder file that actually reached the installer, so check the staged
    copies too.
    """
    if not staged_path.is_file():
        raise BundleVerificationError(f"staged pack compatibility missing: {staged_path}")
    try:
        staged = json.loads(staged_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        raise BundleVerificationError(f"staged pack compatibility unreadable: {exc}") from exc
    problems = placeholder_problems(staged)
    if problems:
        raise BundleVerificationError(
            "staged pack-compatibility.json is the dev placeholder:\n  - " + "\n  - ".join(problems)
        )
    if staged_path.read_bytes() != source_path.read_bytes():
        raise BundleVerificationError(
            f"staged pack compatibility differs from the derived copy: {staged_path} != {source_path}"
        )
    return [f"staged pack compatibility matches derived copy: {staged_path}"]


def check_pack_compatibility_not_placeholder(metadata_path: Path) -> list[str]:
    """Hard gate for an installer built WITHOUT the published-manifest inputs.

    ``--pack-manifest`` is optional locally, but the COMMITTED resource must
    never be a placeholder when the bundle is inspected: if the file at
    ``metadata_path`` still looks un-derived, say so loudly even when no
    manifest is supplied to compare against.
    """
    try:
        metadata = json.loads(Path(metadata_path).read_text(encoding="utf-8"))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        raise BundleVerificationError(f"installer pack compatibility unreadable: {exc}") from exc
    problems = placeholder_problems(metadata)
    if problems:
        raise BundleVerificationError(
            "installer pack-compatibility.json is the dev placeholder:\n  - " + "\n  - ".join(problems)
        )
    return [
        f"installer pack-compatibility.json is manifest-derived "
        f"(pack={metadata.get('pack_version')}, sha={str(metadata.get('manifest_sha256'))[:12]}...)"
    ]


def run_sidecar_smoke(sidecar: Path, wav: Path, target: str) -> list[str]:
    """b. Frozen-sidecar self-check in an install-like layout. Hard gate.

    Tauri strips the ``-<triple>`` suffix from externalBin when installing, so
    we stage ``ffmpeg-<triple>.exe`` as plain ``ffmpeg.exe`` next to the
    sidecar before invoking ``--self-check``. That exercises the exact lookup
    path the shipped app uses; PATH fallback is impossible in a frozen build
    and the self-check also asserts the resolved ffmpeg is exe-adjacent.
    """
    if not sidecar.is_file():
        raise BundleVerificationError(f"sidecar not found: {sidecar} (cannot run frozen smoke test)")
    if not wav.is_file():
        raise BundleVerificationError(f"decoding fixture not found: {wav}")

    fetched = REPO_ROOT / "src-tauri" / "bin" / f"ffmpeg-{target}.exe"
    if not fetched.is_file():
        raise BundleVerificationError(f"fetched ffmpeg not found: {fetched} (fetch step must run first)")

    with tempfile.TemporaryDirectory(prefix="lausu-sidecar-smoke-") as tmp:
        stage = Path(tmp)
        staged_sidecar = stage / sidecar.name
        staged_ffmpeg = stage / "ffmpeg.exe"
        shutil.copy2(sidecar, staged_sidecar)
        shutil.copy2(fetched, staged_ffmpeg)
        # Strip every credential/token from the child env; the self-check
        # needs neither network nor secrets, only the staged ffmpeg + WAV.
        env = {
            k: v
            for k, v in os.environ.items()
            if k.upper() not in {"GITHUB_TOKEN", "GH_TOKEN", "LAUSU_FFMPEG", "LAUSU_FFPROBE"}
        }
        proc = subprocess.run(
            [str(staged_sidecar), "--self-check", str(wav.resolve())],
            capture_output=True,
            text=True,
            timeout=300,
            env=env,
            cwd=str(stage),
            check=False,
        )
        output = (proc.stdout or "") + "\n" + (proc.stderr or "")
        print(output, flush=True)
        if proc.returncode != 0:
            raise BundleVerificationError(
                f"frozen-sidecar --self-check exited {proc.returncode} (expected 0):\n{output}"
            )
        for marker in (
            "SELFCHECK: PASS frozen-build",
            "SELFCHECK: PASS no-path-fallback",
            "SELFCHECK: PASS bundled-ffmpeg",
            "SELFCHECK: PASS decode-samples=16000",
            "SELFCHECK: PASS rnnoise-active",
            NO_DEV_MODEL_MARKER,
        ):
            if marker not in output:
                raise BundleVerificationError(f"frozen-sidecar self-check missing marker {marker!r}")
    return [
        "frozen sidecar resolved ffmpeg next to itself (no PATH fallback)",
        "decoded test_440hz_1s_16k.wav to 16,000 samples",
        "RNNoise active (no GTCRN fallback)",
    ]


def gpl_dll_table(paths: list[Path]) -> list[tuple[str, str, int]]:
    """c. Scan sidecar/worker onefiles + loose DLLs for GPL ffmpeg tokens.

    Chunked (1 MB) scan with a bounded carry so a 200 MB onefile never has to
    be held in memory. GPL token names are short (< 32 bytes), so a 64-byte
    carry is enough to catch a hit straddling a chunk boundary.
    """
    rows: dict[str, tuple[str, int]] = {}
    for path in paths:
        if not path.is_file() or path.suffix.lower() not in {".dll", ".exe"}:
            continue
        carry = b""
        with path.open("rb") as fh:
            while True:
                chunk = fh.read(1024 * 1024)
                if not chunk:
                    break
                buf = carry + chunk
                carry_len = len(carry)
                text = (carry + chunk).decode("latin-1", "replace")
                for match in _GPL_RE.finditer(text):
                    if match.end() <= carry_len:
                        continue  # already counted in the previous chunk
                    token = match.group(0).lower()
                    prev = rows.get(token, (str(path), 0))
                    rows[token] = (prev[0], prev[1] + 1)
                carry = buf[-64:]
    return [(token, where, count) for token, (where, count) in sorted(rows.items())]


def pinned_onefile_tempdir_spec(script: Path | None = None) -> str | None:
    """Read the sidecar's pinned Nuitka onefile spec from its freeze script."""
    path = script or FREEZE_SCRIPT
    if not path.is_file():
        return None
    match = ONEFILE_SPEC_RE.search(path.read_text(encoding="utf-8"))
    return match.group(1) if match else None


def freeze_product_name(script: Path | None = None) -> str | None:
    """Read the sidecar's --product-name from its freeze script."""
    path = script or FREEZE_SCRIPT
    if not path.is_file():
        return None
    match = PRODUCT_NAME_RE.search(path.read_text(encoding="utf-8"))
    return match.group(1) if match else None


def expand_onefile_cache_spec(spec: str, cache_dir: str, product: str | None = None) -> Path | None:
    """Expand the pinned spec's cache/product tokens.

    A spec with {PID}/{TIME}/{PROGRAM} names a throwaway dir that Nuitka
    deletes on exit; it cannot be inspected afterwards, so refuse to guess.
    """
    if any(token in spec for token in ("{PID}", "{TIME}", "{PROGRAM}")):
        return None
    prefix = "{CACHE_DIR}"
    if not spec.startswith(prefix) or not cache_dir:
        return None
    suffix = spec[len(prefix) :].lstrip("/\\")
    if "{PRODUCT}" in suffix:
        if not product:
            return None
        suffix = suffix.replace("{PRODUCT}", product)
    return Path(cache_dir) / suffix


def onefile_extraction_dir(
    explicit: str | None = None,
    script: Path | None = None,
) -> Path | None:
    """Resolve the extraction dir left on disk after the frozen self-check."""
    if explicit:
        return Path(explicit).expanduser()
    spec = pinned_onefile_tempdir_spec(script)
    if spec is None:
        return None
    if os.name == "nt":
        cache = os.environ.get("LOCALAPPDATA", "")
    elif sys.platform == "darwin":
        cache = str(Path.home() / "Library" / "Caches")
    else:
        cache = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    product = freeze_product_name(script)
    if "{VERSION}" in spec:
        root = expand_onefile_cache_spec(spec.split("/{VERSION}/")[0], cache, product)
        if root is None or not root.is_dir():
            return None
        # Version dirs are zero-padded BUILD_STAMPs (YYYY.MM.DD.HHMM), so name
        # order is chronological; mtime ties leave readdir order arbitrary.
        candidates = sorted(
            (p for p in root.glob("*/onefile-tmp") if p.is_dir()),
            key=lambda p: p.parent.name,
        )
        return candidates[-1] if candidates else None
    return expand_onefile_cache_spec(spec, cache, product)


def worker_onefile_extraction_dir(explicit: str | None = None) -> Path | None:
    """Resolve the worker onefile extraction dir (LausuWorker product)."""
    return onefile_extraction_dir(explicit, WORKER_FREEZE_SCRIPT)


def extraction_dll_scan(root: Path) -> tuple[list[ExtractionHit], list[ExtractionHit]]:
    """Recursive name scan: GPL-name hits + retired media DLL inventory."""
    gpl: list[ExtractionHit] = []
    legacy_media: list[ExtractionHit] = []
    if not root.is_dir():
        return gpl, legacy_media
    for path in sorted(root.rglob("*"), key=lambda p: str(p).lower()):
        try:
            if not path.is_file() or path.suffix.lower() != ".dll":
                continue
        except OSError:
            continue
        name = path.name.lower()
        for pattern in GPL_DLL_GLOBS:
            if fnmatch.fnmatchcase(name, pattern):
                gpl.append(ExtractionHit(path, pattern))
                break
        rel = path.relative_to(root)
        if any(_LEGACY_MEDIA_DIR_RE.fullmatch(part) for part in rel.parts[:-1]):
            legacy_media.append(ExtractionHit(path, LEGACY_MEDIA_DIR))
    return gpl, legacy_media


def gpl_gate(
    sidecar: Path,
    target: str,
    enforce: str,
    extraction_dir: Path | None = None,
    worker_extraction_dir: Path | None = None,
) -> list[str]:
    """Name scan of the onefile payload is authoritative; byte scan is not."""
    worker = REPO_ROOT / "src-tauri" / "bin" / f"lausu-worker-{target}.exe"
    loose = _find_files(_bundle_roots(target), lambda p: p.suffix.lower() == ".dll")
    rows = gpl_dll_table([sidecar, worker, *loose])
    if extraction_dir is None:
        raise BundleVerificationError(
            "onefile extraction dir could not be determined; pass --onefile-extract-dir "
            f"or set {ONEFILE_EXTRACT_DIR_ENV} to the pinned cached extraction dir"
        )
    gpl_hits, legacy_hits = extraction_dll_scan(extraction_dir)
    worker_hits: list[ExtractionHit] = []
    worker_dir = worker_extraction_dir
    if worker_dir is not None and worker_dir.is_dir():
        worker_hits, _ = extraction_dll_scan(worker_dir)
    gpl_hits += worker_hits
    enforce_on = enforce.strip() == "1"
    has_files = extraction_dir.is_dir() and any(path.is_file() for path in extraction_dir.rglob("*"))
    reason = ""
    if not has_files:
        reason = (
            f"onefile extraction dir has nothing to scan: {extraction_dir}"
            if extraction_dir.is_dir()
            else f"onefile extraction dir does not exist: {extraction_dir}"
        )
        if enforce_on:
            raise BundleVerificationError(reason)
    lines = [
        "### GPL DLL scan",
        "",
        "exe string scan (blind to compressed onefile payloads)",
        "",
    ]
    if rows:
        lines += [
            "| token | first seen | occurrences |",
            "| --- | --- | ---: |",
        ]
        lines += [f"| `{token}` | `{where}` | {count} |" for token, where, count in rows]
    else:
        lines.append("No libx264*/libx265*/avcodec* strings found in exe bytes.")
    lines += [
        "",
        f"onefile extraction-dir name scan (authoritative; root: {extraction_dir})",
        "",
    ]
    if gpl_hits:
        lines += ["| DLL | matched |", "| --- | --- |"]
        lines += [f"| `{hit.path.name}` | `{hit.reason}` |" for hit in gpl_hits]
    else:
        lines.append("No GPL-named DLLs found in the extraction dir.")
    lines += ["", "DLLs from the retired media runtime (inventory)", ""]
    if legacy_hits:
        lines += ["| DLL |", "| --- |"]
        lines += [f"| `{hit.path}` |" for hit in legacy_hits]
    else:
        lines.append("No DLLs from the retired media runtime.")
    lines += [
        "",
        f"worker onefile extraction-dir name scan (root: {worker_dir})",
        "",
    ]
    if worker_dir is not None and worker_dir.is_dir():
        if worker_hits:
            lines += ["| DLL | matched |", "| --- | --- |"]
            lines += [f"| `{hit.path.name}` | `{hit.reason}` |" for hit in worker_hits]
        else:
            lines.append("No GPL-named DLLs found in the worker extraction dir.")
    else:
        lines.append("Worker extraction dir not available; worker onefile is byte-scanned only.")
    lines.append("")
    sightings = bool(rows or gpl_hits)
    if not has_files:
        lines.append(f"::warning::{reason}; extraction scan is INCONCLUSIVE, not clean.")
    if enforce_on and sightings:
        lines.append("::error::ENFORCE_NO_GPL_DLLS=1 and GPL-licensed DLLs were found.")
        print("\n".join(lines), flush=True)
        raise BundleVerificationError("GPL DLLs found while ENFORCE_NO_GPL_DLLS=1")
    if sightings:
        lines.append(
            "::warning::GPL-licensed DLLs present (legacy media runtime); "
            "ENFORCE_NO_GPL_DLLS=0 so this is informational."
        )
    elif has_files:
        lines.append("ENFORCE_NO_GPL_DLLS check: clean.")
    print("\n".join(lines), flush=True)
    return [
        f"GPL DLL scan: {len(rows)} exe-string token(s), {len(gpl_hits)} "
        f"extraction-name hit(s) ({len(worker_hits)} in worker), "
        f"{len(legacy_hits)} retired-media DLL(s), enforce={enforce!r}"
    ]


def write_summary(
    summary: Path, target: str, nsis: Path | None, msi: Path | None, sidecar: Path, wav: Path, passed: list[str]
) -> None:
    """d. Sizes into GITHUB_STEP_SUMMARY (append, never overwrite)."""

    def size(p: Path | None) -> str:
        if p is None or not p.is_file():
            return "n/a"
        return f"{p.stat().st_size / (1024 * 1024):.2f} MB"

    worker = REPO_ROOT / "src-tauri" / "bin" / f"lausu-worker-{target}.exe"
    ffmpeg = REPO_ROOT / "src-tauri" / "bin" / f"ffmpeg-{target}.exe"
    if worker.is_file() and is_stub_worker(worker):
        worker_label = f"worker build stub (NOT shipped in slim pack) ({size(worker)})"
    elif worker.is_file():
        worker_label = f"real worker exe (NOT shipped in slim pack) ({size(worker)})"
    else:
        worker_label = "worker exe: not present / not in slim bundle"
    lines = [
        "## Windows bundle verification gate",
        "",
        "| artifact | size |",
        "| --- | ---: |",
        f"| NSIS installer | {size(nsis)} |",
        f"| MSI installer | {size(msi)} |",
        f"| frozen sidecar | {size(sidecar)} |",
        f"| {worker_label} | — |",
        f"| ffmpeg exe | {size(ffmpeg)} |",
        "",
        "### Hard checks passed",
        "",
    ]
    lines += [f"- {item}" for item in passed]
    with summary.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"Wrote size summary to {summary}", flush=True)


def self_test() -> int:
    """Pure, network-free checks of the gate's own logic (runnable locally)."""
    rows = gpl_dll_table([])
    assert rows == [], rows
    assert len(GPL_PATTERNS) == 3
    assert NOTICES_CONFIG_ENTRY.startswith("../")
    assert FFMPEG_EXE.startswith("ffmpeg-") and not FFPROBE_EXE.startswith("ffmpeg-")
    # Synthetic binary with a GPL token must be detected.
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "fake.dll"
        p.write_bytes(b"avcodec-61.dll")
        rows = gpl_dll_table([p])
        assert any(token == "avcodec" for token, _, _ in rows), rows
    spec = pinned_onefile_tempdir_spec() or ""
    assert spec == "{CACHE_DIR}/{PRODUCT}/{VERSION}/onefile-tmp", spec
    assert expand_onefile_cache_spec(spec.split("/{VERSION}/")[0], "/cache", "LausuSidecar") == Path(
        "/cache/LausuSidecar"
    )
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "onefile-tmp"
        legacy_dir = root / LEGACY_MEDIA_DIR
        legacy_dir.mkdir(parents=True)
        (root / "avcodec-62-xxxx.dll").write_bytes(b"")
        (root / "libx264-165-xxxx.dll").write_bytes(b"")
        (legacy_dir / "avutil-59.dll").write_bytes(b"")
        gpl_hits, legacy_hits = extraction_dll_scan(root)
        assert {hit.path.name for hit in gpl_hits} == {"avcodec-62-xxxx.dll", "libx264-165-xxxx.dll"}, gpl_hits
        assert {hit.path.name for hit in legacy_hits} == {"avutil-59.dll"}, legacy_hits
        # Worker onefile has its own product/extraction dir; the same name
        # scan must catch a GPL DLL there (byte scan alone is blind).
        assert freeze_product_name(WORKER_FREEZE_SCRIPT) == "LausuWorker"
        worker_root = Path(tmp) / "worker-onefile-tmp"
        worker_root.mkdir()
        (worker_root / "libx265-7e74-xxxx.dll").write_bytes(b"")
        worker_hits, _ = extraction_dll_scan(worker_root)
        assert {hit.path.name for hit in worker_hits} == {"libx265-7e74-xxxx.dll"}, worker_hits
    required = transcribe_cpp_required_files()
    assert {"transcribe.dll", "ggml.dll", "ggml-base.dll", "ggml-vulkan.dll", "contract.json"} <= set(required)
    assert all(name.lower().startswith("ggml-cpu-") for name in required if name.startswith("ggml-cpu-"))
    with tempfile.TemporaryDirectory() as tmp:
        native = Path(tmp) / "resources" / "transcribe-cpp"
        native.mkdir(parents=True)
        for name in required:
            (native / name).write_bytes(b"")
        check_transcribe_cpp_bundle(DEFAULT_TARGET, [Path(tmp)])
        (native / "avcodec-62-xxxx.dll").write_bytes(b"")
        try:
            check_transcribe_cpp_bundle(DEFAULT_TARGET, [Path(tmp)])
        except BundleVerificationError as exc:
            assert "GPL-named DLLs" in str(exc)
        else:
            raise AssertionError("a GPL-named DLL in the native bundle must fail the hard gate")
        (native / "avcodec-62-xxxx.dll").unlink()
        # A generator stub left beside a complete bundle must also fail.
        (native / "STUB.txt").write_bytes(TRANSCRIBE_STUB_MARKER)
        try:
            check_transcribe_cpp_bundle(DEFAULT_TARGET, [Path(tmp)])
        except BundleVerificationError as exc:
            assert "stub marker" in str(exc)
        else:
            raise AssertionError("a stub placeholder must never pass the hard gate")
        (native / "STUB.txt").unlink()
        (native / "contract.json").unlink()
        try:
            check_transcribe_cpp_bundle(DEFAULT_TARGET, [Path(tmp)])
        except BundleVerificationError as exc:
            assert "not staged" in str(exc)
        else:
            raise AssertionError("an incomplete native bundle must fail the hard gate")
    with tempfile.TemporaryDirectory() as tmp:
        assert extraction_dll_scan(Path(tmp)) == ([], [])
        # An empty/missing extraction dir is never reported as "clean".
        try:
            gpl_gate(Path(tmp) / "sidecar.exe", DEFAULT_TARGET, "1", Path(tmp))
        except BundleVerificationError:
            pass
        else:
            raise AssertionError("empty extraction dir must fail under ENFORCE=1")
    from scripts.build.write_pack_compatibility import build_metadata

    fake_manifest = {
        "version": "9",
        "sha256": "0" * 64,
        "files": [
            {"name": "lausu-worker-x86_64-pc-windows-msvc.exe", "sha256": "0" * 64, "size": 1},
            {"name": "translation/vulkan/llama-server.exe", "sha256": "0" * 64, "size": 1},
        ],
        "min_proto_version": 1,
        "components": {
            "worker": {
                "version": "1.0.0",
                "files": ["lausu-worker-x86_64-pc-windows-msvc.exe"],
            },
            "translation": {"version": "b12521", "files": ["translation/vulkan/llama-server.exe"]},
        },
        "app_compatibility": {"min_app_version": "1.0.0"},
        "worker_protocol_version": 1,
        "contract_version": 1,
    }
    raw = json.dumps(fake_manifest).encode("utf-8")
    metadata = build_metadata(raw, "1.0.0")
    assert compare_manifest_to_metadata(raw, metadata) == []
    assert placeholder_problems(metadata) == [], "a manifest-derived copy is never a placeholder"
    metadata["pack_version"] = "8"
    assert compare_manifest_to_metadata(raw, metadata), "a pack-version drift must fail the gate"

    # PLACEHOLDER GATE: the checked-in dev placeholder must be rejected on its
    # own, and must not slip through even against a manifest that agrees with
    # it (empty manifest_sha256 can never equal a real manifest's digest).
    placeholder = json.loads(
        (REPO_ROOT / "src-tauri" / "resources" / "pack-compatibility.json").read_text(encoding="utf-8")
    )
    assert placeholder_problems(placeholder), (
        "the committed src-tauri/resources/pack-compatibility.json must still read as the "
        "dev placeholder; if it became a derived copy this self-test lost its control case"
    )
    with tempfile.TemporaryDirectory() as tmp:
        meta_path = Path(tmp) / "pack-compatibility.json"
        meta_path.write_text(json.dumps(placeholder), encoding="utf-8")
        manifest_path = Path(tmp) / "pack-manifest.json"
        manifest_path.write_bytes(raw)
        try:
            check_pack_compatibility_not_placeholder(meta_path)
        except BundleVerificationError as exc:
            assert "placeholder" in str(exc)
        else:
            raise AssertionError("the dev placeholder must fail the standalone placeholder gate")
        try:
            check_pack_compatibility_bundle(manifest_path, meta_path)
        except BundleVerificationError as exc:
            assert "placeholder" in str(exc) or "manifest_sha256" in str(exc)
        else:
            raise AssertionError("the dev placeholder must fail the manifest-compare gate")
        # The derived copy passes both gates (fresh build: ``metadata`` above
        # was mutated on purpose to prove drift is caught).
        derived = build_metadata(raw, "1.0.0")
        meta_path.write_text(json.dumps(derived), encoding="utf-8")
        assert check_pack_compatibility_not_placeholder(meta_path)
        assert check_pack_compatibility_bundle(manifest_path, meta_path), "a derived copy must pass both gates"
        # STAGED RESOURCE: the copy that actually reaches the installer must
        # match the derived source; a stale placeholder must fail here.
        staged_path = Path(tmp) / "resources" / "pack-compatibility.json"
        staged_path.parent.mkdir(parents=True, exist_ok=True)
        staged_path.write_bytes(meta_path.read_bytes())
        assert check_staged_pack_compatibility(staged_path, meta_path)
        staged_path.write_text(json.dumps(placeholder), encoding="utf-8")
        try:
            check_staged_pack_compatibility(staged_path, meta_path)
        except BundleVerificationError as exc:
            assert "placeholder" in str(exc)
        else:
            raise AssertionError("a staged placeholder must fail the bundle gate")
        staged_path.write_text(json.dumps(derived) + " ", encoding="utf-8")
        try:
            check_staged_pack_compatibility(staged_path, meta_path)
        except BundleVerificationError as exc:
            assert "differs" in str(exc)
        else:
            raise AssertionError("a staged copy that differs from the derived file must fail")
    with tempfile.TemporaryDirectory() as tmp:
        stub = Path(tmp) / "stub.exe"
        stub.write_bytes(b"STUB: not a real sidecar (worker)")
        assert is_stub_worker(stub)
        real = Path(tmp) / "real.exe"
        real.write_bytes(b"MZ" + b"\0" * (1024 * 1024))
        assert not is_stub_worker(real)
    print("verify_windows_bundle.py self-test: PASS", flush=True)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", default=DEFAULT_TARGET)
    parser.add_argument("--sidecar", type=Path)
    parser.add_argument("--wav", type=Path, default=REPO_ROOT / "tests/fixtures/test_440hz_1s_16k.wav")
    parser.add_argument("--nsis", type=Path)
    parser.add_argument("--msi", type=Path)
    parser.add_argument("--summary", type=Path)
    parser.add_argument("--pack-manifest", type=Path, help="Published pack-manifest.json (compatibility authority)")
    parser.add_argument(
        "--require-pack-compatibility",
        type=Path,
        default=None,
        help=(
            "Installer pack-compatibility.json that must NOT be the dev "
            "placeholder. Independent of --pack-manifest/--pack-compatibility: "
            "the build workflow passes this for every release build."
        ),
    )
    parser.add_argument(
        "--pack-compatibility",
        type=Path,
        help="Installer resource pack-compatibility.json (derived copy)",
    )
    parser.add_argument(
        "--staged-pack-compatibility",
        type=Path,
        action="append",
        default=[],
        help=(
            "Staged bundle resource to verify byte-for-byte against the "
            "derived copy. Repeat for every staging root the workflow uses."
        ),
    )
    parser.add_argument(
        "--enforce-no-gpl-dlls",
        default=os.environ.get("ENFORCE_NO_GPL_DLLS", "0"),
        help="0 (default): warn only. 1: fail on libx264*/libx265*/avcodec*.",
    )
    parser.add_argument(
        "--onefile-extract-dir",
        default=os.environ.get(ONEFILE_EXTRACT_DIR_ENV),
        help=(
            f"Override the Nuitka onefile extraction dir (env: {ONEFILE_EXTRACT_DIR_ENV}). "
            "Default: derive from the pinned --onefile-tempdir-spec."
        ),
    )
    parser.add_argument(
        "--worker-onefile-extract-dir",
        default=os.environ.get(WORKER_ONEFILE_EXTRACT_DIR_ENV),
        help=(
            f"Override the worker onefile extraction dir (env: {WORKER_ONEFILE_EXTRACT_DIR_ENV}). "
            "Default: derive from the worker freeze script's pinned tempdir spec."
        ),
    )
    parser.add_argument("--self-test", action="store_true", help="run pure logic checks only")
    args = parser.parse_args(argv)

    if args.self_test:
        return self_test()

    passed: list[str] = []
    failed: list[str] = []

    def collect(label: str, fn) -> None:
        try:
            result = fn()
        except Exception as exc:
            detail = f"{label}: {exc}"
            failed.append(detail)
            print(f"::error::Windows bundle verification FAILED: {detail}", flush=True)
        else:
            passed.extend(result or [])

    collect("bundle contents", lambda: check_bundle_contents(args.target))
    collect("transcribe.cpp native bundle", lambda: check_transcribe_cpp_bundle(args.target))
    if bool(args.pack_manifest) != bool(args.pack_compatibility):
        failed.append("pack compatibility: supply both --pack-manifest and --pack-compatibility, or neither")
        print(
            "::error::Windows bundle verification FAILED: pack compatibility needs both inputs",
            flush=True,
        )
    elif args.pack_manifest is not None and args.pack_compatibility is not None:
        collect(
            "pack compatibility",
            lambda: check_pack_compatibility_bundle(args.pack_manifest, args.pack_compatibility),
        )
    source_metadata = args.pack_compatibility or args.require_pack_compatibility
    if args.require_pack_compatibility is not None:
        # Fail-closed placeholder gate: the committed resource is a dev
        # placeholder until the workflow derives it from the published pack.
        collect(
            "pack compatibility placeholder",
            lambda: check_pack_compatibility_not_placeholder(args.require_pack_compatibility),
        )
    for staged in args.staged_pack_compatibility:
        if source_metadata is None:
            failed.append("staged pack compatibility needs --pack-compatibility or --require-pack-compatibility")
            continue
        collect(
            f"staged pack compatibility ({staged})",
            lambda staged=staged: check_staged_pack_compatibility(staged, source_metadata),
        )
    if args.sidecar is not None:
        collect("frozen self-check", lambda: run_sidecar_smoke(args.sidecar, args.wav, args.target))
    else:
        print("verify_windows_bundle.py: no --sidecar supplied; frozen smoke SKIPPED", flush=True)
    sidecar = args.sidecar or (REPO_ROOT / "src-tauri" / "bin" / f"python-sidecar-{args.target}.exe")
    extraction_dir = onefile_extraction_dir(args.onefile_extract_dir)
    source = "explicit override" if args.onefile_extract_dir else "pinned spec (Nuitka cached mode)"
    print(
        f"onefile extraction dir: {extraction_dir} (from {source}; "
        "left in place — this script does not create or delete it)",
        flush=True,
    )
    collect(
        "GPL DLL scan",
        lambda: gpl_gate(
            sidecar,
            args.target,
            args.enforce_no_gpl_dlls,
            extraction_dir,
            worker_onefile_extraction_dir(args.worker_onefile_extract_dir),
        ),
    )
    if args.summary is not None:
        collect(
            "size summary",
            lambda: write_summary(args.summary, args.target, args.nsis, args.msi, sidecar, args.wav, passed),
        )

    if failed:
        print(
            "Windows bundle verification FAILED CHECKS: " + " | ".join(failed),
            flush=True,
        )
        return 1
    print("Windows bundle verification gate: PASS", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
