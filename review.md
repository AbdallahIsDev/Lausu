## High Priority

These items are the highest-priority remaining work for the project. They block the Tauri migration, fix core functionality, or address critical infrastructure gaps. Items in this section are ordered by priority (top = most urgent).

> **Won't Fix tasks live in `WONT_FIX.md`**: deliberately not solved. Do NOT fix them (AGENTS.md C-REVIEW-1). See that file for the full list.

### Windows/macOS host validation. All fixes tested on Linux sandbox only
**Status:** ⚠️ Partial (2026-09-21 FV session: no further headless slice exists; every remaining item requires a real desktop host, so nothing was changed. Recorded as a host-only gate.) (2026-09-15 wave): headless slices fixed + green headless (signal-handler escalation counter, `binary_path` dead-code cleanup, host-validation workflow import fixes, manifest docstring; focused runs green, ruff + branding clean). Live behavior still needs real hosts per the runbooks.
**Description:** Many platform-specific fixes (Win32 console handler, macOS clipboard restore, native key-listener binaries) have been implemented but only tested on a Linux sandbox. They must be validated on real Windows/macOS hardware.
**User Impact:** Platform-specific regressions may exist on Windows/macOS that are invisible on Linux.
**Root Cause:** No real Windows/macOS desktop session in this sandbox; GHA hosted runners cover only the headless subset.
**Progress:** Headless subset automated in `.github/workflows/host-validation.yml` (undispatched; 2026-09-15 search-first wave extended it: Windows kill-path contracts + safe-handler routing probes, macOS `swiftc` compile + smoke, bundle parity via `plutil`, toolchain presence; contract pins now 8). Real defects fixed headless: `_signal_handler` never incremented `_signal_count`, so second-signal `os._exit(1)` was dead code (one-line fix + `tests/test_signal_delivery_count.py`, 3 passed); `TerminateProcess`-raise handle leak in `teardowns/electron.py` (`try/finally`) + discarded `taskkill` exit now debug-logged (`electron_launcher.py`), covered by 4 new tests; macOS `ClipboardSnapshot` capture/restore edge cases pinned (`tests/test_clipboard_macos_capture.py`, 8 passed) + bundle preflight (`tests/tauri/test_macos_bundle_preflight.py`, 9 passed). Aggregate focused run 129 passed; ruff + branding clean. Live gates blocked on host access + manual dispatch. Known pre-existing (not introduced, left to owner): Windows-fallback teardown test passes solo but fails after controller tests (early `is_windows` stub bind in `teardowns/electron.py`).
**Related Files:** `docs/migration/windows-validation-runbook.md`, `docs/migration/macos-validation-runbook.md`
**Fix:** Run the platform validation runbooks on real Windows and macOS hosts.
**Severity:** 🔴 High
**Priority:** P0

### S1-CR-146, `StartupWMClass=Lausu` may not match Tauri window class
**Status:** ❌ Not Fixed — host-only gate (`VALIDATE ON LINUX HOST` via `xprop WM_CLASS`); intentionally not rewritten blind (2026-09-21 FV session: left unchanged). (mismatch re-confirmed live 2026-09-15: template:28 `StartupWMClass=Lausu` vs `Cargo.toml:15` bin `lausu-tauri`; wiring intact via `tauri.conf.json:98` desktopTemplate + `Exec=lausu-tauri`). Deliberately NOT rewritten blindly; `host-validation.yml` records it as a `::warning` until `xprop WM_CLASS` on a visible Tauri window decides the value. `VALIDATE ON LINUX HOST`.
> - **2026-08-24 audit:** plausible-true (space+case in productName makes default tao WM_CLASS match unlikely vs binary prgname `lausu-tauri`): verify via `xprop WM_CLASS` on a real Linux desktop, then set the matching class in `src-tauri/lausu.desktop.template`.
- Location: `src-tauri/lausu.desktop.template:9`
- Evidence: Binary is `lausu-tauri` (per `Cargo.toml:15`). Tauri v2 sets WM_CLASS based on binary name. If actual WM_CLASS is `lausu-tauri` but `StartupWMClass=Lausu`, WM may show duplicate icon.
- Fix: Verify actual WM_CLASS via `xprop WM_CLASS` on a running Tauri window; set `StartupWMClass` to match. `VALIDATE ON LINUX HOST`. · **Found by**: R15

- **WM-6 / WM-7 / WM-8 / WM-11 / WM-12 / WM-13**, headless slice green 2026-09-15 (`test_clipboard_restore_args` + `test_clipboard_borrow_restore` + `test_sidecar_ws_ready_ordering` + `test_timeout_utils`, 57 passed); live desktop runs (X11/Wayland paste, toasts, hooks, logon) still need real hosts.
- **WM-14**: Windows `taskkill` behavior. **2026-09-17:** Electron-tree kill path (`electron_launcher.py` + `teardowns/electron.py`) was removed with the Electron host; the synthetic `taskkill /T /F` probe remains in `host-validation.yml`. Live Electron-tree kill is N/A post-removal; Tauri sidecar kill paths are owned by `src-tauri/src/sidecar/`.
- **GP-7**: macOS notarization. Preflight verified (`Info.plist` mic/notification keys + entitlements + secrets-gated workflow step); full sign + notarize + staple + clean-Mac Gatekeeper check needs a real macOS host with Developer ID + notary credentials.
- **GP-135**: cross-platform native binaries. Manifest/lookup/source verified headless (x86_64 shas match disk bytes; empty aarch64/macOS shas are fail-closed BY DESIGN; mirror tables match). Open host work: per-platform hash population, `build_native_listener_windows.sh` vs `compile_native.ps1` output-dir mismatch to confirm on Windows Git Bash, arch-aware `get_expected_sha256` gap (owned elsewhere), live per-OS runs.
- **VT-1**: Windows host validation. Code verified present (`config/loader.py` warnings registry, `_timeout_utils` TIMEOUT runner, `tray_lifecycle.py:151-177` degradation) + imports/unit green (`test_timeout_utils` 34 passed); live Windows terminal re-run needs a real host.

### PK-3 - Rehearse the pack/worker failure table on all three systems
**Status:** ⚠️ Partial 2026-10-12 (headless matrix 5/5 + stress 6/6 in worklog.md; Windows/macOS/Linux live runs still open).
**Description:** The pieces exist but were never run as a matrix: `scripts/build/verify_worker_bridge_live.py`, `verify_worker_degrade_live.py`, `verify_worker_handoff_live.py` rehearse worker failure modes, and `.github/workflows/host-validation.yml` (manual dispatch) owns host runs — yet no recorded run covers the pack failure table: worker killed mid-transcription, corrupt pack download (checksum must catch + re-offer), pack folder deleted by hand (noticed + reinstall offered), first launch with no internet (app works, voice politely unavailable), stale pack after app update (feeds PK-1). Untested matrix entries are where the next multi-minute blackout hides.
**Fix:** Run the matrix on Windows, macOS, and Linux (real hosts or dispatched CI): each cell records app behavior + logs in `worklog.md`; file every deviation as a follow-up entry (fix or Won't Fix with rationale, never silent). Split across sessions by OS if too big for one round; do NOT mark complete on partial matrices.
**Related Files:** `scripts/build/verify_worker_*.py`, `.github/workflows/host-validation.yml`, `docs/migration/windows-validation-runbook.md`, `docs/migration/macos-validation-runbook.md`
**Success:** matrix green on all three systems with log evidence, or deviations filed; the "genuinely complete" bar from the architecture report is met.
**Implementation Difficulty:** Medium (mostly execution time on real hosts, not code)
**Severity:** High (unverified failure handling is what produced the last two outages)
**Priority:** P1 (after PK-1/PK-2 land; the matrix tests them)

### SP-1 - Ship the split: slim installer + downloadable offline pack (owner-approved 2026-10-11)
**Status:** OPEN.
**Description:** Owner approved the split as-is: worker moves out of the installer into the background-downloaded offline pack (real build numbers 2026-10-04: sidecar 96.8MB + worker 124MB = 226MB installer; post-split slim installer ≈102MB by subtraction, pack ≈124MB — beats the plan's 180-200MB guess). No subsystem moves in this phase: detector, filters, engines stay sidecar-side; the installer just stops bundling the worker. PK-1 (handshake), PK-2 (state machine/Settings screen), PK-3 (failure matrix) are the component tasks; this entry tracks the build + publish + first-launch wiring that makes them shippable.
**Fix:** (1) Build split: slim installer config (host + sidecar only) alongside the full-offline installer which keeps bundling the pack (see plan §4.1/§11.9, scripts/windows/full-offline-installer.nsi); verify `tauri.windows-x86_64.conf.json` narrowing + no-non-Windows-binaries assertion still hold. (2) Run the publish pipeline once by hand (runtime-pack-publish.yml, manual dispatch); confirm manifest + pack download from a clean machine. (3) First-launch flow: fresh install works offline on day one (cloud engines usable immediately), pack downloads quietly, features unlock with honest states (no silent dead buttons). (4) Update plan §5 numbers to the real 96.8/124/226 measurements.
**Related Files:** `src-tauri/tauri.windows-x86_64.conf.json`, `.github/workflows/runtime-pack-publish.yml`, `scripts/release/publish_pack_release.py`, `scripts/release/build_pack_manifest.py`, `scripts/windows/full-offline-installer.nsi`, `voice_typer/server/service/offline_pack/`, `docs/plan-runtime-pack-split.md` §4/§5/§11
**Success:** clean-machine install ≈102MB; pack downloads in background and unlocks offline transcription; full-offline installer still one-file-installs; PK-1/2/3 all green on top.
**Implementation Difficulty:** High (build + release + first-launch across three systems)
**Severity:** High (the approved prize: every update halves)
**Priority:** P1 (top of the pack program; WL-1 stays independent)

### SP-2 - Move the sound filter chain to the worker (phase two, owner-approved 2026-10-11)
**Status:** OPEN.
**Description:** Owner-approved follow-up after SP-1 ships: move the sidecar's audio filter chain (denoise/pyrnnoise + enhancement, scipy-backed ≈29MB compressed) into the worker, same message-pattern as transcription; brain forwards raw audio. Detector + engines stay sidecar-side until this proves itself. Known accepted gap: mic-test quality scoring can't run until the pack arrives (shows an honest "engine still downloading" state, per PK-2 machine).
**Fix:** New worker command(s) for filter+score (keep brain-side fallback until proven, then remove per E15); slim the sidecar freeze to nofollow what moved with a loud build failure if anything still imports it; mic-test and live paths use the worker path when the pack is ready, fallback before that; regression tests for filtered/unfiltered parity.
**Related Files:** `voice_typer/server/audio_filters/`, `voice_typer/worker/_ws_commands.py`, `voice_typer/server/worker_client.py`, `scripts/build/build_sidecar_windows.sh`, `voice_typer/client/src/renderer/src/pages/microphone/`
**Success:** slim installer ≈73MB (102 − 29); filtered-audio parity byte-identical or within tolerance; mic test honest pre-pack, scoring post-pack; suites green.
**Implementation Difficulty:** High (timing-sensitive pipeline over a process boundary)
**Severity:** Medium (single biggest remaining installer saving)
**Priority:** P2 (starts after SP-1 ships; do NOT interleave with the split)

---

### FV-31 — tests/ root holds 716 flat test files (243 already live in 26 domain subdirs)
**Status:** ❌ Not Fixed (2026-09-21 FV session: re-confirmed 727 flat root files; the entry's own recommendation is 🟡 Defer — opportunistic migration only when a file is already being edited, since a bulk move is churn-for-churn. No bulk move performed.)
**Description:** Newer test domains get subdirectories, but 716 legacy files still sit flat at the tests/ root. The largest sampled files are single-domain, but that sample missed mid-sized catch-alls: `tests/test_platform_fix_regressions.py`, `tests/test_perf_clipboard_cred_security_fixes.py`, `tests/test_service_vocab_template_privacy_fixes.py` and `tests/test_config_group_fixes.py` mix unrelated domains (see RH-18), so E3 mixing IS present — though the 🟡 Defer guidance still rules out a bulk move. Navigability and ownership cost, not a correctness risk.
**User Impact:** None directly; contributors spend time finding the right test file in a 716-file flat directory.
**Root Cause:** Verified — legacy files never migrated as the subdirs evolved.
**Gain vs Trade-off:** Pure organization; risk-free if done opportunistically (migrate files only when already touched, per E1 create-first).
**If We Do It:** Test layout matches the domain structure that already exists.
**If We Don't:** Navigability cost persists and grows.
**My Recommendation:** 🟡 Defer — opportunistic migration only when files are touched anyway; a bulk move is churn-for-churn.
**Progress:** `None yet.`
**Related Files:**
- `tests/` (716 flat root files vs 243 in 26 subdirs)
**Fix:** Opportunistic migration of root files into existing subdirs when touched (no bulk move). Manual/ scripts stay uncollected by design (no test_ prefix).
**Simplified Fix:** Most new test files are organized into folders by topic, but hundreds of old ones sit loose at the root. Moving them only when already editing them avoids churn while slowly tidying.
**Implementation Difficulty:** 🟡 Medium
**Severity:** 🟢 Low

### FV-37 — Entry modules carry module-top test-seam re-exports (`# noqa: F401`) that attract new patch sites
**Status:** ❌ Not Fixed (2026-09-21 FV session: re-confirmed (`ipc_server.py` 18, `app.py` 10 `noqa: F401`). The entry requires an incremental, never-batch migration tied to E1 create-first; no file in this session's scope needed it. Left for opportunistic migration.)
**Description:** The backend entry modules re-export 15+ names purely so old tests can patch them at the entry-module path, with noqa noise on each. The split was meant to remove this coupling; the re-exports keep the entry module a patch attractor, so every new test is incentivized to patch the wrong place, re-growing the coupling.
**User Impact:** None; maintainability cost.
**Root Cause:** Verified — historical patch sites left pointing at the entry module when the god-module was split.
**Gain vs Trade-off:** Incremental migration (only when already touching a file, rewriting the pinned tests in the same change per E1) vs the current silent growth. Batch-swap is explicitly wrong.
**If We Do It:** Entry modules shrink toward the wiring-only budget and the patch surface stops growing.
**If We Don't:** The attractor persists.
**My Recommendation:** 🟡 Defer — opportunistic, never batch.
**Progress:** `None yet.`
**Related Files:**
- `voice_typer/server/ipc_server.py:11-41`
- `voice_typer/server/app.py:8-83`
- Cross-reference: FV-38 (app.py line budget — the same re-export blocks)
**Fix:** Incremental (only when already touching a file): migrate patch sites to the owning submodule per the C-ARCH-2 shape and drop the re-export; each migration must rewrite the pinned tests in the same change (E1 create-first); do NOT batch-swap.
**Simplified Fix:** Old tests reach into the app's front-door modules to swap out internals. Migrating them to the modules that own those internals — one file at a time, only when already editing it — keeps the front doors thin.
**Implementation Difficulty:** 🟡 Medium
**Severity:** 🟢 Low

---

## RH session — 2026-11-18 (Investigation, Groups 1/2/6/7)

### Wave 3 — deeper pass (IPC/config parity, lifecycle/resources, test hermeticity, packaging/docs)

Wave 3 returned 21 findings. The final Review Wave dropped 2 as false claims (pack-publish API idempotency and draft rolling-tag — release-create `already_exists` is handled at `publish_pack_release.py:552-574`, `--clobber` is present at `:172,487`, the manifest is uploaded once, and `runtime-pack-publish.yml` is `workflow_dispatch`-only with intentional `draft=true`), merged 3 into one doc-drift entry, and corrected severities/numbers. 16 canonical entries follow.

### RH-21 — Mic-level worker slot cleared while its thread is still alive
**Status:** ✅ Fixed (2026-11-29, commits `e61351b47`, `80e392725`): worker slot clears only when its generation and thread identity still own it; spawn/stop/cleanup are serialized under one lock, so a late old worker cannot evict the replacement's slot or registry entry. Slow-publish and late-cleanup tests green.

**Description:** `voice_typer/server/level_monitor/mic_level_push.py:118` unconditionally clears `_state._mic_level_worker_thread = None` and unregisters after a `join(timeout=1.0)`, even if the thread is still alive; `:94` then resets the shared stop bool to `False` and spawns a new worker. The two sibling paths guard correctly: `level_monitor/worker.py:128-136` returns early while the worker is alive, and `recording/capture_audio_worker.py:266-269` clears the slot only when `not is_alive()`.

**User Impact:** A rapid stop→start with a slow `event_bus.publish` can leave two live consumers on the shared coalesce queue, an untracked daemon thread for the session, and a stale thread-registry entry. Level values stay correct thanks to the queue lock — this is CPU/handle hygiene, not wrong data.

**Root Cause:** Verified code shape; the slow-publish reachability is suspected (needs the 1s join to expire before the 0.25s backstop).

**Gain vs Trade-off:** Gain: one worker per session, deterministic cleanup. Trade-off: a generation token adds a small amount of state.

**If We Do It:** A restart cannot resurrect a stopped-but-still-running worker.

**If We Don't:** Repeated start/stop cycles can accumulate threads.

**My Recommendation:** ✅ Implement — mirror the existing sibling pattern.

**Progress:** `None yet.`

**Related Files:**
- `voice_typer/server/level_monitor/mic_level_push.py:92-100,110-124`
- `voice_typer/server/level_monitor/worker.py:119-143`
- `voice_typer/server/recording/capture_audio_worker.py:253-269`

**Fix:** Clear `_mic_level_worker_thread` only when `not t.is_alive()`, exactly as `worker.py:128-136` does, and give each worker a generation token checked at the loop top so a late restart cannot undo a stop. Add a stop→restart test with a deliberately slow `event_bus.publish` asserting exactly one live worker. Keep C-MIC-16/22 semantics intact.

**Simplified Fix:** Do not forget an old microphone-level worker until it has actually stopped, and tag each worker so a new one cannot cancel an old stop.

**Implementation Difficulty:** 🟡 Medium

**Severity:** 🟢 Low

---

### RH-22 — Prewarm timeout bounds the waiter, not the PortAudio stream
**Status:** ✅ Fixed (2026-11-29, commits `2235fb0d3`, `814db2d95`): prewarm timeout sets a cancel flag checked before `stream.start()`; the worker is registered with `ThreadRegistry` using that same cancel Event (2s bounded join) and unregisters on completion. Blocking-open, blocking-start and registration tests green.

**Description:** `voice_typer/server/recording/device_prewarm.py:213-226` spawns a nested daemon that opens/starts/stops/closes an `sd.InputStream` (close only in its own `finally`, `:197-201`). The outer thread waits `result["done"].wait(timeout=2.0)` and returns on timeout with no cancel handle. C-MIC-23 records real WASAPI opens blocking ~12s after idle.

**User Impact:** On a stuck device the OS microphone indicator stays lit after the "prewarm timed out" log, and the late stream open can overlap the first dictation's own open.

**Root Cause:** Verified code shape; a cancel token is absent, so the timeout only controls the observer.

**Gain vs Trade-off:** Gain: no privacy-visible orphan stream. Trade-off: raising the timeout alone would hide the symptom without bounding the resource.

**If We Do It:** A timed-out prewarm closes (or never starts) its stream, so the indicator goes dark.

**If We Don't:** The documented worst case keeps producing an unbounded visibility window.

**My Recommendation:** ✅ Implement — C-MIC-23 already supplies the motivation.

**Progress:** `None yet.`

**Related Files:**
- `voice_typer/server/recording/device_prewarm.py:185-226`
- `tests/fixtures/sleep_seam.py`

**Fix:** Add a cancel flag checked immediately before `stream.start()`; when the outer wait times out, set it so the inner thread closes without starting. Register the inner thread with a stop event and keep the `finally` close. Add a fake-`sd.InputStream` test whose `start()` blocks past the timeout, asserting no started/unclosed stream remains. Keep the 2s timeout unless host evidence justifies changing it.

**Simplified Fix:** If prewarming the microphone takes too long, make sure the attempt is actually abandoned rather than just reporting a timeout while the stream keeps opening.

**Implementation Difficulty:** 🟠 Hard

**Severity:** 🟢 Low

---

### RH-23 — Startup daemons lack a uniform cancellation contract
**Status:** ✅ Fixed (2026-11-29, commits `f9fd812c3`, `3e30e9d23`): in the real app path every startup fire-and-forget daemon registers with the app shutdown Event via `ThreadRegistry.spawn_and_register` with bounded joins; entry guards and shutdown-contract test green. Registry-less fallback remains only for test fakes; vestigial retention stop event removed.

**Description:** `voice_typer/server/startup_sequence/_phases_late.py:178-188,213-219,228-234,243-249,290-299,315-321` and `_phases_early.py:132-136,160-164` spawn roughly ten fire-and-forget daemon threads (autostart-sync, pack-check, extractor-refresh, probe-prewarm, desktop-shortcut, mic-guard, VAD/GTCRN preload, history-retention). Only `_pack_check_task` and `_extractor_refresh_task` receive `_shutdown_event` (`_phases_late.py:204,211,226`); the others have no stop event, no `ThreadRegistry` registration, and no join, so `ThreadRegistry.shutdown_all()` cannot signal them. RACE-020's `_shutting_down` re-checks exist between phases, not inside these threads. `_phases_early.py:388-409` registers `history-retention-apply`, proving the pattern is available but applied inconsistently.

**User Impact:** Best-effort startup work (registry writes, disk sweeps, network probes) can keep mutating OS/config state after `_shutting_down` is set, racing teardown. All are daemons, so process exit is the backstop — bounded but not deterministic, and there is no shutdown log for them.

**Root Cause:** Verified — per-thread ad-hoc spawning added incrementally without a uniform contract. Not a claim that RACE-020 is missing.

**Gain vs Trade-off:** Gain: deterministic drain and shutdown observability. Trade-off: touching startup threads is timing-sensitive; keep the existing phase ordering and daemon semantics.

**If We Do It:** Every startup worker is cancellable and bounded-joined at shutdown.

**If We Don't:** The daemon backstop remains the only guarantee.

**My Recommendation:** 🟡 Try and revert — startup timing changes need careful regression testing.

**Progress:** `None yet.`

**Related Files:**
- `voice_typer/server/startup_sequence/_phases_late.py`
- `voice_typer/server/startup_sequence/_phases_early.py:388-409`
- `voice_typer/server/thread_registry.py:208-218`

**Fix:** Use `ThreadRegistry.spawn_and_register` (or register immediately after start) for every startup daemon, pass `_shutdown_event` uniformly, and check it at each thread's first I/O boundary. Keep the two already-signalled tasks unchanged. Add a shutdown test asserting each registered worker is signalled and bounded-joined. Preserve RACE-020 and C-START-1 ordering.

**Simplified Fix:** Register all the little startup helper threads with the same shutdown tracker, so app exit can tell them to stop instead of relying on them being daemons.

**Implementation Difficulty:** 🔴 Very Hard

**Severity:** 🟢 Low

---

### RH-24 — Permission tests assert callback counts after fixed sleeps
**Status:** ✅ Fixed (2026-11-29, commit `d2ca1cd2d`): permission tests wait on timer/callback Events with a 5s deadline instead of fixed sleeps; DE-32 guard mutation check fails 3 tests as intended. 65 scoped tests green.

**Description:** `tests/test_permissions.py:1014-1131` uses `time.sleep(0.10)` at 1030/1050/1082 against `Timer(interval=0.01)`, and `sleep(0.002)`/`0.05`/`0.03` at 1115/1123/1128 against `interval=0.005`. Assertions such as `assert callback.call_count == 0` (1032) and `assert timer_count["n"] == 1` (1085) depend on those sleeps; `wait_until` appears zero times in the file although `tests/fixtures/wait_helpers.py:34-40` provides it. This is an instance of C-TEST-16 ("do not assert a cross-thread transition with a fixed short wait").

**User Impact:** On a loaded CI worker the 0.10s budget can expire before the Timer fires, so a cancellation-guard test passes trivially (the callback never ran) and the baseline test can flake red.

**Root Cause:** Verified code shape; the false-green consequence is suspected (no reproduced flake).

**Gain vs Trade-off:** Gain: a real race guard. Trade-off: instrumenting a fired-marker event is a small test change.

**If We Do It:** "Not fired yet" can no longer masquerade as "the guard worked".

**If We Don't:** The DE-32 cancellation guard keeps a false-green mode.

**My Recommendation:** ✅ Implement — direct C-TEST-16 compliance.

**Progress:** `None yet.`

**Related Files:**
- `tests/test_permissions.py:1014-1131`
- `tests/fixtures/wait_helpers.py:34-40`

**Fix:** Add a `threading.Event` fired-marker set by the callback/Timer, and `wait_until(marker.is_set, timeout=5.0)` before asserting call counts. Use the same deadline helper for the positive case. Prove the negative by the worker still being in-flight (or the marker never being set after a provable fire), not by elapsed time. No production change.

**Simplified Fix:** Wait for the timer to actually fire with a generous deadline before counting calls, so a slow CI machine cannot make the test pass without testing anything.

**Implementation Difficulty:** 🟢 Easy

**Severity:** 🟡 Medium

---

### RH-25 — numpy lazy-import guard is a no-op in the full suite
**Status:** ✅ Fixed (2026-11-29, commit `e009594d8`): numpy guard runs in a fresh subprocess with no ambient-state skip, plus an eager-import self-check. `vad_policy.py` and `filter_divergence.py` now use lazy numpy so all four original targets stay guarded. 19 + 50 scoped tests green.

**Description:** `tests/test_numpy_lazy_import.py:21-22` returns `False` from `_purge_numpy_and_targets()` when `"numpy" in sys.modules`, and both guard tests gate their entire assertion on `if clean_baseline:` (`:46-49,82-92`). Full-suite collection imports numpy via `tests/fixtures/ipc_test_helpers.py:9`, itself imported by `tests/handlers/conftest.py:7-10`. Therefore under CI's `pytest tests/ -n auto` the numpy-absence assertions never execute; only an isolated single-file run activates them. This is the C-TEST-9 class (hermeticity depending on ambient import state).

**User Impact:** The cold-start guard against reintroducing eager `import numpy` in the audio/transcription path is a no-op in CI; a regression can ship green.

**Root Cause:** Verified.

**Gain vs Trade-off:** Gain: a guard that actually runs everywhere. Trade-off: each test must own its `sys.modules` seam via monkeypatch, or use a subprocess.

**If We Do It:** The import guard fails on a real eager-import regression in any run mode.

**If We Don't:** The regression it was written for is unguarded in CI.

**My Recommendation:** ✅ Implement — makes an existing guard real.

**Progress:** `None yet.`

**Related Files:**
- `tests/test_numpy_lazy_import.py:19-25,81-92`
- `tests/fixtures/ipc_test_helpers.py:9`
- `tests/handlers/conftest.py:7-10`

**Fix:** Stop conditioning assertions on ambient import state: patch the `sys.modules` seam per test with monkeypatch `setitem`/`delitem` (restored in teardown), or run the import in a fresh subprocess. Add a self-check that seeds a deliberately eager import and asserts the guard fails, so a no-op guard cannot persist. Do not rely on `if "<pkg>" in sys.modules` skip guards (C-TEST-9).

**Simplified Fix:** Make each test set up its own clean import state instead of skipping when numpy was already imported by another test during collection.

**Implementation Difficulty:** 🟡 Medium

**Severity:** 🟡 Medium

---

### RH-26 — Collection-time bare `MagicMock` modules carry a pytest-9.2 undo hazard
**Status:** ❌ Not Fixed

**Description:** `tests/conftest.py:15-23` uses `sys.modules.setdefault("pystray", _mock_pystray_collection)` with a bare `MagicMock()`, plus `MagicMock(name="collection_pynput")` for pynput/pyperclip, and mutates `_mock_pystray_collection.Menu.SEPARATOR = "SEP"` globally. `tests/test_logging_formatting.py:19-20` uses the same bare-`MagicMock` pattern. The repo already ships the correct stand-in (`tests/fixtures/mock_modules.py:20-35`, children in real `__dict__`). pytest 9.2 snapshots `target.__dict__` for undo, so patching an auto-created mock child can abort `monkeypatch.undo()` (web-confirmed: `github.com/pytest-dev/pytest/issues/15287`). This is C-TEST-15.

**User Impact:** Order-dependent hermeticity — a child patch on a collection mock can poison later tests on the same xdist worker. Fixtures currently replace these mocks before test bodies, so no failure was reproduced.

**Root Cause:** Verified pattern + documented mechanism; reproduced failure not observed.

**Gain vs Trade-off:** Gain: stable undo semantics across pytest versions. Trade-off: none — the correct helper already exists.

**If We Do It:** All stubbed third-party modules round-trip patch/undo like real modules.

**If We Don't:** The exact failure class behind the 8323-failure CI incident stays reachable.

**My Recommendation:** ✅ Implement — delete the duplicate pattern, use the existing helper.

**Progress:** `None yet.`

**Related Files:**
- `tests/conftest.py:15-23`
- `tests/test_logging_formatting.py:12-20`
- `tests/fixtures/mock_modules.py:20-35`

**Fix:** Register `mock_module(name)` stand-ins at collection via `setdefault`, or delete the collection-time mocks and rely on `mock_heavy_imports_session` / `mock_heavy_imports` which already use `mock_module`. Remove the global `MagicMock` class mutation. Keep C-TEST-14/C-TEST-15 semantics; no `sys.modules` patch of dynamically-proxied package names.

**Simplified Fix:** Use the project's proper fake-module helper at import time instead of dropping raw mock objects into `sys.modules`.

**Implementation Difficulty:** 🟡 Medium

**Severity:** 🟢 Low

---

### RH-27 — conftest is a catch-all with silently swallowed teardown errors
**Status:** ❌ Not Fixed

**Description:** `tests/conftest.py` is 632 lines mixing heavy-import mocks, env/config/HF isolation, log and event-bus state, and multiple independent teardown drainers. Six drainers use `with contextlib.suppress(Exception)` (around lines 362-431) and five more use `except Exception`; an ImportError inside a drain is silently swallowed. The diagnostic thread at `:522-527` is a `daemon=True` thread with no RACE-008 why-comment.

**User Impact:** A leaked thread or failed teardown can survive into later tests without a signal; one edit fans out across unrelated concerns. No user-facing failure.

**Root Cause:** Verified — one cleanup fixture added per past leaked-thread incident, never consolidated (C-STRUCT-1/3, RACE-008).

**Gain vs Trade-off:** Gain: narrow error handling and a discoverable fixture layout. Trade-off: splitting conftest must keep every autouse fixture resolving via re-exports (E1 create-first).

**If We Do It:** Teardown failures are visible and fixtures are organized by concern.

**If We Don't:** The catch-all keeps growing and hides its own failures.

**My Recommendation:** 🟡 Defer — opportunistic split only; narrow the `suppress` blocks when touching this file.

**Progress:** `None yet.`

**Related Files:**
- `tests/conftest.py:1-632` (drains ~356-436, diagnostic thread ~522-527)
- `tests/fixtures/`

**Fix:** Split drain/diagnostic fixtures into focused `tests/fixtures/` modules re-exported by conftest; narrow each `contextlib.suppress(Exception)` to the expected import/teardown exceptions and log anything else; add a thread-leak assertion; add the required one-line RACE-008 why-comment to the daemon snapshot thread. Do not remove protected tags or suppressions that pin real false positives without a documented reason (E13).

**Simplified Fix:** Break the giant test-setup file into topic files, stop silently ignoring all teardown errors, and say why the diagnostic thread is a daemon.

**Implementation Difficulty:** 🟠 Hard

**Severity:** 🟢 Low

---

### RH-34 — Renderer request types lag the command allowlist
**Status:** ❌ Not Fixed

**Description:** `voice_typer/client/src/renderer/src/types/ipc/requests.ts:539-642` defines 93 typed `type:` literals while the Rust renderer allowlist (`src-tauri/src/commands/sidecar_cmds/allowlist.rs:40-179`) has 105 commands. Twelve live commands (including `set_output_volume`, `microphone_test_status`, `provider_list/models/test/set_key/clear_key/set_domain`, `quit_app`, `restart_app`) go through the loose `type: string` overload at `usePython.ts:167`. Server↔Rust IPC parity tests already exist (`tests/test_ipc_command_parity.py`, `test_rust_allowlist_parity.py`, `test_ipc_protocol_cross_language_parity.py`); the gap is only renderer type documentation, which AGENTS.md explicitly says is NOT an allowlist.

**User Impact:** Command-name typos and wrong `data` shapes on those 12 calls compile clean. No runtime break — a type-safety and documentation gap, not a defect.

**Root Cause:** Verified — the union grew incrementally and the loose overload silently absorbs gaps.

**Gain vs Trade-off:** Gain: editor/compile-time checking for the remaining calls. Trade-off: MUST NOT create a third allowlist — parity stays server `_COMMAND_REGISTRY` ↔ Rust `allowed_commands()` only.

**If We Do It:** The typed union covers all renderer-reachable commands; the loose overload remains only for the documented escape-hatch cases.

**If We Don't:** Type drift continues on the 12 calls.

**My Recommendation:** ✅ Implement — type-only change, no runtime behavior.

**Progress:** `None yet.`

**Related Files:**
- `voice_typer/client/src/renderer/src/types/ipc/requests.ts:539-642`
- `voice_typer/client/src/renderer/src/lib/python-bridge/usePython.ts:149-167`
- `src-tauri/src/commands/sidecar_cmds/allowlist.rs:40-179`

**Fix:** Add typed request interfaces for the 12 missing commands and append them to `PythonRequest`. Add a test that parses `requests.ts` literals and asserts they cover the commands the renderer actually calls — do NOT assert equality with the Rust allowlist or introduce a new renderer-side allowlist (critical IPC contract; renderer `types/ipc/` is documentation). Keep the existing server↔Rust parity tests as the only allowlist gate.

**Simplified Fix:** Give the remaining untyped renderer calls proper TypeScript request shapes, without turning the type file into a new permission list.

**Implementation Difficulty:** 🟠 Hard

**Severity:** 🟢 Low

---

### RH-35 — Config pruning runs before migrations and backup, killing legacy branches
**Status:** ❌ Not Fixed

**Description:** `voice_typer/server/config/loader.py:225` calls `_filter_unknown_keys_impl` (which returns only dataclass fields at `:163` and physically rewrites `config.json` at `:162,186`) BEFORE `_run_migrations` (`:243`) and `_backup_before_migration_impl` (`:246`). Migration source keys `sound_volume`, `push_to_talk_hotkey`, `runtime_pack_consent`, `silence_rms_threshold`, `normalize_audio` are absent from the current `Config` dataclass and from `_KNOWN_EXTERNAL_CONFIG_KEYS` (`:112-119`), so the `if key in data` branches in `_migrate_to_v3/v4/v5/v7` (`config_internals/migrations.py:99-205`) are dead on real loads. `tests/config/test_config_schema_migration.py:283-317` calls migrators directly with hand-made dicts and never asserts the load-level warning, giving false confidence. Only `offline_pack_consent` is force-healed (`:255`).

**User Impact:** Users with legacy configs get the generic "ignoring N unrecognized settings" warning instead of the specific per-version explanation, and the pre-migration `.bak` contains already-pruned data, so it cannot restore the original keys. This is data-integrity adjacent and was upgraded to High by the final review.

**Root Cause:** Verified — the unknown-key filter was inserted ahead of the migration runner and nothing preserves migration-source keys.

**Gain vs Trade-off:** Gain: migrations actually execute and backups are meaningful. Trade-off: run migrations on raw parsed data and filter only afterwards, preserving C-CONF-5's single-profile and explicit-migration rules.

**If We Do It:** Legacy configs migrate with their specific warnings and the backup captures the pre-migration file.

**If We Don't:** Those migration branches remain dead code and the backup is misleading.

**My Recommendation:** ✅ Implement — config data integrity.

**Progress:** `None yet.`

**Related Files:**
- `voice_typer/server/config/loader.py:112-119,135,162-186,225,243-255`
- `voice_typer/server/config_internals/migrations.py:99-205`
- `tests/config/test_config_schema_migration.py:283-317`

**Fix:** Compute `unknown_keys` against `cls.__dataclass_fields__ | _KNOWN_EXTERNAL_CONFIG_KEYS | <migration-source keys>`, and run `_run_migrations` on the raw parsed dict with the backup taken before any destructive rewrite; filter only after migrations+backup. Add a load-level test asserting the v7 `_load_warnings` string for a v6 config carrying `sound_volume`, and a test that the `.bak` still contains the removed key. Respect C-CONF-5 (no runtime overwrite of valid settings without a documented reason).

**Simplified Fix:** Migrate old config files before deleting settings the current version no longer knows, and make the backup copy the original file.

**Implementation Difficulty:** 🟠 Hard

**Severity:** 🔴 High

---

### RH-36 — `dictation_lost` event is published with no consumer, contradicting silent recovery
**Status:** ❌ Not Fixed

**Description:** `voice_typer/server/crash_recovery/_store.py:195-209` publishes `{"type": "dictation_lost", ...}` (triggered via `check_on_startup` at `:154` from `startup_sequence/_phases_early.py:345`). The event is registered in `event_bus.py:248`, forwarded by `src-tauri/src/sidecar/ws/event_protocol.rs:73`, and pinned by `tests/test_dictation_lost_message.py`, but grep of the renderer finds zero subscribers and no TS interface or `KNOWN_EVENT_TYPES` entry. Meanwhile `_phases_early.py:348-352` describes startup recovery as "fully silent ... no event-bus notification", and `tests/test_notifications.py:48` / `tests/test_recovery_startup_notify.py:65` pin the user-visible silence.

**User Impact:** One wasted WS frame per recovery detection and a contradictory contract in code. User-visible silence is intact — this finding does NOT claim the owner's silent-recovery decision is violated.

**Root Cause:** Suspected — the event/wire/test were added after the silence decision was recorded; resolution needs an owner choice.

**Gain vs Trade-off:** Gain: one truth for the event. Trade-off: deleting the publish also removes its test and allowlist entry; wiring a consumer would change the silent UX and needs owner approval.

**If We Do It:** Either the dead event is removed everywhere, or it is deliberately wired with a real subscriber and the startup text corrected.

**If We Don't:** A no-op frame stays and maintainers read two conflicting statements.

**My Recommendation:** 🟡 Try and revert — owner decision required; do not "fix" by editing only the comment.

**Progress:** `None yet.`

**Related Files:**
- `voice_typer/server/crash_recovery/_store.py:154,195-209`
- `voice_typer/server/startup_sequence/_phases_early.py:345-352`
- `src-tauri/src/sidecar/ws/event_protocol.rs:73`
- `tests/test_notifications.py:48`, `tests/test_recovery_startup_notify.py:65`

**Fix:** Ask the owner which truth governs. If silence stands, delete the publish, its test, the Rust allowlist entry, the `EVENT_TYPES` entry, and the ipc-reference row. If the event is wanted, add a TS interface, `KNOWN_EVENT_TYPES` entry, and a real renderer subscriber, and correct the startup text. Never resolve by editing only the comment or only the test.

**Simplified Fix:** Decide whether the "dictation was recovered" message should exist at all; if not, remove the dead notification end to end, and if yes, actually show it.

**Implementation Difficulty:** 🟢 Easy

**Severity:** 🟢 Low
