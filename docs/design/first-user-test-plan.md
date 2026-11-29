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

## 3. Clean-user install steps

1. On the owner's Windows machine: Settings → Accounts → Family & other users → Add someone else to this PC → create a **local** account (administrator if installer elevation is needed). Sign out and sign in as that user.
2. (Optional smoke only) `Win+R` → `WindowsSandbox.exe`. Availability is UNVERIFIED on this machine; the sandbox discards all state when closed.
3. Copy `Lausu-Windows-Installer`'s `.exe` into the new user's Downloads folder.
4. Double-click. If Windows says "Windows protected your PC", click **More info** → **Run anyway** (expected for an unsigned installer; with `sign=true` the publisher should be shown instead).
5. Approve the microphone privacy prompt when the app first asks. Do not change any dev profile files.
6. Logs to collect afterwards (in the new user's profile):
   - `%APPDATA%\lausu\logs\lausu.log`
   - `%APPDATA%\lausu\logs\lausu-rust.log`
   - `%APPDATA%\lausu\logs\worker.log`
   - `%APPDATA%\lausu\translation\llama-server.log`
   - UI: Settings → About & Privacy → View Main Log / Open Log Folder.

## 4. Acceptance script (expected screen + log anchors)

Each row is a manual action. "PASS" requires BOTH the screen and the log anchor.
Lines are grep fragments from the current source; exact values depend on the run.

| # | Action | Expected screen / state | Expected log anchor |
| --- | --- | --- | --- |
| 1 | First launch | Main window opens; no white screen; tray icon appears; status pill shows real state (not "connected but empty") | `[STARTUP] logging initialized` (first line, trailing `session=`), `{APP_NAME} starting \| model=`, `[HOTKEY] Registering:` |
| 2 | Onboarding | Consent steps appear once; microphone defaults to System Default (no pre-selected device); finish lands on Home | `[CONFIG] …` load line; `config.json` exists under `%APPDATA%\lausu` |
| 3 | Pack download | Models/Settings shows pack downloading with progress, then Ready; first dictation may wait for it | `[UPDATE] background download started for pack` with `https://github.com/AbdallahIsDev/Lausu/releases/.../pack-<n>.zip`; `[PACK] installed pack <n> at …\runtime-pack\<n>` |
| 4 | Model download (Parakeet) | Models page offers Parakeet; explicit download shows progress; consent gate only at the action; then Active | ASR download log under `lausu.log`; model files appear in the shared HF hub cache, not `%APPDATA%\lausu\translation` |
| 5 | First local dictation | Press the configured hotkey; bubble shows recording; press again; text pastes into a focused text field exactly once; History row appears | `[DICTATION] start requested (cycle=#…, origin=…)`, `[HOTKEY] Registering OK:`, `worker_started` relay in `worker.log` |
| 6 | Translation setup | Enable translation with a target language; translator GGUF downloads with consent; `llama-server` starts on first translated dictation; original text kept if it fails | translator model files in HF cache; `%APPDATA%\lausu\translation\llama-server.log` contains the runtime start; pack has pinned `translation/vulkan/llama-server.exe` (CPU fallback under `translation/cpu/`) |
| 7 | Offline | Disconnect network; relaunch; local dictation still works; no error toast about the pack | `[UPDATE] no pack manifest published yet` OR offline fetch failure handled without crash; no `offline_pack_corrupt` |
| 8 | Quit | Close via window X **and** separately via tray quit; both exit cleanly, no orphan worker/sidecar | `[EXIT-SHUTDOWN]`-style shutdown lines; no `lausu-worker` process remains |
| 9 | Relaunch | Reopen; last-used state restored; no second pack download | `[PACK] pack <n> verified against …` / pack existence check, no new `[UPDATE] background download started` |
| 10 | Code-only update N → N+1 | Install a newer NSIS over the old one with the SAME `pack_version`; pack is NOT re-downloaded; History/config survive | old `%LOCALAPPDATA%\lausu\runtime-pack\<n>` unchanged; no new pack install line; app version in `starting \|` banner changed |
| 11 | Pack bump (optional) | Dispatch a new pack version N+1; app detects update, downloads and swaps atomically; no mixed files | new `[PACK] installed pack <n+1>`; old version dir removed by the swap |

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

- The four log files listed in §3, copied in full (not screenshots of the tail), with the wall-clock time of the failing action.
- The screenshot of the failing screen and the expected row number from §4.
- The GitHub run URL for both workflows and the artifact name downloaded.
- Exact strings typed/spoken and the focused application at paste time.
- For pack failures: the contents of `%LOCALAPPDATA%\lausu\runtime-pack\<version>\pack-manifest.json` and the `pack-<version>.partial` file size (do not upload the whole archive).
- For translation failures: `%APPDATA%\lausu\translation\llama-server.log` plus whether the GPU was enabled.
