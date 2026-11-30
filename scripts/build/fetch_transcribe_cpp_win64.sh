#!/usr/bin/env bash
# Fetch and verify the pinned transcribe.cpp Windows x86_64 native bundle.
# The archive contains DLLs only (NO CLI executable); they ship as bundle
# resources, beside the sidecar under resources/transcribe-cpp.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
MANIFEST="$ROOT/scripts/transcribe-cpp-win64.json"
ARCHIVE_SOURCE=""
INSTALL_DIR_OVERRIDE=""

# Optional offline seams for the local harness. Both keep the size + SHA-256
# gates: a fake archive must still match the manifest it came with.
while [ $# -gt 0 ]; do
  case "$1" in
    --manifest) MANIFEST="$2"; shift 2 ;;
    --archive) ARCHIVE_SOURCE="$2"; shift 2 ;;
    --install-dir) INSTALL_DIR_OVERRIDE="$2"; shift 2 ;;
    *) echo "usage: $0 [--manifest PATH] [--archive PATH] [--install-dir PATH]" >&2; exit 2 ;;
  esac
done

read_field() {
  python -c 'import json,sys; d=json.load(open(sys.argv[1],encoding="utf-8")); print(d[sys.argv[2]])' "$MANIFEST" "$1"
}

ASSET="$(read_field asset_name)"
URL="$(read_field download_url)"
EXPECTED_SHA="$(read_field sha256)"
EXPECTED_SIZE="$(read_field archive_size_bytes)"
INSTALL_DIR="$ROOT/$(read_field install_dir)"
if [ -n "$INSTALL_DIR_OVERRIDE" ]; then INSTALL_DIR="$INSTALL_DIR_OVERRIDE"; fi

case "$ASSET" in
  *cpu-vulkan.tar.gz) ;;
  *) echo "Unexpected runner asset name: $ASSET" >&2; exit 1 ;;
esac

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
ARCHIVE="$WORK/$ASSET"

if [ -n "$ARCHIVE_SOURCE" ]; then
  echo "Using offline archive source: $ARCHIVE_SOURCE"
  cp "$ARCHIVE_SOURCE" "$ARCHIVE"
else
  echo "Fetching $ASSET ..."
  curl -fsSL --retry 3 -o "$ARCHIVE" "$URL"
fi

ACTUAL_SIZE="$(python -c 'import os,sys; print(os.path.getsize(sys.argv[1]))' "$ARCHIVE")"
if [ "$ACTUAL_SIZE" != "$EXPECTED_SIZE" ]; then
  echo "Size mismatch: expected $EXPECTED_SIZE, got $ACTUAL_SIZE" >&2
  exit 1
fi
ACTUAL_SHA="$(python -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$ARCHIVE")"
if [ "$ACTUAL_SHA" != "$EXPECTED_SHA" ]; then
  echo "SHA-256 mismatch: expected $EXPECTED_SHA, got $ACTUAL_SHA" >&2
  exit 1
fi

tar -xzf "$ARCHIVE" -C "$WORK"
mkdir -p "$INSTALL_DIR"
# Staging is a separate helper so the no-placeholder contract is testable
# offline. It removes the checked-in STUB.txt after a REAL download and
# refuses a bundle that still carries the do-not-release marker.
python scripts/build/install_transcribe_bundle.py "$MANIFEST" "$WORK" "$INSTALL_DIR"

echo "transcribe.cpp native bundle installed into $INSTALL_DIR"
