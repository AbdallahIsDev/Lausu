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

1. Land the reviewed code on `main`.
2. Actions → **runtime-pack-publish** → *Run workflow*:
   - `pack_version`: next integer (e.g. `1`)
   - `tag`: e.g. `pack-v1`
   - `primary_triple`: `x86_64-pc-windows-msvc`
   - `app_version`: the version being shipped (X.Y.Z, e.g. `1.0.0`)
   - `prerelease`: checked (default)
   - `draft`: **unchecked** (checked skips the verification job and makes assets undownloadable)
   - `sign`: unchecked if no signing secrets are configured
   - wait for **Verify just-published pack with the app's own gates** to be green. It downloads both just-published tags, compares the manifests byte-for-byte, and installs the pack through the app's own `install_offline_pack`.
3. Actions → **Build Windows** → *Run workflow*:
   - `app_version`: the same X.Y.Z used in step 2
   - `pack_version`: the same integer used in step 2 (the job fails if the installer's compatibility metadata does not match the published manifest)
   - `sign`: unchecked if no signing secrets are configured
   - wait for the **Post-build verification gate** to pass.
4. Open that Build Windows run → Artifacts → download **`Lausu-Windows-Installer`** (NSIS `.exe`). Optional evidence: `Lausu-Windows-SHA256SUMS`, `Lausu-Windows-Pack-Compatibility`, `Lausu-Windows-Gate-Output`, `Lausu-Windows-Third-Party-Notices`.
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

- The four log files listed in §3, copied in full (not screenshots of the tail), with the wall-clock time of the failing action.
- The screenshot of the failing screen and the expected row number from §4.
- The GitHub run URL for both workflows and the artifact name downloaded.
- Exact strings typed/spoken and the focused application at paste time.
- For pack failures: the contents of `%LOCALAPPDATA%\lausu\runtime-pack\<version>\pack-manifest.json` and the `pack-<version>.partial` file size (do not upload the whole archive).
- For translation failures: `%APPDATA%\lausu\translation\llama-server.log` plus whether the GPU was enabled.
