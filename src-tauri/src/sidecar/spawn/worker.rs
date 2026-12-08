use crate::platform::worker_path::{
    check_pack_manifest_for_exe, check_pack_proto, pack_dir_from_env, pack_version,
    parse_pack_min_proto_version, worker_exe_path_from_env, PackProtoStatus, WorkerPathEnv,
    HOST_MIN_PROTO_VERSION, HOST_PROTO_VERSION, PACK_MANIFEST_FILE_NAME, WORKER_BIN_BASE_NAME,
};
use crate::state::SidecarHandle;
use crate::state::WorkerState;
use crate::state::{lock as state_lock, SidecarState};
use crate::util::{DEV_SERVER_STARTED_TIMEOUT_MS, SERVER_STARTED_TIMEOUT_MS};
use serde_json::{json, Value};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Arc;
use tauri::{Emitter, Manager};
use tauri_plugin_shell::process::{Command, CommandEvent};
use tauri_plugin_shell::ShellExt;
use tokio::sync::mpsc;
use tokio_tungstenite::tungstenite::Message;

use super::super::handle::ChildExitProbe;
use super::dev_mode::is_dev_mode;
use super::env_allowlist::passthrough_env_allowlist;
use super::handshake::parse_worker_started;
use super::handshake_loop::{
    read_handshake_from_command_events, read_handshake_from_stdout_lines,
    register_kill_on_parent_exit_best_effort, HandshakeLabels,
};
use super::initialize_worker;
use super::worker_restart_policy::{
    decide_worker_restart, should_request_worker_replacement_ack,
    should_skip_verified_pack_restart, PackIdentity, WorkerRestartDecision,
};

const WORKER_REPLACEMENT_ACK_TIMEOUT_MS: u64 = 2000;

fn worker_replacement_request_frame(id: u64) -> Value {
    json!({"type": "worker_replacement_requested", "data": {}, "id": id})
}

fn worker_replacement_ack_matches(response: &Value, id: u64) -> bool {
    response.get("type").and_then(Value::as_str) == Some("worker_replacement_ack")
        && response.get("id").and_then(Value::as_u64) == Some(id)
}

async fn request_worker_replacement_ack(state: &SidecarState) -> bool {
    let Some(ws_tx) = state_lock(&state.ws_tx).clone() else {
        return false;
    };
    let id = state.next_id.fetch_add(1, Ordering::Relaxed);
    let (response_tx, response_rx) = tokio::sync::oneshot::channel();
    state.pending.lock().await.insert(id, response_tx);
    let frame = worker_replacement_request_frame(id);
    if ws_tx
        .try_send(Message::Text(frame.to_string().into()))
        .is_err()
    {
        state.pending.lock().await.remove(&id);
        return false;
    }

    match tokio::time::timeout(
        std::time::Duration::from_millis(WORKER_REPLACEMENT_ACK_TIMEOUT_MS),
        response_rx,
    )
    .await
    {
        Ok(Ok(response)) => worker_replacement_ack_matches(&response, id),
        _ => {
            state.pending.lock().await.remove(&id);
            false
        }
    }
}

async fn request_worker_replacement_ack_if_needed(
    state: &SidecarState,
    child_present: bool,
    child_ready: bool,
    identity_matches: bool,
) -> Option<bool> {
    if !should_request_worker_replacement_ack(child_present, child_ready, identity_matches) {
        return None;
    }
    Some(request_worker_replacement_ack(state).await)
}

fn worker_child_ready_for_replacement_ack(state: &WorkerState) -> bool {
    if !super::super::worker_supervisor::worker_handshake_is_current(state) {
        return false;
    }
    let mut child_guard = state_lock(&state.child);
    match child_guard.as_mut() {
        None => false,
        Some(child) => match child.try_wait_exit_status() {
            Ok(ChildExitProbe::Exited(_)) => false,
            Ok(ChildExitProbe::Running | ChildExitProbe::Unsupported) => true,
            Err(error) => {
                log::debug!(
                    "[WORKER-INIT] child liveness probe failed before ACK: {}",
                    error
                );
                true
            }
        },
    }
}

async fn worker_restart_decision(
    sidecar_state: &SidecarState,
    child_present: bool,
    child_ready: bool,
    identity_matches: bool,
) -> WorkerRestartDecision {
    let ack_succeeded = request_worker_replacement_ack_if_needed(
        sidecar_state,
        child_present,
        child_ready,
        identity_matches,
    )
    .await;
    decide_worker_restart(child_present, child_ready, identity_matches, ack_succeeded)
}

/// Exit code the worker (`python -m voice_typer.worker` in dev, the
/// frozen `lausu-worker` binary in release) uses when another worker
/// already holds the single-instance lock. Mirrors
/// `EXIT_DUPLICATE_INSTANCE` in `voice_typer/worker/__main__.py`; keep
/// the two in lockstep.
pub(crate) const WORKER_EXIT_DUPLICATE_INSTANCE: i32 = 3;

/// True when a spawn error means "another worker is already running".
/// Matches the dev-loop EOF spelling (`... (exit=3)`) and the release
/// `Terminated` spelling (`... (code=Some(3))`); anything else (real
/// crash, timeout, the `"shutdown"` sentinel) is a genuine failure.
pub(crate) fn is_worker_duplicate_exit(err: &str) -> bool {
    err.contains(&format!("(exit={WORKER_EXIT_DUPLICATE_INSTANCE})"))
        || err.contains(&format!("(code=Some({WORKER_EXIT_DUPLICATE_INSTANCE}))"))
}

pub(crate) fn worker_shared_env(token: &str) -> Vec<(&'static str, String)> {
    vec![
        ("VOICE_TYPER_IPC_TOKEN", token.to_string()),
        // Parent PID for the worker's orphan self-exit (if this host
        // dies without reaping the worker, the worker notices the dead
        // parent and shuts down instead of squatting the
        // single-instance lock forever). Same env var the sidecar gets.
        (super::PARENT_PID_ENV_VAR, std::process::id().to_string()),
        // Share the host's per-process session ID so the
        // worker's log lines correlate with the host + sidecar.
        (
            "VOICE_TYPER_SESSION_ID",
            crate::util::session_id().to_string(),
        ),
        // The worker reads the shared config dir for `fast_startup`
        // (prewarm toggle) + its log location.
        (
            "VOICE_TYPER_CONFIG_DIR",
            crate::platform::paths::config_dir()
                .to_string_lossy()
                .to_string(),
        ),
    ]
}

/// Worker launch source (slim install + runtime pack). The pack copy wins when
/// present (updatable without reinstall); otherwise the bundled
/// externalBin copy (full-offline installer); neither means a slim
/// install whose pack never downloaded.
#[derive(Debug, Clone, PartialEq, Eq)]
pub(crate) enum WorkerLaunchTarget {
    PackExe(std::path::PathBuf),
    Bundled,
    Absent,
}

/// Pure target decision over existence probes (fs reads stay in the caller).
pub(crate) fn classify_worker_launch_target(
    pack_exe: Option<std::path::PathBuf>,
    bundled_present: bool,
) -> WorkerLaunchTarget {
    match (pack_exe, bundled_present) {
        (Some(path), _) => WorkerLaunchTarget::PackExe(path),
        (None, true) => WorkerLaunchTarget::Bundled,
        (None, false) => WorkerLaunchTarget::Absent,
    }
}

/// Live pack-root environment. The platform helper owns all path shapes;
/// only the thin env read lives here. Read fresh on every call so an
/// install (or a test env change) is never hidden by a cached bundle.
fn live_worker_path_env() -> WorkerPathEnv {
    fn leak(s: String) -> &'static str {
        Box::leak(s.into_boxed_str())
    }
    #[cfg(target_os = "windows")]
    let home = std::env::var("USERPROFILE")
        .ok()
        .or_else(|| std::env::var("HOME").ok());
    #[cfg(not(target_os = "windows"))]
    let home = std::env::var("HOME").ok();
    let env = WorkerPathEnv {
        home: home.map(leak),
        local_appdata: std::env::var("LOCALAPPDATA").ok().map(leak),
        appdata: std::env::var("APPDATA").ok().map(leak),
        xdg_data_home: std::env::var("XDG_DATA_HOME").ok().map(leak),
        voice_typer_config_dir: std::env::var("VOICE_TYPER_CONFIG_DIR").ok().map(leak),
    };
    env
}

fn safe_pack_version(value: &str) -> bool {
    let mut chars = value.chars();
    match chars.next() {
        Some(first) if first.is_ascii_alphanumeric() => {}
        _ => return false,
    }
    chars.all(|c| c.is_ascii_alphanumeric() || matches!(c, '.' | '_' | '-'))
}

fn version_parts(value: &str) -> Vec<u64> {
    let trimmed = value
        .trim_start_matches(['v', 'V'])
        .split('-')
        .next()
        .unwrap_or("");
    trimmed
        .split('.')
        .map(|part| part.parse::<u64>().unwrap_or(0))
        .collect()
}

fn version_is_newer(candidate: &str, current: &str) -> bool {
    let a = version_parts(candidate);
    let b = version_parts(current);
    let n = a.len().max(b.len());
    for i in 0..n {
        let av = *a.get(i).unwrap_or(&0);
        let bv = *b.get(i).unwrap_or(&0);
        if av != bv {
            return av > bv;
        }
    }
    false
}

/// App-version window check for a manifest (legacy manifests are allowed).
fn manifest_app_compatible(text: &str, app_version: &str) -> bool {
    let Ok(value) = serde_json::from_str::<serde_json::Value>(text) else {
        return false;
    };
    let Some(compat) = value.get("app_compatibility") else {
        return true;
    };
    if !compat.is_object() {
        return false;
    }
    if let Some(min) = compat.get("min_app_version").and_then(|v| v.as_str()) {
        if version_is_newer(min, app_version) {
            return false;
        }
    }
    if let Some(max) = compat.get("max_app_version").and_then(|v| v.as_str()) {
        if version_is_newer(app_version, max) {
            return false;
        }
    }
    true
}

/// Resolve the installed pack version on EVERY call (no process-wide cache).
///
/// The host previously read `VOICE_TYPER_PACK_VERSION` through a `OnceLock`,
/// so a pack installed after boot (first launch or N→N+1) was invisible
/// until restart: the worker kept booting from version v1 while the new
/// files sat one directory over. Scanning the shared pack root here is the
/// same authoritative check the Python downloader uses; a dir counts only
/// when its manifest parses and its protocol floor is supported.
pub(crate) fn discover_installed_pack_version() -> Option<String> {
    if let Ok(version) = std::env::var("VOICE_TYPER_PACK_VERSION") {
        if safe_pack_version(&version) && !version.is_empty() {
            return Some(version);
        }
    }
    let base = pack_dir_from_env(live_worker_path_env());
    let entries = std::fs::read_dir(base).ok()?;
    let mut best: Option<String> = None;
    for entry in entries.flatten() {
        if !entry.path().is_dir() {
            continue;
        }
        let name = entry.file_name().to_string_lossy().to_string();
        if name.ends_with(".new") || name.ends_with(".trash") || !safe_pack_version(&name) {
            continue;
        }
        let manifest = entry.path().join(PACK_MANIFEST_FILE_NAME);
        let Ok(text) = std::fs::read_to_string(manifest) else {
            continue;
        };
        if !matches!(
            check_pack_proto(parse_pack_min_proto_version(&text)),
            PackProtoStatus::Match { .. }
        ) || !manifest_app_compatible(&text, env!("CARGO_PKG_VERSION"))
        {
            continue;
        }
        let newer = match best.as_ref() {
            None => true,
            Some(current) => version_is_newer(&name, current),
        };
        if newer {
            best = Some(name);
        }
    }
    best
}

/// Fresh worker exe path from the CURRENTLY installed pack.
pub(crate) fn live_worker_exe_path() -> Option<std::path::PathBuf> {
    let version = discover_installed_pack_version()?;
    Some(worker_exe_path_from_env(live_worker_path_env(), &version))
}

/// Bundled externalBin path: beside the host exe under the plain base
/// name (the bundler strips the triple at install time, so the shell
/// plugin joins the name verbatim). Mirrors the plugin's `deps/`
/// test-harness rule so probes stay honest under `cargo test`.
fn bundled_worker_exe_path() -> Option<std::path::PathBuf> {
    let exe = std::env::current_exe().ok()?;
    let dir = exe.parent()?;
    let base = if dir.ends_with("deps") {
        dir.parent().unwrap_or(dir)
    } else {
        dir
    };
    let mut path = base.join(WORKER_BIN_BASE_NAME);
    if cfg!(windows) {
        path.as_mut_os_string().push(".exe");
    }
    Some(path)
}

fn bundled_worker_present() -> bool {
    bundled_worker_exe_path().is_some_and(|p| p.exists())
}

fn pack_worker_exe_present() -> Option<std::path::PathBuf> {
    let path = live_worker_exe_path()?;
    path.exists().then_some(path)
}

fn resolve_worker_launch_target() -> WorkerLaunchTarget {
    classify_worker_launch_target(pack_worker_exe_present(), bundled_worker_present())
}

/// Shared tail for both release launch paths: spawn, handshake, wrap.
async fn launch_worker_command(
    cmd: Command,
    shutting_down: Option<&AtomicBool>,
) -> Result<(u16, SidecarHandle, mpsc::Receiver<CommandEvent>), String> {
    let (rx, child) = cmd
        .spawn()
        .map_err(|e| format!("failed to spawn worker: {e}"))?;

    // Kill-on-parent-exit so the OS reaps the orphan worker when the
    // host dies (mirrors spawn_sidecar_release). Best-effort.
    let worker_pid = child.pid();
    register_kill_on_parent_exit_best_effort(
        "[WORKER]",
        "worker may be orphaned on host crash",
        worker_pid,
    );

    let (port, child, rx) = read_handshake_from_command_events(
        &HandshakeLabels {
            log_tag: "[WORKER]",
            err_noun: "worker",
            event_name: "worker_started",
            kill_target: "worker",
            fresh_target: "worker",
        },
        rx,
        child,
        shutting_down,
        parse_worker_started,
        SERVER_STARTED_TIMEOUT_MS,
    )
    .await?;
    Ok((port, SidecarHandle::ShellPlugin(Some(child)), rx))
}

/// Pure refusal text for the spawn-boundary backstop (no emit here).
pub(crate) fn pack_refusal_message(exe_path: &std::path::Path, status: &PackProtoStatus) -> String {
    match status {
        PackProtoStatus::Mismatch { min_proto_version } => format!(
            "refusing stale pack worker (min_proto_version={min_proto_version}, \
             host supports {HOST_MIN_PROTO_VERSION}..={HOST_PROTO_VERSION}): {}",
            exe_path.display()
        ),
        PackProtoStatus::MissingManifest { reason } => format!(
            "refusing pack worker without a readable manifest ({reason}): {}",
            exe_path.display()
        ),
        PackProtoStatus::Match { .. } => format!("pack worker verified: {}", exe_path.display()),
    }
}

pub(crate) async fn spawn_worker_release(
    app: &tauri::AppHandle,
    token: &str,
    shutting_down: Option<&AtomicBool>,
) -> Result<(u16, SidecarHandle, mpsc::Receiver<CommandEvent>), String> {
    match resolve_worker_launch_target() {
        WorkerLaunchTarget::PackExe(path) => {
            // Pack-proto enforcement backstop: the start gate already refused +
            // signalled, but a swapped pack between gate and spawn must
            // still refuse here (no emit: never double-signal).
            let status = check_pack_manifest_for_exe(&path);
            if !status.launch_allowed() {
                return Err(pack_refusal_message(&path, &status));
            }
            // Rust-side absolute launch needs no shell scope (ACL gates
            // the JS surface only, not `app.shell()`).
            let cmd = app
                .shell()
                .command(&path)
                .env_clear()
                .envs(passthrough_env_allowlist())
                .envs(worker_shared_env(token))
                .env("KMP_DUPLICATE_LIB_OK", "TRUE");
            launch_worker_command(cmd, shutting_down).await
        }
        WorkerLaunchTarget::Bundled => {
            let worker = app
                .shell()
                .sidecar("lausu-worker")
                .map_err(|e| format!("failed to resolve worker binary: {e}"))?;

            let cmd = worker
                .env_clear()
                .envs(passthrough_env_allowlist())
                .envs(worker_shared_env(token))
                .env("KMP_DUPLICATE_LIB_OK", "TRUE");
            launch_worker_command(cmd, shutting_down).await
        }
        WorkerLaunchTarget::Absent => Err("no worker binary on disk".to_string()),
    }
}

pub(crate) async fn spawn_worker_dev_mode(
    token: &str,
    shutting_down: Option<&AtomicBool>,
) -> Result<(u16, SidecarHandle), String> {
    let python_bin = super::dev_python::resolve_dev_python();

    let mut cmd = tokio::process::Command::new(&python_bin);
    cmd.args(["-m", "voice_typer.worker"])
        .env_clear()
        .envs(passthrough_env_allowlist())
        .envs(worker_shared_env(token))
        .env("KMP_DUPLICATE_LIB_OK", "TRUE")
        .env("VOICE_TYPER_DEBUG", "1")
        .stdout(std::process::Stdio::piped())
        // Keep worker stderr out of logs verbatim; the drain retains only
        // a bounded, structurally redacted tail for the exit diagnostic.
        .stderr(std::process::Stdio::piped())
        // Ensure the dev worker dies with the host (no zombie python).
        .kill_on_drop(true);

    let mut child = cmd
        .spawn()
        .map_err(|e| format!("failed to spawn dev worker ({}): {e}", python_bin))?;

    let mut stderr = child
        .stderr
        .take()
        .ok_or_else(|| "dev worker stderr not captured".to_string())?;
    tauri::async_runtime::spawn(async move {
        use tokio::io::AsyncReadExt;

        let mut buffer = [0u8; 4096];
        loop {
            match stderr.read(&mut buffer).await {
                Ok(0) | Err(_) => break,
                Ok(read) => crate::sidecar::child_log::record_worker_stderr(&buffer[..read]),
            }
        }
    });

    // Defense in depth beside the worker's own parent-PID watch: dev only had
    // `kill_on_drop(true)`, which does nothing on an abnormal host death.
    if let Some(pid) = child.id() {
        register_kill_on_parent_exit_best_effort(
            "[WORKER-DEV]",
            "dev worker may be orphaned on host crash",
            pid,
        );
    }

    let stdout = child
        .stdout
        .take()
        .ok_or_else(|| "dev worker stdout not captured".to_string())?;
    let mut reader = tokio::io::BufReader::new(stdout);

    let port = read_handshake_from_stdout_lines(
        &HandshakeLabels {
            log_tag: "[WORKER-DEV]",
            err_noun: "dev worker",
            event_name: "worker_started",
            kill_target: "worker",
            fresh_target: "dev worker",
        },
        &mut reader,
        &mut child,
        shutting_down,
        parse_worker_started,
        DEV_SERVER_STARTED_TIMEOUT_MS,
    )
    .await?;
    Ok((port, SidecarHandle::DevMode(child)))
}

pub(crate) fn try_claim_restart_slot(flag: &AtomicBool) -> bool {
    flag.compare_exchange(false, true, Ordering::SeqCst, Ordering::SeqCst)
        .is_ok()
}

fn worker_binary_present() -> bool {
    // Dev always has a worker (`python -m`); release needs the pack
    // copy or the bundled externalBin copy (slim installs have neither).
    is_dev_mode() || !matches!(resolve_worker_launch_target(), WorkerLaunchTarget::Absent)
}

pub(crate) async fn stop_worker_child(state: &Arc<WorkerState>) {
    let generation = state.worker_spawn_generation.load(Ordering::SeqCst);
    super::super::worker_supervisor::clear_worker_handshake_for_generation(state, generation);
    let taken = crate::state::lock(&state.child).take();
    if let Some(child) = taken {
        if let Err(e) = child.kill_tree().await {
            log::warn!(
                "[WORKER-INIT] stop worker child kill_tree failed (best-effort): {}",
                e
            );
        } else {
            log::info!("[WORKER-INIT] stopped previous worker child");
        }
    }
}

/// Pure start gate: run only while the host is alive AND a worker
/// binary exists. Pure so both triggers stay unit-testable.
pub(crate) fn should_start_worker(shutting_down: bool, binary_present: bool) -> bool {
    !shutting_down && binary_present
}

/// Shared start sequence for cold boot + pack-verified events. Real
/// replacements stop first (frees the pack dir on Windows); duplicate
/// verification of the already-running pack is a no-op. Serialized on
/// the restart slot; a missing binary or quitting host skips quietly.
pub(crate) async fn start_worker_if_ready(app_handle: &tauri::AppHandle, state: Arc<WorkerState>) {
    start_worker_if_ready_with_verified_pack(app_handle, state, false).await;
}

/// Start from a checksum event. Repeated verification of the already-running
/// pack is a no-op; reason-only requests still force the normal restart path.
async fn start_worker_if_ready_with_verified_pack(
    app_handle: &tauri::AppHandle,
    state: Arc<WorkerState>,
    verified_identity_present: bool,
) {
    if !try_claim_restart_slot(&state.respawn_in_progress) {
        log::info!("[WORKER-INIT] worker (re)start already in flight: skipping duplicate");
        return;
    }
    let child_present = crate::state::lock(&state.child).is_some();
    let child_ready = worker_child_ready_for_replacement_ack(&state);
    let identity_matches = verified_identity_present
        && should_skip_verified_pack_restart(
            child_ready,
            true,
            state.active_pack_identity().as_ref(),
            selected_pack_identity().as_ref(),
        );
    let sidecar_state = app_handle.state::<Arc<SidecarState>>();
    match worker_restart_decision(
        sidecar_state.inner(),
        child_present,
        child_ready,
        identity_matches,
    )
    .await
    {
        WorkerRestartDecision::SkipMatchingPack => {
            log::info!("[WORKER-INIT] verified pack already active: skipping replacement");
            state.respawn_in_progress.store(false, Ordering::SeqCst);
            return;
        }
        WorkerRestartDecision::StartCold => {
            log::info!("[WORKER-INIT] no current worker child: starting worker without ACK");
        }
        WorkerRestartDecision::ReplaceBeforeHandshake => {
            log::info!("[WORKER-INIT] replacing worker before handshake: proceeding without ACK");
        }
        WorkerRestartDecision::ReplaceAfterAck => {}
        WorkerRestartDecision::ReplaceAfterAckFailure => {
            log::warn!("[WORKER-INIT] replacement ACK failed: continuing with worker replacement");
        }
    }
    if child_present {
        super::super::worker_supervisor::mark_intentional_worker_stop(&state);
    }
    stop_worker_child(&state).await;
    if !should_start_worker(
        state.shutting_down.load(Ordering::SeqCst),
        worker_binary_present(),
    ) {
        if !state.shutting_down.load(Ordering::SeqCst) {
            log::info!("[WORKER-INIT] no worker binary on disk: skipping worker start");
        }
        state.respawn_in_progress.store(false, Ordering::SeqCst);
        return;
    }
    // Stale-pack fast refuse (release pack launches only: dev spawns python,
    // which has no pack manifest to gate on).
    if !is_dev_mode() {
        if let WorkerLaunchTarget::PackExe(path) = resolve_worker_launch_target() {
            match check_pack_manifest_for_exe(&path) {
                PackProtoStatus::Match { .. } => {}
                PackProtoStatus::Mismatch { min_proto_version } => {
                    log::warn!(
                        "[WORKER-INIT] refusing stale pack (min_proto_version={min_proto_version}, \
                         host supports {HOST_MIN_PROTO_VERSION}..={HOST_PROTO_VERSION}): outdated signal emitted"
                    );
                    let installed = discover_installed_pack_version().unwrap_or_else(pack_version);
                    relay_pack_outdated_to_sidecar(app_handle, &installed, min_proto_version);
                    state.respawn_in_progress.store(false, Ordering::SeqCst);
                    return;
                }
                PackProtoStatus::MissingManifest { reason } => {
                    log::warn!(
                        "[WORKER-INIT] pack manifest {reason}, refusing pack worker launch (fail-closed)"
                    );
                    state.respawn_in_progress.store(false, Ordering::SeqCst);
                    return;
                }
            }
        }
    }
    if let Some(version) = discover_installed_pack_version() {
        state.set_active_pack_version(version);
    }
    state.set_active_pack_identity(selected_pack_identity());
    initialize_worker(app_handle, state.clone()).await;
    state.respawn_in_progress.store(false, Ordering::SeqCst);
}

/// Identity of the pack selected for the current worker launch. Dev runs source
/// code; release runs the pack executable when present, otherwise no pack.
pub(crate) fn selected_pack_identity() -> Option<PackIdentity> {
    let (manifest_path, expected_version) = if is_dev_mode() {
        let version = discover_installed_pack_version()?;
        let path = pack_dir_from_env(live_worker_path_env())
            .join(&version)
            .join(PACK_MANIFEST_FILE_NAME);
        (path, version)
    } else {
        let WorkerLaunchTarget::PackExe(exe) = resolve_worker_launch_target() else {
            return None;
        };
        let expected_version = exe.parent()?.file_name()?.to_str()?.to_owned();
        (
            crate::platform::worker_path::pack_manifest_path_for_exe(&exe)?,
            expected_version,
        )
    };
    let text = std::fs::read_to_string(manifest_path).ok()?;
    let value: Value = serde_json::from_str(&text).ok()?;
    let version = value.get("version")?.as_str()?;
    if version != expected_version {
        return None;
    }
    let sha256 = value.get("sha256")?.as_str()?;
    PackIdentity::from_fields(version, sha256)
}

/// Stale-pack signal for the UI: the pack's
/// `min_proto_version` fell outside the host range, so the UI offers
/// re-download instead of a dead worker.
pub(crate) const PACK_OUTDATED_EVENT: &str = "offline_pack_outdated";

/// Pure outdated payload. Versions stay typed (E9: u32 both sides).
pub(crate) fn pack_outdated_payload(version: &str, min_proto_version: u32) -> Value {
    json!({
        "version": version,
        "min_proto_version": min_proto_version,
        "host_min_proto_version": HOST_MIN_PROTO_VERSION,
        "host_proto_version": HOST_PROTO_VERSION,
    })
}

/// Pure frame for the host→sidecar hop. Wire shape (until the sidecar
/// slice intercepts it, the frame lands as an orphaned-reply debug,
/// never a UI error):
/// `{"type": "offline_pack_outdated", "data": {...}, "id": N}`.
pub(crate) fn pack_outdated_relay_frame(version: &str, min_proto_version: u32, id: u64) -> Value {
    json!({"type": PACK_OUTDATED_EVENT, "data": pack_outdated_payload(version, min_proto_version), "id": id})
}

/// Best-effort immediate send over the host→sidecar hop.
fn send_pack_outdated_frame(
    state: &Arc<SidecarState>,
    version: &str,
    min_proto_version: u32,
) -> Option<u64> {
    let ws_tx = state_lock(&state.ws_tx).clone()?;
    let id = state.next_id.fetch_add(1, Ordering::Relaxed);
    let frame = pack_outdated_relay_frame(version, min_proto_version, id);
    match ws_tx.try_send(Message::Text(frame.to_string().into())) {
        Ok(_) => {
            log::info!(
                "[WORKER-INIT] Pack-outdated notice sent to the app (version={}, min_proto_version={}, id={})",
                version,
                min_proto_version,
                id
            );
            Some(id)
        }
        Err(e) => {
            // Expected while the link is down and the bounded retry is
            // still running; the loop's final line reports a real miss.
            log::debug!(
                "[WORKER-INIT] Sending the pack-outdated notice failed (id={}): {}",
                id,
                e
            );
            None
        }
    }
}

/// Emit the outdated signal: direct renderer event first (drives the
/// UI with no sidecar round-trip), then the sidecar hop with the same
/// bounded retry as the worker_started relay (cold-start race cover).
pub(crate) fn relay_pack_outdated_to_sidecar(
    app: &tauri::AppHandle,
    version: &str,
    min_proto_version: u32,
) {
    let _ = app.emit(
        PACK_OUTDATED_EVENT,
        pack_outdated_payload(version, min_proto_version),
    );
    let state: tauri::State<'_, Arc<SidecarState>> = app.state();
    let state = state.inner().clone();
    if send_pack_outdated_frame(&state, version, min_proto_version).is_some() {
        return;
    }
    log::info!("[WORKER-INIT] App not connected yet. Retrying the pack-outdated notice");
    let version = version.to_string();
    let budget_ms = relay_retry_budget_ms(is_dev_mode());
    tauri::async_runtime::spawn(async move {
        let send_state = state.clone();
        let outcome = relay_with_bounded_retry(
            budget_ms,
            RELAY_RETRY_INTERVAL_MS,
            move || send_pack_outdated_frame(&send_state, &version, min_proto_version).is_some(),
            move || state.shutting_down.load(Ordering::SeqCst),
        )
        .await;
        if outcome == RelayRetryOutcome::Expired {
            log::warn!("[WORKER-INIT] Could not send the pack-outdated notice to the app");
        }
    });
}

/// ADR-0024 Step 2 port relay: host pushes `worker_started
/// {pid, version, port}` to the sidecar over the existing host↔sidecar
/// WS hop (fire-and-forget TEXT frame + numeric id, same envelope as
/// `send_fire_and_forget_frame`). `port` is additive: old
/// {pid, version} readers keep working, no allowlist churn.
/// NOTE: see docs/code-notes/worker-port-relay.md#host-emit

/// Pure frame constructor. `port` is u16 on both sides of the hop
/// (E9); the sidecar validates 1..=65535 and drops anything else.
pub(crate) fn worker_started_relay_frame(pid: u32, version: &str, port: u16, id: u64) -> Value {
    json!({"type": "worker_started", "data": {"pid": pid, "version": version, "port": port}, "id": id})
}

/// Best-effort immediate send. `Some(id)` on queued, `None` when the
/// sidecar link is down (caller falls back to the bounded retry).
fn send_worker_started_frame(
    state: &Arc<SidecarState>,
    pid: u32,
    version: &str,
    port: u16,
) -> Option<u64> {
    let ws_tx = state_lock(&state.ws_tx).clone()?;
    let id = state.next_id.fetch_add(1, Ordering::Relaxed);
    let frame = worker_started_relay_frame(pid, version, port, id);
    match ws_tx.try_send(Message::Text(frame.to_string().into())) {
        Ok(_) => {
            log::info!(
                "[WORKER-INIT] Worker address sent to the app (pid={}, port={}, id={})",
                pid,
                port,
                id
            );
            Some(id)
        }
        Err(e) => {
            // Expected while the link is down and the bounded retry is
            // still running; the loop's final line reports a real miss.
            log::debug!(
                "[WORKER-INIT] Sending the worker address failed (id={}): {}",
                id,
                e
            );
            None
        }
    }
}

// Cold-start race cover: worker and sidecar spawn in parallel, so the
// link may be down when the worker bind lands. The retry runs against
// a deadline (never forever): the sidecar's own startup budget, the
// longest a healthy cold boot may take to reach its WS bind. The old
// fixed 20 x 500 ms window (10 s) lost the race on 2026-12-08, when
// the worker bound at +2 s but the backend needed 13.2 s to its first
// log, so the relay gave up about a second before the link came up.
const RELAY_RETRY_INTERVAL_MS: u64 = 500;

/// Retry deadline for a host-to-sidecar relay, in ms: the sidecar
/// handshake budget for this launch mode (30 s release, 180 s dev).
pub(super) fn relay_retry_budget_ms(dev_mode: bool) -> u64 {
    if dev_mode {
        DEV_SERVER_STARTED_TIMEOUT_MS
    } else {
        SERVER_STARTED_TIMEOUT_MS
    }
}

/// Whether a retry loop has used up its deadline (pure; fake clocks
/// in tests drive it directly).
pub(super) fn relay_retry_expired(elapsed: std::time::Duration, budget_ms: u64) -> bool {
    elapsed >= std::time::Duration::from_millis(budget_ms)
}

/// How a bounded relay retry loop ended.
#[derive(Debug, PartialEq, Eq)]
pub(super) enum RelayRetryOutcome {
    /// The frame was queued.
    Delivered,
    /// Host shutdown stopped the loop; not a delivery failure.
    ShuttingDown,
    /// The deadline passed with the link still down.
    Expired,
}

/// Retry `try_send` every `interval_ms` until it queues the frame,
/// shutdown is requested, or `budget_ms` elapses. Bounded by
/// construction: a dead link can never retry forever. Production
/// passes [`RELAY_RETRY_INTERVAL_MS`]; tests pass a few milliseconds.
pub(super) async fn relay_with_bounded_retry<F, S>(
    budget_ms: u64,
    interval_ms: u64,
    mut try_send: F,
    mut is_shutting_down: S,
) -> RelayRetryOutcome
where
    F: FnMut() -> bool,
    S: FnMut() -> bool,
{
    let started = tokio::time::Instant::now();
    loop {
        tokio::time::sleep(std::time::Duration::from_millis(interval_ms)).await;
        if is_shutting_down() {
            return RelayRetryOutcome::ShuttingDown;
        }
        if try_send() {
            return RelayRetryOutcome::Delivered;
        }
        if relay_retry_expired(started.elapsed(), budget_ms) {
            return RelayRetryOutcome::Expired;
        }
    }
}

/// Relay the worker bind to the sidecar. Skips (warn) when the pid is
/// unknown rather than sending a garbage pid; retries under the
/// bounded deadline (see [`relay_retry_budget_ms`]) when the sidecar
/// link is not up yet.
pub(crate) fn relay_worker_started_to_sidecar(app: &tauri::AppHandle, pid: Option<u32>, port: u16) {
    let pid = match pid {
        Some(pid) => pid,
        None => {
            log::warn!(
                "[WORKER-INIT] Worker process id unknown. Skipping the worker address (port={})",
                port
            );
            return;
        }
    };
    // Report the pack that was actually selected for THIS spawn. The
    // spawn-time snapshot wins; only a missing snapshot falls back to a
    // fresh scan, and the cached env default is the last resort.
    let version = app
        .state::<Arc<WorkerState>>()
        .active_pack_version()
        .or_else(discover_installed_pack_version)
        .unwrap_or_else(pack_version);
    let state: tauri::State<'_, Arc<SidecarState>> = app.state();
    let state = state.inner().clone();
    if send_worker_started_frame(&state, pid, &version, port).is_some() {
        return;
    }
    log::info!(
        "[WORKER-INIT] App not connected yet. Retrying the worker address (port={})",
        port
    );
    let budget_ms = relay_retry_budget_ms(is_dev_mode());
    tauri::async_runtime::spawn(async move {
        let send_state = state.clone();
        let outcome = relay_with_bounded_retry(
            budget_ms,
            RELAY_RETRY_INTERVAL_MS,
            move || send_worker_started_frame(&send_state, pid, &version, port).is_some(),
            move || state.shutting_down.load(Ordering::SeqCst),
        )
        .await;
        if outcome == RelayRetryOutcome::Expired {
            log::warn!(
                "[WORKER-INIT] Could not send the worker address to the app (port={})",
                port
            );
        }
    });
}

/// `offline_pack_verified` trigger (called from the WS reader, sync
/// context: the async work runs on a spawned task, never `block_on`:
/// C-TOKIO-1). A well-formed manifest identity enables duplicate-start
/// suppression; reason-only restart requests still force replacement.
pub(crate) fn on_pack_verified(app: &tauri::AppHandle, payload: &Value) {
    let verified_identity_present = payload
        .get("version")
        .and_then(Value::as_str)
        .zip(payload.get("sha256").and_then(Value::as_str))
        .and_then(|(version, sha256)| PackIdentity::from_fields(version, sha256))
        .is_some();
    let app_handle = app.clone();
    tauri::async_runtime::spawn(async move {
        let state = app_handle.state::<Arc<WorkerState>>().inner().clone();
        start_worker_if_ready_with_verified_pack(&app_handle, state, verified_identity_present)
            .await;
    });
}

// Sibling test module: tests live in `worker_tests.rs` (per C-TEST-5:
// no inline `#[cfg(test)] mod tests` blocks in production source).
#[cfg(test)]
#[path = "worker_tests.rs"]
mod worker_tests;
