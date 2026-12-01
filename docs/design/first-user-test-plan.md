# First-user install test plan (clean profile, owner-clicked CI)

This is the runbook for validating a published build on a Windows user profile
that has never seen the dev checkout. It was prepared without running either
workflow or installing anything; every "EXPECTED" line below is a grep anchor
taken from the shipping code, not a captured log. Results on a real machine are
**UNVERIFIED** until the owner performs the steps and sends the evidence back.

## 0. Hosting decision (verified, no change needed)

`gh repo view --json visibility,isPrivate,url,nameWithOwner` returned
`PUBLIC` / `isPrivate=false` / `AbdallahIsDev/Lausu`. Unauthenticated users can
therefore download GitHub Release assets; no second hosting account is needed.
The app's own code resolves these exact URLs:

| Purpose | URL | Source |
| --- | --- | --- |
| Primary manifest | `https://github.com/AbdallahIsDev/Lausu/releases/latest/download/pack-manifest.json` | `voice_typer/server/service/update_check_urls.py:14` via `branding.APP_REPO` |
| Rolling manifest (fallback) | `https://github.com/AbdallahIsDev/Lausu/releases/download/offline-pack/pack-manifest.json` | same file, line 20 |
| Pack archive | the manifest URL's directory + `pack-<version>.zip` | `voice_typer/server/service/update_check.py:124-131` |

A GitHub **pre-release is not "latest"**. The pack workflow therefore publishes
BOTH the versioned pre-release tag and the rolling `offline-pack` tag; the
rolling release is never a draft (draft assets are not downloadable). The
manifest is fetched over HTTPS; `offline_pack/gates.py:69-97` allowlists
`github.com`, `objects.githubusercontent.com` and `codeload.github.com`, and
`download.py:49` checks the URL before streaming. The SHA-256 comparison in
`download.py:278-302` runs before `install_offline_pack`; installation hashes
every file again (`install.py:137-149`). Nothing from the archive is executed
before those comparisons pass. No signature verification is claimed on Windows.

## 1. Data isolation: installed app vs dev app

Both builds resolve paths from the **same Windows user profile**, so on the
owner's account an installed app would read and overwrite the dev profile:

| Data | Installed + dev path (same user) | Authority |
| --- | --- | --- |
| Config, history DB, recovery, settings | `%APPDATA%\lausu` (or legacy `~/.lausu` if it exists — it wins) | `config_internals/paths.py:186-241` |
| Logs | `%APPDATA%\lausu\logs\lausu.log`, `lausu-rust.log`, `worker.log` | `server/log/paths.py:78-133`, `src-tauri/src/platform/logging/init.rs:62` |
| Runtime pack | `%LOCALAPPDATA%\lausu\runtime-pack\<version>\` (fallback `%APPDATA%\lausu\runtime-pack`) | `offline_pack/core.py:91-138` |
| Speech models / translation GGUF | shared Hugging Face hub cache (`HF_HUB_CACHE`, default `~/.cache/huggingface/hub`); legacy read-only copy at `%APPDATA%\lausu\huggingface\hub` | `model_availability.py:21-39`, `translation/paths.py:37-40` |
| Translation runtime (manual installs) | `%APPDATA%\lausu\translation`; published builds resolve it from the pack's `translation/vulkan/` then `translation/cpu/` subtrees | `translation/paths.py:106-185` |

Env overrides (`VOICE_TYPER_CONFIG_DIR`, `VT_PACK_ROOT`, `HF_HOME`,
`LAUSU_TRANSLATION_MODEL`, `LAUSU_TRANSLATION_RUNTIME`) can redirect each one.
**Safe test:** use a SECOND Windows local account. Its `%APPDATA%`,
`%LOCALAPPDATA%` and `~/.cache` are separate, so the dev profile is untouched.
Windows 10 Pro 25H2 is present; Windows Sandbox is edition-supported, but its
feature state is **UNVERIFIED** (the read-only query required elevation). Sandbox
is disposable and loses settings on close — use it only for a first-launch
smoke test, not for the full acceptance script.

## 2. Owner's GitHub clicks, in order

Every dispatch below is `workflow_dispatch` only (C-CI-4). Nothing runs on a
push.

### 2a. Publish the runtime pack (Windows only)

Actions → **runtime-pack-publish** → *Run workflow* (branch `main`):

| Input | Value | Why |
| --- | --- | --- |
| `pack_version` | next integer (e.g. `1`) | names `lausu-runtime-pack-1-<triple>.zip` and the downloader alias `pack-1.zip` |
| `tag` | e.g. `pack-v1` | release the assets attach to |
| `primary_triple` | `x86_64-pc-windows-msvc` | the zip that `pack-manifest.json` hashes |
| `app_version` | the version being shipped (X.Y.Z) | must equal `voice_typer.__version__` or `publish` stops |
| `targets` | **`windows-x64`** (default) | scope switch; see below |
| `prerelease` | checked (default) | the rolling `offline-pack` tag is always updated too |
| `draft` | **unchecked** | a draft's assets are not downloadable and skips verification |
| `sign` | unchecked if no signing secrets | with `sign=true` and no secrets the run fails in seconds |

`targets` is a choice list: `windows-x64` (default), `windows-x64,linux-x64`,
`windows-x64,macos-arm64,macos-x64`,
`windows-x64,linux-x64,macos-arm64,macos-x64`. Only the legs you name are
built; the manifest lists only the triples that were built. `primary_triple`
must be one of them, otherwise the run stops in the `prepare` job in seconds.

Jobs, in order, and what a green run means:

1. **Resolve target scope** — resolves the slugs, rejects an unknown one or a
   non-integer `pack_version` in seconds. No build.
2. **Build worker (<triple>)** — the ~1h47m Nuitka freeze; ends by uploading
   `worker-exe-<triple>` (7 days). Fails fast if `sign=true` without secrets or
   if the worker exceeds 200 MB.
3. **Assemble pack (<triple>)** — downloads the worker, fetches the pinned
   llama.cpp runtimes (Windows only), runs `assemble_runtime_pack.py`, uploads
   `runtime-pack-<triple>`.
4. **Write manifest + publish release** — builds `pack-manifest.json` +
   `pack-sha256sums.txt` + the `pack-<n>.zip` alias and publishes the
   versioned tag AND the rolling `offline-pack` tag.
5. **Verify just-published pack with the app's own gates** — re-downloads both
   tags, compares them byte-for-byte, and installs the archive through
   `install_offline_pack`.

### 2b. If a job fails: "Re-run failed jobs", not a full re-dispatch

Run page → **Re-run failed jobs** is the correct button for every failure
EXCEPT a failure inside **Build worker**:

| Failing job | What to click | Cost |
| --- | --- | --- |
| Assemble pack / Write manifest / Verify | **Re-run failed jobs** and tick *"Re-run all jobs"* OFF | seconds-to-minutes; reuses `worker-exe-<triple>` |
| Build worker | **Re-run failed jobs** (it re-runs the dependents too) | the ~2h freeze again |

If GitHub's "Re-run failed jobs" refuses because a dependency artifact expired
(7 days), re-dispatch the workflow with the same inputs.

### 2c. Build the Windows installer (after 2a is green)

Actions → **Build Windows** → *Run workflow*:

| Input | Value | Why |
| --- | --- | --- |
| `app_version` | the same X.Y.Z as 2a | compared with the published pack range |
| `pack_version` | the same integer as 2a | the pre-bundle gate fails on mismatch |
| `sign` | unchecked if no signing secrets | |

The run's **Post-build verification gate** step now also fails if
`src-tauri/resources/pack-compatibility.json` is still the dev placeholder
(empty `manifest_sha256`) or does not match the published manifest. That is
deliberate: a placeholder must never ship.

### 2d. What to download

Open that Build Windows run → Artifacts → download **`Lausu-Windows-Installer`**
(NSIS `.exe`). Optional evidence: `Lausu-Windows-SHA256SUMS`,
`Lausu-Windows-Pack-Compatibility`, `Lausu-Windows-Gate-Output`,
`Lausu-Windows-Third-Party-Notices`.

**Do NOT install** from `windows-worker-exe`, `windows-sidecar-exe`, `Lausu-Windows-Sidecar-Binaries`, `runtime-pack-*` artifacts, the raw `pack-<n>.zip` release asset, or `pack-manifest.json`. Those are build inputs; the app downloads the pack itself.

## 3. Second-user test checklist (prepare → install → first launch)

Verified against `main` at `2841ea6fd` on 2026-12-01. Screen strings are the
shipping English copy; log anchors are grep fragments from the code, so exact
values depend on the run.

### 3a. Read this first: two verified blockers

Both were reproduced from the code and from the owner's own `lausu.log`, and
neither is fixed in this round.

1. **The pack manifest cannot be fetched.** The primary URL
   (`releases/latest/download/pack-manifest.json`) 302s to the `v1.1.0` release,
   which carries no pack asset, so it answers **404**. The fallback
   (`releases/download/offline-pack/pack-manifest.json`) 302s to
   `release-assets.githubusercontent.com`, which is **not** in the pack
   allowlist (`offline_pack/gates.py:89` adds only `github.com`,
   `objects.githubusercontent.com`, `codeload.github.com`), so the fetch is
   refused as an SSRF redirect target. Live check: `curl -sI` on the fallback
   returns `302 -> https://release-assets.githubusercontent.com/...`.
2. **Therefore no offline engine installs itself on the test account**, and
   local dictation stays unavailable. Cloud and browser-plugin dictation are
   unaffected.

Expect rows 3, 5 and 9 of §4 to fail on this build for that reason alone. Run
the test anyway if the goal is to capture the failure evidence; fix blocker 1
first if the goal is a green first run.

### 3b. Prepare (~10 minutes, owner)

1. **Free space on the test user's system drive:** at least 2 GB. The pack gate
   requires 630 MB (`OFFLINE_PACK_REQUIRED_MB`, `offline_pack/core.py:69`) and
   Parakeet is 740 MB (`gguf_model_registry.py:48-56`).
2. **Create the account:** Settings → Accounts → Family & other users → Add
   someone else to this PC → create a **local** account with administrator
   rights (the NSIS installer elevates). Sign out, sign in as that user. Its
   `%APPDATA%`, `%LOCALAPPDATA%` and `~/.cache` are separate, so the dev profile
   is untouched.
3. **Stage the model** (only if testing model detection). A second user cannot
   read `C:\Users\11\`, so copy through `C:\Users\Public` first — exact commands
   in §4a.
4. Copy the installer `.exe` into the test user's Downloads folder.

### 3c. Install

1. Double-click the `.exe`. Windows shows **"Windows protected your PC"** because
   the installer is unsigned: click **More info** → **Run anyway**.
2. Accept the UAC prompt, then the Components page. Leave
   **"Include the offline engine pack"** ticked; it writes
   `include_offline_engine_pack: true` to `%LOCALAPPDATA%\lausu\installer-state.json`
   and the launch-time check reads it back (`installer_state.py:96-121`).
3. Finish the installer and let it start the app.

### 3d. First launch: what you should see

| Moment | What appears | Why |
| --- | --- | --- |
| First paint | Main window paints; tray icon appears; the status pill shows the real state | Startup banner and host init |
| Onboarding, step 1 | Welcome → Consent → Model → Hotkey. **Nothing downloads by itself on the model step.** | `ModelStep.tsx:60-63`: the app never auto-downloads a model |
| Model step | Rows show **Select** when the file is already on disk, **Download** when it is not | `ModelStep.tsx:184` reads `modelStatus[name].downloaded` |
| Shortly after the sidecar connects | A **sticky info toast titled "Voice update"**: "Local dictation needs the offline speech engine (~118 MB). It downloads automatically." | `offline_pack_missing` → `usePackUpdateToast` |
| If a transfer starts | The same toast switches to "Downloading voice pack N% — X MB/s, Ys remaining" with **Cancel** and **View details** | `pack.downloadingDetailed` |
| On failure | Error toast "The update manifest is unavailable. Local dictation will not work until it is published." with **Retry** | `pack.failReasonManifestUnavailable`; this is the expected state until blocker 1 is fixed |
| Pressing the hotkey with no pack | Toast + OS notification "Offline pack is not installed. Open Settings to download it." | `dictation_notices.py:26` |

The download is **not silent** today: it is automatic, but it always shows a
sticky toast with a live percentage.

### 3e. Open the log folder

There is **no** Settings button for this. The in-app "View logs" action exists
only on the renderer's crash screen (`globalErrorHandler.ts:344`), and
Settings → Advanced → Diagnostics shows the config directory plus a
**Copy diagnostics** button. On the test account, open the folder directly:

- `Win+R` → `%APPDATA%\lausu\logs` → Enter.

Files written there: `lausu.log` (sidecar), `lausu-rust.log` (Tauri host),
`worker.log` (only exists once a worker runs, i.e. after a pack install),
`lausu-crash-buffer.log` (crash/VEH tail). Each is a single file, truncated in
place at 40 MB (`_log_constants.py:9`, mirrored in `util::LOG_MAX_BYTES`);
files older than 7 days or larger than 25 MB are deleted at the next start.

### 3f. What to send back

The four files in §3e copied in full (not screenshots of the tail), the
wall-clock time of the action that failed, a screenshot of the toast or screen,
and `%LOCALAPPDATA%\lausu\runtime-pack\` listed (or noted as absent). For a
pack failure also send `%APPDATA%\lausu\installer-state.json`.

## 4. Acceptance script (expected screen + log anchors)

Each row is a manual action. "PASS" requires BOTH the screen and the log anchor.
Lines are grep fragments from the current source; exact values depend on the run.

| # | Action | Expected screen / state | Expected log anchor |
| --- | --- | --- | --- |
| 1 | First launch | Main window opens; no white screen; tray icon appears; status pill shows real state (not "connected but empty") | `[STARTUP] logging initialized` (first line, trailing `session=`), `{APP_NAME} starting \| model=`, `[HOTKEY] Registering:` |
| 2 | Onboarding | Consent steps appear once; microphone defaults to System Default (no pre-selected device); finish lands on Home | `[CONFIG] …` load line; `config.json` exists under `%APPDATA%\lausu` |
| 3 | Pack download | Sticky "Voice update" toast appears within ~1 s of connect; today it ends in the red "update manifest is unavailable" toast (blocker 1, §3a) instead of Ready | `[PACK] offline transcription pack not installed, checking for a download in background`, then `[UPDATE] remote pack manifest not published yet ... pack-manifest.json` (DEBUG, hidden at INFO) and `[UPDATE] Manifest fetch failed (SSRF block on redirect target ... release-assets.githubusercontent.com ...)` (WARN) |
| 4 | Model detection (copied Parakeet) | Model step lists Parakeet with **Select**, not **Download**; no download progress, no consent dialog | no log line at INFO; the detection is silent (`model_availability.is_available` → size compare). Only a failed load logs a WARN |
| 5 | First local dictation | Press the configured hotkey; bubble shows recording; press again; text pastes into a focused text field exactly once; History row appears | `[DICTATION] start requested (cycle=#…, origin=…)`, `[HOTKEY] Registering OK:`, `worker_started` relay in `worker.log` |
| 6 | Translation setup | Enable translation with a target language; translator GGUF downloads with consent; `llama-server` starts on first translated dictation; original text kept if it fails | translator model files in HF cache; `%APPDATA%\lausu\translation\llama-server.log` contains the runtime start; pack has pinned `translation/vulkan/llama-server.exe` (CPU fallback under `translation/cpu/`) |
| 7 | Offline | Disconnect network; relaunch; local dictation still works; no error toast about the pack | `[UPDATE] no pack manifest published yet` OR offline fetch failure handled without crash; no `offline_pack_corrupt` |
| 8 | Quit | Close via window X **and** separately via tray quit; both exit cleanly, no orphan worker/sidecar | `[EXIT-SHUTDOWN]`-style shutdown lines; no `lausu-worker` process remains |
| 9 | Relaunch | Reopen; last-used state restored; no second pack download | `[PACK] pack <n> verified against …` / pack existence check, no new `[UPDATE] background download started` |
| 10 | Code-only update N → N+1 | Install a newer NSIS over the old one with the SAME `pack_version`; pack is NOT re-downloaded; History/config survive | old `%LOCALAPPDATA%\lausu\runtime-pack\<n>` unchanged; no new pack install line; app version in `starting \|` banner changed |
| 11 | Pack bump (optional) | Dispatch a new pack version N+1; app detects update, downloads and swaps atomically; no mixed files | new `[PACK] installed pack <n+1>`; old version dir removed by the swap |

### 4a. Copying an already-downloaded Parakeet (verified file facts)

The production catalogue expects **one** file: repo
`handy-computer/parakeet-ultra-gguf`, file `parakeet-ultra-Q8_0.gguf`,
quantization **Q8_0**, **740,363,168 bytes**
(`gguf_model_registry.py:48-56`). An ONNX Parakeet copy is **not** recognised:
nothing in the shipping path resolves ONNX for Parakeet, and the registry holds
no ONNX repo id.

The app looks in the shared Hugging Face cache, resolved by
`huggingface_hub` itself — `HF_HOME` if set, otherwise
`%USERPROFILE%\.cache\huggingface\hub` (`asr_setup.ensure_hf_env` never forces
`HF_HOME`; `model_availability.shared_hub_dir`). The folder layout is fixed:

```
models--handy-computer--parakeet-ultra-gguf\
    refs\main                                     <- commit hash, one line
    snapshots\<commit>\parakeet-ultra-Q8_0.gguf   <- the weights
```

On Windows there is no `blobs\` directory: `HF_HUB_DISABLE_SYMLINKS` is set, so
the weights sit in the snapshot folder itself. Acceptance is a **size compare
only** (`transcription_download.py:226-232`); no hash is recomputed at
detection time.

As the owner, stage it where the second user can read it:

```bat
robocopy "%USERPROFILE%\.cache\huggingface\hub\models--handy-computer--parakeet-ultra-gguf" ^
         "C:\Users\Public\parakeet-ultra-gguf" /E
```

Then, signed in as the **test user**, copy it into that user's own cache:

```bat
mkdir "%USERPROFILE%\.cache\huggingface\hub" 2>nul
robocopy "C:\Users\Public\parakeet-ultra-gguf" ^
         "%USERPROFILE%\.cache\huggingface\hub\models--handy-computer--parakeet-ultra-gguf" /E
```

Check the size before trusting it: `parakeet-ultra-Q8_0.gguf` must be exactly
`740,363,168` bytes. Start the app **after** the copy (a running app caches the
verdict for 30 s). Onboarding then shows the Parakeet row with **Select**; there
is no "use existing" prompt — it simply stops offering a download.

## 5. Reset after a failed first launch

1. Quit the app from the tray, then close any `lausu-worker*` / sidecar processes.
2. Settings → Apps → Installed apps → uninstall the app.
3. Only if a clean retry is needed, in the **new test user's** profile delete the directories the installer created: `%APPDATA%\lausu` and `%LOCALAPPDATA%\lausu`. Do not delete the owner's dev profile or the shared HF hub cache.
4. Reinstall the same artifact and repeat from step 1.

## 6. What to send back on failure

### 6a. If a workflow run fails (before you even install)

For each red job, the run page → the failed job → **the step log**, plus:

- the run URL (`https://github.com/AbdallahIsDev/Lausu/actions/runs/<id>`),
- the job name (`Build worker (x86_64-pc-windows-msvc)` / `Assemble pack (...)` /
  `Write manifest + publish release` / `Verify just-published pack ...`),
- the failing step name and the last ~50 lines of its log,
- the dispatch inputs you used (paste the table row values, especially
  `targets`, `pack_version`, `primary_triple`, `sign`, `draft`).

The post-freeze jobs run on a bare Python with no app dependencies, so an
`ImportError`/`ModuleNotFoundError` there is a release-tooling bug (it is
covered by `tests/release/test_bare_interpreter_scripts.py` locally) — send the
traceback verbatim.

### 6b. If the installed app fails

- The log files listed in §3e, copied in full (not screenshots of the tail), with the wall-clock time of the failing action. `worker.log` only exists once a worker has run, so its absence is itself evidence.
- The screenshot of the failing screen and the expected row number from §4.
- The GitHub run URL for both workflows and the artifact name downloaded.
- Exact strings typed/spoken and the focused application at paste time.
- For pack failures: the contents of `%LOCALAPPDATA%\lausu\runtime-pack\<version>\pack-manifest.json` and the `pack-<version>.partial` file size (do not upload the whole archive).
- For translation failures: `%APPDATA%\lausu\translation\llama-server.log` plus whether the GPU was enabled.
