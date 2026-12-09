# Tauri host code notes

Deep lasting contracts that no longer fit as multi-paragraph module comments.
Anchors referenced from source stay short (`C-*`, `SEC-*`, `RACE-*`, `PERF-*`).

## Logging format (C-LOG-1)

FILE lines: `YYYY-MM-DD  HH:MM:SS  LEVEL  msg` — two spaces after the date,
seconds-only, short level labels (`WARN` not `WARNING`), no `T`/timezone,
no thread/module path. The only per-session id is the trailing
`session=` on the first `[STARTUP] logging initialized:` banner line.

TERMINAL lines: `HH:MM:SS  LEVEL  msg` — time only; the date lives in the
file. Both sinks build from a single `now_timestamps()` clock read so one
record cannot straddle a second boundary. Two deliberate shape exceptions,
identical on the Rust host and the Python `_ColorFormatter`: INFO carries
no level label (`HH:MM:SS  msg`, the default mode stays out of the way),
and DEBUG renders label + body in the line's topic colour with only the
timestamp dim.

The Rust formatters live in `util.rs` / `platform/logging/*`. Python twins
are `voice_typer/server/log/formatters.py`. Pinned by
`src-tauri/src/util_tests.rs` (`test_now_timestamp_format`) and
`src-tauri/src/platform/logging_tests.rs`.

## Terminal colour (C-LOG-1 ANSI palette)

The stderr terminal sink renders the same ANSI palette as the Python
sidecar's `_ColorFormatter`: dim timestamp `38;5;242`, WARN `38;5;226`
(yellow — never the `38;5;214` orange, which Windows conhost quantizes to
bright-red and so inverts WARN against ERROR), ERROR `38;5;196`, and a
`[TOPIC]` colour table mirroring `_TOPIC_COLOR`. The palette was originally
owned by the Electron main process (`src/main/logging/colors.ts`, deleted
with the Electron shell in `17461108`).

Colouring never moves the visible text: `colorize_with(...)` with its SGR
sequences stripped is byte-identical to `format_terminal_line(...)`, so the
C-LOG-1 column layout holds for every level. Only the terminal sink is
coloured; the file sinks stay plain and grep-friendly.

**Why `FORCE_COLOR` exists.** `tauri dev` spawns the app with a PIPED
stderr (`tauri-cli/src/interface/rust/desktop.rs`:
`dev_cmd.stdout(os_pipe::dup_stdout())` + `dev_cmd.stderr(Stdio::piped())`)
and then re-emits every line to its own stderr, so the bytes reach the
terminal but the child's stderr is a pipe. The host then spawns the sidecar
with `Stdio::inherit()`, handing it that same pipe. Both descendants
therefore see `isatty() == false` — which is exactly why the Python
sidecar's `_ColorFormatter` silently fell back to `_TerminalFormatter` after
the Tauri migration (Electron had spawned it from node with inherited
stdio, so the TTY survived).

`scripts/tauri-dev.mjs` — the last process in the chain that still owns the
terminal — decides once and exports `FORCE_COLOR=1`; the host reads it and
forwards it to the sidecar through `sidecar/spawn/env_allowlist.rs`.
Precedence in all three languages: `NO_COLOR` (any non-empty value) wins,
then an explicit `FORCE_COLOR` (`""`/`1`/`true`/`yes` on, `0`/`false`/`no`
off), then `isatty()`. The production autostart launcher opts out the other
way — `voice_typer/server/autostart/_spawn_env.py` sets `NO_COLOR=1` +
`FORCE_COLOR=0` — so redirected production output stays plain.

Sources: `src-tauri/src/platform/logging/color.rs`,
`voice_typer/client/scripts/log-colors.mjs`,
`voice_typer/server/log/levels.py::_console_color_enabled`.

## Logging rotation tiers (ADR-0020 §11)

Mirrors `voice_typer/server/_log_constants.py`:

1. Age retention: delete logs older than `LOG_AGE_RETENTION_SECS` (7d) at
   session start.
2. Size fallback: delete logs larger than `LOG_SIZE_FALLBACK_BYTES` (25 MB)
   at session start.
3. Mid-session ceiling: `LOG_MAX_BYTES` (40 MB) — truncate in place; no
   numbered backups.

`bubble_level` (~60 Hz) is excluded from the file sink by prefix
(`[WS-READER] bubble_level event`) for Info+ only; Error/Warn are preserved.

## Shutdown ack timeouts

- `SHUTDOWN_ACK_TIMEOUT_MS` (2s): renderer-invoked `shutdown_sidecar`.
  UI is alive; a long block freezes it.
- `EXIT_SHUTDOWN_ACK_TIMEOUT_MS` (30s): `RunEvent::Exit` →
  `on_host_exit` → `shutdown_sidecar_for_exit`. Last-resort teardown;
  sidecar history/WAL/crash-recovery flush + native hotkey teardown can
  legitimately take ~30s on a cold disk. A 2s budget force-killed mid-cleanup
  and could leave WAL uncheckpointed.

## Dispatch timeouts

- `DISPATCH_TIMEOUT_SECS` (120): model lifecycle (download/import/delete/
  cancel/pause/resume).
- `DISPATCH_DOWNLOAD_TIMEOUT_SECS` (3600): multi-GB model download/import.
- `DISPATCH_SHORT_TIMEOUT_SECS` (15): every other command.

Routing lives in `commands/sidecar_cmds/dispatch.rs`.

## Bubble coalesce interval

`bubble_coalesce_should_emit` uses `Duration::from_nanos(1_000_000_000 / hz)`.
The old `from_millis(1000 / hz)` integer-divided to 0 for `hz > 1000`,
silently disabling coalescing. At the default `BUBBLE_LEVEL_COALESCE_HZ = 30`
the interval is 33.333 ms (60 Hz in → every other event → 30 Hz out).

## Toggle rate limiter encoding

`LAST_TOGGLE: Mutex<Option<u64>>` stores nanoseconds since a process-lifetime
`OnceLock<Instant>` anchor. `None` = never toggled; `Some(0)` is a real
anchored-at-zero timestamp. An `AtomicU64` + `0` sentinel collided with that
Windows QueryPerformanceCounter case and let the second rapid toggle through.
`Instant` (not `SystemTime`) closes the NTP-step bypass.

## Sidecar handle Drop safety net

`SidecarHandle::ShellPlugin(Option<CommandChild>)` wraps in `Option` because
`CommandChild::kill` consumes `self`. Drop takes the inner child and calls
`kill()` only — never the recursive tree walk (blocking `taskkill /T` /
`pgrep` can stall a Tokio worker). Release spawn already registers
`kill_on_parent_exit`; Drop is the in-process fallback. DevMode relies on
tokio `kill_on_drop(true)`.

## Plugin config contract (C-TAURI-2)

`tauri.conf.json` `plugins` block (Tauri v2, verified against plugins-workspace
+ tauri#8769):

- `single-instance` / `notification` / `dialog`: must be `null` (serde unit).
  `{}` crashes startup.
- `shell`: only `{ "open": bool }`. A v1 `{sidecar, scope}` block crashes.

Sidecar spawn scoping is owned by the Rust host via `app.shell().sidecar(...)`.
CI builds but never launches, so these shapes are easy to reintroduce.

## Dispatch arg shape (C-TAURI-3)

Renderer contract is exactly `invoke('dispatch', { cmd, data })`. The Rust
`dispatch` command keeps FLAT params `(cmd: String, data: Option<Value>)`.
A struct-typed `args` param makes the host expect a top-level `args` key and
every invoke fails with `missing required key args`.

## WS handshake order (C-WS-1)

Post-auth frames must be: `auth_ok`/`ready` first (Rust reader accepts only
those as first frame), then subscriber install, then `ready` if first, then
the `state_changed` snapshot. Snapshot-before-ready races in as first frame
and every handshake dies with `WS auth unexpected frame type: state_changed`.

## WS frame type (C-WS-2)

Sidecar→host frames MUST be `str` (TEXT opcode). `bytes` maps to BINARY and
the host reader drops them. Every dispatch response echoes a numeric `id`.

## Respawn generation (C-WS-3)

`trigger_respawn_off_thread` carries `expected_generation`; dequeue-time
re-check drops stale requests so a cleanup that decided "connection died"
cannot kill a newer healthy reconnect. Only heartbeat-liveness and auth-failure
paths may pass `None`.

## block_on bridges (C-TOKIO-1)

`tauri::async_runtime::block_on` is legal only on non-runtime threads
(dedicated std threads in `respawn_scheduler.rs`, `heartbeat.rs`,
`state.rs::on_host_exit`). Inside spawned tasks / async commands use `.await`
or `spawn_blocking`. Panic capture on the sidecar init task is
`AssertUnwindSafe(fut).catch_unwind().await`.

## Window guards (SEC-026)

`commands::require_main_window` / `require_bubble_window` gate every
user-defined `#[tauri::command]` that a compromised renderer could invoke.
Tauri capabilities only cover plugin commands. Error envelope matches the
sidecar WS error shape so the renderer reject path is shared.

## Constants source-inspection tests

`util.rs` holds the shared constants block in-place (not a `consts` submodule)
because `tests/tauri/mig15|16|17` regex the raw `pub(crate) const` declarations
in this file. Relocating them regresses those tests without a coordinated
update. `ALLOWED_EVENT_TYPES` in `sidecar/ws/event_protocol.rs` is likewise
parsed by Python source-inspection tests — do not reformat that slice literal.

## Env markers (startup timeline)

Cross-language contract with `voice_typer/server/startup_timeline.py`:

- `VOICE_TYPER_BOOT_EPOCH_MS` — host process start (first statement in `main`).
- `VOICE_TYPER_SPAWN_EPOCH_MS` — immediately before each sidecar spawn.

Values are decimal epoch milliseconds as strings. Absent markers mean "skip
the timeline line" (standalone launches).

## Early WS bind (launch order)

`sidecar/spawn/env_allowlist.rs::early_bind_env()` forwards
`VT_EARLY_SERVER_STARTED` into the sidecar from BOTH spawn paths
(`dev_mode.rs`, `release_mode.rs`), default **on**: unset or empty host value
becomes `"1"`, any non-empty host value passes through verbatim, so
`VT_EARLY_SERVER_STARTED=0` in the host environment restores the historical
build-then-serve order without a rebuild.

Under `"1"` the Python entry point binds the WS listener (and accepts the
renderer's `ready`) BEFORE `LausuApp()` construction, then replays the buffered
frames once the real server exists — the UI paints and connects in ~1s instead
of waiting out host boot + Python cold import + prewarm. Pinned by
`spawn_tests.rs` (`test_early_bind_value_defaults_on_and_host_override_wins`,
`..._pins_the_cross_language_name`, `..._every_spawn_path_forwards_early_bind_env`).

## WorkerState (runtime-pack split)

A SECOND spawned child (ML worker exe) with its own state struct so worker
respawn never trips the sidecar circuit breaker and vice versa. The slim-core
sidecar — not the Tauri host — is the worker's WS client. Worker auth token is
a process-lifetime `OnceLock` (`VOICE_TYPER_WORKER_TOKEN`); the sidecar reuses
it across worker respawns. Crash→respawn policy (Step 5):
`sidecar/worker_supervisor.rs`, rationale in
`docs/code-notes/worker-lifecycle-policy.md`.

## Autostart / hidden launch (C-BG-1)

Direct-binary flags (`--hidden`, `--delay N`) are parsed in `main` before the
builder. `VT_START_HIDDEN=1` makes `window_bootstrap` hide + skip_taskbar so
a background autostart does not flash the window or activate the mic
indicator. Delay is a plain `std::thread::sleep` in `main` (C-TOKIO-1: never
on a runtime worker).

## Module layout (orchestrator files)

These files are re-export surfaces only; logic lives in the submodules:

- `commands/sidecar_cmds.rs` → allowlist, dispatch, restart, shutdown,
  window_close.
- `commands/system_cmds.rs` → dialog_titles, dialogs, export, heartbeat,
  locale, redaction, renderer_log, stats_image.
- `platform/logging/mod.rs` → combined, early, init, panic_hook, redact,
  rotating. Sibling tests: `platform/logging_tests.rs`.
- `sidecar/mod.rs` → bubble_coalesce, child_log, handle, lifecycle, shutdown,
  spawn, supervisor, worker_supervisor, ws. Sibling tests wired per-module (not all here:
  `spawn_tests` is declared inside `spawn.rs` so `super::*` resolves).

`state.rs` re-exports `SidecarHandle`, lifecycle callbacks, and test-gated
`shutdown_sidecar_for_exit` so historical `crate::state::*` paths keep
resolving (create-first split, AGENTS.md E1).

## Fire-and-forget id0

`dispatch_fire_and_forget` sends `{"type",data,"id":0}` via `ws_tx.try_send`
with NO pending entry and no await. Used only by bubble `toggle_dictation`
(the sole SEC-026 dispatch-allowlist bypass: fixed command name built in Rust).

The Python sidecar treats `id=0` like any other request and may echo a response.
The Rust WS reader finds no pending entry and DEBUG-drops the frame
(`RX response id=0 had NO pending entry`) — no WARN. Mechanism is
reader-side drop, not server-side suppress.

## Pending-entry Drop guard

`PendingEntryGuard` removes `state.pending[id]` when a dispatch future is
cancelled mid-await (e.g. heartbeat's outer 15s timeout drops the inner
future before any explicit remove path runs). Double-remove is a HashMap
no-op (ids unique via `next_id.fetch_add`).

C-TOKIO-1: `Drop` is sync and may run on a runtime worker; the guard uses
`tauri::async_runtime::spawn` (submit-only, detached JoinHandle) — never
`block_on` / `blocking_lock` on the AsyncMutex. Tests poll for the async
removal with a bounded deadline.

## Dispatch frame

`dispatch_frame` builds the WS frame, inserts a pending oneshot, sends, awaits.
Invariants:
- Cap data payload before pending insert / writer enqueue
  (`DISPATCH_DATA_MAX_BYTES` = `MAX_FRAME_BYTES` − `ENVELOPE_HEADROOM_BYTES`).
- Check `ws_tx` once before pending insert (None must not leak an entry).
- Serialize data once into a `Cow<str>` for size check + frame body.
- Send-failure and timeout remove the pending entry; Drop guard covers cancel.
- `type:"error"` responses become `lausuError::server_from_data` so the
  renderer invoke rejects with the sidecar envelope intact.

## Bubble window commands

Most bubble commands are intentionally not `require_main_window`-gated: the
sandboxed bubble may self-manage visibility/position/drag/resize (SEC-026).
SEC-016 gates (`require_bubble_window`) apply only to `bubble_signal_ready`,
`bubble_hide_complete`, and `bubble_dismiss` — spoofing those from another
window would break readiness/hide UX.

`bubble_toggle_dictation` is the first dispatch-allowlist bypass (fixed command
+ fire-and-forget + 500ms rate limit). The second is
`bubble_request_screenshot_capture` (fixed `screenshot_capture` envelope with
pill-to-screen rect translation + cycle id, request/response so the renderer
can log captured/failed, bubble-window-gated). The sandboxed bubble has no
`window.python`, so these host hops are the only sidecar paths it can use.
`bubble_move_by` uses `spawn_blocking`
because OS-IPC at ~60 Hz mousemove must not pin an async worker.
Resize clamps to predecessor pill MIN/MAX (cross-host consistency + SEC-016
phishing-overlay bound).

### Startup placement (who owns it)

The HOST owns the pill's initial geometry. The sidecar pushes
`bubble_config` (carrying `bubble_position`) on every authenticated WS
connection, ahead of any `bubble_show`; the WS reader calls
`apply_bubble_config_edge`, which places the still-hidden window and arms
the re-anchor edge. Placement that only lived in the main window's
`get_config` hydration raced every host-initiated show (hidden autostart,
dev rebuild, slow cold start) and lost, leaving the pill at the OS default
position (top-left) for the session. `bubble_set_position` remains as the
renderer's idempotent backstop; a user drag (or `bubble_move_by`) disarms
the edge so config frames never undo it. Drags stay session-local: the
config edge is the only persisted placement intent, and `bubble_x` /
`bubble_y` are cleared at startup.

## Bubble work-area clamp

The pill drags through the OS caption region, so it can be dropped on top of
the taskbar — and once the taskbar is activated it repaints over an
always-on-top window, leaving the pill unreachable (it cannot even be grabbed
again). Reported 2026-11-18: dropping it fully below the taskbar hid it for the
rest of the session.

The rule is the one browsers use (Chromium `WindowSizer::AdjustBoundsToBeVisible-
OnDisplay` / `gfx::Rect::AdjustToFit`): allow the drag, then constrain the window
into the work area of the monitor it landed on. Chrome behaves exactly like this
— you can drag under the taskbar and it snaps back the moment you release.

- `commands/bubble/clamp.rs`: `clamp_bubble_into_work_area` (apply now) and
  `schedule_work_area_clamp` (drag-settled, `DRAG_SETTLE_MS = 250`). Never clamp
  mid-drag: the OS owns the move loop, and a write inside it fights the user.
  The settle waiter is single-flight (`WAITING`) and generation-guarded
  (`GENERATION`), and it reads the LIVE window position at clamp time, so the
  final resting position of the drag is the one constrained.
- `commands/bubble/math.rs`: `clamp_into_work_area` — pure geometry, each axis
  moved the minimum distance in-bounds, an axis the pill cannot fit aligned to
  the work area's origin. Unit-pinned in `clamp_tests.rs`.
- Monitor choice uses the window CENTER (`resolve_monitor_at_point`), so a pill
  dropped below a stacked monitor's top edge belongs to that monitor.
- Callers: `window_events.rs` (bubble `Moved` / `Resized` /
  `ScaleFactorChanged` → scheduled clamp), `bubble_move_by` (keyboard nudge
  clamps its own target), the resize path when no edge re-anchor applies (a
  grown pill can push its bottom under the taskbar), and `bubble_show` before
  `show()` so a stale position never paints.
- `Monitor::work_area()` is cross-platform from Tauri: Windows
  `GetMonitorInfo`/`rcWork, macOS `NSScreen.visibleFrame` (menu bar + Dock
  excluded), Linux `gdk_monitor.workarea()` (EWMH `_NET_WORKAREA`; the full
  monitor on Wayland, which publishes no work area). Never hardcode full-screen
  bounds: that is what "under the taskbar" means.
- An unchanged position is never re-applied (C-LOG-8) and the correction logs
  one line (`[BUBBLE] moved back into the work area at (x,y)`).

## Bubble system-menu kill + drag frame sync

Right-click on the caption drag region summoned the OS system menu even
on the frameless pill. Tried and removed: a wndproc subclass (leaked
clicks in tao's restore gap, then deadlocked the UI holding its
registry lock across the chained call). What stays: a thread-local
`WH_GETMESSAGE` hook (`ensure_bubble_msg_hook`) eating the six
right-button messages at the queue (tao subclasses, it never
unhooks), plus a one-shot `DeleteMenu` gutting for the Alt+Space
corner no queue hook can eat. The `WS_SYSMENU` style strip is back
as well, for a different reason than the menu: sysmenu presence
freezes caption drag (verified live twice: stripped → drags,
present → frozen), and the strip's `FRAMECHANGED` pass re-syncs
input routing. It runs when dirty after show/hide/resize/setup/scale
— never on `Moved`, where a recalc would fight the active move loop
(`sync_frame` flag on `harden_bubble_chrome`).

## Supervisor respawn

`respawn` serializes via `respawn_in_progress`, runs `respawn_inner` under
`AssertUnwindSafe(...).catch_unwind()` so a panic always clears the flag.

`respawn_inner`: cancellable backoff (`select!` sleep vs `shutdown_notify`),
kill-old-child before spawn (ShellPlugin Drop does not kill the OS process),
atomic child install under `state.child` lock with shutting_down re-check
inside the lock. Counter increment lives ONLY on the exhaustion path
immediately before `app.restart()` so the breaker trips on the 3rd actual
relaunch. Every return path clears `respawn_in_progress`. Disk I/O for the
restart counter goes through `spawn_blocking` (C-TOKIO-1).

User-initiated tray Restart calls `clear_restart_counter_for_user_restart`
only — never wire that into supervisor exhaustion (defeats the breaker).
Adopted-backend (MO-110) and power-suspend (MO-126) paths disable respawn.

## Sidecar spawn

`initialize_sidecar` (cold start) + `spawn_sidecar_and_get_port_with_shutdown`
(supervisor + cold start). Adopted-backend mode (VT_PYTHON_PORT/VT_IPC_TOKEN)
attaches without spawning; no child handle; no respawn fallback.
Post-spawn shutting_down re-check kills a child that would outlive the host.
`initialize_sidecar_guarded` (C-ARCH-1) is the panic-captured body main.rs
spawns; C-TOKIO-1: catch_unwind on the future, never block_on.

## Migration

One-time predecessor userData → Tauri config_dir (ADR-0020 §8).
Idempotent via `.migrated-from-legacy` sentinel written ONLY when all
critical steps succeed (model copy failures also defer the sentinel).
Probes legacy userData candidates; skips a candidate equal to the Tauri
target. models/: copy-absent only; history.db: copy-if-absent (no
append); config.json: newest-mtime-wins merge. Never panics.
Runs on spawn_blocking before sidecar spawn.

## Config dir

`config_dir()` matches Python `_paths.config_dir()` byte-for-byte via
env vars — NOT Tauri `app_config_dir()` (bundle-id path). APP_SLUG is
the machine-readable leaf name, distinct from APP_NAME display string.
Cached with OnceLock; `config_dir_from_env` stays pure for tests.
Windows reads USERPROFILE first so legacy `~/.lausu` probes work.
TAURI_SIDECAR=1 disables the Python Win32 single-instance mutex.

## Kill-on-parent-exit

Release `CommandChild::Drop` does not kill the OS process. Windows uses
a process-wide Job Object (`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`).
POSIX uses a detached `/bin/sh` reaper polling `kill -0 <parent_pid>`
every 1s then SIGKILL to the sidecar. Not PR_SET_PDEATHSIG because
Tauri externalBin has no pre_exec hook. Best-effort: spawn continues
on registration failure.

## WS reader cleanup

Reader body is catch_unwind-wrapped. Cleanup (clear ws_tx, drain pending,
emit supervisor_relaunching, trigger respawn) runs unconditionally after
exit/panic but is generation-gated (C-WS-3): if `ws_generation` changed,
a newer reconnect owns recovery and this cleanup is a no-op.
`trigger_respawn_off_thread` receives `Some(my_generation)`.
Heartbeat-liveness respawn is the one path allowed to pass `None`.

## Heartbeat

10s `heartbeat` dispatch loop; N consecutive misses (error/timeout/panic)
→ supervisor respawn via `trigger_respawn_off_thread` with generation None.
Handle lock held across take+spawn+store to prevent interleaved reconnects
from leaking tasks. `abort_heartbeat` is shared by both shutdown paths.
15s outer timeout cancels dispatch_inner; PendingEntryGuard cleans pending.
The interval uses `MissedTickBehavior::Delay` (suspend-safe): the default
Burst fired ~1600 queued ticks back-to-back after a 4.5h sleep, flooding
the sidecar past its 100/10s heartbeat cap; dropped beats timed out while
accepted ones reset the miss counter, so it pinned at #1/3 forever. The
renderer watchdog and the Python predecessor watchdog share the same
suspend rule (C-SUSPEND-1): power-monitor resume rebases their clocks, and
a >10x-threshold gap rebases once instead of firing a false stall/quit.
