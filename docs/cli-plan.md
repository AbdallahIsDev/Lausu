# Lausu CLI Expansion — Living Plan

This is the **single** living CLI document. It consolidates `docs/cli-audit.md` (committed at `8279d3f1c` + addendum `69dd78cf9`) and all interview decisions. It is updated after every owner answer. Nothing here is implementation code.

## Tracker (updated after every answer)

| # | Item | State | Decision / reason |
|---|---|---|---|
| 1 | Public command grammar prefix | DECIDED | Every public command is `lausu <command> [flags]`; never `python -m ...`. |
| 2 | Exact command names / aliases / top-level flags | DECIDED (D-GRAMMAR) | Noun-verb, **no aliases in v1**; `--dev`/`--hidden` are app flags; `--version` added (section 4.5). Full tree section 6. |
| 3 | Users | DECIDED | Agents priority 1; humans priority 2; ships to ALL users. |
| 4 | CLI vs MCP | DECIDED | Plain CLI only; MCP out of scope. |
| 5 | General settings exposed | DECIDED (owner A) | **FOUR** keys: `autostart`, `fast_startup`, `show_notifications`, `model_idle_unload_minutes`. App Language excluded (GUI-only, owner A). |
| 6 | Plugin visibility | DECIDED (owner B) | CLI mirrors the app secret-toggle gate exactly; NOT build-type gated. Visible only while gate open. |
| 7 | Output default | DECIDED (D1) | JSON default; `--human` readable view. |
| 8 | Success/failure | DECIDED (D1) | `status` success/failure + message + stable code; exact exit map section 5.1. |
| 9 | Destructive actions | DECIDED (D2) | Reads/adds free; destructive need `--yes`; `--dry-run` previews; clear needs `--confirm-count`. |
| 10 | History privacy | DECIDED (D3) | Readable by default; no toggle, access log or row cap; local-only. |
| 11 | Plugin output rule | DECIDED (owner B + batch 2) | Gate closed - zero plugin tokens in commands/help/guide/errors/settings; stored History model labels mirror the GUI's real label (owner batch 2); gate open - real names/targets; two-state scan test. |
| 12 | Dictionary/translation-fixing workflow | DECIDED (Q12) | Six tools, language-agnostic, test-before-save, conflict check `already_exists`. |
| 13 | History reading | DECIDED (Q13) | 20 default, `--cursor`, filters, max 500, diff, `search_history`. |
| 14 | Analytics fields / totals | DECIDED (D-CROSS) | Exact DB totals from one backend aggregator; GUI fixed too; local-day definition (section 4.1). |
| 15 | Model download | DECIDED (Q15) | Existing progress/pause/resume/cancel/checksum + free-space check; no metered detection. |
| 16 | Media limits | DECIDED (Q16) | No cap; warning above 2 h, job continues, no `--allow-long` (section 5.8). |
| 17 | Mic selection | DECIDED (D-MIC) | Canonical list, stable IDs, System Default first, no fallback. |
| 18 | Agent docs | DECIDED (D-DISCOVERY) | `help --json` generated from section 6 table + `agent-guide`; no skill/harness file. |
| 19 | Testing | DECIDED | RED/GREEN at CLI entry, fakes only at transport; section 7. |
| 20 | Phased rollout | DECIDED | Phases with dependencies and DoD in section 8; deferred section 9. |
| 21 | Translation switch | DECIDED | `translation_enabled`, 8 targets, global switch + retranslate. |
| 22 | Engine selection | DECIDED (owner B) | `models select local|cloud`, plus `plugin <id>` only while gate open; canonical write releases previous engine. |
| 23 | Dictation start | DECIDED | No start command; status/stop/cancel only (C-START-USER-1). |
| 24 | Completions | DECIDED | Deferred (additive later). |
| 25 | Mic edge cases | DECIDED (D-MIC) | Empty list, disappear mid-session, default change, duplicate names (section 5.2). |
| 26 | Retranslation storage | DECIDED | Preview default, `--save` adds version, original never lost, GUI unchanged. |
| 27 | History export | DECIDED | `--out`, `jsonl|csv`, streaming, skip report, overwrite needs `--yes`. |
| 28 | Applied-rules field | DECIDED | Additive nullable field; no merge into other stores. |
| 29 | Translation versions migration | DECIDED | Additive table, schema v8, old rows untouched. |
| 30 | Bare `lausu` fix | DECIDED | Installed/release only; debug rejected with exact message. |
| 31 | Final commit removes `docs/cli-audit.md` | DECIDED | Section 12. |
| 32 | Media warning contract | DECIDED (owner) | `MEDIA_LONG_WARNING_SECONDS = 7200`, advisory, no flag. |
| 33 | Additions beyond owner list | DECIDED (owner batch) | Keep all seven; section 6.3. |
| 34 | `history clear` safety | DECIDED (owner batch) | Count confirmation + mandatory local backup; section 6.4. |
| 35 | Windows terminal / UTF-8 / RTL | DECIDED | Section 4.2: UTF-8 no BOM, bidi-safe `--human`, Arabic tests. |
| 36 | App Language in CLI | DECIDED (owner A) | Removed from CLI entirely; GUI-only. |
| 37 | CLI-to-app connection | DECIDED (evidence) | Endpoint file + role-tagged WS + Python least-privilege allowlist; section 5.0. |
| 38 | Plugin gate source of truth | DECIDED (owner B) | CLI asks running app every command (new `cli_gate_state`, allowlisted); never caches/reads env or file itself; CLI cannot toggle gate. |
| 39 | Time zone / day boundary | DECIDED (evidence) | App uses LOCAL day; one backend function for CLI + aggregator; no UTC-day question needed (section 4.1). |
| 40 | `--version` top-level flag | DECIDED | Plain + `--json`; version from `pyproject.toml:27`, synced by `scripts/build/sync_versions.py`. |
| 41 | App-not-running behavior | DECIDED (owner batch 2) | CLI auto-starts the app hidden, polls the endpoint with a deadline, never opens a window or microphone; §5.9. |
| 42 | History model labels while gate closed | DECIDED (owner batch 2) | Mirror the GUI's real label even while hidden (`formatSourceDisplayName`, `lib/utils/format.ts:138-167`); neutral `"Dictation model"` stays only as fallback for unrecognised labels; §5.10. |
| 43 | A CLI frame is bounded by FIELD, not only by command name | AGENT-PROPOSED (needs owner approval) | What it means: the settings allowlist is enforced by the server on `role=cli` (`ipc/cli_policy.py`) - `set_config` refuses everything outside the seven keys and the config-shaped reads are filtered - because a same-user process that read the endpoint file can speak the protocol without the CLI, so a CLI-side filter proves nothing. Why it is not an owner decision: the owner ruled that the gate must be server-side; the key lists themselves (writable seven as applied, the read-only set, the gate-hidden fields including `loaded_via`, the never-visible name families) are this agent's reading of §6.5. |
| 44 | `history clear` and dictionary/snippet edits get their own app-side commands | AGENT-PROPOSED (needs owner approval) | What it means: new commands `cli_history_clear` (exact count check + backup inside the app) and `cli_dictionary_apply` (one entry at a time, `conflict` when the GUI changed the list meanwhile), because `clear_history`/`delete_history`/`restore_history` stay unreachable from a CLI frame and whole-list `save_vocabulary` could clobber a newer GUI edit. Why it is not an owner decision: the owner required that every write name one allowlisted app-side route; inventing these two names and their semantics widens the registry contract. |
| 45 | `plugins_visible` is absent while the gate is closed, not `false` | AGENT-PROPOSED (needs owner approval) | What it means: keep the field name, emit it only while the gate is open, because a `false` still tells an agent that a plugin surface exists. Why it is not an owner decision: it reads §6.5's "no plugin field name may appear while closed" as covering this status field; the owner may prefer the key always present. |
| 46 | Exit code for a timed-out hidden auto-start; relaunchable spawn | AGENT-PROPOSED (needs owner approval) | What it means: `app_start_timeout` is exit **3** with a `failure` envelope - the owner's rule is success = 0, failure = non-zero, and an agent that trusts the exit code must not read a timeout as success. An earlier draft of this plan made it 0; that is reverted, and the reasoning survives only as a proposal under the §5.1 table. Also proposed: the auto-start keeps no CLI-side lock or persisted state (so a later call can join or retry the same startup), `file_exists` moves 4 -> 1, and `export_write_failed` names `backup_path`. Why it is not an owner decision: only the exit-3 rule is the owner's; the rest is this agent's proposal. |
| 47 | Phase -1 ships `cli_transport.py`, no `cli/` package | AGENT-PROPOSED (needs owner approval) | What it means: the transport lives beside `cli_endpoint.py`; `voice_typer/server/cli.py` stays a module and Phase 0 performs the `git mv`. Why it is not (entirely) an owner decision: a `cli/` package shadowed the pinned production launcher and turned `tests/test_cli_production_entry.py` red 9-for-9; the owner picked "defer the package to Phase 0" from the options offered, but the wording of the Phase 0 sequence and the non-colliding file name are this agent's. |

**Tracker count recomputed from the table: 42 DECIDED, 5 AGENT-PROPOSED (rows 43-47), 0 OPEN.** Rows are contiguous 1-47; old gaps 21-22 were removed. Rows 43-47 are this agent's judgements, written while implementing the owner's review notes - they are NOT owner decisions and every one is listed in the PR under "Needs owner approval". Two of them (row 43's `loaded_via` being gate-hidden, and capability fields readable while credential/trust fields never are) were approved by the planner on the owner's behalf; they stay on the list until the owner approves them directly.

---

## 1. Consolidated audit facts (from `docs/cli-audit.md`)

### Current CLI state

- `lausu` console script (`pyproject.toml:315`) → `voice_typer/server/cli.py:146-167`; flags `--dev`, `--hidden` only. `--version` is unsupported (real output: `error: unrecognized arguments: --version`, exit 2).
- `lausu-server` console script (`pyproject.toml:316`) → `voice_typer/server/ipc_server.py` → `ipc/entrypoint.py:219`; not on PATH in this dev checkout.
- `python -m voice_typer` (`voice_typer/__main__.py:20-57`): `--version/--debug/--quiet/--no-tray/--config`, internal/test entry.
- `python -m voice_typer.server[.ipc_server]` (`voice_typer/server/__main__.py:1-6`, `ipc/entrypoint.py:99-197`): sidecar; `--ws`, `--debug`, `--version`; `--port` rejected with exit 4; **`--help` is ignored**, boots app, then exits 4.
- `python -m voice_typer.worker` (`voice_typer/worker/__main__.py:189-232`): `--version/--debug/--help`.
- Tauri host `lausu-tauri[.exe] --hidden/--delay` (`src-tauri/src/launch_args.rs:36-65`): autostart-only.
- Dev file channel: `tools/internal_plugins/debug/dev-command/command.json` with commands `toggle/hotkey/button/tray/start/stop/cancel/status` (`voice_typer/server/plugin_dev_driver.py:23-25,44-116`), frozen/marker gated (`:28-41`).
- `scripts/*.py` / `scripts/build/*.py` are dev/build tools, never public CLI.
- Exit codes today: 0 clean, 1 crash, 2 port conflict, 3 duplicate instance, 4 bad args (`voice_typer/__main__.py:12-17`).

### Real command outputs captured in the audit

`lausu --help` → usage `[-h] [--dev] [--hidden]`, exit 0. `python -m voice_typer --help` → `[-h] [--version] [--debug] [--quiet] [--no-tray] [--config PATH]`, exit 0. `python -m voice_typer.server.ipc_server --version` → `voice_typer.server.ipc_server 1.0.0`, exit 0. `python -m voice_typer.server.ipc_server --help` → no help; app startup logs then `[IPC] No transport specified...`, exit 4. `lausu --hidden` twice → both exit 0 and spawn a child, but only one app process remains (host single-instance). `scripts/diagnostics.py --help` → usage line + 5 subcommands, exit 1. `scripts/run_bench.py --help` → `UnicodeDecodeError`, exit 1.

### Architecture

```
agent/terminal -> lausu <command> -> [NEW CLI LAYER] -> existing IPC commands
Tauri host -> python-sidecar --ws -> 127.0.0.1:<ephemeral> + bearer token
   -> IPCServer._dispatch -> handlers/*.py -> service/*.py -> LausuApp
      -> history.db / config.json / vocabulary.json / templates.json / model packs / MediaJobManager
```

- 111 IPC commands: `voice_typer/server/ipc/registry.py:113-252`.
- Read-only commands: `registry.py:30-71`. Instant controls: `:76-84`. Self-serialized long jobs: `:100-107`. Host-only: `:110`.
- Stdin IPC is env-gated (`ipc/lifecycle.py:105-121` via `VOICE_TYPER_ALLOW_STDIN_IPC`) and unreachable from the real CLI entry (`ipc/entrypoint.py:336,355` sets `_tcp_mode=True`).
- WS auth: loopback ephemeral port, one-shot 256-bit bearer token generated per spawn by the host (`sidecar_ws.py:27-41,437-452`, `:304-322`). No replay protection, no external exposure.
- Concurrency guards: `_config_mutation_lock` (`config_handlers.py:150-175`), history DB writer/reader split (`history_db_internals/writer.py`, `reader.py`), IPC dispatch lock with bypass sets (`registry.py:30-107`), download single-flight/queue (`registry.py:86-107`).

### Reusable modules (never reimplement these)

| Area | Module / function | Evidence |
|---|---|---|
| History | `handlers/history_handlers.py:75-147`; `ipc/history_bounds.py:104-121`; schema `history_db_internals/schema.py:323-337` | limit/offset, cursor, UTC window, frame cap 1 MiB−32 KiB; fields `text`, `original_text`, `duration`, `model`, `device`, `word_count`, `char_count`, `favorite`, `language`, `method`, `source_type` |
| Analytics | `pages/Dashboard/hooks/useDashboardData.ts:126-198`; `pages/Dashboard/lib/streaks.ts:30-49` | todayCount/todayChars/todayWordCount/todayDuration, totalCount, totalWords, totalDuration, favoritesCount, model, device, language, currentStreak, maxStreak, activeDays, sampleSize; 500-row sample + `get_history_count` + `get_correction_usage` |
| Vocabulary | `handlers/vocabulary_handlers.py:130-154`; `service/vocabulary.py:280-289`; `vocabulary_apply.py:90-144`; constants `vocabulary_constants.py:15-34` | six categories; bundled `corrections.json` + user `vocabulary.json`; `test_vocabulary_correction` applies LIVE rules with `track_usage=False`; no per-language field; duplicates silently skipped (`vocabulary_apply.py:71-74`) |
| Templates | `ipc/registry.py:154-155`, `template_persistence.py:3`, `templates.py:33` | `get_templates` / `save_templates`, `templates.json` |
| STT models | `handlers/model_handlers.py:100-111`; `gguf_model_registry.py:186-209`; `gguf_download.py:34,85-139` | catalog metadata, download with progress callback + SHA-256 verification; pause/resume/cancel/queue in `registry.py:186-192` |
| TTS | `service/tts.py:32-51`; `registry.py:226-232` | `tts_status/prepare/delete/speak/stop` |
| Engine switching | `config_handlers.py:156-182,287-302`; `internal_plugin_hook.sync_selection` | local model selection releases plugin in same persisted write; refused switch restores plugin |
| Settings | `config_handlers.py:61-99`; `config_validators/allowlist.py`; `config/_schema.py:30-394` | `get_config`/`get_defaults`/`set_config`; secrets pattern-redacted (`ipc/history_bounds.py:43-97`) |
| Media | `ipc/registry.py:215-221`; `handlers/media_handlers.py:25-92`; `media_ingest/jobs.py:109,162,285-317`; `storage.py:59` | job ids, status polling, scoped cancel, results to History; yt-dlp + ffmpeg; `MIN_MEDIA_SECONDS=1.0` (`validation.py:18`) |
| Dictation | `ipc/registry.py:115,204`; `status_handlers.py:61-88` | `toggle_dictation`, `force_cancel_transcription`, `get_status` |

### Plugin gate facts

- Shared gate: `internal_plugin_hook.internal_surface_enabled()` at `voice_typer/server/internal_plugin_hook.py:66-84` (developer mode + usable workspace; `VOICE_TYPER_INTERNAL_PLUGINS=1` dev escape hatch). `plugins_enabled()` at `:87-107` adds selected plugin id + `PLUGINS_ENABLED` marker (`tools/internal_plugins/_common/daemon.py:38-40`).
- Packaging excludes markers/debug: `scripts/build/stage_internal_plugins.py:31-46`.
- `get_plugins` locked-install behavior: `handlers/plugin_handlers.py:22-38` returns `{"available": false, "plugins": []}`.
- Caveats from audit: `get_config` exposes plugin field *names*; `get_status` message can expose plugin display name from a dev profile; History rows can carry plugin model labels in `model` and `method`.

**Historical audit proposal — SUPERSEDED by owner batch 2 (§5.10).** The earlier idea was to replace plugin engine labels with `"Dictation model"`. The owner then chose to **mirror the GUI's real label** on History rows in both gate states (`Google STT`/`Claude STT`/`OpenAI STT` via `lib/utils/format.ts:138-167`). `"Dictation model"` survives only as a fallback for unrecognised/legacy labels. `method` values such as `recovered (partial)` are not plugin names and stay as-is.

### Bare `lausu` bug — implementation spec (from audit addendum)

- Shim `C:\Users\11\.local\bin\lausu.cmd` runs `python.exe -c "from voice_typer.server.cli import main; sys.exit(main(sys.argv[1:]))"`.
- `cli.main()` (`cli.py:146-167`) with no flags calls `launch_production(False)`.
- `find_production_binary()` (`:36-51`) checks `VT_TAURI_BINARY`, then install paths from `tauri-binaries.json:27-30`, then **local** `src-tauri/target/release` and `target/debug` candidates (`:30-33,48-50`).
- `_is_local_build()` (`:54-61`) marks them local, and `launch_production()` (`:91-107`) spawns a debug host as if it were production. A debug host embeds `"devUrl": "http://localhost:1420"` (`src-tauri/tauri.conf.json:8`); with no dev server, a browser shows `ERR_CONNECTION_REFUSED`.
- Fix to implement: remove the `target/debug` candidate; only installed binaries and release-built local binaries count as production. If none exist, print exactly: `Lausu is not installed/built on this machine. Run the installer, or use 'lausu --dev' for development.` to stderr and exit `1` (`EXIT_CRASH`). Never open a dev URL by itself. `--dev` remains the only explicit dev entry (`cli.py:114-119`). `--hidden` sets `VT_START_HIDDEN=1` in the local branch (`:96-100`) and passes `hidden` to the installed branch (`:109-111`).
- Tests required: no installed/release binary → exact error + exit 1 + no browser/dev URL opened; debug binary present → still rejected; release binary present → spawned; `--dev` unaffected.

### Entry points that violate app-name-first rule (internal only)

`python -m voice_typer`, `python -m voice_typer.server`, `python -m voice_typer.server.ipc_server`, `python -m voice_typer.worker`, `lausu-server`, `scripts/*.py`, `lausu-tauri --hidden/--delay`, dev file channel. None may be presented as public CLI.

### Risks carried into implementation

Reimplementing service logic; leaking plugin names while the app's gate is closed; letting a background caller start the microphone; output shape changes after agents depend on them; direct DB/config writes racing the GUI; a looping agent starving the GUI's IPC budget.

### UNVERIFIED (carried from audit)

Packaged installer contents (no installer artifact; evidence from build scripts only); Windows ACLs (no ACL inspection needed for audit questions); 111 IPC commands not executed (no user client/token; many destructive); end-user availability of `lausu-server` (declared in pyproject, not on PATH here).

---

## 2. Decisions (full detail)

1. **Grammar**: `lausu <command> [flags]`; internal `python -m`/scripts entries never public. Exact names/aliases **DECIDED** in §6: noun–verb, no aliases in v1.
2. **Users**: agents priority 1, humans priority 2, ships to all users.
3. **CLI only, no MCP**: MCP is a possible future phase.
4. **Settings**: expose exactly **FOUR** General settings (owner A removed App Language), plus translation and microphone. Exact production key allowlist for `settings get/set`:
   - `autostart` bool true (`_schema.py:99`)
   - `fast_startup` bool true (`_schema.py:105`)
   - `show_notifications` bool true (`_schema.py:101`)
   - `model_idle_unload_minutes` int 60; GUI values 15/30/60/90/120/Never(0) (`_schema.py:357-364`)
   - App Language: **excluded from the CLI entirely** (owner A). It lives in renderer localStorage `lausu-ui-locale` + `set_tray_locale` IPC (`GeneralSettingsSection.tsx:45,200,211`; `i18n/locale.ts:23-30`), is not a `config.json` key, and is GUI-only.
   - Plugin keys `plugin_visible`, `plugin_notify` bool true (`_schema.py:49-53`; `allowlist.py:307-310`) are in the CLI allowlist **only while the app's plugin gate is open** (owner B); while closed they must behave exactly like unknown keys.
   - `translation_enabled`, `translation_target_language` (`_schema.py:160-162`); `microphone` (`allowlist.py:154`).
   - Full settings parity out of scope. Every key not in this list returns `invalid_key` with identical message/timing — no enumeration by trial (§6.5).
5. **Wish list**: history metadata + original/translated/both; analytics; full dictionary/snippets; STT/TTS models; translation on/off; mic list/select; local file + URL transcription; translation-fixing workflow.
6. **D1 output**: JSON default. Human-readable table/text via `--human`. Every response: `status` success/failure, plain `message`, `error.code` on failure. Technical exit 0/non-zero. Stable JSON field names.
7. **D2 destructive**: reads and non-destructive adds/edits free; deletes require `--yes`; `--dry-run` previews. Flag names DECIDED in §4.
8. **D3 History privacy**: agents read History by default; no GUI switch, permission screen, access log or privacy row cap. Local-only transport is a fact: loopback WS + token, no network exposure from CLI; if implementation finds any path where History leaves the machine or is reachable by another machine/OS user, it must be reported as a finding in the spec, not silently shipped.
9. **Plugin exposure (owner B, supersedes Q8 build-type framing)**: the CLI mirrors the app's secret-toggle gate (`developer_mode` + usable workspace) on EVERY command via the allowlisted `cli_gate_state` call; gate open → real plugin names/targets/settings/help entries appear; gate closed → no plugin commands/targets/settings/help/errors/field names and plugin requests are indistinguishable from unknown ones; **stored History model labels mirror the GUI's real label even while closed** (owner batch 2, §5.10) — the only exception to "no plugin token". Two-state automated scan test required. `developer_mode` is a persisted config field (`_schema.py:54-57`), so the gate is NOT a build-type flag: a frozen install still has the plugin source (stager `stage_internal_plugins.py:27-59`), and the toggle is Ctrl+Shift+Alt+D three times in 1.5 s (`useDeveloperModeUnlock.ts:14-17,62-80`; config write `:34-60`; mounted `App.tsx:136`).
10. **Bare `lausu` fix**: as specified above.

### 2.1 Owner-delegated decisions (D-* batch)

All D-* choices in this document were **chosen by Claude on the owner's behalf; owner may override.**
They are recorded as DECIDED in the tracker and detailed in §5.

Conflicts re-checked against the owner's own wording and the GUI the user actually sees. Where the
owner used a word, **his word wins**; the old skeleton names were our earlier draft, not his decision.

| Delegated choice | Conflict (owner word / GUI evidence) | Final choice |
|---|---|---|
| D-GRAMMAR example `lausu dictionary add` | Earlier §3 draft used `vocabulary`/`templates`. Owner says "dictionary" and "snippets". GUI nav label is "Dictionary & Snippets" (`en.json:174`, `Sidebar.tsx:56`); header toggle labels are exactly "Dictionary" and "Snippets" (`en.json:2498-2499`, `DictionarySnippets.tsx:48-53`); old `templates`/`vocabulary` routes are aliases to the same page with a tab intent (`routes.ts:58-59`). **No real conflict with owner or GUI.** | Canonical CLI nouns `dictionary` and `snippets`; `vocabulary`/`templates` are pre-v1 draft names only, not aliases. Internal module names stay unchanged. |
| D-GRAMMAR `--cursor` | Earlier §3 draft used `--next`; owner explicitly wrote `--cursor`. Owner wins. | `--cursor`, token `before_timestamp|before_id`. |
| D-EXPORT `--out PATH`, `jsonl|csv` | Earlier §3 draft used `--output`, `json|csv`; owner explicitly wrote `--out` and `jsonl|csv`. Owner wins. | `--out`; formats `jsonl` (training/review) and `csv` (humans). |
| D-DISCOVERY `help --json` / `agent-guide` | §3 draft listed `lausu help [--json]`; consistent. | Keep both, generated from the §6 table. |
| D-MIC / D-ENGINE nouns | Earlier §3 draft used `microphones`; owner wrote `lausu mic`. Owner wins. | `mic`, `models`. |
| Old verb-first `status` / `analytics` / `translate` | D-GRAMMAR says noun–verb; these were our draft, not owner wording. | `app status`, `analytics show`, `translation on/off`; `translation set-target` is kept as an explicit owner-approved addition (§6.3). |
| D-RETRANSLATE-STORAGE `--save` | Owner said the GUI keeps showing what it shows today. | `transcriptions.text` stays version 1; new versions in an additive table; CLI "current" = highest version only for export/compare. |
| D-ENGINE release of plugin | Owner B: hidden gate must leak nothing; visible gate must show plugins like the GUI. | Release through the canonical write (`config_handlers.py:156-182,287-302`); when the gate is closed the response is exactly the ordinary local/cloud message with no plugin field; when open it follows the GUI wording. |
| Earlier "dev builds only" / "production never mentions plugins" framing | Owner B: the gate is the app's secret toggle, not a build type. Frozen installs contain plugin source (`stage_internal_plugins.py:27-59`, `build_sidecar_windows.sh:121-127`); `developer_mode` persists in config. | Replaced everywhere by "visible only while the app's plugin gate is open". No `plugin_key_in_production` error code, no `released_plugin` dev-only field. |

Final naming choices (owner wording and GUI wording checked):

| Concept | Owner's word | GUI word (evidence) | Final CLI noun / flag | Reason |
|---|---|---|---|---|
| Corrections page | "dictionary" | "Dictionary" (`en.json:2498`) | `dictionary` | identical |
| Reusable snippets | "snippets" | "Snippets" (`en.json:2499`) | `snippets` | identical |
| Combined page | "Dictionary & Snippets" | "Dictionary & Snippets" (`en.json:174`) | no single combined CLI noun | the CLI exposes the two halves as two nouns |
| Pagination cursor | `--cursor` | n/a | `--cursor` | owner's word |
| Export destination | `--out` | n/a | `--out` | owner's word |
| Microphone | `lausu mic` | "Microphone" nav | `mic` | owner's word; CLI shorthand |
| Analytics | "analytics" | "Analytics" | `analytics show` | noun–verb grammar |
| Translation switch | "translation global switch" | "Translation" settings | `translation on/off` | noun–verb grammar |
| GUI version display | "GUI keeps showing what it shows today" | History shows `text` | unchanged `text` = version 1 | owner's explicit constraint |

---

## 3. Command reference (living skeleton — superseded by §6 for v1 grammar)

Cross-cutting output contract (DECIDED):

```json
{"status":"success","data":{...},"message":"Done."}
{"status":"failure","error":{"code":"stable_error_code","message":"Plain-English explanation."}}
```

Human-readable variant: organized table/text with the same fields via `--human`. Every command's app requirement, gate-open-only status and destructive flag are pinned in the §6 tree; output fields and errors in §6.2. This §3 skeleton is historical; §6 is the v1 contract.

| Command (syntax pending grammar decision) | Purpose | Reuse (file:line) | New code needed | Errors (code strings) |
|---|---|---|---|---|
| `lausu status` | app state + active engine, no private text | `status_handlers.py:61-88`, `service/status.py:154-198` | thin CLI adapter | `app_not_running` |
| `lausu history list [--limit N] [--cursor TOKEN] [--from TS] [--to TS] [--model M] [--language L] [--translated yes/no] [--min-chars N]` | paged history, metadata only by default | `history_handlers.py:75-147`, `history_bounds.py:104-121` | filter translation, cursor formatting | `invalid_filter`, `app_not_running` |
| `lausu history show ID [--include original|final|both]` | one item; side-by-side original vs final | `history_handlers.py` `get_transcription_text`; schema `schema.py:323-337` | diff/compare formatter | `not_found`, `invalid_id` |
| `lausu history diff ID` | original vs translated with differences | same as above | new diff helper | `not_found` |
| `lausu analytics [--range today|7d|all|custom]` | Dashboard numbers | `useDashboardData.ts:126-198`, `streaks.ts:30-49` | backend aggregator or CLI-side reuse | `invalid_range` |
| `lausu vocabulary list|add|edit|delete|test|import|export` | dictionary control | `vocabulary_handlers.py`, `service/vocabulary.py:280-289`, `vocabulary_apply.py:90-144` | CLI adapter; duplicate/conflict checker if decided | `already_exists`, `not_found`, `validation_failed` |
| `lausu templates list|add|edit|delete` | snippets | `registry.py:154-155`, `template_persistence.py:3` | CLI adapter | `not_found`, `validation_failed` |
| `lausu models list|status|select|download|pause|resume|cancel|delete|import` | STT models | `model_handlers.py:100-111`, `gguf_download.py`, `registry.py:186-193` | progress formatter, disk/checksum policy if decided | `invalid_model`, `download_failed`, `checksum_mismatch` |
| `lausu tts list|select|prepare|delete|speak|stop` | TTS | `service/tts.py:32-51`, `registry.py:226-232` | CLI adapter | `invalid_engine` |
| `lausu settings get|set KEY VALUE` | four General + translation + mic; plugin keys only while app gate open (§6.5) | `config_handlers.py:61-99`, `allowlist.py` | allowlist subset gate | `invalid_key`, `invalid_value` (no plugin-specific code) |
| `lausu microphones list|select` | mic list/select | `registry.py:43,131` | CLI adapter | `invalid_microphone` |
| `lausu translate on|off [--target LANG]` | translation switch | `config_handlers.py`, `_schema.py:64-66` | CLI adapter | `invalid_language` |
| `lausu media transcribe PATH|URL [--job ID] [--status] [--cancel]` | media to History | `media_handlers.py:25-92`, `jobs.py:109,285-317`, `storage.py:59` | job formatter, limits if decided | `invalid_source`, `job_not_found`, `media_too_short` |
| `lausu dictation status|stop` | status/stop only; start deliberately excluded unless later decision | `registry.py:115,204`, `status_handlers.py` | CLI adapter | `no_active_cycle` |
| `lausu help [--json]` | agent-readable command catalogue | new generated from command registry | new generator | n/a |

Grammar details, exact flag names, aliases, and where `--dev`/`--hidden` fit are **DECIDED** in §6 and §4: noun–verb v1, no aliases, `--dev`/`--hidden` top-level app flags only.

### 3.1 Decided command details (Q12–Q16)

**Dictionary / snippets (Q12 + D-GRAMMAR, DECIDED, language-agnostic).** No per-language tag, no per-language evaluation. Canonical v1 nouns are `dictionary` and `snippets`; `vocabulary`/`templates` below are pre-v1 skeleton names replaced by the §6 tree (conflict note in §2.1). Commands: `lausu dictionary list|add|edit|delete|test|import|export` with `--source`, `--target`, `--text`, `--yes`, `--dry-run` as pinned in §6. Reuse: `handlers/vocabulary_handlers.py:130-154` + `service/vocabulary.py:280-289` for test-before-save (`input`, `output`, `applied`); `vocabulary_apply.py:90-144` for the real apply path; six categories in `vocabulary_constants.py:21-28`. Import/export must preserve the six categories and `_deleted` tombstones (C-PERSIST-1). Duplicate originals are case-insensitively skipped by the real engine (`vocabulary_apply.py:71-74`); the CLI must report that as `already_exists`, not silently. Applied-rules per History item is a DECIDED new nullable field (§5.6.1; currently only aggregate counts in `correction_usage.json`, C-PERSIST-2). It is `null` until the real apply path records it; the plan must not fabricate it.

**History (Q13 + D-GRAMMAR, DECIDED).** Canonical flags are `--cursor` and `--limit` (§6; the earlier `--next` skeleton name is replaced):
`lausu history list --limit 20 --cursor TOKEN --from TS --to TS --model M --language L --translated yes|no --min-chars N --query TEXT`
`lausu history show ID --include original|final|both` → one row with side-by-side `original` and `final`, plus a computed `diff` (new helper), plus `applied_rules` (the new nullable field from §5.6.1; `null` until the real apply path records it — never fabricated).
`lausu history export --out PATH --format jsonl|csv --from TS --to TS` (range export; no privacy row cap).
Reuse: `history_handlers.py:75-147` (limit/offset/cursor/UTC window/frame cap), `service/history.py:38-55` (`search_history` text query), `history_bounds.py:104-121`, schema `schema.py:323-337`. Cap: default 20, max 500 per call; asking for more requires an explicit `--limit` above 500 and returns error `limit_exceeded` with the message "Ask for at most 500 rows per command; use --cursor to page." Cursor is `before_timestamp|before_id`. JSON example shape for `history list`:
```json
{"status":"success","message":"2 dictations.","data":{"rows":[{"id":42,"timestamp":"2026-11-28T10:31:00Z","model":"Dictation model","language":"ar","duration":3.2,"char_count":95,"word_count":19,"has_original":true,"method":""}],"next_cursor":null,"total_count":312}}
```
History `model` values mirror the GUI's real display label in both gate states (owner batch 2, §5.10); `"Dictation model"` is only a fallback for unrecognised labels. Text search is cheap: existing `search_history` (FTS5), so include `--query`.

**Analytics (Q14 + D-CROSS, DECIDED fields and DECIDED exact totals).** Return exactly `DashboardData` (`pages/Dashboard/lib/streaks.ts:30-49`): todayCount/todayChars/todayWordCount/todayDuration, totalCount/totalWords/totalDuration, favoritesCount, model, device, language, currentStreak, maxStreak, activeDays, sampleSize. DECIDED: exact whole-database totals from one backend aggregator shared by GUI and CLI (§6.1); `sampleSize` equals `totalCount` because nothing is sampled. Do not define second numbers. The old 500-row page sample (`useDashboardData.ts:63`) and 5000 custom cap (`:74`) are replaced by the aggregator, not kept as a parallel path.

**Models (Q15, DECIDED).** Reuse `get_model_catalog`, `get_model_status`, `download/pause/resume/cancel/get_download_queue/delete/import` (`registry.py:186-193`), `gguf_download.py:85-139` for progress callback + SHA-256 verification, `service/tts.py:32-51` for TTS. Free-disk-space check is NEW: before download, compare required size to free bytes on the target drive; fail with `disk_space_low`. No metered-connection detection. Progress events are JSON rows with `job_id`, `state`, `bytes_done`, `bytes_total`, `percent` (only where the real callback provides bytes; never fabricate).

**Media (Q16, DECIDED: no cap, warning only).** Canonical syntax and flags are in §6: `lausu media transcribe PATH|URL`, `lausu media status <job_id>`, `lausu media cancel <job_id> --yes`. Reuse `media_handlers.py:25-92`, `jobs.py:162,285-317`, `storage.py:59`; results go to History (not stdout), stdout gets `job_id` + status. JSON example:
```json
{"status":"success","message":"Media job started.","data":{"job_id":"a1b2c3d4e5f6","state":"running","source":"file","result_in_history":true,"warning":null,"duration_seconds":null}}
```
**No length limit.** Above `MEDIA_LONG_WARNING_SECONDS = 7200` (2 hours) the CLI adds `"warning":"This recording is longer than 2 hours. Transcription will continue."` and sets `duration_seconds` when the backend supplies it; the job continues, the exit code stays 0, and there is no `--allow-long` flag. No time estimates. `media_too_short` already exists (`media_ingest/errors.py:48`, `validation.py:18`); `media_truncated` exists; both stay intact (C-MEDIA-3). No new abort signal (C-MEDIA-2), no model switch during jobs (C-MEDIA-4).

---

## 4. Cross-cutting implementation rules

- **Output stability**: JSON field names are a contract; changes are additive only after v1. Every command prints one JSON object on stdout in v1; diagnostics go to stderr. `--human` swaps the body for a readable table/text but keeps the same fields.
- **Local-only**: CLI uses loopback IPC only (127.0.0.1 + per-spawn bearer token); no new network egress, no telemetry, no cloud upload; `history export` writes a local file only.
- **Concurrency**: all mutations go through existing handlers/services and their locks; never direct DB/config writes. Multiple CLI calls and the GUI are safe together; a CLI long job returns a job id instead of holding a connection.
- **Plugin gate mirroring (owner B + batch 2)**: the CLI asks the running app for gate state on EVERY command via the allowlisted `cli_gate_state` call and never caches it, never reads its own env/file. Gate closed → no plugin commands/targets/settings/help/entries and a plugin key/model/flag returns exactly `invalid_key`/`invalid_model` as any unknown value, identical message shape and timing. **One deliberate exception:** stored History `model` labels (and export `model` fields) mirror the GUI's real display label in both states (owner batch 2, §5.10) — the GUI itself shows those labels gate-independently. Gate open → plugin entries appear exactly as the GUI names them. The CLI cannot reveal/hide the gate (no command, flag, setting or allowlist entry). Two-state + toggle-mid-session scan tests in §7, with the History-label exception asserted.
- **Confirmation/preview**: destructive commands (`dictionary delete`, `snippets delete`, `models delete`, `tts delete`, `history translate --save`, overwriting an export file, `history clear`) require `--yes`; `--dry-run` previews the exact effect and writes nothing. Missing `--yes` returns `confirmation_required` and exit 4; `--dry-run` returns `status:"success"` with `data.preview:true` and no mutation. `history clear`, if kept, additionally requires `--confirm-count N` (§6.4).
- **Pagination**: `--limit` default 20, max 500; `--cursor` is `before_timestamp|before_id`; asking above 500 returns `limit_exceeded` with "Ask for at most 500 rows per command; use --cursor to page."
- **Performance**: commands never start the full GUI; status/list/current commands are fast (no model load, no mic stream); long jobs return job ids; export streams rows instead of buffering a whole history.
- **REAL-PATH TEST RULE**: tests enter through the real CLI entry point with fakes only at the app boundary (WS/IPC transport, clock, process spawn); no reimplementation of CLI logic in tests. A test that passes while the real path would fail is a broken test.
- **REAL-APP VERIFICATION RULE**: fakes are not proof in a real app. At implementation time, drive the installed binary and the running GUI once per changed flow, capture logs/screenshots with timestamps, and record them in `worklog.md`; if the sandbox cannot, mark the claim UNVERIFIED with the exact reason.
- **MODEL LIFECYCLE RULE (C-MODEL-1)**: `models status/current/select` read model/engine state from the shared `model_lifecycle` policies and `get_model_status`; the CLI never implements private load/unload/idle logic.
- **Top-level flags**: `lausu --hidden` and `lausu --dev` remain app flags, never commands; they are not part of the noun–verb table; `--dev` is the only dev entry point for the installed binary (audit §1). `--version` is a new top-level flag (§4.5); `--json` is only used with `help`/`agent-guide`/`--version`.

### 4.1 Exact flag types, defaults and time rules (cold-read fix)

| Flag | Type | Default | Notes |
|---|---|---|---|
| `--human` | bool flag | false | Readable view; same fields as JSON. |
| `--json` | bool flag | false (JSON is already the default) | Only meaningful on `help` / `agent-guide`. |
| `--yes` | bool flag | false | Required on destructive rows in §6. |
| `--dry-run` | bool flag | false | Never mutates; `data.preview:true`. |
| `--limit` | int | 20 | Max 500; above → `limit_exceeded`. |
| `--cursor` | string | null (first page) | `before_timestamp|before_id`. |
| `--from`, `--to` | ISO-8601 date or datetime string | null | Accept `YYYY-MM-DD` (LOCAL calendar day, converted to UTC bounds by the shared local-day function) or `YYYY-MM-DDTHH:MM:SS` with optional `Z`/`±HH:MM` (exact instant, converted to UTC). Invalid → `invalid_filter` / exit 2. |
| `--translated` | enum `yes|no` | null (no filter) | Maps to existing history filter. |
| `--min-chars` | int ≥ 0 | 0 | Invalid negative → `invalid_filter`. |
| `--model`, `--language`, `--provider` | string | null | `--model` also accepts the neutral label `"Dictation model"` for old rows. |
| `--include` | enum `original|final|both` | `both` | `history show`. |
| `--target` | string | null | One of `en,zh,hi,es,ar,fr,ru,de` for translation/translate; for `dictionary add/edit` `--target` means the corrected text string — same spelling, different noun. Invalid language → `invalid_language`. |
| `--format` | enum `jsonl|csv` | `jsonl` | `history export`. |
| `--out` | local path string | required | `history export`; never a URL. |
| `--confirm-count` | int | required | `history clear` only; must equal `--dry-run` count. |
| `--range` | enum `today|7d|all|custom` | `today` | `analytics show`; `custom` requires `--from`/`--to`. |

**Verified real behavior (cold-read fix, 2026-11-29):** stored timestamps are UTC `YYYY-MM-DD HH:MM:SS` with no zone marker (`history_db_internals/schema.py:327`); the renderer parses them as UTC instants and converts to the user's LOCAL calendar day (`lib/format.ts:190-231`: `parseUtcTimestamp` appends `Z`, `dateKey` calls `localDateKey`); streaks and "today" buckets use that local day (`pages/Dashboard/lib/streaks.ts:90,178`, `useDashboardData.ts:152-159`). The backend's `get_today_stats` also uses the local day via SQLite `DATETIME('now','localtime','start of day','utc')` (`history_db_internals/search.py:354,372-373`). **So the app is local-day, not UTC-day.** No owner question is needed: the exact-totals aggregator and the CLI must use the SAME local-day definition from ONE backend function; do not change the day boundary.

**Chosen representation:** every timestamp in CLI JSON is an ISO-8601 UTC string with `Z`, e.g. `2026-11-28T10:31:00Z` (the DB's zone-less UTC value plus `T` and `Z`). Use it in every command, example and export; no second format, no `timestamp_utc` flag field. `--from`/`--to` given as a bare `YYYY-MM-DD` are interpreted as **local calendar days** (converted to UTC bounds with the same local-day function); a value with `Z`/offset is an exact instant. Invalid → `invalid_filter` / exit 2. This matches the GUI's existing local-day behavior and the owner's UTC+2 location.

### 4.2 Windows terminal and text encoding (cold-read fix)

- JSON on stdout is **always UTF-8 without BOM**. The adapter calls `sys.stdout.reconfigure(encoding="utf-8", errors="strict")` at startup (Python 3.13 in this repo); if the stream cannot be reconfigured, fail with `validation_failed` and a plain-English message rather than emitting mojibake.
- Never depend on the Windows console code page (`chcp`, cp1252/cp437). When stdout is piped or redirected the bytes are still UTF-8; tests assert no BOM and correct Arabic bytes in a redirected file.
- `--human` keeps the terminal's LTR layout but wraps each user-provided value in Unicode bidi isolates (`U+2068 … U+2069`) so Arabic/Hindi text does not scramble adjacent numbers or columns. Do not reverse digits or reorder table headers.
- Tests must include Arabic and English content in both JSON and `--human` modes, run once with an explicit non-UTF-8 console code page and once piped to a file.
- Diagnostics and errors go to stderr in the same UTF-8 encoding.

### 4.3 File map (cold-read fix)

- `voice_typer/server/cli/` — the package the tree above ends up in: `main.py` (entry point, wiring only), `commands.py` (the single command table used by dispatch and generated help), `output.py` (JSON envelope, UTF-8 stdout, `--human` renderer), `transport.py` (loopback IPC adapter, fakes at this boundary in tests), and one module per noun (`history.py`, `dictionary.py`, `models.py`, `mic.py`, `media.py`, `dictation.py`, `settings.py`, `translation.py`, `tts.py`, `analytics.py`).
- **Placement by phase (owner decision 2026-11-29, replacing the one-step move).** `voice_typer/server/cli.py` is the production launcher, pinned at `pyproject.toml:315` (`lausu = "voice_typer.server.cli:main"`) and covered by `tests/test_cli_production_entry.py`; a `cli/` package in the same directory would shadow it. So **Phase -1 creates no package**: its transport lands as `voice_typer/server/cli_transport.py`, a sibling of `cli_endpoint.py`. **Phase 0's first step** is the structural move, as a `git mv` in that phase: `cli.py` → `cli/__init__.py` (verbatim, so `voice_typer.server.cli:main` still resolves and the existing monkeypatch targets keep working — or the tests are updated deliberately in the same commit), then `cli_transport.py` → `cli/transport.py`, and only then the split into `main.py` / `commands.py` / `output.py`.
- `tests/cli/` — one test file per noun plus `test_command_table.py`, `test_plugin_output_scan.py`, `test_encoding.py`.
- Existing files read but not reimplemented: `ipc/registry.py`, `handlers/*.py`, `service/*.py`, `history_db_internals/schema.py`, `config_validators/allowlist.py`, `internal_plugin_hook.py`.
- Backup path for `history clear` uses the canonical config directory from `Config` (`~/.lausu` / `%APPDATA%\lausu`, C-CONF-5) — never a hardcoded `C:\` path.
- `cli_endpoint.py` (new, §5.0) publishes/reads/unlinks `<config>/run/cli-endpoint.json`; `cli_handlers.py` (new) implements `cli_gate_state`, `commit_dictation`, `cli_retranslate`. All are app-side code, not CLI-adapter code.

### 4.4 Verified facts behind the expanded tree (cold-read fix)

- **Snippets/templates schema**: persisted fields are exactly `trigger`, `output`, `match_mode` (`exact|contains`), `created_at` (`templates.py:214-261`; loader drops anything else, `template_persistence.py:73-85`). There is **no** id/name/text field; the CLI `snippets edit` key is the `trigger` string. Renderer-only fields (`index`, `id`, `expansion`, `variables`) are UI-only (`pages/Templates/lib/types.ts:21-29`).
- **`tts speak`**: input `{text?, engine?, voice?, sample?}` (`handlers/tts_handlers.py:114-152`); `--sample` ignores `--text` and replays a shipped clip (`service/tts.py:53-68`). Audio is played on the sidecar via `sounddevice` (`tts/manager.py:32,331,372`; `tts/playback.py:52,68,137`). `tts stop` stops the currently playing clip only (`service/tts.py:70-74`; shutdown `stop_tts()` also kills runtimes, `:81-86`). The CLI never supplies a file path or history id.
- **`models import`**: `import_model` accepts only `dir_path` (`model_handlers.py:113-168`); allowed roots home/temp/`<config>/huggingface/hub`/`$HF_HOME` (`config_internals/paths.py:94-116`); scans one level for `models--Org--Repo` dirs containing a registered snapshot file, refuses symlinks, copies into the shared HF hub dir (`service/model/_delete_import.py:326-422`). **No hash/size verification on import today** — the CLI must not claim it verifies; the download path does verify exact size + SHA-256 (`gguf_download.py:100-139`). The CLI reports what the existing path actually does.
- **`--version`**: unsupported today (`cli.py:146-161`; `error: unrecognized arguments: --version`, exit 2). Source of truth `pyproject.toml:27-29` (`1.0.0`), synced to `package.json`, `tauri.conf.json`, `Cargo.toml`, `tauri-binaries.json` by `scripts/build/sync_versions.py:2-7,53-81`. Unknown commands today produce argparse usage + exit 2 (`cli.py:146-161`); the CLI must instead print the standard failure JSON with the closest command suggestion (`difflib.get_close_matches` against §6 names) and exit 2.
- **Hidden launch / app-not-running evidence** (decided in §5.9): `--hidden` sets `VT_START_HIDDEN=1` (`cli.py:96-100`; installed path `autostart/tauri_spawn.py:357-391`), the host hides the main window (`window_bootstrap.rs:34-41`) and the backend skips mic prewarm (`recording/device_prewarm.py:53-67,103-113`); spawn is fire-and-forget `Popen` with no readiness wait (`autostart/_spawn.py:15-36`), renderer cold-start patience is 360 s (`lib/python-bridge/usePython.ts:94,102,108-137`); single-instance focuses the existing window and the second process exits (`main.rs:99-106`, `single_instance.py:301-352`). An auto-starting CLI would therefore get "spawned" immediately, not "ready", and could not know when IPC is live without polling the endpoint file.

---

## 5. Delegated decisions — exact contract

All choices below were **chosen by Claude on the owner's behalf; the owner may override.** Conflicts and proposed alternatives are in §2.1.

### 5.0 How the CLI reaches the running app (security-critical, DECIDED by evidence)

**Verified problem.** A standalone `lausu` process has **no** discovery path today: the bearer token is minted in the Rust host (`src-tauri/src/main.rs:233-236`, `util/crypto.rs:6-10`, 32 random bytes → 64 hex), lives only in `SidecarState.auth_token`, is injected into the sidecar env (`sidecar/spawn/release_mode.rs:46`, `dev_mode.rs:45`) and never written to a file or logged. The port is OS-assigned `127.0.0.1:0` (`voice_typer/server/sidecar_ws.py:437-450`) and emitted only on stdout as `{"event":"server_started","port":N}` (`sidecar_ws_internals/stdout_banner.py:40-48`), read by the Rust pipe. `docs/cli-audit.md:142` already records that an agent CLI would need the host token, deliberately not exposed. A second authenticated WS client is also rejected today (`sidecar_ws_internals/connection.py:70-107`, close 1008 `duplicate_connection`; `SECURITY.md:122-124`), and the Rust `allowed_commands()` is **renderer-only** (`allowlist.rs:29-31`; `dispatch.rs:80-88` bypasses it through `dispatch_inner`) — a direct WS client would bypass it entirely; `_dispatch` only checks `_COMMAND_REGISTRY` (`ipc/dispatcher.py:74-117`). Therefore a **new Python-side CLI gate is mandatory**.

**Selected design (options evaluated with evidence):** an **endpoint file + role-tagged WS connection**.

| Option | Evidence | Decision |
|---|---|---|
| Endpoint file written by the sidecar under the canonical config `run/` dir, user-only permissions | Canonical dir resolved identically in Python (`config_internals/paths.py:186-241`) and Rust (`platform/paths.rs:12-113`); safe atomic write + chmod 0o600 already exists (`security/atomic_write.py:111-255`), Windows ACL helper exists (`config/_saving.py:20-105`); stale PID handling exists (`backend_pid.py:34-71`) | **Chosen** — reuses existing primitives, no new transport, no new network surface |
| Named pipe / Unix socket | No existing CLI transport; new Windows ACL code, new Python+Rust implementation, E11/E13 cost | Rejected (too much new surface for this goal) |
| Fixed port | Loses ephemeral-port binding (`sidecar_ws.py:35-42`), predictable target | Rejected |
| Host-mediated `dispatch` Tauri command | Webview-only; would grant the full renderer allowlist | Rejected (violates least privilege) |

**Endpoint contract** — `<config_dir>/run/cli-endpoint.json`, written **after** the loopback bind succeeds (`sidecar_ws.py:437-452`) via `_secure_atomic_write` (`atomic_write.py:111-239`, fsync + `os.replace` + chmod 0o600; Windows ACL via `config/_saving.py:20-87`), deleted at graceful shutdown (`ipc/lifecycle.py:163-266`). Contents:
```json
{"port":52341,"pid":1234,"credential_id":"<opaque role-bound id>","protocol":"ws-1","role":"cli","written_at":"2026-11-29 10:00:00Z"}
```
The file carries a **CLI-scoped credential id**, never the GUI bearer token; the CLI sends `{type:"auth",credential_id,role:"cli"}` and the server binds that connection to `role=cli`. No GUI token is exposed to the CLI process. No new listener, no new egress (C-DATA-1): same loopback bind, same Origin rejection (`connection.py:306-319`), per-spawn credential rotation.

- **Stale file after a crash**: CLI reads the file, checks the recorded PID with `_is_pid_alive` (`backend_pid.py:34-71`). Dead PID or refused auth → `app_not_running` / exit 3 with "Lausu is not running. Start it and retry." Never retry with the old credential, never hang. A file that exists but points to a dead process is reported as `endpoint_stale` internally and mapped to the same `app_not_running` response (no extra detail to the user).
- **Startup race**: absence of the file means "not serving yet", bounded retry with a deadline (C-START-2: do not score not-yet-listening as dead); after the deadline → `app_not_running`. Presence is only trusted after the atomic replace and PID check.
- **Multiple Windows users**: path is per-user `%APPDATA%\lausu\run` with owner-only ACL; the named mutex is session-scoped (`single_instance.py:269`); no cross-user read.
- **No new network exposure**: loopback only, per-spawn credential, no telemetry, no fallback to a non-loopback transport.

**Least-privilege CLI credential allowlist (Python side, `ipc/dispatcher.py` before handler lookup).** Exact IPC command names the CLI may call:

| CLI command group | Allowed IPC names |
|---|---|
| app status / dictation status | `get_status`, `cli_gate_state` (new) |
| dictation stop / cancel | `force_cancel_transcription` only. `toggle_dictation` is **excluded** — it starts AND stops (`registry.py:117`) and must never be reachable by an agent (C-START-USER-1). A dedicated `commit_dictation` must be added before `dictation stop` exists (see §5.4). |
| translation on/off/set-target | `set_config`, `get_config` (translation keys only — enforced SERVER-side by `ipc/cli_policy.py`, not by the CLI's own filter; see "Per-role field policy" below) |
| history list/show/diff/export/translate | `get_history`, `get_history_count`, `get_transcription_text`, `search_history`, `get_favorites`; `cli_retranslate` (new) for translate; `cli_history_clear` (new, §6.4) for clear; diff/export computed CLI-side |
| analytics show | `get_today_stats`, `get_history_count`, `get_correction_usage`, `get_model_status`, `get_config` |
| dictionary/snippets | `get_vocabulary`, `save_vocabulary`, `test_vocabulary_correction`, `get_correction_usage`, `get_templates`, `save_templates` |
| models | `get_model_catalog`, `get_model_status`, `get_download_queue`, `download_model`, `pause_model_download`, `resume_model_download`, `cancel_model_download`, `import_model`, `delete_model`; select/current via `get_config`/`set_config` |
| tts | `tts_status`, `tts_prepare`, `tts_delete`, `tts_speak`, `tts_stop`; select via `set_config` |
| mic | `get_microphones`, `get_microphone_volume`; select/current via `get_config`/`set_config` |
| media | `media_transcribe_start`, `media_transcribe_status`, `media_transcribe_cancel` |
| settings | `get_config`, `get_defaults`, `set_config` (key allowlist below, applied by the SERVER for `role=cli`) |

**Threat model (review note A), three lines.** The adversary is a **same-user local process** that read `run/cli-endpoint.json` (owner-only `0600` / DACL) and speaks the WebSocket protocol by hand. The exposure is **loopback only** — the credential never leaves the machine and is per-spawn, so nothing here widens the network surface. What that process must not obtain is what the CLI is never offered either: the plugin gate, secrets, provider endpoints and trust decisions — and a filter inside the CLI process cannot express that, because the CLI process is the thing being bypassed.

**Per-role field policy (review note A, mandatory).** The command allowlist bounds *which handlers* a CLI connection may reach; two allowlisted commands are wide enough to carry anything, so they are bounded by field as well, in `ipc/cli_policy.py`, on the connection's role:

- **`set_config`** — a CLI frame may write exactly the seven §6.5 keys while the gate is closed, plus `plugin_visible` / `plugin_notify` while the app's own plugin gate is open, and NEVER `developer_mode` / `active_plugin`. Every other key (provider credentials, hotkeys, paths, consent and trusted-endpoint settings, unknown names) is dropped before validation and reported in the ack's `rejected` list — the identical response, message shape and code path an unknown key already produces, so a CLI frame is not an oracle for the config schema. Type and range validation still runs on what survives: the command is narrowed, never re-implemented.
- **`get_config` / `get_defaults`** — a CLI frame sees only the allowlisted keys plus a documented read-only set (`CLI_CONFIG_READ_ONLY_KEYS`: the current-value half of `models current`, `translation status`, `tts current`, `mic current`); a guard test rejects any addition that is a credential, an endpoint, a trust decision or a plugin field. The renderer keeps receiving all declared fields.
- **`get_status`, `get_model_status`, `get_download_queue`, `get_history` (rows), `search_history`, `get_history_count`** — projected by name, recursively: no secret / endpoint / trust key, and no plugin or internal-surface field while the gate is closed (including `loaded_via`, which can name the serving runtime — §5.10 exempts only stored History labels).
> AGENT-PROPOSED (needs owner approval) - except the requirement itself, which the owner ruled: the field gate must be server-side. The concrete lists above (the seven writable keys as applied, the documented read-only set, the gate-hidden fields including `loaded_via`, and the secret/endpoint/trust name families that are never visible) are this agent's reading of §6.5 and §2.1. `tests/cli/test_cli_field_policy.py` names each one, so editing a list fails a specific test instead of drifting.

The gate state is read on every command and never cached (owner B), so opening or closing it changes the very next frame. Tests: a raw WS client authenticated as `role=cli` sends `set_config` for `developer_mode`, `active_plugin`, a provider key, a hotkey and an unknown key — all five answered identically and nothing reaches the writer; `get_config` on the same connection never returns a key outside the allowlist; toggling the gate mid-session flips what `plugin_visible` / `plugin_notify` do, on the next frame.

**Mutating and destructive CLI commands: the exact IPC name (review note B).** Every write §6's tree offers must have a named, allowlisted app-side path; a command whose only route is a forbidden one is a dead end, not a plan.
> AGENT-PROPOSED (needs owner approval): the command chosen for each row - above all the two NEW registry names `cli_history_clear` and `cli_dictionary_apply`, and the `save: true` extension of `cli_retranslate`. The requirement that every write name one allowlisted app-side command is the owner's review note.

| CLI command | Allowlisted IPC name | Why this name |
|---|---|---|
| `dictation stop` | `commit_dictation` (new) | The only other stop control is `toggle_dictation`, which also STARTS a cycle (C-START-USER-1). |
| `dictation cancel` | `force_cancel_transcription` | Already the app's cancel path; refuses with `no_active_cycle` when nothing is live. |
| `translation on/off/set-target`, `settings set`, `mic select`, `models select`, `tts select` | `set_config` | The canonical config write (`config_handlers.py:383`), narrowed per role as above. |
| `history translate --save` | `cli_retranslate` with `save: true` (same handler, Phase 2) | The preview is read-only; the write is an explicit, separately-flagged call that goes through the History writer and adds a version (§5.6) without touching `text`. |
| `history clear` | `cli_history_clear` (new, Phase 2) | `clear_history` / `delete_history` / `restore_history` stay unreachable. The handler counts the rows, refuses unless `confirm_count` equals that exact count (`confirmation_required` with the expected count otherwise), writes + `fsync`s + verifies the backup, and only then deletes through the existing history writer, returning `cleared_count` + `backup_path`; a failed backup deletes nothing. |
| `history export` overwrite | none (local file write, no IPC) | `file_exists` / `--yes` are file decisions in the CLI process; there is nothing to allowlist. |
| `dictionary add/edit/delete`, `snippets add/edit/delete` | `cli_dictionary_apply` (new, Phase 4) | `save_vocabulary` / `save_templates` REPLACE the whole list, so a CLI edit through them could clobber a concurrent GUI edit. A single-entry handler applies one change inside the app, re-checks the list it read, and answers `conflict` / exit 1 ("the list changed; re-run") when they differ — never a read-modify-write of the whole file from the CLI process. |
| `models download/pause/resume/cancel/delete/import` | `download_model`, `pause_model_download`, `resume_model_download`, `cancel_model_download`, `delete_model`, `import_model` | Existing app handlers, which already own the disk-space, checksum and in-use refusals; `delete_model` refuses the active engine (C-MODEL-1). |
| `media transcribe start/cancel` | `media_transcribe_start`, `media_transcribe_cancel` | Job-scoped cancel only, never a shared abort signal (C-MEDIA-2). |
| `tts prepare/delete/stop/speak` | `tts_prepare`, `tts_delete`, `tts_stop`, `tts_speak` | `tts_speak` plays audio out; it opens no microphone and starts no capture cycle. |

Destructive-safety logic (exact counts, backup write + `fsync` + row verification, refusing the active model, refusing while a cycle is live) lives in these app handlers, not only in the CLI process, so a hand-built frame cannot skip it either.

**Must stay unreachable for the CLI credential**: `toggle_dictation`, `microphone_test_start`, `level_monitor_start`, `live_preview`, `chat_listen_start`, `onboarding_start`, `onboarding_apply` (all can open a mic or start recording); `start_cuda_download`, `run_prewarm`, `transcribe_offline`; `clear_history`, `delete_history`, `restore_history`, `undo_last`; `restart_app`, `quit_app`; host-only `shutdown`, `tray_click`, `heartbeat`, `relaunch_ack`, `bubble_host_hidden` (`registry.py:112`); secret/OS commands `provider_set_key`, `provider_clear_key`, `add_trusted_endpoint`, `test_cloud_connection`, all `screenshot_*`, `reset_macos_accessibility`, `reset_linux_permissions`, `open_data_folder`, `open_mic_settings`, `open_prewarm_log`. Any call outside the allowlist returns `endpoint_forbidden` / exit 1. **No CLI command or flag may toggle the plugin gate** (`§2.1` B): no such command exists in this allowlist.

**Concurrency / rate limits.** Existing: cost-weighted sliding limiter 200/1s burst, 600/10s sustained (`ipc/rate_limiter.py:65-68,212-337`), per-process but shared across WS connections (`sidecar_ws.py:82-85`; reconnect does not reset), dispatch lock with ≤12 s mutator wait (`dispatcher.py:33-34,104-109`), config RLock + cross-process file lock, single history writer queue. Missing: caller role, per-role budget, CLI connection slot. Add: `role` in the auth frame; allow a second authenticated connection only when `role=cli` while keeping the host/renderer single-connection invariant (`connection.py:70-107`); a **separate CLI budget** with headroom reserved for host heartbeat (`heartbeat` already bypasses the limiter at `rate_limiter.py:306-308`); a CLI connection slot so a looping agent cannot crowd the GUI's 200/600 window.

**Exact app-side change sites** (new app code, not just a CLI adapter):
1. `voice_typer/server/cli_endpoint.py` (new) — publish/read/unlink the endpoint file; reuse `security/atomic_write.py:111-255`, `security/secure_read.py`, `backend_pid.py:34-71`, `_paths.run_dir():92-98`.
2. `voice_typer/server/sidecar_ws.py:437-452` — publish after bind; unlink on shutdown (`ipc/lifecycle.py:163-266`).
3. `sidecar_ws_internals/handshake.py:27-97` — accept `role` additively.
4. `sidecar_ws_internals/connection.py:70-107` — allow one `role=cli` connection.
5. `ipc/registry.py:30-71,113-255` — add `_CLI_ALLOWED_COMMANDS`, add `cli_gate_state` and `commit_dictation` and `cli_retranslate` as read-only/self-serialized as appropriate, with handlers in `handlers/cli_handlers.py` (new).
6. `ipc/dispatcher.py:40-117` — enforce the CLI allowlist before handler lookup; return `endpoint_forbidden`. The same role also narrows the FIELDS of `set_config` and projects the config-shaped reads, through `ipc/cli_policy.py` (review note A) — the command gate alone leaves `set_config` able to write `developer_mode`.
7. `ipc/rate_limiter.py:71-199,212-393` — per-role budget and new command costs.
8. Rust `allowlist.rs` **only if** the renderer needs the new commands; otherwise parity pins must record an explicit CLI-only delta (`tests/test_ipc_command_parity.py:122-164`, `test_security_doc_command_count.py:122-145`, `docs/ipc-reference.md:45`, `SECURITY.md:37-38,51`, `FEATURES.md`, `CONTRIBUTING.md`) — update all counts in the same change (E9/C-PARITY-1/SEC-019).
9. CLI side: `voice_typer/server/cli_transport.py` (Phase -1 name; `cli/transport.py` from Phase 0, §4.3) reads the endpoint, connects WS, authenticates with `role:"cli"`, sends flat `{type:cmd,data,id}` frames.
10. `ipc/cli_policy.py` (new, review note A) — the per-role FIELD policy: the `set_config` key allowlist and the read projections. `ipc/dispatcher.py` applies both on the connection's role; a filter inside the CLI process is a convenience, never the enforcement point.
> AGENT-PROPOSED (needs owner approval): giving the field gate its own `ipc/cli_policy.py` module instead of extending `ipc/registry.py`, so the registry keeps only command names.

**Tests** (real path, fakes only at the WS transport): stale endpoint file + dead PID → `app_not_running`, never a hang; endpoint file with wrong owner/permissions → refused; missing file during startup → bounded retry then `app_not_running`; two CLI connections → second rejected; **a non-allowlisted command is rejected with `endpoint_forbidden`** (test with `toggle_dictation` and `clear_history`); CLI cannot toggle the plugin gate (no command/flag exists — source-guard test); per-role budget test (looping CLI leaves GUI budget headroom); parity/count tests green. This is its own phase item before Phase 0's adapter can function (§8).

### 5.1 Success, failure and exit codes (D1, stable)

Success (always):
```json
{"status":"success","data":{...},"message":"Plain-English result."}
```
Failure (always):
```json
{"status":"failure","error":{"code":"stable_error_code","message":"Plain-English explanation and next action."}}
```
No other top-level fields in v1. Exit codes are a technical carrier:

| Exit | Meaning |
|---|---|
| 0 | Success (including `--dry-run` previews). |
| 1 | Command failed (any domain error not listed below). |
| 2 | Bad arguments / invalid flag / validation failure. |
| 3 | `app_not_running` — start Lausu and retry. |
| 4 | `confirmation_required` — re-run with `--yes`. |

Stable error codes with their exact exit (never renamed in v1):

| Error code | Exit | When |
|---|---|---|
| `invalid_arguments` | 2 | Unknown command/flag, missing required argument, wrong value type. Unknown command message suggests the closest command from the §6 table. |
| `validation_failed` | 2 | Schema/value validation failed (bad date, bad language, bad path). |
| `invalid_filter` | 2 | Bad `--from`/`--to`/`--translated`/`--min-chars` on history/export/analytics. |
| `invalid_language` | 2 | Unsupported target language. |
| `invalid_id` | 2 | Malformed id (not an integer / not a known job form). |
| `limit_exceeded` | 2 | `--limit` above 500: "Ask for at most 500 rows per command; use --cursor to page." |
| `not_found` | 1 | Well-formed id does not exist. |
| `version_not_found` | 1 | History translation version number does not exist. |
| `already_exists` | 1 | Duplicate dictionary/snippet entry (real apply path skips case-insensitively; report, never silently skip). |
| `confirmation_required` | 4 | Missing `--yes` on a destructive command, or wrong/missing `--confirm-count` on `history clear`; message includes the expected count. |
| `app_not_running` | 3 | Connection failed after a hidden auto-start attempt timed out (§5.0/§5.9). Exception: `app status`, which succeeds with `state:"not_running"`. |
| `app_start_timeout` | 3 | Hidden auto-start was spawned but the endpoint did not appear within 60 s; message "Lausu did not become ready in time. Try again." |
| `app_not_installed` | 1 | Bare `lausu` with no installed/release binary (§1), exact message there. |
| `microphone_not_found` | 1 | Mic id/name not in the canonical list; no fallback. |
| `invalid_microphone` | 2 | Duplicate exact-name match, or malformed value. |
| `model_not_installed` | 1 | `models select` target not on disk. |
| `model_loading` | 1 | Target model still loading; no selection change. |
| `dictation_in_progress` | 1 | Switch refused while a cycle is active (C-CONC-1). |
| `no_active_cycle` | 1 | `dictation stop`/`cancel` with nothing active. |
| `disk_space_low` | 1 | Download refused; free bytes below required size. |
| `download_failed` | 1 | Verified transfer failed. |
| `checksum_mismatch` | 1 | SHA/size verification failed. |
| `invalid_source` | 2 | Media source is neither an existing local file nor a supported URL. |
| `job_not_found` | 1 | Unknown media/download job id. |
| `media_too_short` | 1 | Decoded audio below `MIN_MEDIA_SECONDS`. |
| `media_truncated` | 1 | Decoded audio below expected − tolerance (C-MEDIA-3). |
| `file_exists` | 1 | Export/import would overwrite an existing file without `--yes`; the message names the path and the `--yes` retry. AGENT-PROPOSED (needs owner approval): this row said **4** before; the change keeps `failure` non-zero as the owner's rule requires, and only moves it from the confirmation code to the domain code, because `confirmation_required` / 4 is the code `--confirm-count` gates answer with (§6.4). |
| `export_write_failed` | 1 | Local file write/fsync failed; no upload attempted. AGENT-PROPOSED (needs owner approval): for `history clear` the envelope should also carry `data.backup_path`, which only restates what §6.4's backup column already requires ("return `export_write_failed` / exit 1 with the path and reason") - the half-written backup is the user's recovery point. |
| `endpoint_stale` | 3 | Endpoint file exists but points to a dead process; treated as `app_not_running` (§5.0). |
| `endpoint_forbidden` | 1 | CLI credential rejected by the least-privilege allowlist (§5.0). |

There is **no** plugin-specific error code. While the app's plugin gate is closed, plugin keys/models/flags are indistinguishable from unknown ones (`invalid_key`/`invalid_model` as appropriate), with identical message shape and timing (§5.0/§2.1).

When the app is not running, all commands except `help`, `agent-guide`, `--version` and `app status` first attempt a hidden auto-start (§5.9), then return `app_not_running` / `app_start_timeout` / exit 3 if it never becomes ready. `app status` never auto-starts and succeeds with `state:"not_running"`.

> **AGENT-PROPOSED (needs owner approval) — recorded, not applied.** An earlier pass of this plan made `app_start_timeout` exit 0 with a `failure` envelope, arguing that a timeout on the launch *this command* started is a normal completion and that agents scripted to halt on non-zero would halt on a launch that may still succeed. **Reverted**: the owner's rule is `success` = exit 0 and `failure` = non-zero, and an agent that trusts the exit code must not read a timeout as success. If the underlying concern (distinguish "retry me" from "halt") is worth solving, the shape that fits the rule is a stable field inside the failure envelope (e.g. `error.retryable: true`), not an exit-code exception — that is a v1-scope decision for the owner, so it is listed here and in the PR's Needs-owner-approval section instead of being written into the contract.

### 5.2 D-MIC — `mic list|select|current`

- `lausu mic list [--human]` — canonical device list from `list_microphones()` (`server_platform/microphone_list.py:293`), System Default first, stable IDs `"<host api>|<name>[#N]"`, no UI-side filtering (C-MIC-5/7/9).
```json
{"status":"success","data":{"devices":[{"id":"WASAPI|Microphone (Realtek)","name":"Microphone (Realtek)","is_system_default":true,"available":true},{"id":"WASAPI|Headset Mic","name":"Headset Mic","is_system_default":false,"available":true}],"system_default_id":"WASAPI|Microphone (Realtek)"},"message":"2 microphones."}
```
- `lausu mic select <id-or-exact-name> [--dry-run] [--human]` — resolves by stable id first, then exact name; writes `config.microphone` through `set_config` (SEC-002 allowlist, `allowlist.py:154`). Missing/unplugged device → `{"status":"failure","error":{"code":"microphone_not_found","message":"Microphone '<value>' was not found. Run 'lausu mic list' and use an exact name or id."}}`, exit 1. **Never a silent fallback** (C-MIC-2/C-MIC-4). Explicit System Default is the id `system-default` mapping to `config.microphone = null` (C-MIC-1/9).
- `lausu mic current [--human]` — reads `config.microphone` and live enumeration:
```json
{"status":"success","data":{"id":null,"name":"System Default","is_system_default":true,"available":true,"state":"follows_os"},"message":"Using System Default."}
```
  - Concrete selection: `{"id":"WASAPI|Headset Mic","name":"Headset Mic","is_system_default":false,"available":true,"state":"selected"}`.
  - **No devices at all**: `list` succeeds with `devices:[]` and message "No microphones were found. Connect a microphone and try again."; `select` fails `microphone_not_found`; `current` returns `available:false`, `state:"unavailable"`.
  - **Device disappears mid-session**: `current` reports `available:false`, `state:"unavailable"`, and the last known `name`; no substitute device is chosen; message "The selected microphone is unavailable. Run 'lausu mic list' to pick another." The GUI's existing C-MIC-2 feedback stays unchanged.
  - **Default-device change by the OS**: a `config.microphone:null` selection keeps following the OS (`state:"follows_os"`); `is_system_default` re-reads live on every call. A concrete selection is unaffected.
  - **Duplicate display names**: the canonical list can contain same-name records with distinct `#N` ids (C-MIC-7); an exact-name match with more than one result fails `invalid_microphone` with "Several microphones share that name. Use the id from 'lausu mic list'." — never pick the first.

### 5.3 D-ENGINE — `models select|current`

`lausu models select local|cloud [--model ID] [--provider ID] [--dry-run] [--human]`, plus **`lausu models select plugin <plugin-id> [--dry-run] [--human]` only while the app's plugin gate is open** (owner B). When the gate is closed, `plugin` is an unknown value and returns `invalid_model` with the same message/timing as any unknown engine — never a plugin-specific error.

Switching releases the previous engine through the canonical `internal_plugin_hook.sync_selection(app)` path in the same persisted write (`config_handlers.py:156-182,287-302`): selecting local writes `model_size`/`asr_backend` and clears `active_plugin`; selecting a plugin writes `active_plugin` and leaves the local model idle. With the gate closed, a previously active plugin is reported as the local/cloud state (the backend's derived `active_plugin_name` is `""` when closed, `service/config_service.py:93-98`, `internal_plugin_hook.py:175-188`) — the CLI mirrors the GUI sidebar, which shows the model instead of the plugin (`SidebarActiveModel.tsx:20-31`). The response wording: gate closed → `"Local speech model is now active."` / `"Cloud speech provider is now active."` with **no plugin field**; gate open → the plugin's real display name as the GUI shows it, plus a plain statement that the dedicated browser may open and the first press may wait for its window (`bridge/session.py:307-361`). Selecting a plugin **never starts a recording** (C-START-USER-1).

```json
{"status":"success","data":{"engine":"local","model":"parakeet-ultra-q8-0","provider":null,"state":"idle"},"message":"Local speech model is now active."}
```
Gate-open plugin row in `models list`: `{"id":"google-stt-web","name":"Google STT","engine":"plugin","installed":true,"usable":true,"needs_browser_profile":true}` — display names come from the GUI mapping (`lib/utils/format.ts:138-143`). Selecting a plugin with Chrome missing returns `invalid_model` with the GUI's plain hint ("install Chrome or set LUASU_CHROME_PATH", `bridge/chrome_profile.py:370-373`) and exit 1; a locked profile returns the same generic failure with the GUI's "profile busy" hint (`internal_plugin_hook.py:152-154`) — no dedicated plugin error code exists in the backend today (`plugin_failure` event carries a message only, `session.py:1353`). `lausu models current [--human]` returns the same `data` shape without mutating; with the gate closed it never includes a plugin field.

- Selected model not installed → `model_not_installed`, message "Model <id> is not installed. Run 'lausu models download <id>'." No selection change.
- Model loading → `model_loading`, message "Model <id> is still loading. Try again in a moment." No selection change.
- Dictation in progress → `dictation_in_progress`, message "Wait for the current dictation to finish, then switch again." No selection change (C-CONC-1).
- `--dry-run` reports the before/after values and `preview:true`, writes nothing.
- Cloud selection needs the existing provider consent (`asr_provider_consent`, `_schema.py:197`) already in place; the CLI never grants consent silently and never starts a model download as part of `select`.

### 5.4 D-DICTATION — `status|stop|cancel`, no start

- `lausu dictation status [--human]` → `{"status":"success","data":{"state":"idle|recording|transcribing","cycle_id":null,"started_at":null},"message":"No dictation is in progress."}`. Production never includes plugin fields.
- `lausu dictation stop [--human]` commits the active dictation through the same commit path as the UI (C-ASR-4: commit control is distinct from discard). **Verified gap:** the registry has only `toggle_dictation`, whose handler calls `service.toggle_dictation()` inside `dictation_origin.user_action("button")` (`handlers/dictation_handlers.py:12-29`) — it both starts and stops, so it must NOT be exposed to the CLI. New app code `commit_dictation` (stop/commit only, refuses when nothing is recording) is required (§5.0); it goes in the CLI allowlist, not the renderer allowlist unless the UI adopts it. It returns status only (`{"state":"transcribing","cycle_id":"..."}` / `"idle"`); transcribed text is never printed by the CLI (C-TRANS-1) — it goes to paste and History.
- `lausu dictation cancel [--human]` uses the existing `force_cancel_transcription` command (`ipc/registry.py:206`; handler `dictation_handlers.py:42-53`) and discards the active cycle.
- Nothing recording: both `stop` and `cancel` return `no_active_cycle`, message "No dictation is in progress.", exit 1. No crash, no state change.
- **There is no `lausu dictation start`.** Reason: C-START-USER-1 (USER-INITIATED-START RULE) — a microphone recording may only start from an explicit user action; an AI agent must never open the microphone. The agent's need for audio is covered by `lausu media transcribe PATH|URL`. A future start command is a separate owner decision (§9).

### 5.5 D-DISCOVERY — help and agent guide

- `lausu help --json` → generated from the single command table in §6 (no second hand-maintained list):
```json
{"status":"success","data":{"version":"1.0.0","commands":[{"name":"history list","noun":"history","verb":"list","syntax":"lausu history list [--limit N] [--cursor TOKEN] [--human]","arguments":[],"flags":[{"name":"--limit","type":"int","default":20},{"name":"--cursor","type":"string"}],"output_shape":"{rows,next_cursor,total_count}","error_codes":["invalid_filter","app_not_running"],"destructive":false,"dev_only":false,"needs_app_running":true}],"global_flags":["--human","--yes","--dry-run","--dev","--hidden"]},"message":"Command catalogue."}
```
  The table is **generated per call from the current gate state** obtained via `cli_gate_state`: gate closed → plugin commands, `plugin` targets and every plugin string are **absent**, not merely marked; gate open → `models select plugin <id>` and plugin entries appear with the GUI's names. `dev_only` becomes `gate_open` (boolean) in this entry. `global_flags` includes `--version`.
- `lausu agent-guide [--json]` prints a ready-to-use plain-English guide: the full §6 command table, safe workflows (notably the translation-fixing workflow: `dictionary test` before `dictionary add`, then `history translate ID --target LANG` preview, then `--save`), and the rules: **JSON by default, `--human` for reading, destructive actions need `--yes`, `--dry-run` previews**. `--json` returns the same guide as structured data. No installed skill file, no guide file on disk, no per-harness setup (same reasoning as rejecting MCP).
- Pasteable snippet for any agent's instructions: **`Run \`lausu agent-guide\` before using Lausu.`** Documentation location: recorded here (§5.5); at implementation time add it to the README section that introduces the CLI for agents. No installed skill file, no guide file on disk, no per-harness setup (same reasoning as rejecting MCP).
- `agent-guide` is also generated per call from the same gate state; gate closed → zero plugin names/targets/flags/notes anywhere, gate open → plugin targets present with GUI wording. Both states are covered by the two-state plugin-output scan test (§7), including toggle-mid-session: open → next CLI command shows plugins, close → next command shows none, reopen → they return.

### 5.6 D-RETRANSLATE-STORAGE — `history translate`

`lausu history translate <id> --target LANG [--human]` is a **preview by default**: it applies the current language-agnostic dictionary through the real apply path and returns the proposed translation; **nothing is saved**.

```json
{"status":"success","data":{"id":42,"target":"en","preview":true,"original":"مرحبا بالعالم","current_translation":"Hello world","proposed_translation":"Hello, world","dictionary_rules_applied":["مرحبا -> Hello"],"compare":{"old":"Hello world","new":"Hello, world"}},"message":"Preview only; nothing saved. Re-run with --save --yes to store a new version."}
```
`lausu history translate <id> --target LANG --save --yes` stores an **additional version** on the same History item; original raw text and all earlier versions are never overwritten or lost.

```json
{"status":"success","data":{"id":42,"target":"en","version":2,"saved":true,"compare":{"old":"Hello world","new":"Hello, world"}},"message":"Saved translation version 2."}
```
- Storage: additive migration to schema v8 (current is 7, `history_db_internals/schema.py:26`): new table `translation_versions(id, history_id, version, text, target_language, model, dictionary_state TEXT NULL, created_at)`, plus an additive nullable `applied_rules TEXT` on `transcriptions` (§5.6.1). Old rows are untouched; `_backup_before_migration` and the transactional version bump stay as-is (`:320-420`).
- **Which version is current:** version 1 is the existing `transcriptions.text` (what the GUI shows today); each `--save` inserts 2,3,…; the CLI's "current" for export/compare is the highest-numbered version. **The GUI keeps showing `text`/version 1 unchanged** — versions are visible from the CLI only.
- `lausu history show <id>` adds `"versions":[{"version":1,"created_at":"...","model":"...","dictionary_state":null},{"version":2,...}]` and keeps the existing fields.
- `lausu history diff <id> [--from-version N] [--to-version M]` defaults to 1 vs current and returns `{"old":"...","new":"..."}`; this is the compare field the agent uses to measure improvement after adding a dictionary rule.
- Delete: deleting a History row deletes its versions with it (cascade in the same transaction); `restore_history` restores them. Individual version deletion is deferred (§9).
- `dictionary_state` is recorded when the apply path can expose it; otherwise `null` — never fabricated.

#### 5.6.1 Applied-rules field (audit fix, DECIDED)
- Add `transcriptions.applied_rules TEXT NULL` (JSON array of rule strings) in the same v8 migration. It is per-History-row, language-agnostic, and stays `null` until the real apply path records it. It is **not** merged into `vocabulary.json` or `correction-usage.json` (C-PERSIST-1/2). `history show` and export expose it; preview returns the rules used without writing.

### 5.7 D-EXPORT — `history export`

`lausu history export --out <path> --format jsonl|csv [--from TS] [--to TS] [--has-translation] [--raw-only] [--corrected] [--model M] [--language L] [--limit N] [--cursor T] [--yes] [--human]`

- JSONL is the training/review format (one JSON object per line); CSV is for humans. Optional plain-text original/translated pairs if cheap. Streaming write; local path only, never uploaded.
- Fields per row: `id`, `timestamp`, `original_text`, `translated_text` (current = highest version for CLI), `translation_versions` (all, optional), `language_pair`, `model` (GUI's real display label in both gate states; neutral fallback only for unrecognised labels, §5.10), `applied_rules` (null until recorded), `version_number`, `edited` (bool).
- Filters: has translation, raw untranslated only, corrected by the agent (`version > 1`), date range, model, language.
- Skip empty/corrupt rows; report `{"skipped_count":N,"skip_reasons":[...]}` in the response and never silently drop them.
- Refuse to overwrite an existing file without `--yes` (`file_exists`, exit 1 — §5.1, AGENT-PROPOSED there).
- Realistic JSONL lines:
```json
{"id":42,"timestamp":"2026-11-28 10:31:00","original_text":"مرحبا بالعالم","translated_text":"Hello, world","translation_versions":[{"version":1,"text":"Hello world"},{"version":2,"text":"Hello, world"}],"language_pair":"ar-en","model":"Dictation model","applied_rules":["مرحبا -> Hello"],"version_number":2,"edited":true}
{"id":43,"timestamp":"2026-11-28 10:34:12","original_text":"See you tomorrow","translated_text":null,"translation_versions":[],"language_pair":"en-ar","model":"Dictation model","applied_rules":null,"version_number":1,"edited":false}
```

### 5.8 Q16 media warning contract (owner decision, DECIDED)

- Constant: `MEDIA_LONG_WARNING_SECONDS = 7200` in the CLI adapter (no new backend constant; the backend never refuses long media).
- `lausu media transcribe` always returns `data.warning` (`null` or the string in §3.1) and `data.duration_seconds` (`null` when the backend did not measure duration). The warning is advisory only: `status:"success"`, exit 0, job keeps running.
- `lausu media status <job_id>` returns the same `warning` field once duration is known; it never changes `state` or cancels the job.
- There is **no** `--allow-long` flag and no length cap of any kind. Do not add one in a later phase without a new owner decision.

### 5.9 App-not-running behavior — DECIDED (owner batch 2): auto-start hidden

Today every command except `help`/`agent-guide` would return `app_not_running` / exit 3. `app status` is changed to succeed with `state:"not_running"` regardless of the owner's choice, so an agent can ask safely.

| Option | Evidence from the real code | Pros | Cons |
|---|---|---|---|
| 1. Keep the error | Endpoint file absent/dead → `app_not_running` (§5.0); no new behavior. | Simplest, no new failure modes; agent can ask the user to start the app. | Agents cannot do anything headless; cold-start autostart default is true (`_schema.py:99`) but a user can disable it. |
| 2. CLI auto-starts the app hidden | `--hidden` sets `VT_START_HIDDEN=1` (`cli.py:96-100`, `tauri_spawn.py:357-391`); host hides window (`window_bootstrap.rs:34-41`) and mic prewarm is skipped (`device_prewarm.py:53-67`); spawn is fire-and-forget (`_spawn.py:15-36`) with no readiness signal; renderer patience 360 s (`usePython.ts:94-137`); single-instance focuses existing window and exits the second process (`main.rs:99-106`). | Headless agents work; no window or mic on hidden start. | CLI returns "spawned" before "ready" — must poll the endpoint with a deadline; could start an app the user closed deliberately; timeout behavior needed; single-instance race. |
| 3. Hybrid: read-only commands work from local files when app down | History DB (`history_db_internals/`), `config.json`, vocabulary/templates files are local; single writer queue (`writer.py:46-110`), cross-process config lock (`config_internals/paths.py:315-424`). | Agents can read History/analytics/dictionaries with no app. | Two readers of the DB/schema (migrations happen only in app startup, `schema.py:320-420`); risk of reading a mid-migration or uncommitted state; duplicate filter/day-boundary logic unless one shared backend function is used; writes still need the app; more code and a new consistency class of bugs. |

**Owner chose option 2: auto-start hidden, then run.** AGENT-PROPOSED (needs owner approval): the spawn should stay *relaunchable* — the CLI writes or reuses no lock, file or state of its own to "own" the launch, and a second CLI invocation polling while the first spawn is still coming up joins that startup instead of starting another app (the single-instance guard makes a repeat spawn a no-op that exits, so the poller just keeps polling); nothing in the auto-start path may persist across processes. Implement exactly:
1. If the endpoint file is absent/dead, the CLI first verifies an installed/release binary exists (§1); otherwise `app_not_installed` / exit 1.
2. Spawn via the existing hidden path (`cli.py:96-100`, `autostart/tauri_spawn.py:357-391`, `autostart/_spawn.py:15-36`): `VT_START_HIDDEN=1`, no window (`window_bootstrap.rs:34-41`), no mic prewarm (`device_prewarm.py:53-67,103-113`). A recording may only start from a real user hotkey (C-START-USER-1) — the CLI never starts one.
3. Poll the endpoint file with a bounded deadline (C-START-2: not-yet-listening is not dead). While waiting, the CLI emits a single line to stderr "Lausu is starting..." and prints no partial JSON. The deadline is 60 s (matching the host's spawn path; renderer patience is 360 s at `usePython.ts:94-137`). On timeout: `app_start_timeout` / exit 3, message "Lausu did not become ready in time. Try again." (the exit follows the owner's rule; see the §5.1 proposal).
4. Once the endpoint appears, verify PID + permissions, then run the command normally. Single-instance is safe: if the app was already starting, the second process exits and the first focuses the existing window (`main.rs:99-106`, `single_instance.py:301-352`); the CLI then finds the endpoint from that instance.
5. Auto-start applies to reads and writes; destructive commands still require `--yes` and `--dry-run` rules. The CLI never grants consent, downloads a model or opens a microphone as part of startup.
6. `app status` is the safe probe: it succeeds with `state:"not_running"` without auto-starting, then reports `state:"starting"` / `"ready"` for a CLI-initiated start.

### 5.10 History model labels — DECIDED (owner batch 2): mirror the GUI

**Verified GUI reality:** History rows are labelled from the stored `model` id via `formatSourceDisplayName` (`lib/utils/format.ts:138-167`, called at `dashboard/ActivityList.tsx:121`) with NO gate check — a plugin row keeps its real label even when the gate is closed. The neutral `"Dictation model"` string existed only in this plan, not in the renderer. `active_plugin` persists in config (`_schema.py:48`) but the derived `active_plugin_name` is `""` while closed (`config_service.py:93-98`), so the GUI sidebar shows the local model instead (`SidebarActiveModel.tsx:20-31`).

**Owner decision:** the CLI mirrors the GUI — History `model` labels and export `model` fields use `formatSourceDisplayName`'s real labels (`Google STT`, `Claude STT`, `OpenAI STT`, mapping at `lib/utils/format.ts:138-143`) regardless of gate state. The gate-closed "no plugin token anywhere" rule therefore has one deliberate exception: **stored History model labels**, matching the app's own behavior. `"Dictation model"` remains only as the neutral fallback for an unrecognised/legacy engine label, not as a way to hide a known one. Plugin commands, targets, settings keys, help/guide entries and errors still disappear completely while the gate is closed (§4, §5.5, §6.5).

Active plugin while the gate closes: the CLI mirrors the GUI sidebar — `active_plugin_name` is `""` while closed (`config_service.py:93-98`), so `models current`, `app status` and `dictation status` report the local/cloud engine and model; the plugin is not named. The stored `active_plugin` is left untouched by the CLI; only the GUI secret toggle changes the gate (owner B item 3). `models select local/cloud` still releases a plugin through the canonical write (`config_handlers.py:156-182,287-302`); when the gate is closed the response is the ordinary local/cloud message with no plugin field.

---

## 6. Full command tree (v1, no aliases)

Noun-verb only. `destructive?` means `--yes` required; `gate-open?` rows exist only while the app's
plugin gate is open (owner B); "app?" = needs the app running (hidden auto-start per §5.9 applies when it is not).
Argument types are exact; `--human` and `--dry-run` are available on every read unless stated.

| Noun | Exact syntax | Argument types | Flags | Destructive? | Gate-open? | App? | JSON `data` on success |
|---|---|---|---|---|---|---|---|
| app | `lausu app status [--human]` | - | `--human` | no | no | yes | `state` (incl. `not_running`), `version`, `active_engine`, `model`, `started_at`, `plugins_visible` (the key is ABSENT while the gate is closed, never `false` — review note C) |
| history | `lausu history list [--limit N] [--cursor T] [--from TS] [--to TS] [--model M] [--language L] [--translated yes\|no] [--min-chars N] [--query TEXT] [--human]` | N:int<=500, T:string, TS:ISO-8601/local date, M:string, L:string, TEXT:string | as shown | no | no | yes | `rows[]` (id:int, timestamp:string+zone, model:string, language:string, duration:float, char_count:int, word_count:int, has_original:bool, method:string), `next_cursor`, `total_count` |
| history | `lausu history show <id> [--include original\|final\|both] [--human]` | id:int | `--include` default both | no | no | yes | `id`, `timestamp`, `original`, `final`, `diff`, `applied_rules`, `versions[]`, `edited` |
| history | `lausu history diff <id> [--from-version N] [--to-version M] [--human]` | id:int, N/M:int>=1 | versions, `--human` | no | no | yes | `id`, `old`, `new` |
| history | `lausu history translate <id> --target LANG [--save] [--yes] [--dry-run] [--human]` | id:int, LANG:one of 8 | `--save`, `--yes`, `--dry-run` | `--save` | no | yes | preview: `id`, `target`, `preview:true`, `original`, `current_translation`, `proposed_translation`, `dictionary_rules_applied`, `compare`; save: `version`, `saved:true`, `compare` |
| history | `lausu history export --out PATH --format jsonl\|csv [--from TS] [--to TS] [--has-translation] [--raw-only] [--corrected] [--model M] [--language L] [--limit N] [--cursor T] [--yes] [--human]` | PATH:local path, TS:ISO/local date, N:int<=500 | as shown | overwrite only | no | yes | `out`, `format`, `written_count`, `skipped_count`, `skip_reasons[]` |
| history | `lausu history clear --yes --confirm-count N [--dry-run]` | N:int (exact dry-run count) | `--yes`, `--confirm-count` | **yes** | no | yes | `cleared_count`, `backup_path`; dry-run `preview:true`, `would_clear`, `confirm_count` |
| analytics | `lausu analytics show [--range today\|7d\|all\|custom] [--from TS] [--to TS] [--human]` | TS:ISO/local date | `--range` default today | no | no | yes | exact `DashboardData` fields (section 3.1), local-day bucketing |
| dictionary | `lausu dictionary list [--limit N] [--cursor T] [--human]` | N:int, T:string | pagination | no | no | yes | `rows[]` (id:int, source:string, target:string, category:string), `next_cursor`, `total_count` |
| dictionary | `lausu dictionary add --source TEXT --target TEXT [--dry-run] [--human]` | TEXT:string | `--source`, `--target` required | no | no | yes | `id`, `source`, `target`, `category`, `preview` when dry-run |
| dictionary | `lausu dictionary edit <id> [--source TEXT] [--target TEXT] [--dry-run] [--human]` | id:int, TEXT:string | as shown | no | no | yes | same as add |
| dictionary | `lausu dictionary delete <id> --yes [--dry-run]` | id:int | `--yes`, `--dry-run` | **yes** | no | yes | `id`, `deleted:true` / `preview:true` |
| dictionary | `lausu dictionary test --text TEXT [--human]` | TEXT:string | `--text` required | no | no | yes | `input`, `output`, `applied[]` (real apply path, track_usage false) |
| dictionary | `lausu dictionary import PATH [--dry-run] [--human]` | PATH:local path | `--dry-run` | no | no | yes | `written_count`, `skipped_count`, `skip_reasons[]` |
| dictionary | `lausu dictionary export PATH [--yes] [--human]` | PATH:local path | `--yes` | overwrite only | no | yes | `written_count`, `skipped_count`, `skip_reasons[]` |
| snippets | `lausu snippets list [--limit N] [--cursor T] [--human]` | N:int, T:string | pagination | no | no | yes | `rows[]` (`trigger`, `output`, `match_mode` = exact\|contains, `created_at`); no id/name/text fields in storage (templates.py:214-261) |
| snippets | `lausu snippets add --trigger TEXT --output TEXT [--match-mode exact\|contains] [--dry-run] [--human]` | TEXT:string, mode enum default exact | as shown | no | no | yes | `trigger`, `output`, `match_mode`, `preview` |
| snippets | `lausu snippets edit <trigger> [--trigger TEXT] [--output TEXT] [--match-mode exact\|contains] [--dry-run] [--human]` | trigger:string (key), TEXT:string | as shown | no | no | yes | same as add |
| snippets | `lausu snippets delete <trigger> --yes [--dry-run]` | trigger:string | `--yes`, `--dry-run` | **yes** | no | yes | `trigger`, `deleted:true` / `preview:true` |
| models | `lausu models list [--human]` | - | `--human` | no | no | yes | `models[]` (id, installed, active, size_bytes, state); plugin rows only when gate open, with `needs_browser_profile` |
| models | `lausu models status [--human]` | - | `--human` | no | no | yes | `jobs[]` (job_id, state, bytes_done, bytes_total, percent) |
| models | `lausu models current [--human]` | - | `--human` | no | no | yes | `engine`, `model`, `provider`, `state`; plugin fields only when gate open |
| models | `lausu models select local [--model ID] [--dry-run] [--human]` | ID:string | `--model`, `--dry-run` | no | no | yes | `engine`, `model`, `state` |
| models | `lausu models select cloud [--provider ID] [--dry-run] [--human]` | ID:string | `--provider`, `--dry-run` | no | no | yes | `engine`, `provider`, `state` |
| models | `lausu models select plugin <plugin-id> [--dry-run] [--human]` | plugin-id:string from `get_plugins` | `--dry-run` | no | **yes** | yes | `engine`, `name` (GUI label), `state`, `browser_may_open:true` |
| models | `lausu models download <id> [--human]` | id:string registry key | `--human` | no | no | yes | `job_id`, `state`, `bytes_done`, `bytes_total`, `percent` |
| models | `lausu models pause <id> [--human]` | id:string job id | `--human` | no | no | yes | `job_id`, `state:paused` |
| models | `lausu models resume <id> [--human]` | id:string job id | `--human` | no | no | yes | `job_id`, `state:queued` |
| models | `lausu models cancel <id> --yes [--dry-run]` | id:string job id | `--yes`, `--dry-run` | **yes** | no | yes | `job_id`, `cancelled:true` |
| models | `lausu models delete <id> --yes [--dry-run]` | id:string | `--yes`, `--dry-run` | **yes** | no | yes | `id`, `deleted:true` / `preview:true` |
| models | `lausu models import PATH [--dry-run] [--human]` | PATH:local dir (home/temp/HF hub/HF_HOME only, paths.py:94-116) | `--dry-run` | no | no | yes | `imported[]` (repo, file, size_bytes), `skipped[]`; registry SHA/size verification after copy |
| tts | `lausu tts list [--human]` | - | `--human` | no | no | yes | `engines[]` (id, installed, active, state, size_bytes) |
| tts | `lausu tts select <engine> [--dry-run] [--human]` | engine:string | `--dry-run` | no | no | yes | `engine`, `state` |
| tts | `lausu tts prepare <engine> [--dry-run] [--human]` | engine:string | `--dry-run` | no | no | yes | `job_id`, `state`, `percent` (real progress events only) |
| tts | `lausu tts delete <engine> --yes [--dry-run]` | engine:string | `--yes`, `--dry-run` | **yes** | no | yes | `engine`, `deleted:true` / `preview:true` |
| tts | `lausu tts speak --text TEXT [--engine E] [--voice V] [--sample] [--human]` | TEXT:string (or `--sample` replays the shipped clip, tts_handlers.py:114-152) | `--engine`, `--voice`, `--sample` | no | no | yes | `state:playing`; audio rendered on the sidecar via sounddevice (tts/manager.py:32,331,372) |
| tts | `lausu tts stop [--human]` | - | `--human` | no | no | yes | `state:stopped`; stops the currently playing clip only (service/tts.py:70-74) |
| mic | `lausu mic list [--human]` | - | `--human` | no | no | yes | `devices[]`, `system_default_id` (empty list is success) |
| mic | `lausu mic select <id-or-exact-name> [--dry-run] [--human]` | value:string | `--dry-run` | no | no | yes | `id`, `name`, `is_system_default`, `state`, `preview` |
| mic | `lausu mic current [--human]` | - | `--human` | no | no | yes | `id`, `name`, `is_system_default`, `available`, `state` |
| settings | `lausu settings get KEY [--human]` | KEY:string from the four-key allowlist (plus translation/mic keys) | `--human` | no | plugin keys gate-open only | yes | `key`, `value` (secrets redacted), `gate_open` flag - never `dev_only` |
| settings | `lausu settings set KEY VALUE [--dry-run] [--yes] [--human]` | KEY:string, VALUE:typed per key | `--dry-run`, `--yes` on plugin keys | plugin keys only | plugin keys gate-open only | yes | `key`, `value`, `changed:true`, `preview` |
| translation | `lausu translation on [--target LANG] [--dry-run] [--human]` | LANG:one of 8 | `--target`, `--dry-run` | no | no | yes | `enabled:true`, `target`, `preview` |
| translation | `lausu translation off [--dry-run] [--human]` | - | `--dry-run` | no | no | yes | `enabled:false`, `preview` |
| translation | `lausu translation set-target LANG [--human]` | LANG:one of 8 | `--human` | no | no | yes | `target` |
| media | `lausu media transcribe PATH\|URL [--human]` | source:local path or http(s) URL | `--human` | no | no | yes | `job_id`, `state`, `source`, `result_in_history:true`, `warning` (null or >2h text), `duration_seconds` |
| media | `lausu media status <job_id> [--human]` | job_id:string | `--human` | no | no | yes | `job_id`, `state`, `warning` |
| media | `lausu media cancel <job_id> --yes [--dry-run]` | job_id:string | `--yes`, `--dry-run` | **yes** | no | yes | `job_id`, `cancelled:true` |
| dictation | `lausu dictation status [--human]` | - | `--human` | no | no | yes | `state`, `cycle_id`, `started_at`; plugin engine shown only when gate open |
| dictation | `lausu dictation stop [--human]` | - | `--human` | no | no | yes | `state`, `cycle_id` (no text) |
| dictation | `lausu dictation cancel --yes [--dry-run]` | - | `--yes`, `--dry-run` | **yes** | no | yes | `state`, `cancelled:true` |
| help | `lausu help --json [--human]` | - | `--json`, `--human` | no | no | **no** | `version`, `commands[]`, `global_flags[]`, generated from current gate state |
| agent-guide | `lausu agent-guide [--json] [--human]` | - | `--json`, `--human` | no | no | **no** | text guide or `{sections[],commands[],rules[]}`, generated from current gate state |
| (flag) | `lausu --version [--json]` | - | `--json` | no | no | **no** | plain text version; JSON `{"status":"success","data":{"version":"1.0.0"}}` |

`lausu --dev` and `lausu --hidden` are top-level app flags, not commands. Bare `lausu` is not a command and follows the §1 fix. There is **no** `lausu dictation start` in v1. Enabling translation never downloads or starts the translator — that stays a separate consented command.

Rows `tts speak/stop`, `models import`, `history clear`, `translation set-target`, `app status`, `history diff`, `models pause/resume` were reviewed by the owner and **all are kept** (§6.3). Implement every row in this tree.

### 6.1 Analytics exact-totals GUI fix (own item, DECIDED)
- The GUI currently derives totals from a 500-row sample plus `get_history_count` (`useDashboardData.ts:126-198`, `:63`, `:74`). DECIDED: report **exact whole-database totals** from one backend aggregator used by both the GUI and `lausu analytics show`. No second definition of the numbers; fields stay exactly the `DashboardData` list in §3.1. This is a separate implementation item from the CLI adapter because it changes GUI numbers; it needs its own RED/GREEN test and owner-visible note in the rollout. CLI must never report a `sampleSize`-based total while claiming exact.

### 6.2 Per-command output and error matrix (completeness audit fix)

Every row below uses the §5.1 envelope; exit follows §5.1 (0 success, 1 domain failure, 2 bad args, 3 app down, 4 confirmation required). "app down" applies to all rows except `help` and `agent-guide`.

| Command | `data` fields on success | Failure codes |
|---|---|---|
| `app status` | `state` (incl. `not_running`), `version`, `active_engine`, `model`, `started_at`, `plugins_visible` (present ONLY while the gate is open; while closed the key does not exist in the object — review note C: a `false` would still tell an agent the plugin surface is there) | none when app down — success with `state:"not_running"` |
| `history list` | `rows[]` (id, timestamp, model, language, duration, char_count, word_count, has_original, method), `next_cursor`, `total_count` | `app_not_running`, `invalid_filter`, `limit_exceeded` |
| `history show` | `id`, `timestamp`, `original`, `final`, `diff`, `applied_rules`, `versions[]`, `edited` | `app_not_running`, `invalid_id`, `not_found` |
| `history diff` | `id`, `old`, `new` (default v1 vs current; `--from-version`/`--to-version`) | `app_not_running`, `not_found`, `version_not_found` |
| `history translate` | preview: `id`, `target`, `preview:true`, `original`, `current_translation`, `proposed_translation`, `dictionary_rules_applied`, `compare`; save: `version`, `saved:true`, `compare` | `app_not_running`, `invalid_id`, `not_found`, `invalid_language`, `confirmation_required` |
| `history export` | `out`, `format`, `written_count`, `skipped_count`, `skip_reasons[]` | `app_not_running`, `invalid_arguments`, `file_exists`, `export_write_failed` |
| `history clear` | `cleared_count`, `backup_path` (`--dry-run`: `preview:true`, `would_clear`, `confirm_count`) | `app_not_running`, `confirmation_required` (missing `--yes` or wrong `--confirm-count`; message includes the expected count; exit 4) |
| `analytics show` | `todayCount`, `todayChars`, `todayWordCount`, `todayDuration`, `totalCount`, `totalWords`, `totalDuration`, `favoritesCount`, `model`, `device`, `language`, `currentStreak`, `maxStreak`, `activeDays` | `app_not_running`, `invalid_range` |
| `dictionary list` | `rows[]` (id, source, target, category), `next_cursor`, `total_count` | `app_not_running`, `invalid_filter`, `limit_exceeded` |
| `dictionary add/edit` | `id`, `source`, `target`, `category`, `preview` when `--dry-run` | `app_not_running`, `already_exists`, `validation_failed`, `not_found` (edit) |
| `dictionary delete` | `id`, `deleted:true` / `preview:true` | `app_not_running`, `not_found`, `confirmation_required` |
| `dictionary test` | `input`, `output`, `applied[]` | `app_not_running`, `validation_failed` |
| `dictionary import/export` | `written_count`, `skipped_count`, `skip_reasons[]`, `preview` | `app_not_running`, `invalid_arguments`, `validation_failed`, `file_exists` |
| `snippets *` | same fields as `dictionary *` | same as `dictionary *` |
| `models list` | `models[]` (id, installed, active, size_bytes, state), `local`/`cloud` summary | `app_not_running` |
| `models status` | `jobs[]` (job_id, state, bytes_done, bytes_total, percent) | `app_not_running` |
| `models current` | `engine`, `model`, `provider`, `state`; plugin fields only while gate open | `app_not_running` |
| `models select` | `engine`, `model`, `provider`, `state`; gate-open plugin selection adds `name`, `browser_may_open:true`; no `released_plugin` field exists | `app_not_running`, `invalid_model` (also for `plugin` while gate closed), `model_not_installed`, `model_loading`, `dictation_in_progress`, `invalid_arguments` |
| `models download/pause/resume/cancel` | `job_id`, `state`, `bytes_done`, `bytes_total`, `percent` (no time estimate) | `app_not_running`, `invalid_model`, `job_not_found`, `disk_space_low`, `download_failed`, `checksum_mismatch`, `confirmation_required` (cancel) |
| `models delete/import` | `id`/`path`, `deleted`/`imported`, `preview` | `app_not_running`, `not_found`, `confirmation_required`, `validation_failed` |
| `tts list/select/prepare/delete/speak/stop` | `engines[]`/`engine`, `state`, `installed`, `progress` where real; `speak` uses `--text` or `--sample`, audio played server-side; `stop` stops the playing clip | `app_not_running`, `invalid_engine`, `download_failed`, `confirmation_required` (delete) |
| `mic list` | `devices[]`, `system_default_id` (empty list is success) | `app_not_running` |
| `mic select/current` | `id`, `name`, `is_system_default`, `available`, `state`, `preview` | `app_not_running`, `microphone_not_found`, `invalid_microphone` |
| `settings get` | `key`, `value` (secrets redacted), `gate_open` flag | `app_not_running`, `invalid_key` (also for plugin keys while gate closed) |
| `settings set` | `key`, `value`, `changed:true`, `preview` | `app_not_running`, `invalid_key`, `invalid_value`, `confirmation_required` (plugin keys while gate open) |
| `translation on/off/set-target` | `enabled`, `target`, `preview` | `app_not_running`, `invalid_language`, `validation_failed` |
| `media transcribe` | `job_id`, `state`, `source`, `result_in_history:true`, `warning` (null or >2h text), `duration_seconds` (null when unknown) | `app_not_running`, `invalid_source`, `media_too_short`, `media_truncated` |
| `media status/cancel` | `job_id`, `state`, `result_in_history`, `warning` / `cancelled:true` | `app_not_running`, `job_not_found`, `confirmation_required` (cancel) |
| `dictation status` | `state`, `cycle_id`, `started_at`; plugin engine shown only while gate open | `app_not_running` |
| `dictation stop` | `state`, `cycle_id` (no transcribed text) | `app_not_running`, `no_active_cycle` |
| `dictation cancel` | `state`, `cancelled:true` | `app_not_running`, `no_active_cycle`, `confirmation_required` |
| `help --json` | `version`, `commands[]`, `global_flags[]` | `invalid_arguments` |
| `agent-guide` | text guide or structured `{sections[],commands[],rules[]}` with `--json` | `invalid_arguments` |

### 6.3 Additions beyond the owner's list (owner DECIDED to keep all)

The owner's wish list (§2 item 5 + D-* decisions) asks for: history reading/export/retranslation,
analytics, full dictionary/snippets, STT/TTS models, mic list/select, media transcription,
translation switch, agent guide. These rows go beyond it. The owner reviewed them in plain English
and explicitly chose **keep all**; the risks below stay recorded because they shape the safeguards:

| Command | Why it exists | Risk | Owner decision |
|---|---|---|---|
| `tts speak`, `tts stop` | TTS models are in the wish list; playback was assumed useful. | An agent could make the machine speak without a user action; audio surprise. | **Keep** — require an explicit user-triggered command; never auto-play; document the audio-output behavior in the guide. |
| `models import` | Copied from the existing model-management IPC surface. | Adds a file-path-taking command; extra attack surface. | **Keep** — local path only, verify hash/size through the existing path, `--dry-run` previews. |
| `history clear` | Symmetry with other history commands. | Wipes the whole History; irreversible. | **Keep** with the strong §6.4 design (count confirmation + backup). |
| `translation set-target` | Needed to pick one of the 8 target languages. | Duplicates `translation on/off --target LANG`. | **Keep** — both forms write the same canonical config value through `set_config`; no second store. |
| `app status` | Answers "is the app running?" before other commands. | Low: read-only, no private text. | **Keep**. |
| `history diff` | Compare old vs new after a dictionary rule. | Duplicates `history show` diff/compare. | **Keep** — same shared compare helper as `history show` and `history translate`; no duplicated logic. |
| `models pause`, `models resume` | Q15 reuses the existing pause/resume/cancel download path. | Minimal: existing handlers and locks are reused. | **Keep** (also owner-decided via Q15). |

### 6.4 Destructive commands and safeguards (incl. `history clear`)

`--dry-run` always shows the exact effect and writes nothing; missing `--yes` returns
`confirmation_required` / exit 4. For whole-history deletion that is not enough:

| Command | Safeguard in v1 | Backup / recovery |
|---|---|---|
| `history clear` (owner kept) | `--dry-run` first prints `would_clear` = exact item count; the real call requires **both** `--yes` and `--confirm-count N`, where N must equal that exact count. Message states: "This cannot be undone." Wrong/missing count → `confirmation_required` with the expected count, exit 4 (same code everywhere). | Automatic local backup is **required** (owner decision). A file write cannot be part of a SQLite transaction, so the real order is: (1) write the full export to `<config>/history-backups/history-<UTC timestamp>.jsonl` via a streaming writer; (2) `flush()` + `os.fsync()`; (3) re-open and verify its JSONL row count equals `would_clear` and every row parses; (4) only then delete through the existing history writer - NOT via the `clear_history` IPC command, which §5.0 keeps unreachable for a CLI frame, so steps (1)-(5) run inside the dedicated `cli_history_clear` handler (AGENT-PROPOSED, tracker row 44); (5) return `data.backup_path`. If any backup step fails, **delete nothing** and return `export_write_failed` / exit 1 with the path and reason. No upload. |
| `dictionary delete` / `snippets delete` | `--dry-run` shows id, source, target, category; `--yes` required; a missing id returns `not_found` before anything is deleted. | No automatic backup needed: single row, and the six-category + `_deleted` tombstone semantics stay intact (C-PERSIST-1). Re-adding is cheap. |
| `models delete` | `--dry-run` shows id, installed size, active state; `--yes` required; active model refuses with `dictation_in_progress` unless idle. | No backup: files are re-downloadable from the verified source; never delete a model mid-use (C-MODEL-1). |
| `tts delete` | `--dry-run` shows engine and pack size; `--yes` required; active TTS engine refuses while in use. | No backup: pack is re-downloadable; config field cleared through canonical `apply_config`. |
| `models cancel` / `media cancel` / `dictation cancel` | `--dry-run` shows the exact job/cycle id; `--yes` required; `no_active_cycle` / `job_not_found` if nothing is live. | No backup: cancellation is scoped, never a shared abort signal (C-MEDIA-2). |
| `history export` overwrite | Refuses an existing file without `--yes`; `--dry-run` shows target path and row count. | Writes a new local file; never overwrites silently. |

Owner decision 2026-11-29: `history clear` stays with the count confirmation and the automatic local backup. The same "show exact effect first" rule applies to every destructive row above.

### 6.5 Exact settings allowlists (no enumeration by trial)

- **Gate closed** — `settings get/set` accepts exactly: `autostart`, `fast_startup`, `show_notifications`, `model_idle_unload_minutes`, `translation_enabled`, `translation_target_language`, `microphone`. Every other key (including `plugin_visible`, `plugin_notify`, `developer_mode`, `active_plugin`) returns `invalid_key` with the same message and the same timing as any unknown key. No key is listed in help/guide while closed. `get_config` still exposes all declared fields to the GUI — a CLI connection must not forward or display plugin field names while closed (`config_sanitizer.py:200-210`).
- **Where the allowlist is enforced (review note A).** Both halves are SERVER-side, in `ipc/cli_policy.py`, keyed on the connection's role (§5.0): the key set narrows `set_config` before validation, and `get_config` is projected before the answer leaves the process. The CLI-side filter stays — it is what makes `help --json`, `agent-guide` and the `invalid_key` message possible for a human — but it is a presentation layer, never the security boundary, because any same-user process can speak the protocol without the CLI.
- **Gate open** — additionally accepts `plugin_visible`, `plugin_notify` (`_schema.py:49-53`, `allowlist.py:307-310`). `developer_mode` and `active_plugin` are NEVER CLI-writable: the gate is toggleable only by the GUI secret sequence (owner B item 3).
- Tests: identical message/exit/timing for a plugin key and a random unknown key in both states; no plugin key appears in `help --json`/`agent-guide` while closed; no CLI command can set `developer_mode`/`active_plugin`; the same three assertions re-run on the RAW protocol for `role=cli` with no CLI process in the loop, plus `get_config` never carrying a non-allowlisted key on that connection (`tests/cli/test_cli_field_policy.py`).
> AGENT-PROPOSED (needs owner approval): keeping a CLI-side filter as the presentation layer (it is what makes `help --json`, `agent-guide` and the `invalid_key` message possible for a human) while the server holds the enforcement. The server-side enforcement is the owner's ruling.

---

## 7. Test plan and acceptance checks

Shape for every command: (1) RED test at the real CLI entry with fakes only at WS/IPC transport, clock and process spawn; (2) minimal adapter to the existing handler/service; (3) GREEN through a real handler with transport fake; (4) failure-path test for the error codes in §5.1; (5) two-state plugin-output scan; (6) `--help`/guide generated-table test.
Connection tests (phase -1) are listed in §5.0: stale/dead endpoint, wrong permissions, startup race, second CLI connection, non-allowlisted command → `endpoint_forbidden`, CLI cannot toggle gate, per-role rate budget, parity/count gates — plus the per-role FIELD policy (review note A): a raw `role=cli` socket answering a forbidden `set_config` key exactly like an unknown one, `get_config` on that connection never carrying a non-allowlisted key, and secret/endpoint/trust/plugin names absent from `get_status` / `get_model_status` / history rows (including nested rows).
Exit codes follow §5.1 and the owner's rule that a `failure` envelope is always non-zero and `success` is always 0; `tests/cli/test_cli_exit_code_invariant.py` asserts that invariant against the §5.1 table itself, so no future row can ship an exit-0 failure.

| Command group | RED test name / assertion | Key acceptance command → expected output |
|---|---|---|
| bare `lausu` | `no_installed_binary_exits_1_with_exact_message`; `debug_binary_rejected`; `dev_flag_still_launches` | `lausu` with no installed binary → stderr exact §1 sentence, exit 1, no browser/dev URL |
| `app status`, `models current`, `mic current`, `dictation status` | each returns the exact §5 JSON shape; with gate closed no plugin token, with gate open plugin entries present; `app status` succeeds with `state:"not_running"` when app is down | `lausu dictation status` → `{"status":"success","data":{"state":"idle",...},"message":"No dictation is in progress."}` |
| `history list/show/diff` | default 20, `--cursor`, `limit_exceeded` above 500, History `model` mirrors GUI real label in both gate states, diff old vs new | `lausu history list --limit 20` → rows + `next_cursor` + `total_count` |
| `history translate` | preview writes nothing; `--save` adds version 2; original + v1 byte-identical; `compare` present | `lausu history translate 42 --target en` → `preview:true`, no row change; `... --save --yes` → `version:2` |
| `history export` | JSONL line shape with Arabic+English; skip counts; overwrite refused without `--yes` (`file_exists`, exit 1); a failed backup write carries `backup_path`; streamed (no full buffer) | `lausu history export --out /tmp/out.jsonl --format jsonl` → file + `skipped_count` |
| `dictionary`/`snippets` | real apply path used by `test`; duplicate → `already_exists`; six categories + `_deleted` preserved on import/export | `lausu dictionary test --text "..."` → `{input,output,applied}` |
| `models select` | previous engine released via `sync_selection` (`config_handlers.py:156-182,287-302`); gate closed `plugin` → `invalid_model` identical to unknown; gate open → GUI name + browser hint; not-installed / loading / busy cases | `lausu models select local` → "Local speech model is now active."; `lausu models select plugin google-stt-web` only while gate open |
| `mic list/select/current` | System Default first and stable ids; unplugged → `microphone_not_found`; no fallback; default change followed | `lausu mic select "Headset Mic"` → selected id; removed device → `microphone_not_found` |
| `media` | job id returned, no time estimate, History row written, `media_too_short`/`media_truncated` intact; >2h warning at exactly 7200 s, job continues, no `--allow-long` flag | `lausu media transcribe long.mp4` → job id + `warning` text; status stays running |
| `history clear` (kept, strong design) | `--dry-run` count exact; missing or wrong `--confirm-count` deletes nothing; backup file created before delete; "cannot be undone" in message | `lausu history clear --dry-run` → `would_clear:N`; `... --yes --confirm-count N` → `cleared_count:N`, `backup_path` |
| `dictation stop/cancel` | no active cycle → `no_active_cycle`; stop commits, cancel discards; no start command exists | `lausu dictation stop` with nothing recording → error + exit 1 |
| `help --json` / `agent-guide` / `--version` | generated from §6 table and current gate state; `--version` plain and `--json`; two-state scan: gate closed zero plugin tokens in every output incl. errors/help/guide, gate open plugin targets present and correct | `lausu help --json` → commands array; gate closed has no `plugin` target |
| plugin gate (two-state + toggle) | `gate_closed_leaks_nothing` across commands/help/guide/errors/settings (History `model` exception asserted separately); `gate_open_matches_gui_names`; `toggle_open_close_reopen` — next command reflects the new state every time; CLI has no command/flag/IPC to toggle gate; History labels mirror GUI in BOTH states | open → plugin entries appear; close → next command shows none; reopen → they return; `history list` model label unchanged across toggle |
| `settings get/set` | exact four-key + translation/mic allowlist; plugin keys behave as `invalid_key` with identical message/timing while gate closed; gate open they work; the SAME assertions run against the raw socket with no CLI process (server-side enforcement, review note A) | `lausu settings get plugin_visible` gate closed → same `invalid_key` as `bogus_key` |
| app down | hidden auto-start spawns with `VT_START_HIDDEN=1`, no window, no mic stream, endpoint polled with 60 s deadline; `app status` returns `not_running` without starting; timeout → `app_start_timeout` / exit 3; (AGENT-PROPOSED) a second CLI call while a spawn is still coming up joins that startup instead of launching a second app, with no CLI-side lock |
| cross-cutting | `--dry-run` writes nothing; missing `--yes` → exit 4; JSON field names stable | `lausu models delete x` without `--yes` → `confirmation_required`, exit 4 |
| analytics exact totals | aggregator returns exact DB count; GUI and CLI agree; no 500-row sample in totals | `lausu analytics show --range all` → exact `totalCount` |

All tests run locally; no model download, no real microphone capture, no network. UNVERIFIED until a real Windows build: installer contents, real IPC token exchange with the shipped host.

---

## 8. Phased rollout (dependencies in order)

| Phase | Deliverable | Depends on | Definition of done (all required) |
|---|---|---|---|
| -1 | **CLI connection + least privilege (§5.0)**: endpoint file, role-tagged second WS connection, `cli_gate_state`, `commit_dictation`, Python CLI allowlist, per-role rate budget, and the per-role FIELD policy (`ipc/cli_policy.py`) that narrows `set_config` and projects config-shaped reads | — | Stale/dead endpoint → `app_not_running` never a hang; wrong permissions refused; startup race bounded; second CLI connection rejected; non-allowlisted command (`toggle_dictation`, `clear_history`) → `endpoint_forbidden`; CLI cannot toggle plugin gate — as a command AND as a `set_config` key, asserted over the raw socket; `get_config` as `role=cli` carries only allowlisted keys; the 3 CLI-only names recorded in the Rust/Python parity buckets; transport at `cli_transport.py` with no `cli/` package (§4.3); parity/count docs updated in the same change. Phase 0 cannot function without this. |
| 0 | **Structural move first (§4.3): `git mv cli.py cli/__init__.py` + `cli_transport.py` → `cli/transport.py`** — then the Bare-`lausu` fix (§1) + CLI skeleton, global flags incl. `--version`, JSON contract, exit codes, `help --json` generated from command table, `agent-guide`, two-state plugin-output test | Phase -1 | `tests/test_cli_production_entry.py` green in the same commit as the move (entry point still resolves); exact §1 error text + exit 1; one table drives dispatch/help; UTF-8-no-BOM + Arabic tests green; `help`/guide generated from current gate state (closed = zero tokens, open = plugins present); `agent-guide` snippet documented. |
| 1 | `app status` (`not_running` success), `dictation status/stop/cancel`, `translation on/off/set-target` (owner-kept) | Phase 0 | No start command; `no_active_cycle` verified; gate closed hides plugin info; enabling translation never downloads; real-app stop/cancel evidence captured. |
| 2 | History `list/show/diff`, applied-rules field + schema v8 migration, `history translate` preview/`--save`, `cli_history_clear` (§5.0/§6.4), version table | Phase 1 + DB migration gate | Old rows byte-identical; preview writes nothing; `--save` adds v2 without touching `text`; compare works; `--cursor` paging and 500 cap verified; `cli_history_clear` refuses a wrong `confirm_count`, writes + verifies its backup before deleting, and `clear_history` itself stays unreachable from a CLI role. |
| 3 | `history export` (JSONL/CSV) + exact-totals Analytics aggregator + GUI fix (§6.1) | Phase 2 | Arabic+English JSONL reproduced; skipped rows counted; overwrite refused without `--yes`; GUI and CLI show identical exact totals on the same local-day definition; no 500-row sample remains. |
| 4 | `dictionary`/`snippets` commands + `cli_dictionary_apply` (§5.0, single-entry semantics) + translation-fixing workflow | Phase 2 | Six categories + `_deleted` preserved; duplicate → `already_exists`; a concurrent GUI edit surfaces as `conflict` and never overwrites the newer list; `test` uses real apply path before save. |
| 5 | `models list/status/current/select/download/pause/resume/cancel/delete/import`, `tts`, `mic list/select/current`, `settings get/set` — plugin targets/settings appear only while gate open | Phase 0 + gate-state test | Canonical write releases previous engine; gate closed → `invalid_model`/`invalid_key` identical to unknown; gate open → GUI names and browser hint; mic missing → `microphone_not_found`; destructive safeguards from §6.4 pass. |
| 6 | `media transcribe/status/cancel` | Phase 1 | >2h warning at 7200 s, job continues, no `--allow-long`; short/truncated errors intact; no shared abort; result in History. |
| 7 | Acceptance suite, plugin two-state + toggle-mid-session scan (with History-label exception), hidden auto-start behavior, local-only audit, docs snippet placement | all above | Every §7 acceptance command produces exact JSON; full targeted suites green; per-phase real-app evidence recorded; no egress beyond loopback; reopen/close gate reflected on the very next CLI command; hidden start opens no window/mic and times out cleanly. |

Each phase ends with its own targeted pytest + real-CLI-entry tests and a green contract gate before the next. No phase starts the full GUI.

---

## 9. Deferred (explicitly not in v1)

- Any `dictation start` command (C-START-USER-1; needs a fresh owner decision).
- Command aliases and shell completion scripts (additive later).
- Per-version delete; exporting hidden GUI-edited flags beyond the agreed field list.
- MCP server, installed skill/guide file, per-harness setup (same reasoning as rejecting MCP).
- A media length **cap** or an `--allow-long` flag — explicitly NOT wanted; the owner decided no cap, warning only (§5.8).
- Per-language dictionary rules (rejected by Q12).
- Full settings parity beyond the four General keys + translation + microphone; App Language stays GUI-only (owner A).

---

## 10. Completeness audit (2026-11-29)

Checked the plan against the owner's checklist; gaps found were fixed inline:

| Gap found | Fix |
|---|---|
| Tracker still marked grammar, mic, discovery, tests, rollout, analytics totals, engine, dictation and flags OPEN | All DECIDED rows in the tracker with D-* attribution (§5); stale "flag names OPEN" / "follow-up decides totals" notes in §2–§3 removed. |
| Delegated choices not written as exact syntax / JSON / examples | §5.1–§5.7 with envelopes, exit codes, error-code table, mic/engine/dictation/help/translate/export JSON examples. |
| No single full command tree | §6 table: noun, verb, arguments, flags, destructive?, dev-only?, needs-app-running? for every command (no aliases). |
| Per-command JSON shape and error cases missing | §6.2 matrix for every row in §6. |
| Conflicts between delegated choices and earlier skeleton / real code | §2.1 conflict table with one-line alternatives; no silent changes. |
| Bare `lausu` fix and Analytics exact-totals fix buried in prose | §1 implementation spec and §6.1 own implementation item. |
| Applied-rules field, translation-versions migration not specified | §5.6.1 and §5.6 (schema v8, additive, old rows untouched, GUI unchanged). |
| Agent snippet and documentation location missing | §5.5: "Run `lausu agent-guide` before using Lausu." plus README placement in rollout phase 7; no skill/harness file. |
| Plugin-output test and neutral labels only mentioned once | §4 cross-cutting rule + §7 test plan row scanning every production output. |
| REAL-APP VERIFICATION and C-MODEL-1 not carried into CLI rules | §4 bullets added. |
| Duplicate mic names, cloud consent, translation download could be invented | §5.2 duplicate-name rule, §5.3 consent rule, §6 note: enabling translation never downloads. |
| Phases missing dependencies / deferred list | §8 (phases -1–7 with dependencies and DoD), §9 (deferred). |
| CLI-to-app connection assumed "loopback + token" with no mechanism | §5.0 verified evidence and chosen endpoint file + role-tagged WS + Python allowlist, app-side files and tests; phase -1 added before phase 0. |
| App Language treated as a fifth CLI setting | Owner A: removed entirely; four keys and explicit allowlists in §2, §6.5, tracker. |
| Plugins treated as dev-build-only | Owner B: gate-mirroring behavior in §2, §4, §5.3, §5.5, §6, §6.2, §6.5, §7, §8; no `plugin_key_in_production`, no `released_plugin`. |
| `history clear` backup "in same transaction" | §6.4 real order: write + fsync + verify row count, then delete; failure → delete nothing. |
| Collapsed command rows | §6 expanded to one row per verb with exact syntax, argument types, flags and JSON `data` (tts, snippets, models, --version). |
| Time zone claim "UTC unchanged" | §4.1 verified LOCAL day (`format.ts:190-231`, `streaks.ts:90,178`, `search.py:372-373`); one backend function; JSON timestamps carry explicit zone. |
| `history clear` wrong-count error contradiction | §6.2 and §6.4 both `confirmation_required` / exit 4. |
| Four-key settings allowlist / plugin enumeration | §6.5 exact closed/open allowlists with identical message and timing; test in §7. |

### Cold-read test (cloud agent, no conversation context)

Re-read from §1 to §10 assuming implementation from the text alone. Gaps found and fixed:

| Cold-read question | Fix |
|---|---|
| Media cap contradiction: tracker deferred a cap the owner had decided against | Tracker row 16, §3.1 and §5.8 now say no cap, advisory warning at `MEDIA_LONG_WARNING_SECONDS = 7200`, no `--allow-long`; §9 no longer lists it as open. |
| Exact flag types, defaults, time zone | §4.1 table with types/defaults; stored UTC + explicit zone in JSON; bare dates are LOCAL calendar days, matching GUI. |
| Arabic text in Windows terminal / pipes | §4.2: UTF-8 without BOM, `stdout.reconfigure`, no console-code-page reliance, bidi isolates in `--human`, Arabic tests in console and piped modes. |
| Where the code and tests live; backup path | §4.3 file map; canonical config dir via `Config`, never hardcoded `C:\`. |
| Scope additions nobody requested | §6.3 table with why/risk; owner reviewed the batch and chose keep all; §6 tree now marks every row as kept. |
| `history clear` safety too weak | §6.4: `--dry-run` exact count + `--yes` + `--confirm-count N`, "cannot be undone", mandatory local backup with fsync + row-count verification before delete. |
| Other destructive commands underspecified | §6.4 table covers dictionary/snippet delete, models delete, tts delete, cancellations and export overwrite. |
| Naming conflicts decided without owner/GUI check | §2.1 re-checked against owner words and GUI labels (`en.json:174,2498-2499`, `Sidebar.tsx:56`, `DictionarySnippets.tsx:48-53`, `routes.ts:58-59`); final choices table added. |
| No per-phase completion criteria | §8 "Definition of done" column on every phase. |
| No instructions for a fresh implementation agent | §11 "How the cloud agent must work". |

**OPEN now: none.** Owner batch 2 decided hidden auto-start (§5.9) and GUI-mirroring History labels (§5.10); all other items are DECIDED. Future `dictation start`, aliases/completions and per-version deletion are explicitly deferred, not pending decisions. **Plan ready for owner review.** No commit or push before the owner explicitly approves the final plan.

Second cold-read pass (same rules): the new connection design now has an exact endpoint path/format, role/auth frame, discovery + stale/startup-race rules, per-user ACL, an explicit CLI command allowlist and an exclusion list, per-role rate budget, app-side change sites, and tests; the CLI package file map includes `cli_endpoint.py`/`cli_handlers.py` (§4.3); every §6 row is expanded with argument types and `data` fields; flag types/defaults are in §4.1; per-command errors in §5.1 and §6.2; plugin behavior is gate-driven with both-state tests; `--version` and unknown-command behavior are in §4.4. No remaining guesses: both owner questions are answered in §5.9 and §5.10.

---

## 11. How the cloud agent must work

- Implement **one phase at a time** in the order in §8; do not start a later phase or mix phases.
- For each command, write the RED test at the real CLI entry first (§7), then the minimal adapter, then GREEN through a real handler with fakes only at the §4.3 transport boundary.
- Verify in the real app per AGENTS.md: run the installed binary and drive the GUI for each changed flow, capture timestamped logs/screenshots, and record them in `worklog.md`. If the sandbox cannot, mark UNVERIFIED with the exact reason — never write "fixed" from fakes alone.
- Do **not** change any DECIDED behavior, wording, JSON field, error code, exit code or naming. If code, AGENTS.md or a real GUI label disagrees with the plan, STOP and ask the owner before deviating; do not silently adapt.
- Report after every phase: what shipped, exact commands run with outputs, failures classified ours/other/known, real-app evidence path, and anything still UNVERIFIED.
- Never commit or push CLI docs until the owner explicitly says the final plan is approved (§12).

---

## 12. Final commit instruction (do not forget)

When the owner explicitly approves this plan as final: one commit with `python scripts/git_safe_commit.py -m "<final plan message>" -- docs/cli-plan.md docs/cli-audit.md`, where `docs/cli-audit.md` is removed via `git rm docs/cli-audit.md` as part of that commit, so only `docs/cli-plan.md` remains. Then `git fetch`, push `main` normally; if `origin/main` advanced touching none of our files, merge `origin/main --no-edit`; otherwise STOP and report. **No commit or push before that explicit approval.**
