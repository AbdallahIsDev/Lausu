#![allow(
    clippy::unwrap_used,
    clippy::expect_used,
    clippy::panic,
    clippy::unreachable,
    clippy::todo,
    clippy::unimplemented,
    clippy::cast_possible_truncation
)]

//! Sibling tests for `sidecar::spawn::worker` pack-dir launch +
//! stale-pack handshake (per C-TEST-5, sibling test file, no inline
//! tests in production source).
//!
//! Covers the pure launch-target decision (`classify_worker_launch_target`)
//! and the outdated signal shape (`pack_outdated_payload` +
//! `pack_outdated_relay_frame`). Async spawn paths need a Tauri
//! `AppHandle`, so they stay covered by `cargo check` + live runs.

use super::*;

#[tokio::test]
async fn test_worker_replacement_requires_sidecar_ack() {
    let sidecar = std::sync::Arc::new(SidecarState::new());
    let (ws_tx, mut ws_rx) = tokio::sync::mpsc::channel::<Message>(1);
    *state_lock(&sidecar.ws_tx) = Some(ws_tx);

    let request_state = sidecar.clone();
    let request = tokio::spawn(async move { request_worker_replacement_ack(&request_state).await });
    let Some(Message::Text(text)) = ws_rx.recv().await else {
        panic!("replacement request must be sent as a text frame");
    };
    let frame: Value = serde_json::from_str(text.as_ref()).unwrap();
    assert_eq!(
        frame.get("type").and_then(Value::as_str),
        Some("worker_replacement_requested")
    );
    assert_eq!(frame.get("data"), Some(&json!({})));
    let id = frame.get("id").and_then(Value::as_u64).unwrap();

    let pending = sidecar.pending.lock().await.remove(&id).unwrap();
    pending
        .send(json!({"type": "worker_replacement_ack", "id": id}))
        .unwrap();
    assert!(request.await.unwrap());
}

#[tokio::test]
async fn test_cold_worker_start_does_not_wait_for_replacement_ack() {
    let sidecar = SidecarState::new();
    let started = tokio::time::Instant::now();
    let decision = tokio::time::timeout(
        std::time::Duration::from_millis(100),
        worker_restart_decision(&sidecar, false, false, false),
    )
    .await
    .expect("cold start must not wait for the two-second ACK timeout");

    assert_eq!(decision, WorkerRestartDecision::StartCold);
    assert!(sidecar.pending.lock().await.is_empty());
    assert!(started.elapsed() < std::time::Duration::from_millis(100));
}

#[tokio::test]
async fn test_missing_sidecar_link_fails_ack_but_keeps_replacement_decision() {
    let sidecar = SidecarState::new();
    let decision = worker_restart_decision(&sidecar, true, true, false).await;

    assert_eq!(decision, WorkerRestartDecision::ReplaceAfterAckFailure);
}

#[tokio::test]
async fn test_matching_pack_skips_without_requesting_ack() {
    let sidecar = SidecarState::new();
    let decision = worker_restart_decision(&sidecar, true, true, true).await;

    assert_eq!(decision, WorkerRestartDecision::SkipMatchingPack);
    assert!(sidecar.pending.lock().await.is_empty());
}

#[test]
fn worker_child_without_a_handle_is_not_ready_even_if_handshake_flag_is_stale() {
    let state = WorkerState::new();
    let generation = crate::sidecar::worker_supervisor::begin_worker_spawn(&state);
    crate::sidecar::worker_supervisor::mark_worker_handshake_complete(&state, generation);

    assert!(!worker_child_ready_for_replacement_ack(&state));
}

#[tokio::test]
async fn exited_dev_child_is_not_ready_for_replacement_ack() {
    let executable = std::env::current_exe().expect("test executable path");
    let mut child = tokio::process::Command::new(executable)
        .arg("--list")
        .stdout(std::process::Stdio::null())
        .stderr(std::process::Stdio::null())
        .spawn()
        .expect("spawn isolated test-list child");
    child.wait().await.expect("test-list child exits");

    let state = WorkerState::new();
    let generation = crate::sidecar::worker_supervisor::begin_worker_spawn(&state);
    crate::sidecar::worker_supervisor::mark_worker_handshake_complete(&state, generation);
    *crate::state::lock(&state.child) = Some(crate::state::SidecarHandle::DevMode(child));

    assert!(!worker_child_ready_for_replacement_ack(&state));
}

// ── live pack discovery (no restart after install) ───────────────────

static PACK_DISCOVERY_ENV_LOCK: std::sync::Mutex<()> = std::sync::Mutex::new(());

struct EnvGuard {
    home: Option<std::ffi::OsString>,
    localappdata: Option<std::ffi::OsString>,
    xdg_data_home: Option<std::ffi::OsString>,
    pack_version: Option<std::ffi::OsString>,
}

impl Drop for EnvGuard {
    fn drop(&mut self) {
        for (name, value) in [
            ("HOME", self.home.take()),
            ("LOCALAPPDATA", self.localappdata.take()),
            ("XDG_DATA_HOME", self.xdg_data_home.take()),
            ("VOICE_TYPER_PACK_VERSION", self.pack_version.take()),
        ] {
            match value {
                Some(value) => std::env::set_var(name, value),
                None => std::env::remove_var(name),
            }
        }
    }
}

fn pack_root_env(root: &std::path::Path) -> (EnvGuard, std::path::PathBuf) {
    let guard = EnvGuard {
        home: std::env::var_os("HOME"),
        localappdata: std::env::var_os("LOCALAPPDATA"),
        xdg_data_home: std::env::var_os("XDG_DATA_HOME"),
        pack_version: std::env::var_os("VOICE_TYPER_PACK_VERSION"),
    };
    // Production resolves the pack root differently per OS (LOCALAPPDATA on
    // Windows, XDG_DATA_HOME/HOME on Unix). Redirect ALL of them and derive
    // the base from the SAME function the discovery code uses: a hard-coded
    // root/lausu path made these tests pass on Windows and fail on Linux CI.
    std::env::set_var("LOCALAPPDATA", root);
    std::env::set_var("XDG_DATA_HOME", root);
    std::env::set_var("HOME", root);
    // An empty override is filtered exactly like an unset one.
    std::env::set_var("VOICE_TYPER_PACK_VERSION", "");
    let base = crate::platform::worker_path::pack_dir_from_env(live_worker_path_env());
    (guard, base)
}

fn write_pack(base: &std::path::Path, version: &str, proto: u32) {
    let dir = base.join(version);
    std::fs::create_dir_all(&dir).unwrap();
    std::fs::write(
        dir.join(PACK_MANIFEST_FILE_NAME),
        format!(r#"{{"version":"{version}","min_proto_version":{proto}}}"#),
    )
    .unwrap();
    std::fs::write(
        dir.join(format!(
            "{WORKER_BIN_BASE_NAME}-triple{}",
            if cfg!(windows) { ".exe" } else { "" }
        )),
        b"worker",
    )
    .unwrap();
}

#[test]
fn test_pack_version_is_rediscovered_after_mid_session_install() {
    let _lock = PACK_DISCOVERY_ENV_LOCK
        .lock()
        .unwrap_or_else(|e| e.into_inner());
    let root = std::env::temp_dir().join(format!("lausu-pack-discover-{}", std::process::id()));
    let _ = std::fs::remove_dir_all(&root);
    let (_guard, base) = pack_root_env(&root);

    assert_eq!(discover_installed_pack_version(), None);
    write_pack(&base, "1", 1);
    assert_eq!(discover_installed_pack_version().as_deref(), Some("1"));
    // Still the same process: installing v2 MUST be picked up without any
    // host restart (the old OnceLock cache hid it for the whole session).
    write_pack(&base, "2", 1);
    assert_eq!(discover_installed_pack_version().as_deref(), Some("2"));
    let live = live_worker_exe_path().expect("installed pack must yield a worker path");
    assert!(
        live.to_string_lossy().contains("2"),
        "worker must launch from the newly installed pack, got {}",
        live.display()
    );

    // Staging/trash dirs and an unsupported protocol never win.
    write_pack(&base, "9.new", 1);
    write_pack(&base, "8.trash", 1);
    write_pack(&base, "99", 99);
    assert_eq!(discover_installed_pack_version().as_deref(), Some("2"));
    drop(_guard);
    let _ = std::fs::remove_dir_all(&root);
}

#[test]
fn test_pack_for_a_different_app_version_is_never_launched() {
    let _lock = PACK_DISCOVERY_ENV_LOCK
        .lock()
        .unwrap_or_else(|e| e.into_inner());
    let root = std::env::temp_dir().join(format!("lausu-pack-compat-{}", std::process::id()));
    let _ = std::fs::remove_dir_all(&root);
    let (_guard, base) = pack_root_env(&root);

    write_pack(&base, "1", 1);
    let incompatible = base.join("2");
    std::fs::create_dir_all(&incompatible).unwrap();
    std::fs::write(
        incompatible.join(PACK_MANIFEST_FILE_NAME),
        r#"{"version":"2","min_proto_version":1,"app_compatibility":{"max_app_version":"0.0.1"}}"#,
    )
    .unwrap();
    assert_eq!(
        discover_installed_pack_version().as_deref(),
        Some("1"),
        "a pack whose app window excludes this build must not be launched"
    );
    drop(_guard);
    let _ = std::fs::remove_dir_all(&root);
}

#[test]
fn test_version_is_newer_matches_dotted_pack_versions() {
    assert!(version_is_newer("2", "1"));
    assert!(version_is_newer("1.2.1", "1.2"));
    assert!(!version_is_newer("1.2", "1.2.0"));
    assert!(!version_is_newer("v1", "1"));
}

// ── classify_worker_launch_target ─────────────────────────────

/// Pack copy wins when present, even alongside a bundled binary (the
/// pack is the updatable copy; the bundle is the fallback).
#[test]
fn test_classify_pack_exe_wins_over_bundled() {
    let pack = std::path::PathBuf::from("/pack/v1/lausu-worker-triple");
    assert_eq!(
        classify_worker_launch_target(Some(pack.clone()), true),
        WorkerLaunchTarget::PackExe(pack),
        "pack copy present must win over the bundled copy"
    );
}

/// Pack copy alone launches from its absolute path.
#[test]
fn test_classify_pack_exe_alone() {
    let pack = std::path::PathBuf::from("/pack/v1/lausu-worker-triple");
    assert_eq!(
        classify_worker_launch_target(Some(pack.clone()), false),
        WorkerLaunchTarget::PackExe(pack),
        "pack copy alone must resolve to the absolute-path launch"
    );
}

/// No pack copy + bundled binary means the full-offline install path.
#[test]
fn test_classify_bundled_when_no_pack() {
    assert_eq!(
        classify_worker_launch_target(None, true),
        WorkerLaunchTarget::Bundled,
        "bundled copy must launch via externalBin when no pack copy exists"
    );
}

/// Neither copy means a slim install with no pack: the start gate
/// skips quietly (no spawn attempt, no error log).
#[test]
fn test_classify_absent_when_no_binary_anywhere() {
    assert_eq!(
        classify_worker_launch_target(None, false),
        WorkerLaunchTarget::Absent,
        "slim install with no pack must resolve Absent so the start gate skips quietly"
    );
}

// ── pack_outdated_payload ─────────────────────────────────────

/// The outdated payload carries the pack version, the pack's required
/// minimum, and the host range, all typed (E9: u32 both sides).
#[test]
fn test_pack_outdated_payload_shape() {
    let v = pack_outdated_payload("v1", 2);
    assert_eq!(v.get("version").and_then(|s| s.as_str()), Some("v1"));
    assert_eq!(v.get("min_proto_version").and_then(|n| n.as_u64()), Some(2));
    assert_eq!(
        v.get("host_min_proto_version").and_then(|n| n.as_u64()),
        Some(crate::platform::worker_path::HOST_MIN_PROTO_VERSION as u64)
    );
    assert_eq!(
        v.get("host_proto_version").and_then(|n| n.as_u64()),
        Some(crate::platform::worker_path::HOST_PROTO_VERSION as u64)
    );
}

// ── pack_outdated_relay_frame ─────────────────────────────────

/// The relay frame reuses the worker_started hop shape: literal
/// `offline_pack_outdated` type + data + numeric id (C-WS-2).
#[test]
fn test_pack_outdated_relay_frame_shape() {
    let v = pack_outdated_relay_frame("v2", 3, 9);
    assert_eq!(
        v.get("type").and_then(|t| t.as_str()),
        Some("offline_pack_outdated"),
        "relay must use the pack-outdated event name"
    );
    let data = v.get("data").expect("relay frame must carry data");
    assert_eq!(data.get("version").and_then(|s| s.as_str()), Some("v2"));
    assert_eq!(
        data.get("min_proto_version").and_then(|n| n.as_u64()),
        Some(3)
    );
    assert_eq!(v.get("id").and_then(|i| i.as_u64()), Some(9));
}

/// The event-name const pins the stale-pack contract string in one
/// place (renderer + sidecar slices subscribe to this literal).
#[test]
fn test_pack_outdated_event_name_pinned() {
    assert_eq!(PACK_OUTDATED_EVENT, "offline_pack_outdated");
}

// ── pack_refusal_message ──────────────────────────────────────

/// The stale-pack refusal names the pack minimum, the host range,
/// and the exe path (the operator needs all three to act).
#[test]
fn test_pack_refusal_message_mismatch() {
    let msg = pack_refusal_message(
        std::path::Path::new("/pack/v2/lausu-worker-triple"),
        &crate::platform::worker_path::PackProtoStatus::Mismatch {
            min_proto_version: 2,
        },
    );
    assert!(
        msg.contains("min_proto_version=2"),
        "refusal must name the pack minimum: {msg}"
    );
    assert!(
        msg.contains("/pack/v2/lausu-worker-triple"),
        "refusal must name the exe path: {msg}"
    );
}

/// The missing-manifest refusal names the reason (corrupt downloads
/// read differently from absent ones in triage).
#[test]
fn test_pack_refusal_message_missing_manifest() {
    let msg = pack_refusal_message(
        std::path::Path::new("/pack/v1/lausu-worker-triple"),
        &crate::platform::worker_path::PackProtoStatus::MissingManifest {
            reason: "invalid_json",
        },
    );
    assert!(
        msg.contains("invalid_json"),
        "refusal must name the reason: {msg}"
    );
}

// ── relay retry deadline (cold-start race cover) ──────────────────────
// 2026-12-08: the worker bound 2 s after spawn while the backend took
// 13.2 s to its first log; the old 20 x 500 ms window gave up about a
// second before the sidecar link came up. The deadline is now the
// sidecar's own startup budget, so it outlasts a healthy cold boot.

#[test]
fn test_relay_retry_budget_outlasts_backend_init() {
    // Observed backend init that day: 13.2 s. Both modes must beat it
    // (and the old 10 s window), with the dev budget matching the dev
    // handshake budget that pending cold boots already rely on.
    assert!(relay_retry_budget_ms(false) > 13_200);
    assert_eq!(relay_retry_budget_ms(true), DEV_SERVER_STARTED_TIMEOUT_MS);
    assert_eq!(relay_retry_budget_ms(false), SERVER_STARTED_TIMEOUT_MS);
    assert!(relay_retry_budget_ms(true) > relay_retry_budget_ms(false));
}

#[test]
fn test_relay_retry_expired_uses_the_deadline() {
    let budget_dev = relay_retry_budget_ms(true);
    // The 2026-12-08 landing point: backend ready 11 s after the relay
    // started must still be inside the window.
    assert!(!relay_retry_expired(
        std::time::Duration::from_millis(11_000),
        budget_dev
    ));
    assert!(!relay_retry_expired(
        std::time::Duration::from_millis(13_200),
        budget_dev
    ));
    assert!(relay_retry_expired(
        std::time::Duration::from_millis(budget_dev),
        budget_dev
    ));
    assert!(relay_retry_expired(
        std::time::Duration::from_millis(budget_dev + 1),
        budget_dev
    ));
}

#[tokio::test]
async fn test_relay_retry_delivers_when_link_comes_up() {
    // Fake transport: down for two tries, up on the third (the link
    // arriving mid-window, exactly the cold-start race). The interval
    // is a parameter so the test runs in real milliseconds.
    let mut calls = 0u32;
    let outcome = relay_with_bounded_retry(
        relay_retry_budget_ms(true),
        5,
        || {
            calls += 1;
            calls >= 3
        },
        || false,
    )
    .await;
    assert_eq!(outcome, RelayRetryOutcome::Delivered);
    assert_eq!(calls, 3);
}

#[tokio::test]
async fn test_relay_retry_expires_at_the_bounded_deadline() {
    // A permanently down link ends at the deadline, never loops. The
    // call count is scheduler-tolerant; termination is the pin.
    let mut calls = 0u32;
    let outcome = relay_with_bounded_retry(
        100,
        10,
        || {
            calls += 1;
            false
        },
        || false,
    )
    .await;
    assert_eq!(outcome, RelayRetryOutcome::Expired);
    assert!(
        (5..=15).contains(&calls),
        "bounded retries ran {calls} times"
    );
}

#[tokio::test]
async fn test_relay_retry_stops_on_shutdown_without_a_failure() {
    let mut calls = 0u32;
    let mut ticks = 0u32;
    let outcome = relay_with_bounded_retry(
        relay_retry_budget_ms(true),
        5,
        || {
            calls += 1;
            false
        },
        || {
            ticks += 1;
            ticks > 2
        },
    )
    .await;
    assert_eq!(outcome, RelayRetryOutcome::ShuttingDown);
    assert_eq!(calls, 2);
}
