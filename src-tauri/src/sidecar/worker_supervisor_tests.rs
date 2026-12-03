//! Sibling tests for `sidecar::worker_supervisor` (per C-TEST-5):
//! pure policy surface only (backoff pin, C-WS-3 predicate, §7.3
//! hook). The async engine needs a live child, so the host run covers
//! it, not here.

use super::worker_supervisor::{
    begin_worker_spawn, classify_worker_exit, clear_worker_handshake_for_generation,
    mark_intentional_worker_stop, mark_worker_handshake_complete, respawn_worker,
    should_keep_worker_running, spawn_worker_exit_watcher, take_worker_exit_receiver,
    try_start_worker_exit_watcher, worker_backoff_delay_ms, worker_generation_is_stale,
    worker_handshake_is_current, worker_probe_exit_code, WorkerExitDisposition,
};
use crate::state::WorkerState;
use crate::util::SUPERVISOR_BACKOFF_MS;
use tauri_plugin_shell::process::{CommandEvent, TerminatedPayload};

#[test]
fn test_unobserved_intentional_stop_is_cleared_before_next_spawn() {
    let state = WorkerState::new();
    let stopped_generation = begin_worker_spawn(&state);
    mark_intentional_worker_stop(&state);

    assert_eq!(
        state
            .intentional_stop_generation
            .load(std::sync::atomic::Ordering::SeqCst),
        stopped_generation
    );
    assert_eq!(begin_worker_spawn(&state), stopped_generation + 1);
    assert_eq!(
        state
            .intentional_stop_generation
            .load(std::sync::atomic::Ordering::SeqCst),
        0
    );
}

#[test]
fn test_only_one_worker_exit_watcher_can_start() {
    let state = WorkerState::new();
    assert!(try_start_worker_exit_watcher(&state));
    assert!(!try_start_worker_exit_watcher(&state));
}

#[tokio::test]
async fn test_exit_receiver_is_consumed_and_later_spawn_receiver_is_observed() {
    let state = WorkerState::new();
    let old_generation = begin_worker_spawn(&state);
    let (old_tx, old_rx) = tokio::sync::mpsc::channel(1);
    *state.child_exit_rx.lock().await = Some((old_generation, old_rx));
    let (received_generation, mut old_rx) = take_worker_exit_receiver(&state)
        .await
        .expect("first spawn receiver is present");
    assert_eq!(received_generation, old_generation);
    drop(old_tx);
    assert!(old_rx.recv().await.is_none());
    assert!(take_worker_exit_receiver(&state).await.is_none());

    let new_generation = begin_worker_spawn(&state);
    let (new_tx, new_rx) = tokio::sync::mpsc::channel(1);
    *state.child_exit_rx.lock().await = Some((new_generation, new_rx));
    let (received_generation, mut new_rx) = take_worker_exit_receiver(&state)
        .await
        .expect("later spawn replaces the consumed receiver");
    assert_eq!(received_generation, new_generation);
    new_tx
        .send(CommandEvent::Terminated(TerminatedPayload {
            code: Some(0),
            signal: None,
        }))
        .await
        .unwrap();
    assert!(matches!(
        new_rx.recv().await,
        Some(CommandEvent::Terminated(_))
    ));
    assert!(take_worker_exit_receiver(&state).await.is_none());
}

#[tokio::test]
async fn delayed_old_terminated_after_respawn_is_ignored_as_superseded() {
    let state = WorkerState::new();
    let old_generation = begin_worker_spawn(&state);
    let (old_tx, old_rx) = tokio::sync::mpsc::channel(1);
    *state.child_exit_rx.lock().await = Some((old_generation, old_rx));
    let (receiver_generation, mut old_rx) = take_worker_exit_receiver(&state)
        .await
        .expect("old watcher already owns the old child's receiver");
    mark_intentional_worker_stop(&state);

    let new_generation = begin_worker_spawn(&state);
    mark_worker_handshake_complete(&state, new_generation);
    let (_new_tx, new_rx) = tokio::sync::mpsc::channel(1);
    *state.child_exit_rx.lock().await = Some((new_generation, new_rx));

    old_tx
        .send(CommandEvent::Terminated(TerminatedPayload {
            code: Some(0),
            signal: None,
        }))
        .await
        .unwrap();
    let Some(CommandEvent::Terminated(_)) = old_rx.recv().await else {
        panic!("old child must deliver its delayed termination event");
    };

    assert_eq!(
        classify_worker_exit(&state, receiver_generation),
        WorkerExitDisposition::SupersededChild
    );
    assert!(worker_handshake_is_current(&state));
    assert_eq!(
        state
            .worker_handshake_generation
            .load(std::sync::atomic::Ordering::SeqCst),
        new_generation
    );
    assert_eq!(
        take_worker_exit_receiver(&state)
            .await
            .map(|(generation, _)| generation),
        Some(new_generation),
        "the successor receiver remains installed for its own exit"
    );
}

#[test]
fn genuine_current_generation_exit_still_requests_crash_handling() {
    let state = WorkerState::new();
    let generation = begin_worker_spawn(&state);
    mark_worker_handshake_complete(&state, generation);

    assert_eq!(
        classify_worker_exit(&state, generation),
        WorkerExitDisposition::UnexpectedExit
    );
    assert!(clear_worker_handshake_for_generation(&state, generation));
    assert!(!worker_handshake_is_current(&state));
}

#[test]
fn handshake_readiness_follows_only_the_current_spawn_generation() {
    let state = WorkerState::new();
    let old_generation = begin_worker_spawn(&state);
    mark_worker_handshake_complete(&state, old_generation);
    assert!(worker_handshake_is_current(&state));

    let current_generation = begin_worker_spawn(&state);
    assert!(!worker_handshake_is_current(&state));
    mark_worker_handshake_complete(&state, current_generation);
    assert!(worker_handshake_is_current(&state));

    assert!(!clear_worker_handshake_for_generation(
        &state,
        old_generation
    ));
    assert!(worker_handshake_is_current(&state));
}

#[tokio::test]
async fn test_dev_worker_exit_probe_reports_code_and_consumes_dead_child() {
    let executable = std::env::current_exe().expect("test executable path");
    let child = tokio::process::Command::new(executable)
        .arg("--list")
        .stdout(std::process::Stdio::null())
        .stderr(std::process::Stdio::null())
        .spawn()
        .expect("spawn isolated test-list child");
    let state = std::sync::Arc::new(WorkerState::new());
    *crate::state::lock(&state.child) = Some(crate::sidecar::handle::SidecarHandle::DevMode(child));

    let deadline = tokio::time::Instant::now() + std::time::Duration::from_secs(5);
    loop {
        if let Some(exit_code) = worker_probe_exit_code(&state) {
            assert_eq!(exit_code, Some(0));
            break;
        }
        assert!(
            tokio::time::Instant::now() < deadline,
            "child did not exit in time"
        );
        tokio::time::sleep(std::time::Duration::from_millis(10)).await;
    }
    assert!(crate::state::lock(&state.child).is_none());
    assert_eq!(worker_probe_exit_code(&state), None);
}

#[test]
fn test_worker_backoff_pins_shared_doubling_schedule() {
    assert_eq!(
        SUPERVISOR_BACKOFF_MS,
        &[500, 1000, 2000, 4000, 8000],
        "worker respawn shares the sidecar supervisor backoff schedule"
    );
}

#[test]
fn test_worker_backoff_first_attempt_is_500ms() {
    assert_eq!(worker_backoff_delay_ms(0), Some(500));
}

#[test]
fn test_worker_backoff_doubles_each_attempt() {
    for i in 1..SUPERVISOR_BACKOFF_MS.len() {
        assert_eq!(
            worker_backoff_delay_ms(i),
            Some(worker_backoff_delay_ms(i - 1).unwrap_or(0) * 2),
            "backoff must double at attempt {}",
            i
        );
    }
}

#[test]
fn test_worker_backoff_past_end_is_none() {
    assert_eq!(worker_backoff_delay_ms(SUPERVISOR_BACKOFF_MS.len()), None);
    assert_eq!(worker_backoff_delay_ms(usize::MAX), None);
}

#[test]
fn test_respawn_path_relays_the_new_bind() {
    // Regression guard (ADR-0024 Step 6 row b, found by the host run).
    //
    // The initial spawn relays `worker_started` from
    // `spawn.rs::initialize_worker`, but the RESPAWN path used to return
    // without relaying. A live host run proved the consequence: after
    // killing the worker, the supervisor respawned it on a NEW port
    // (65289 -> 63792) while the sidecar still held the dead port, so
    // the worker hop was unreachable until the app restarted.
    //
    // Pins the source so the relay cannot be dropped again.
    let src = include_str!("worker_supervisor.rs");
    let inner = src
        .split("async fn respawn_worker_inner")
        .nth(1)
        .expect("respawn_worker_inner must exist");
    let success_arm = inner
        .split("respawn succeeded on attempt")
        .nth(1)
        .expect("the respawn success arm must exist");
    assert!(
        success_arm.contains("relay_worker_started_to_sidecar"),
        "the respawn success path MUST relay worker_started to the sidecar; \
         otherwise the sidecar keeps the dead worker's port after a crash"
    );
    assert!(
        success_arm.contains("relay_worker_started_to_sidecar(app, fresh_pid, port)"),
        "the respawn relay must pass the freshly-spawned worker pid + the new port"
    );
}

#[test]
fn test_worker_generation_stale_on_mismatch() {
    assert!(worker_generation_is_stale(Some(2), 3));
    assert!(worker_generation_is_stale(Some(0), 1));
}

#[test]
fn test_worker_generation_fresh_on_match() {
    assert!(!worker_generation_is_stale(Some(3), 3));
}

#[test]
fn test_worker_generation_none_never_stale() {
    assert!(!worker_generation_is_stale(None, 0));
    assert!(!worker_generation_is_stale(None, 99));
}

#[test]
fn test_should_keep_worker_running_is_passthrough() {
    assert!(should_keep_worker_running(true));
    assert!(!should_keep_worker_running(false));
}

/// Compile-time contract: the supervisor entry points exist under
/// their documented names (mirrors `test_worker_spawn_stubs_exist`).
#[test]
fn test_worker_supervisor_entry_points_exist() {
    let _respawn_fn = respawn_worker;
    let _watch_fn = spawn_worker_exit_watcher;
}

#[test]
fn test_every_worker_spawn_clears_unobserved_intentional_stop() {
    let source = include_str!("spawn.rs");
    let entry = source
        .split("pub(crate) async fn spawn_worker_and_get_port_with_shutdown")
        .nth(1)
        .expect("shared worker spawn entry must exist");
    let clear = entry
        .find("begin_worker_spawn(&state)")
        .expect("every worker spawn must advance and retire prior stop generation");
    let clear_stderr = entry
        .find("clear_worker_stderr_tail()")
        .expect("every worker spawn must clear the prior worker stderr tail");
    let dev_spawn = entry
        .find("spawn_worker_dev_mode(")
        .expect("dev worker spawn must use the shared entry");
    let release_spawn = entry
        .find("spawn_worker_release(")
        .expect("release worker spawn must use the shared entry");
    assert!(clear < dev_spawn && clear < release_spawn);
    assert!(clear_stderr < dev_spawn && clear_stderr < release_spawn);
}

#[test]
fn test_pack_verified_restart_has_one_host_start_owner() {
    let supervisor = include_str!("worker_supervisor.rs");
    let reader = include_str!("ws/reader.rs");
    assert!(
        !supervisor.contains("listen(\"offline_pack_verified\""),
        "the supervisor must not start a second worker for the WS reader's event"
    );
    let call = reader
        .split("on_pack_verified(")
        .nth(1)
        .expect("the WS reader must handle offline_pack_verified");
    let args = call.split(");").next().unwrap_or("");
    assert!(
        args.contains("&payload"),
        "the WS reader owns the verified-pack start and passes its identity payload"
    );
}
