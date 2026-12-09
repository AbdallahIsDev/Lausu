# Packaging and runtime-pack architecture (evidence map, read-only)

Read-only audit, 2026-11-27. Everything below is from code, build config, workflow files,
local build outputs, GitHub REST metadata (read-only) and logs. `VERIFIED` means the
artifact was read or measured here; `UNVERIFIED` means the evidence was not available.
No build, download, install, repo edit outside this file, or process kill was performed.
Owner recollections and reviewer hypotheses are treated as unverified until proven.

## Plain English first

The split is real in source and CI config, but it is only half-wired:

* The Windows installer built by CI is the **slim** one. It carries the Rust host, the
  Python sidecar, ffmpeg, the native speech DLLs, the hotkey listener, notices and tray
  icons. It does **not** carry the worker (`src-tauri/tauri.windows-x86_64-slim.conf.json:48-57`,
  `.github/workflows/tauri-windows-build.yml:594,923-951`). VERIFIED.
* The "runtime pack" published by the other workflow is **a zip containing one file:
  the frozen worker exe** (`.github/workflows/runtime-pack-publish.yml:309-327`). It does
  **not** contain the speech DLLs, ffmpeg, or GGUF weights. VERIFIED.
* A downloader exists and runs on every launch, but **no pack manifest or pack zip has
  ever been published on GitHub**. Both manifest URLs 404 today. The app logs
  `no pack manifest published yet, nothing to download`. VERIFIED (GitHub REST +
  `%APPDATA%\lausu\logs\lausu.log`).
* Therefore a normal user **cannot obtain the pack today**, and a machine that has only
  the slim installer has no usable local ASR: the worker reports
  `The speech runtime is not installed. Reinstall the app or contact support.`
  (`voice_typer/worker/asr_runner/runner.py:171`). VERIFIED in live logs.
* That message is **fully explained by the missing runtime directory**, not by a bad
  model or a broken decoder: with a scratch pack root pointing at the already-present
  real DLLs, Parakeet loaded and decoded 12 s of real audio in 1.85 s on CPU, and a
  source-app dictation produced bubble show → recording → stop → transcribe → bubble
  hide. VERIFIED in this session (scratch evidence:
  `C:\Users\11\AppData\Local\Temp\opencode\r8-s1-scratch\`).
* Full hardware-hotkey → on-screen bubble → paste with LOCAL provider remains
  **UNVERIFIED**: OS key injection is barred by the worker rules, the scratch take was
  near-silent (no text to paste), and no Tauri host window was driven.

## What ships where (diagram-like table)

| Product | Where built | What is inside | Evidence |
| --- | --- | --- | --- |
| Slim NSIS installer (`Lausu-Windows-Installer`) | `tauri-windows-build` → `cargo tauri build --config tauri.windows-x86_64-slim.conf.json` (`.github/workflows/tauri-windows-build.yml:834-846`) | Rust host + WebView assets; `python-sidecar-*.exe` and `ffmpeg.exe` as `externalBin`; `resources/transcribe-cpp/` (13 DLLs + `contract.json`), `windows-key-listener.exe`, `THIRD_PARTY_NOTICES.md`, `icons/tray/` as resources. **No worker.** | VERIFIED config `:48-57`; gate `:923-951` |
| MSI installer (`Lausu-Windows-MSI`) | same `cargo tauri build` | same payload as NSIS, different container | VERIFIED workflow `:1088-1093` |
| Intermediate sidecar artifact (`windows-sidecar-exe`) | `build-sidecar-exe` Nuitka freeze | onefile Python sidecar containing `voice_typer`, `websockets`, `Crypto`, yt-dlp, package data (`*.onnx`, JSON), numpy/scipy/ORT transitive deps | VERIFIED `.github/workflows/tauri-windows-build.yml:286-329`; `scripts/build/build_sidecar_windows.sh:154-164` |
| Intermediate worker artifact (`windows-worker-exe`) | `build-worker-exe` Nuitka freeze | onefile Python worker: `voice_typer`, `onnxruntime`, `websockets`, numpy/scipy, package data. **No native speech DLLs, no ffmpeg, no GGUF weights.** | VERIFIED `.github/workflows/tauri-windows-build.yml:526-562`; `scripts/build/build_worker_windows.sh:200-252` |
| Runtime-pack zip (`lausu-runtime-pack-<n>-<triple>.zip`) | `runtime-pack-publish` | the worker exe only (one `zipfile.write`) | VERIFIED `.github/workflows/runtime-pack-publish.yml:309-327` |
| Downloader alias (`pack-<n>.zip`) | `publish` job | byte-identical copy of the primary triple's zip | VERIFIED `runtime-pack-publish.yml:377-379` |
| `pack-manifest.json` | `publish` job | `{version, sha256 of ARCHIVE, files:[{name,sha256,size}], min_proto_version}` | VERIFIED `scripts/release/build_pack_manifest.py:96-127`, `voice_typer/server/service/offline_pack/core.py:27-34` |
| Full-offline installer | `scripts/build/build_full_offline_installer_windows.sh` + `scripts/windows/full-offline-installer.nsi` | slim installer + pack zip, intended to write `pack_bundled: true` | Scripts VERIFIED; **not invoked by any workflow** (grep of `.github/workflows/`). UNVERIFIED as a shipped artifact. |
| Translation runtime (`llama-server.exe` + ggml DLLs) | no workflow stages it | installed into `%APPDATA%\lausu\translation`; app resolves writable app-data dir last | VERIFIED `voice_typer/server/translation/paths.py:92-106,123-127`; present on this machine (%APPDATA% listing). NOT in installer config. |

### Measured sizes

`MEASURED` = read from the local filesystem; `CI METADATA` = GitHub REST artifact zip
size of run `45024128135` (latest completed `Build Windows`, 2026-11-22, head
`9c099320`), **not** the uncompressed payload. `ESTIMATED` = inferred from freeze flags.

| Artifact / file | Size | Label |
| --- | ---: | --- |
| CI `Lausu-Windows-MSI` artifact zip | 185,345,958 B / 176.76 MiB | CI METADATA |
| CI `Lausu-Windows-Installer` artifact zip | 171,607,767 B / 163.66 MiB | CI METADATA |
| CI `Lausu-Windows-Sidecar-Binaries` artifact zip | 124,534,220 B / 118.77 MiB | CI METADATA |
| CI `windows-sidecar-exe` artifact zip | 124,442,947 B / 118.68 MiB | CI METADATA |
| CI `windows-worker-exe` artifact zip | 123,540,191 B / 117.82 MiB | CI METADATA |
| `ffmpeg-x86_64-pc-windows-msvc.exe` in `src-tauri/bin` | 134,459,904 B / 128.23 MiB | MEASURED |
| `onefile-tmp/slim-check.exe` (old local extraction) | 175.50 MiB | MEASURED, stale local artifact |
| `onefile-tmp/python-sidecar-*.exe` (old local extraction) | 144.19 MiB | MEASURED, stale local artifact |
| `%APPDATA%\lausu\translation\ggml-vulkan.dll` | 41.10 MiB | MEASURED |
| `onefile-tmp\numpy.libs\libopenblas…dll` | 36.40 MiB | MEASURED |
| `onefile-tmp\onnxruntime\capi\onnxruntime_pybind11_state.pyd` | 17.88 MiB | MEASURED |
| `onefile-tmp\voice_typer\server\dpdfnet2.onnx` | 9.71 MiB | MEASURED |
| `src-tauri\resources\transcribe-cpp\STUB.txt` | 134 B | MEASURED, placeholder |
| `src-tauri\bin\lausu-worker-x86_64-pc-windows-msvc.exe` | 63 B | MEASURED, placeholder |

Top-30 local file scan (largest 30 under `src-tauri/{bin,resources}`,
`%LOCALAPPDATA%\lausu\onefile-tmp`, `%APPDATA%\lausu\translation`) is dominated by:
`slim-check.exe` 175.50, sidecar 144.19, ffmpeg 128.23, translation ggml-vulkan 41.10,
three OpenBLAS DLLs 36.40/19.55/19.32/19.32, stale media codec DLLs 18.37/18.32/12.16/
11.98, ORT pybind 17.88, ORT dll 17.26, llama-connect 10.94, llama-server-impl 10.00,
DPDFNet 9.71, cryptography `_rust.pyd` 9.48, `hf_xet.pyd` 9.06, llama-common 8.22,
more stale codec DLLs 7.32/5.62, tokenizers 7.21, python312.dll 6.61, highspy 6.40,
two probe exes 6.35/6.27, libcrypto 5.66, python311.dll 5.58 MiB. All MEASURED.
The **current** installer's internal sidecar byte split is NOT measurable locally: the
one exe is a compressed Nuitka bundle; only the CI artifact zip size is known.
Estimated pack-zip contents: one worker exe ≈118 MiB compressed (from the CI artifact),
plus zip overhead. ESTIMATED.

## First-launch flow (code-verified)

1. **Trigger.** Startup phase calls `startup_tasks.check_offline_pack_on_launch`
   (`voice_typer/server/startup_sequence/_phases_late.py:211`) on a fire-and-forget
   daemon thread. Renderer also calls `check_offline_pack_update` on network-online and
   on a manual Settings action (`voice_typer/client/src/renderer/src/hooks/useNetworkOnline.ts:124-152`,
   `components/settings/OfflinePackSection.tsx:166`). VERIFIED.
2. **Local scan.** `_local_offline_pack_version()` scans the pack root for a version dir
   whose `pack-manifest.json` + every declared file exist
   (`update_check.py:59-83`, `offline_pack/core.py:279-291`). Root is
   `%LOCALAPPDATA%\lausu\runtime-pack` on Windows, overridable by `VT_PACK_ROOT`
   (`core.py:91-104`). VERIFIED.
3. **Manifest fetch.** Ordered candidates: explicit arg → `VT_PACK_MANIFEST_URL` →
   `https://github.com/AbdallahIsDev/Lausu/releases/latest/download/pack-manifest.json`
   → `https://github.com/AbdallahIsDev/Lausu/releases/download/offline-pack/pack-manifest.json`
   (`update_check_urls.py:13-34`, `branding.APP_REPO`). 1 MiB cap, SSRF allowlist + HTTPS
   (`gates.py:68-91`, `urls:42-43`). VERIFIED.
4. **404 handling.** If *all* default candidates are 404, the check returns
   `success=True, reason="no_remote_manifest"` and logs
   `[UPDATE] no pack manifest published yet, nothing to download`
   (`update_check.py:243-254`). This exact line is in the live log at 2026-11-27
   22:18:49, 22:29:11, 22:47:32, 23:54:48, and in `docs/design/model-lifecycle.md:248`.
   VERIFIED. No error toast for this benign case.
5. **Download.** URL is derived by replacing `pack-manifest.json` with
   `pack-<version>.zip` in the fetched URL (`update_check.py:118-125`). Resume with
   Range, SHA-256 of the archive, rate-limit backoff, disk-space gate, cross-process
   lock (`offline_pack/download.py:35-105`, `gates.py:25-53`, `core.py:45-52`).
   VERIFIED from code; never exercised against a real published asset (see below).
6. **Install.** Extract to `<root>/<version>.new`, check every file against manifest
   hashes, write `pack-manifest.json` after verification, atomic swap, emit
   `offline_pack_verified` (`offline_pack/install.py:93-175`). VERIFIED from code.
7. **Worker.** Rust host spawns the worker on `offline_pack_verified`
   (`src-tauri/src/sidecar/ws/reader.rs:188-189`, `src-tauri/src/sidecar/spawn/worker.rs:534`);
   sidecar learns the port from a host-relayed `worker_started` frame
   (`voice_typer/server/sidecar_ws_internals/read_loop.py:103-109`, `worker_relay.py:59-107`).
   Scratch probe verified this relay and `get_status` reported `offline_pack.state="ready"`.
8. **UI.** `useOfflinePackDownload` tracks 12 lifecycle events with a progress percent
   (`voice_typer/client/src/renderer/src/hooks/useOfflinePackDownload.ts:88-128,167-347`);
   Settings card shows status and re-check button (`OfflinePackSection.tsx:101-175`).
   The hook's own header says "silent-mode" and "no progress bar in the main UI"
   (`:1-11`), which conflicts with the progress-bearing code path. VERIFIED text drift.

### Can a user get the pack today?

**No.** GitHub REST (read-only, 2026-11-27):
`/releases?per_page=30` returned exactly three releases — two old app releases with a
setup exe, and one prerelease holding only the pinned ffmpeg archive. No release has
`pack-manifest.json`, `pack-<n>.zip` or `lausu-runtime-pack-*.zip`. `/releases/latest`
resolves to `v1.1.0` (2026-06-02), which has no pack asset. `git/ref/tags/offline-pack`
is 404. VERIFIED. `runtime-pack-publish.yml` is `workflow_dispatch`-only
(`:37-38`) and defaults to `draft: true` (`:58-62`), so even a manual run would be
invisible to `/releases/latest` until published (file comment `:29-33`). The
end-to-end download→verify→install→worker path has only been driven with synthetic
manifests (`scripts/verify_pack_failure_matrix.py`, `tests/test_pack_manifest_builder.py`,
`tests/test_frozen_slim_live_gate.py`) and scratch pack roots
(`scripts/verify_worker_degrade_live.py`, ADR-0024 Step 6/7). **UNVERIFIED** against a
real published asset.

## Runtime lookup seams (A3)

| Asset | Installer or pack? | Resolver | Mismatch |
| --- | --- | --- | --- |
| ffmpeg | Slim installer `externalBin` (`tauri.windows-x86_64-slim.conf.json:50`); fetch step `tauri-windows-build.yml:816-822` | `ffmpeg_binaries.py:157-163` → `LAUSU_FFMPEG` → shipped dirs → dev-only PATH (`:142-154`) | Pack workflow never fetches or stages ffmpeg (`runtime-pack-publish.yml:243-257`). A pack-only download has no ffmpeg. |
| `transcribe.dll` + ggml DLLs + `contract.json` | Slim installer resource (`slim conf:53`); fetch step `tauri-windows-build.yml:227-231,828-832`; pin `scripts/transcribe-cpp-win64.json:15-30` | `voice_typer/worker/asr_runner/runner.py:103-121,167-203` → `TRANSCRIBE_LIBRARY` → shipped dirs incl. `transcribe-cpp/`; contract check `contract.py:54-74` | Pack workflow does **not** fetch/stage the native bundle. The worker exe has no DLLs. This is the direct cause of the shipped-app error. |
| `llama-server.exe` | Neither installer config nor pack | `translation/paths.py:27-30,92-106,109-127` → `LAUSU_TRANSLATION_RUNTIME` → shipped dirs → `%APPDATA%\lausu\translation` | Present locally only as manually installed app-data files; no CI step produces it. Frozen builds have no bundled translator. |
| ONNX Runtime + noise models | Slim sidecar (VAD/noise on real-time path) and worker (`--include-package=onnxruntime`, `build_worker_windows.sh:242`, `--include-package-data=voice_typer.server:244`) | package imports | Consistent with ADR-0031 Phase 1 (ORT stays for noise). No regression found. |
| GGUF weights | Neither; downloaded on first use into HF cache | `gguf_download.py:56-79` (`local_files_only=True`) | Registry complete (`gguf_model_registry.py:43-108,366-374`). VERIFIED on this machine: parakeet GGUF 740,363,168 B resolves from `~/.cache/huggingface/hub`. |

## Live proof: missing runtime vs. bad decoder (A6)

Paths the app checks on Windows: `%LOCALAPPDATA%\lausu\runtime-pack` (`core.py:97-99`),
fallback `%APPDATA%\lausu\runtime-pack` (`:129-134`), plus `VT_PACK_ROOT` override
(`:93-95`). Actual state: the Local root exists and contains empty version dirs
`1.2.3`, `2.0.0`, `2.1.0` plus three `.lock` files and `media-extractor.json`; it has
**no** `pack-manifest.json` and no worker. Roaming root does not exist. VERIFIED.
Real runtime elsewhere on this machine (not in the app bundle):
`C:\Users\11\gguf-spike\bin\cpu-vulkan\out\transcribe-native-windows-x86_64-cpu-vulkan\`
contains `transcribe.dll` 2,052,608 B, 12 ggml DLLs (ggml-vulkan 43,652,608 B), and
`contract.json` 125 B; HF cache holds the parakeet GGUF. VERIFIED.

Scratch probe (own processes, hard links only, scratch config, nothing downloaded,
committed or copied): `VOICE_TYPER_CONFIG_DIR=<scratch>\cfg`,
`VT_PACK_ROOT=<scratch>\pack`, `TRANSCRIBE_LIBRARY=<scratch>\pack\v9\transcribe.dll`,
`HF_HUB_CACHE=<real HF cache>`, `PYTHONPATH=<repo>`. Source sidecar + source worker were
spawned from the repo venv and terminated by the probe afterwards.

* **PASS — worker load:** `load_parakeet_model_result {loaded:true, backend:"parakeet",
  device_info:"auto (transcribe.cpp)"}` in **0.44 s**; worker log
  `23:55:54 INFO [WORKER] parakeet model loaded: language=None`,
  `load_backend: loaded Vulkan backend from …\pack\v9\ggml-vulkan.dll`,
  `load_backend: loaded CPU backend from …\pack\v9\ggml-cpu-cascadelake.dll`.
  Worker RSS 5.7 MiB before and after load (weights are mmap'd; resident pages are
  touched at decode, not at open). MEASURED.[^asr-memory]

* **PASS — real decode:** 12.0 s / 192,000 samples from `test16k.wav` through
  `transcribe_samples` returned 259 chars in **1.85 s**,
  `device_info:"cpu (transcribe.cpp)"`, `error:null`; worker log
  `[GGUF] run complete: status=0 segments=1` and
  `[WORKER] offline transcription complete (len=259 chars) 1.9s`. MEASURED.
* **PASS — production dictation entry (no OS key):** sidecar WS `toggle_dictation`
  (origin `button`) produced `23:55:56 [DICTATION] start requested`,
  `[DICTATION] Recording started OK`, `[WAVEFORM] Bubble shown`,
  `[STREAMING] worker streaming session started`, then stop at 23:55:59,
  `[DICTATION] Recording stopped 3.0s of audio`, `[TRANSCRIBE] Transcription complete
  (len=0) 0.8s`, `[WORKER] offline transcription complete (len=0 chars) 0.7s`, bubble
  hide. VERIFIED.
* **FAIL/UNVERIFIED — paste:** the mic take was near-silent (rms 0.0049), so there was
  no text to deliver (`dictation_suppressed`). `paste_on_stop` was set false in the
  scratch config to avoid pasting into another session's window, and no hardware hotkey
  or Tauri bubble window was driven (C-HOOK-1). Paste path is therefore UNVERIFIED, not
  failed by the runtime.
* **Conclusion:** the missing pack/runtime directory fully explains
  `The speech runtime is not installed` in the live profile. With the seam in place the
  same code loads and decodes correctly. VERIFIED.

## Findings and proposed fixes (fix NONE applied)

1. **Pack zip omits the native runtime.** `runtime-pack-publish.yml:243-257` builds only
   the worker; `build_worker_windows.sh:200-252` includes no DLLs; the installer fetch
   steps (`tauri-windows-build.yml:227-231,828-832`) are the only places that stage
   `transcribe.dll`/ggml DLLs. Proposed: make the pack contain the pinned native bundle
   + ffmpeg (or make the worker resolve them from the installer and document that the
   pack is worker-only), and add a pack-level gate. UNVERIFIED which the owner intends.
2. **No published manifest.** `runtime-pack-publish.yml:37-38,58-62` is dispatch-only and
   draft-by-default; GitHub has no pack assets. Proposed: publish a real `offline-pack`
   tag once the pack contents are decided, then run the download path end to end.
3. **"worker exe 0.00 MB" in the gate table is the local stub, not the CI worker.**
   `verify_windows_bundle.py:546-561` sizes `src-tauri/bin/lausu-worker-<target>.exe`;
   locally that file is 63 B (`gen_tauri_icons_stub.py:656-725`), so it prints 0.00 MB.
   The real 117.82 MiB artifact comes from the separate `build-worker-exe` job
   (`tauri-windows-build.yml:556-562`), which the installer job does not depend on
   (`:576`). Not a bug in the gate, but the table is easy to misread. Proposed: label
   the row `worker exe (slim bundle: stub)` or show the artifact size separately.
4. **Redundant artifacts.** `windows-sidecar-exe` duplicates
   `Lausu-Windows-Sidecar-Binaries` (`:363-369` vs `:1095-1108`); `windows-worker-exe`
   duplicates the zip's single payload (`runtime-pack-publish.yml:309-335`); two
   `windows-pybs-freeze-x86_64` uploads share one name in the same run. Additive naming
   is required by C-CI-13, so these are kept, not deleted.
5. **Signature claim not wired.** IPC docs claim `offline_pack_verified` means SHA256 +
   Authenticode/notarization (`docs/ipc-reference.md:377`), but the only signature
   helper is `offline_pack/core.py:304-333` (macOS) and it has **no production caller**
   (grep across `voice_typer/`). Proposed: wire it or correct the doc.
6. **Soft GPL gate still default 0.** `.github/workflows/tauri-windows-build.yml:1158`
   and `scripts/verify_windows_bundle.py:25-29`. ADR-0031's last step says flip after a
   real frozen build; no frozen build was made this round, so status is UNVERIFIED, not
   a regression.
7. **Full/full-offline configs exist but are not shipped.** `tauri.windows-x86_64.conf.json:50`
   still lists the worker; CI builds the slim overlay (`:594`) and asserts no worker in
   the bundle (`:923-951`). `build_full_offline_installer_windows.sh` has no workflow
   caller. Proposed: document that these are test/optional paths, not release paths.
8. **No stale retired-stack build refs found.** Production build scripts and workflows
   contain no import/include/fetch of the retired ASR stack (grep of `*.py,*.sh,*.yml,*.json,*.ps1,*.nsi,*.toml`);
   the only remaining mentions are prohibition tests and the soft gate's pattern list.
   Hidden-import regression in the frozen worker: UNVERIFIED (no build produced).
9. **Doc drift:** `useOfflinePackDownload.ts:1-11` says consent-gated/silent/no progress
   bar; backend is always-on (`offline_pack/gates.py:56-65`) and the hook tracks a
   progress percentage (`:118-122,189-200`). Proposed: update the header comment.

## Open questions

* Should the runtime pack own the native speech runtime (and ffmpeg), or only the
  Python worker, with DLLs always installed by the slim installer? Evidence for both
  exists; no owner decision found in code or docs.
* If the pack stays worker-only, what is the supported upgrade path when the pinned
  DLL version changes? No version-gate was found between `contract.json` (version
  0.6.0, header hash pin) and the pack manifest's `min_proto_version`.
* Should `llama-server` be bundled, or stay a manual app-data install? No CI step
  ships it today.
* Who publishes `offline-pack`, and who runs the download path end to end once the
  manifest exists? Not answerable from the repo.

[^asr-memory]: Round 9 correction (MEASURED 2026-11-28, same Windows counters as
  the translator's 1.8 GB private): the 5.7 MiB figure above was the worker
  **launcher parent**. The real worker child that owns the GGUF measured 26.2 MB
  private / 35.6 MB working set before load, **421.9 MB private / 95.8 MB WS
  after load**, 500.1 MB / 143.8 MB after a 12 s decode, and peaked around
  **1,508 MB private / 837 MB WS** during load+decode. The in-process runner
  settles at ~420 MB private after load and ~580 MB after a 120 s decode; its
  `unload()` frees nothing (working set +0.07 MB, private +0.04 MB — noise),
  so only process death reliably returns memory. The GGUF is mmap'd, which is
  why resident pages are small at open and grow at decode.

---

## Round 10 Part D — local first-launch pack E2E (2026-11-28)

Everything above was a read-only audit. This section is a **local, no-network,
no-publish** execution of the real downloader/installer/updater chain against a
loopback HTTP server. VERIFIED = pytest probe or harness output on this machine.

### Plain English

The download → hash → extract → verify → atomic-swap chain works when fed a
real `pack-manifest.json` and zip over local HTTP. The frozen-flag guard works:
the loopback opt-in is inert when either frozen marker is simulated. Two real
user-visible gaps were found and fixed:

* an offline/server-down failure or a disk-space refusal killed the background
  thread with **no failure event**, so the renderer stayed on "Preparing…";
* a corrupt zip left a full-size `.partial` that the next check resumed at
  byte 0-of-N and failed again forever — now removed after a failed install.

One product gap remains and is **not** silently "fixed": the Rust host caches
`VOICE_TYPER_PACK_VERSION` in a `OnceLock` (`src-tauri/src/platform/worker_path.rs:23-38`),
so a newly installed N+1 pack is not the worker path until host restart/respawn
with the new version. Report item, not a code change in this part.

### Harness (tests only, never active in production)

* `tests/offline_pack_e2e/pack_server.py` — 127.0.0.1 HTTP server, Range/416,
  optional mid-body disconnect, records requests.
* `tests/offline_pack_e2e/fixtures.py` — builds zip + manifest through the real
  `scripts/release/build_pack_manifest.py`.
* `tests/offline_pack_e2e/test_*.py` — 22 pytest cases (dev seam, happy path,
  failure matrix, installed-worker handshake).
* `tests/offline_pack_e2e/run_local_pack_e2e.py` — owner manual harness: local
  pack, real worker launched from the installed pack path via the supported
  source dev seam (`runpy.run_module("voice_typer.worker")`), real host relay,
  real sidecar worker client, real native runtime via `TRANSCRIBE_LIBRARY` +
  the shared HF cache. No frozen worker is built locally, so the zip carries a
  launcher script instead of the Nuitka exe; the installed path and protocol
  are still exercised exactly as in a release.

The test-only opt-in is `VT_PACK_DEV_LOCAL_SERVER=1` plus
`VT_PACK_MANIFEST_URL=http://127.0.0.1:<port>/pack-manifest.json`. It is read
through `voice_typer/server/service/offline_pack/local_dev.py`, which calls the
same `is_frozen_build()` authority as ffmpeg and the ASR runner. Frozen test
simulates both `sys.frozen` (PyInstaller) and `__compiled__` (Nuitka): the
opt-in is refused and loopback HTTP raises from the SSRF gate in both cases.
No production caller sets either variable.

### Results table (all VERIFIED locally)

| Case | Observed result | Evidence |
| --- | --- | --- |
| First launch, no pack | `download_started` → `download_progress` → `download_completed` → `verified`; worker hash + per-file hashes match; version recorded; archive consumed | `test_first_launch_downloads_verifies_and_installs` |
| Local manifest 404, explicit URL | `success=False`, `reason=fetch_failed`, new `manifest_unavailable` failure event, nothing installed | `test_manifest_404_explicit_url_reports_failure` |
| Local manifest 404, default URLs | benign `reason=no_remote_manifest`, **no** failure event (today's policy preserved) | `test_manifest_404_default_candidates_stays_benign` |
| Server down / offline | `manifest_unavailable` failure event, no silent wait | `test_server_down_publishes_manifest_failure` |
| Drop mid-download | `offline_pack_corrupt` / `sha256_mismatch`, partial deleted, no installed version | `test_drop_mid_download_deletes_partial_and_installs_nothing` |
| Resume from partial | Range `bytes=128-` sent, verify + install succeed | `test_resume_from_partial_uses_range_and_finishes` |
| Hash mismatch | corrupt event, partial deleted, nothing installed | `test_hash_mismatch_installs_nothing` |
| Zip corruption | `install_failed` event, no version dir content, `.new` removed, partial deleted | `test_zip_corruption_removes_bad_partial_and_installs_nothing` |
| Disk full (simulated `disk_usage`) | `disk_full` event before any zip request | `test_disk_full_gate_refuses_before_any_download` |
| N → N+1 | new version verified and active; old version dir remains (host version pin is a separate gap) | `test_update_n_to_n_plus_1_replaces_worker` |
| Downgrade | `update_available=False`, no zip request | `test_downgrade_is_refused_without_download` |
| Two instances | one `download_started`, one zip request; in-flight dedupe + OS lock | `test_two_instances_only_one_download_starts` |
| Lock contention | `locked` failure event, no zip request | `test_lock_contention_reports_busy_without_second_stream` |
| Frozen flag | loopback opt-in inert under `sys.frozen` and `__compiled__` | `test_opt_in_is_inert_in_frozen_build` |
| Installed worker | launcher spawned from installed pack path, real handshake parsed, `offline_pack_ready` published | `test_installed_worker_launcher_handshake_and_ready` |
| Real worker dev seam | `python -m voice_typer.worker --version` exits 0 | `test_real_worker_dev_seam_is_available` |
| Local dictation with real runtime | REAL worker + native runtime: `parakeet` backend loaded, Vulkan/CPU DLLs loaded, `[GGUF] run complete status=0`, transcript returned with `error=null` in 2.7 s (tone fixture → no words); hardware hotkey/paste still UNVERIFIED | `run_local_pack_e2e.py`, evidence `C:\Users\11\AppData\Local\Temp\opencode\r10-s3-manual-evidence.json`, worker log in scratch |

Test command (repo venv, from repo root):

```bash
.venv\Scripts\python.exe -m pytest tests/offline_pack_e2e -q --no-cov --tb=short --import-mode=importlib
ruff check tests/offline_pack_e2e voice_typer/server/service/offline_pack voice_typer/server/service/update_check.py
```

Result at final state: **22 passed in 11.62s**; ruff clean. No full suite was run
(worker-session rule).

Fail-before evidence: the same four failure tests were run from a scratch copy
with `events.py`, `download.py`, `install.py`, `__init__.py` and `update_check.py`
restored to HEAD content (old code) and current tests/harness: **3 failed,
1 passed**. Failures were `no offline_pack_download_failed event: []` for
server-down and disk-gate, and `condition never became true before the deadline`
for the corrupt-partial deletion. The fourth (mid-download drop) passed on old
code — it is a regression pin, not one of the fixes. Log:
`C:\Users\11\AppData\Local\Temp\opencode\r10-s3-red3.txt`.

### Signature decision

The manifest/schema, downloader and installer verify SHA-256 only. The only
signature helper is `verify_offline_pack_signature_macos()` in
`voice_typer/server/service/offline_pack/core.py:304-333` and it still has **no
production caller**. Decision: do **not** call it. Reasons: (1) Authenticode on
Windows needs `signtool`/WinTrust, not available in the frozen Python runtime;
(2) the helper is macOS-only and would make the guarantee platform-dependent;
(3) the trust chain here is HTTPS + pinned GitHub release + archive SHA + every
extracted file SHA, and build-time signing already happens in CI. The IPC doc
claim that `offline_pack_verified` means Authenticode/notarization must be
corrected (owner/S4 action on `client/src/renderer/src/types/ipc/push_events.ts`),
not implemented in this part.

### User-visible states and remaining gaps

The backend now emits stable machine-readable reasons:
`offline`, `fetch_failed`, `manifest_unavailable`, `rate_limited`, `disk_full`,
`locked`, `sha256_mismatch`, `install_failed`, `io_error`, `internal_error`
(`offline_pack/events.py`). Gaps the renderer still has (owner/S1 action; no
renderer or locale file was touched here):

* `usePackUpdateToast.ts:104-115` maps every failure to one generic
  "Voice update failed" and drops the `reason`; the hook records it but the
  toast does not show it.
* A first-launch 404 stays intentionally silent; About still maps the result
  to "Up to date". Owner needs to decide whether "No pack published yet" is a
  distinct About outcome.
* No cancel control exists; the download has no cancellation IPC. Retry and
  Repair already exist in `OfflinePackSection.tsx`.
* `useOfflinePackDownload.ts:1-11` still says "silent-mode / consent-gated /
  no progress bar" while the hook tracks progress and the backend is always-on.

Suggested new i18n keys for the parent to add to all 8 locales (not added here):
`pack.downloadFailedOffline`, `pack.downloadFailedHash`,
`pack.downloadFailedDiskFull`, `pack.downloadFailedManifestUnavailable`,
`pack.downloadSize`, `pack.cancelDownload`,
`about.updateOutcome.packUnavailable`.

Automatic-vs-consent policy is **unchanged**: `require_offline_pack_consent()`
is a no-op and `offline_pack_consent` is not settable via SEC-002. Decision
options for the owner: (A) keep always-on (current, no consent UI), (B) keep
always-on but add a first-launch notice with size + cancel/retry, (C) restore a
SEC-002 allowlisted consent toggle with a just-in-time gate (new IPC + 8 locale
keys). Recommendation: **B** — it fixes the visibility gap without a new
security surface or a new permission prompt; A leaves users confused, C changes
a settled product decision.

### Manual repeat steps

1. From the repo root with the venv active:
   `python tests/offline_pack_e2e/run_local_pack_e2e.py --native-dir <dir with transcribe.dll + contract.json> --audio <16k mono wav> --expect "<text>" --out <evidence.json>`
2. Expect console lines: `pack-verified`, installed worker `worker_started`,
   sidecar client connected, transcript text, `matched=True`, evidence path.
   In `<scratch>/worker.log` expect `slim-core sidecar connected`,
   `loaded backend: parakeet`, `loaded Vulkan/CPU backend`, and
   `[GGUF] run complete: status=0`.
3. Delete only the scratch path printed at the end (the harness created it).
   No system pack root, config dir or user model cache is touched.

Hardware hotkey → bubble → clipboard paste with local ASR remains UNVERIFIED:
OS key injection is barred by C-HOOK-1 and no Tauri host window was driven.



---

## Round 11 — no-restart pickup, cancel and first-launch states (2026-11-28)

A first install used to cache the pack version in a process-wide `OnceLock`, so
the app needed a restart before the worker could start. The host now discovers
the installed version per spawn and snapshots it into `WorkerState`; the relay
publishes `worker_started` and `offline_pack_ready` from that snapshot. Result:
download → verify → install → worker spawn → model load → decode happen in one
process lifetime, for both first launch and an N→N+1 update. A failed install
keeps the previous version usable; offline first launch retries on reconnect
without a restart.

The transfer now has an instant IPC control command
`cancel_offline_pack_download`. It is in the Python registry's instant-control
set, the Rust renderer allowlist and the TS request union (three allowlists stay
in lockstep). The downloader checks the cancel flag at each chunk boundary,
deletes the partial, and publishes reason `cancelled`; the sticky toast and the
Settings card show a localized reason with Retry and a Cancel button. All eight
locales carry the two new strings. A real-entry test drives
`check_offline_pack_update` plus the IPC handler and proves the transfer stops
and the partial disappears.

Visible states now are: missing (what it is, ~118 MB, automatic), downloading
(percent, speed, ETA, Cancel, Details), installing/verifying, ready, failed
(specific reason + Retry). The Help line sits after the action row so starting
or stopping a transfer never moves a button. Cancel was the last missing action
from Round 10's first-launch audit.

Hermetic tests: every test sees a fake 512 GiB disk, tmp pack root and tmp
native/translation runtime; `--hostile-env` inverts those seams to find leaks.
The production thresholds are unchanged (pack 630 MB, translator 1,752 MB,
ASR up to 1,819 MB). The recorded failure cause for the owner's full run was
real disk exhaustion: C: measured 10.28 GB free early in the round and 0.06 GB
free later, after scratch cargo output on the same drive. Only agent-created
scratch output was removed; no user artifact was touched.

---

## Round 12a — first publish attempt: what broke and the Windows-only path (2026-11-29)

The owner's manual dispatch `runtime-pack-publish` run **46198730552** (main,
`b650e63`) built all four workers and then failed or skipped everything after
them. The evidence below is from the run's job graph (`gh run view`) and its FAILED
LOG, read on 2026-11-29 with `gh run view 46198730552 --log-failed` into
`/tmp/r12a-failed-log.txt` (4,118 lines). Every cause line names both the
source file and the log line where available; build results stay UNVERIFIED
because no dispatch was permitted.

| Leg | Step that failed | Cause | Evidence |
| --- | --- | --- | --- |
| Windows x64 | *Resolve canonical zip name + assemble the runtime pack* | `ModuleNotFoundError: No module named 'numpy'` while importing the pack schema | VERIFIED from source: `assemble_runtime_pack.py:28` imported `voice_typer.server.service.offline_pack`, which executed `voice_typer/server/service/__init__.py:11` (the service facade composing every mixin) → `service/microphone_test.py:7` → `conversation/__init__.py:3` → `conversation/capture.py:13` `import numpy as np`. Fixed this round. |
| Linux x64 | same step | **Verified from the failed log**: the same `ModuleNotFoundError: numpy` in `assemble_runtime_pack.py:28`. Log lines `2026-11-29T00:34:54.3953303Z ... line 28 ... from voice_typer.server.service.offline_pack`, `.3961512Z ... capture.py:13 import numpy as np`, `.3962222Z ModuleNotFoundError: No module named 'numpy'`; the worker freeze and 200 MB gate both passed first. | VERIFIED from `gh run view --log-failed` (the earlier "UNVERIFIED" note was wrong). The bare-interpreter fix applies to this leg too. |
| macOS arm64 | *Build the worker with Nuitka* | `FATAL: failed to find path @rpath/libonnxruntime.1.dylib for onnxruntime/capi/libonnxruntime.1.32.0.dylib` (dll-files plugin) | Log line `2026-11-29T00:38:22.6182360Z FATAL: failed to find path @rpath/libonnxruntime.1.dylib ...`. Mechanism VERIFIED against the pinned Nuitka; fix UNVERIFIED. |
| macOS x64 | *Build the worker with Nuitka* | `FATAL: cannot use file .../_sounddevice_data/portaudio-binaries/libportaudio32bit-asio.dll (PE32 Windows DLL) for build arch x86_64` | Log line `2026-11-29T01:29:12.8942600Z FATAL: ... libportaudio32bit-asio.dll (PE32 executable ... Intel 80386) to build arch 'x86_64'`. Mechanism VERIFIED: the macOS `sounddevice` wheel really ships six PE32 DLLs; fix UNVERIFIED. |

### Windows: the bare-interpreter fix (what changed)

The CI job runs `actions/setup-python` with no `pip install` of the project, so
the only packages available are the stdlib. The release scripts now reach the
dependency-free pack leaf through `scripts/_bare_import.py`
(`service_submodule("offline_pack")`), which installs one directory-only
stand-in for `voice_typer.server.service` so the normal import machinery
resolves `...service.offline_pack.*` from disk while the facade `__init__`
never executes. The helper is inert when the facade is already imported (dev
venv, test suite, app), and it refuses any name that is not on its allowlist.

Five scripts were fixed: `scripts/build/assemble_runtime_pack.py`,
`scripts/release/build_pack_manifest.py`,
`scripts/build/write_pack_compatibility.py`,
`scripts/build/check_pack_compatibility.py`,
`scripts/release/verify_published_pack.py`.
The other six scripts the workflow calls already imported cleanly
(`artifact_names`, `write_pack_checksums`, `publish_pack_release`,
`fetch_llama_vulkan_win64`, `update_tauri_manifests`, `verify_windows_bundle`
— the last one only through the two fixed modules above).

Regression guard: `tests/release/test_bare_interpreter_scripts.py` runs every
one of those scripts in a subprocess whose meta-path finder refuses
numpy/scipy/sounddevice/onnxruntime/pystray/pynput, replays the real CLI
arguments of the workflow, and statically rejects new heavy imports.
`tests/release/test_pack_pipeline_dry_run.py` goes further: it runs the whole
post-freeze chain and then installs the produced zip through
`install_offline_pack` + `verify_offline_pack_or_skip`.

### Workflow shape after this round (cheap retries + scope)

```
prepare (seconds)            ->  build-worker (240 min, Nuitka freeze, per selected triple)
   |                                 |
   +--> triples/rows/labels          v
                             build-pack (45 min, per selected triple: download worker-exe-<triple>,
   |                             fetch pinned llama.cpp runtimes, assemble the zip)
   |                                 |
   +---------------------------------+--> publish (manifest + release assets)
                                              |
                                              +--> verify-published (install the published assets)
```

* `build-worker` uploads `worker-exe-<triple>` and stops there. Before this
  round the freeze and the zip lived in the same job, so a typo in the
  assemble step re-ran 1h47m of Nuitka.
* A failure in `build-pack` / `publish` / `verify-published` is now retried
  with **Re-run failed jobs** and reuses the same worker artifact (7-day
  retention). Only a `build-worker` failure pays for another freeze.
* The `targets` dispatch input (default `windows-x64`) selects the legs. The
  macOS/Linux definitions are kept in the `prepare` LEGS table and come back by
  naming `linux-x64`, `macos-arm64`, `macos-x64`. `primary_triple` must be one
  of the selected targets or the run fails in `prepare` (seconds).
* Scope is expressed as `fromJSON` matrices, NOT as a job-level `if:`: GitHub
  does not expose the `matrix` context to `jobs.<id>.if` and rejects such a
  workflow at validation time (run completes with **0 jobs** and no
  downloadable logs). `tests/test_runtime_pack_publish_workflow.py` pins that.

### Known non-Windows build failures

**macOS arm64 — `@rpath/libonnxruntime.1.dylib` (log line VERIFIED; build fix UNVERIFIED)**

Mechanism: `nuitka/plugins/standard/standard.nuitka-package.config.yml` (pinned
2.8.10, lines 3574-3586) collects `capi/libonnxruntime*` for `not win32` and
sets `dest_path: '.'`. The onnxruntime macOS wheel's dylib carries the install
name `@rpath/libonnxruntime.1.dylib`, but the file on disk is the fully
versioned `libonnxruntime.1.32.0.dylib`; the wheel has no `libonnxruntime.1.dylib`
entry (exactly the "one Mach-O, two names" problem reported upstream for
onnxruntime and for Nuitka). Nuitka treats the install name as a required
dependency and aborts the dll-files step.

Most likely fix (NOT implemented here — it needs a macOS runner to verify, and
the task forbids spending CI on it):

1. Rewrite the dylib's own load identity before Nuitka runs, so the id matches
   the real filename: `install_name_tool -id @rpath/libonnxruntime.1.32.0.dylib
   <site-packages>/onnxruntime/capi/libonnxruntime.1.32.0.dylib` (and re-point
   anything that still references the short id with `-change`). This is the
   approach a peer project shipped for the same failure.
2. Alternative: keep the wheel untouched and add
   `--nofollow-import-to=onnxruntime.capi.onnxruntime_pybind11_state` — rejected
   as a first choice because the worker's VAD/noise path needs ORT.
3. Do NOT "fix" it with `--include-dll` of the short name: that would ship a
   second 35 MB copy and still leave the load command wrong.

**macOS x64 — `libportaudio32bit-asio.dll (PE32 Windows DLL)` (log line VERIFIED; build fix UNVERIFIED)**

VERIFIED: the macOS wheel `sounddevice-0.5.6-py3-none-macosx_10_6_x86_64.macosx_10_6_universal2.whl`
ships, under `_sounddevice_data/portaudio-binaries/`, one universal2
`libportaudio.dylib` **and six PE32 Windows DLLs**
(`libportaudio32bit.dll`, `libportaudio32bit-asio.dll`,
`libportaudio64bit.dll`, `libportaudio64bit-asio.dll`,
`libportaudioarm64.dll`, `libportaudioarm64-asio.dll`; all start with `MZ`).
Nuitka's `sounddevice` rule for `macos` matches `prefixes: ['libportaudio']`,
which also matches the six DLLs; Nuitka 2.8.10 refuses to place a PE32 file in
an x86_64 Mach-O standalone, so the x64 leg dies in dependency detection.

Most likely fix (NOT implemented here): exclude the Windows payload on macOS
only, either by narrowing the matched files in a local Nuitka package config
override for `sounddevice` (`suffixes: ['dylib']` on the `macos` rule) or by
deleting `_sounddevice_data/portaudio-binaries/*.dll` from the build
environment in `scripts/build/build_worker_macos.sh` before Nuitka runs. The
second is a two-line, platform-guarded change and is the one to try first; it
must be verified on a macOS runner because a wrong removal would break the
arm64 leg too (arm64 passed dependency detection and only failed later on
onnxruntime, so it does not tell us whether the DLLs were the trigger there).

**Why these are not "just delete the macOS legs"**

The macOS/Linux legs are still the only way to produce those triples, and the
`targets` input now makes them opt-in, so they cost nothing on a Windows-only
retry. Nothing above is verified on a real macOS runner; treat it as the next
experiment, not as a fix.

### Failed-log retrieval note (2026-11-29)

The earlier note that `gh run view --log-failed` returned `EOF` was a
transient sandbox limitation, not a GitHub restriction. Re-running the
read-only command from this Windows session returned the full 4,118-line
log, including the exact Linux traceback and both macOS FATAL lines quoted
above. Nothing in the workflow or scripts changed as a result; only this
documentation now reflects the verified evidence.


---

## Round 12c — strict review of the first-publish path (2026-11-29)

Evidence below is from commands run on this Windows session, not from reading
code alone. No workflow was dispatched and nothing was published.

### Shim lifetime (real defect found and fixed)

`scripts/_bare_import.py` used to leave its directory-only stand-in in
`sys.modules["voice_typer.server.service"]` for the rest of the process. Proof:

```
$ python -c "import sys; sys.path.insert(0, repo); import scripts.build.assemble_runtime_pack; from voice_typer.server.service import LausuService"
ImportError: cannot import name 'LausuService' from 'voice_typer.server.service'
```

The stand-in is now removed as soon as the allowlisted leaf import finishes
(the caller keeps the leaf module object). The same probe now exits 0 and
`LausuService` imports normally. Regression:
`tests/release/test_bare_interpreter_scripts.py::test_script_import_does_not_poison_later_facade_import`.
A second latent dependency was found while fixing this: `offline_pack/core.py`
resolved `_parse_version` through the absolute service package path at call
time, which re-imported the facade on a bare interpreter after the shim was
released. It now uses the dependency-free sibling leaf via a relative import;
the full bare-intervocation chain passes again.

The regression test's strength was proved in a scratch copy (outside the repo):
adding `import numpy` to the offline_pack leaf made
`test_pipeline_runs_end_to_end` and `test_allowlisted_leaves_import_without_the_facade`
fail with `ModuleNotFoundError: bare-interpreter gate: 'numpy' is blocked`.
The scratch copy was deleted afterwards.

### Real invocations on a bare Python 3.12.10 venv

A fresh venv with no site packages (numpy/yaml absent) ran the workflow chain
with workflow arguments and fake inputs. All steps exited 0 except the two
expected negative gates:

```
artifact_names --runtime-pack --pack-version 3 --triple ...            rc=0
fetch_llama --check-pin (vulkan + cpu)                                 rc=0
assemble_runtime_pack (fake >1 MiB worker + both llama variants)       rc=0
build_pack_manifest (version=3 files=21)                               rc=0
write_pack_checksums (23 entries)                                      rc=0
write_pack_compatibility (pack=3 app=1.0.0)                            rc=0
check_pack_compatibility (good)                                        rc=0
verify_published_pack --manifest ... --archive ...                     rc=0
verify_windows_bundle --self-test                                      rc=0
update_tauri_manifests --check (source checkout, empty hash)           rc=1 by design
check_pack_compatibility (drifted pack_version=99)                     rc=1 by design
check_pack_compatibility (dev placeholder)                             rc=1 by design
```

`verify_published_pack` needs only local `--manifest` + `--archive`, so the
local fake release dir was sufficient; no network was used. The
`update_tauri_manifests --check` failure is correct in a source checkout: the
Windows build workflow first runs the non-check form
(`tauri-windows-build.yml:1254`) against the freshly built
`src-tauri/target/<triple>/release/lausu-tauri.exe`, then the check form at
`:1261`. The build step is at `:878`, so the hash cannot be empty in real
workflow order.

### Strict workflow review

| Item | Verdict |
| --- | --- |
| `targets` choice input | FIXED elsewhere / verified: exists only under `workflow_dispatch` (`:44-93`); no `workflow_call` key in the file. |
| Job graph with `targets=windows-x64` | `prepare` → one `build-worker` → one `build-pack` → `publish` → `verify-published`; `fail-fast: false`; manifest and verification iterate `needs.prepare.outputs.triples`. |
| `permissions` | Top-level `contents: write` (`:108`); `verify-published` narrows to `contents: read` (`:649-650`). Publish inherits write. |
| Timeouts | `build-worker` 240 min vs the observed 1h47m freeze: safe. `build-pack` 45, `publish` 60, `verify` 30. |
| Artifact round-trip | Upload `src-tauri/bin/lausu-worker-<triple>.exe` → download into `src-tauri/bin` → exactly the path `assemble` expects; assembly re-asserts the 200 MB gate. Re-run-failed-jobs reuse of an older artifact is UNVERIFIED (GitHub-side behaviour). |
| llama fetch/pin | One `gh api` digest loop per variant and one `--check-pin` + one fetch per variant in `build-pack`; the digests are compared before download and fail closed. |
| Publish assets | Per-triple zips, `pack-<n>.zip`, `pack-manifest.json`, `pack-sha256sums.txt`; versioned pre-release plus the rolling `offline-pack` tag; verify downloads both tags and byte-compares each selected zip. |
| Pre-release + app URLs | `update_check_urls.py:14` uses `releases/latest/download/pack-manifest.json`; GitHub's `/releases/latest` ignores pre-releases, so this URL is NOT guaranteed after a pre-release. The fallback at `:20` uses `releases/download/offline-pack/pack-manifest.json`, which the workflow always publishes (never draft). The app tries both candidates (`update_check_urls.py:34`). |
| macOS/Linux legs | Definitions retained in `prepare.LEGS`; off by default (`windows-x64`); no Windows-only step depends on them. |
| Multi-target failure | With `fail-fast: false`, one failed leg still causes `build-pack`/`publish` to be skipped because they depend on the whole matrix job. Documented; not changed (any fix would alter skip semantics and needs a real multi-leg CI run). |
| Action versions | `actions/upload-artifact@v6`, `download-artifact@v6`, `setup-python@v7` match the other workflows (e.g. `build.yml`). |

`actionlint`/`yamllint` are not installed; YAML was parsed with PyYAML and
expressions were reviewed by hand.

### Staged installer resource gate

Ordering proved in `tauri-windows-build.yml`: fetch manifest `:858` → derive
`pack-compatibility.json` `:866` → build Tauri app `:878` → stage the resource
into both `target/<triple>/release/resources` and `target/release/resources`
`:929` → post-build gate `:1218`. The old gate only inspected the source file;
it now also receives `--staged-pack-compatibility` for both staging roots and
requires each staged copy to be a non-placeholder, byte-identical copy of the
derived file. Proof on a fake staged bundle: gate rc=0 with derived copies;
replacing one staged copy with the dev placeholder produced
`staged pack-compatibility.json is the dev placeholder` and rc=1. The
self-test covers derived, placeholder, drift and missing cases.
