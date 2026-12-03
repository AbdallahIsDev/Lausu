//! Worker crash→respawn policy (plan §7.2/§7.3).
//! NOTE: see docs/code-notes/worker-lifecycle-policy.md

use futures_util::FutureExt;
use std::panic::AssertUnwindSafe;
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::{Duration, Instant};
use tauri::{Emitter, Listener};
use tauri_plugin_shell::process::CommandEvent;

use super::handle::ChildExitProbe;
use super::lifecycle::format_duration_suffix;
use super::spawn::event_drain::spawn_child_event_drain;
use super::spawn::spawn_worker_and_get_port_with_shutdown;
use super::spawn::worker::{stop_worker_child, try_claim_restart_slot};
use crate::state::{WorkerState, lock as mutex_lock};
use crate::util::SUPERVISOR_BACKOFF_MS;

/// Poll interval for the liveness probe (dev-mode path; release mode
/// wakes on the drained exit channel instead).
const WORKER_WATCH_POLL_MS: u64 = 1000;

/// Set only for a host-confirmed stop of the current worker. Reset before
/// every new child spawn so a missing terminal event cannot poison its successor.
static INTENTIONAL_STOP: AtomicBool = AtomicBool::new(false);

/// Mark the current child exit as host-requested (idle unload or replacement).
pub(crate) fn mark_intentional_worker_stop() {
    INTENTIONAL_STOP.store(true, Ordering::SeqCst);
}

/// Clear any unconsumed stop marker immediately before spawning a new child.
pub(crate) fn clear_intentional_worker_stop_on_spawn() -> bool {
    INTENTIONAL_STOP.swap(false, Ordering::SeqCst)
}

pub(crate) fn try_start_worker_exit_watcher(state: &WorkerState) -> bool {
    !state
        .worker_exit_watcher_started
        .swap(true, Ordering::SeqCst)
}

pub(crate) async fn take_worker_exit_receiver(
    state: &WorkerState,
) -> Option<tokio::sync::mpsc::Receiver<CommandEvent>> {
    state.child_exit_rx.lock().await.take()
}

/// Backoff delay before respawn attempt `attempt` (0-based). `None`
/// past the schedule end: the episode is exhausted. Shares the sidecar
/// supervisor schedule: one doubling policy, not two.
pub(crate) fn worker_backoff_delay_ms(attempt: usize) -> Option<u64> {
    SUPERVISOR_BACKOFF_MS.get(attempt).copied()
}

/// C-WS-3: a respawn request is stale when it names a generation older
/// than the current one. `None` (liveness path) never goes stale.
pub(crate) fn worker_generation_is_stale(expected: Option<u64>, current: u64) -> bool {
    matches!(expected, Some(exp) if exp != current)
}

/// Plan §7.3 idle hook. The worker is long-lived; the future "Keep
/// offline engine running" toggle threads through here. Hook only:
/// identity today, so `worker_unloaded` semantics stay untouched.
#[allow(dead_code)] // wired when the idle-unload toggle lands (pending)
pub(crate) fn should_keep_worker_running(keep_running_setting: bool) -> bool {
    keep_running_setting
}

/// Watch the worker child and respawn on exit. One watcher owns the
/// replaceable exit receiver across initial starts and respawns.
pub(crate) fn spawn_worker_exit_watcher(app: &tauri::AppHandle, state: Arc<WorkerState>) {
    if !try_start_worker_exit_watcher(&state) {
        log::debug!("[WORKER] exit watcher already running");
        return;
    }
    install_lifecycle_listeners(app, state.clone());
    let app_handle = app.clone();
    tauri::async_runtime::spawn(async move {
        worker_exit_watch_loop(&app_handle, &state).await;
    });
}

/// The sidecar owns the DECISION, the host owns the child. Both signals are
/// existing allowlisted events, so no fourth event name is introduced.
fn install_lifecycle_listeners(app: &tauri::AppHandle, state: Arc<WorkerState>) {
    let stop_state = state.clone();
    app.listen("worker_unloaded", move |event| {
        if serde_json::from_str::<serde_json::Value>(event.payload()).is_err() {
            return;
        }
        let child_present = mutex_lock(&stop_state.child).is_some();
        if !child_present {
            log::debug!("[WORKER] idle unload received with no child: no stop marker needed");
            return;
        }
        mark_intentional_worker_stop();
        log::info!("[WORKER] idle unload: intentional stop, exit will not respawn");
        let st = stop_state.clone();
        #[allow(clippy::let_underscore_future)] // fire-and-forget child teardown
        let _ = tauri::async_runtime::spawn(async move {
            stop_worker_child(&st).await;
        });
    });
}

async fn worker_exit_watch_loop(app: &tauri::AppHandle, state: &Arc<WorkerState>) {
    loop {
        if state.shutting_down.load(Ordering::SeqCst) {
            break;
        }
        let rx_opt = take_worker_exit_receiver(state).await;
        if let Some(mut rx) = rx_opt {
            match rx.recv().await {
                Some(CommandEvent::Terminated(payload)) => {
                    state
                        .worker_handshake_complete
                        .store(false, Ordering::SeqCst);
                    if INTENTIONAL_STOP.swap(false, Ordering::SeqCst) {
                        log::info!(
                            "[WORKER] child exit classified: initiator=host-stop exit_code={:?} \
                             startup_phase=post-handshake; staying stopped",
                            payload.code
                        );
                        continue;
                    }
                    // Renderer does not subscribe to the sidecar event bus
                    // directly: emit the same envelope the WS reader uses,
                    // so a death is visible even if the Python hop is lost.
                    let _ = app.emit(
                        "python-event",
                        serde_json::json!({
                            "type": "worker_crashed",
                            "data": {
                                "pid": 0,
                                "exit_code": payload.code.unwrap_or(-1),
                            },
                        }),
                    );
                    log::warn!(
                        "[WORKER] worker exited (code={:?}, signal={:?}): respawning",
                        payload.code,
                        payload.signal
                    );
                    let generation = state.ws_generation.load(Ordering::SeqCst);
                    let _ = respawn_worker(app, state, Some(generation)).await;
                    continue;
                }
                _ => {
                    log::debug!(
                        "[WORKER] exit channel closed without Terminated: probing liveness"
                    );
                }
            }
        }
        if let Some(exit_code) = worker_probe_exit_code(state) {
            state
                .worker_handshake_complete
                .store(false, Ordering::SeqCst);
            log::info!(
                "[WORKER] connection ended (exit_code={:?}, stderr_tail={:?})",
                exit_code,
                super::child_log::worker_stderr_tail()
            );
            if INTENTIONAL_STOP.swap(false, Ordering::SeqCst) {
                log::info!(
                    "[WORKER] child exit classified: initiator=host-stop exit_code={:?} \
                     startup_phase=post-handshake; staying stopped",
                    exit_code
                );
                continue;
            }
            let generation = state.ws_generation.load(Ordering::SeqCst);
            let _ = respawn_worker(app, state, Some(generation)).await;
            continue;
        }
        tokio::time::sleep(Duration::from_millis(WORKER_WATCH_POLL_MS)).await;
    }
    log::info!("[WORKER] exit watcher stopping (host shutting down)");
}

/// Non-blocking liveness probe for the dev-mode child (release mode
/// reports through the exit channel above). Returns the exit code only
/// after observing process death; unknown states remain unclassified.
pub(crate) fn worker_probe_exit_code(state: &Arc<WorkerState>) -> Option<Option<i32>> {
    let mut guard = mutex_lock(&state.child);
    match guard.as_mut() {
        Some(handle) => match handle.try_wait_exit_status() {
            Ok(ChildExitProbe::Exited(exit_code)) => {
                // The process status is re-reported by `try_wait` until the
                // handle is dropped. Remove it now so an intentional exit
                // cannot make the watcher spin on the same closed process.
                guard.take();
                Some(exit_code)
            }
            Ok(ChildExitProbe::Running | ChildExitProbe::Unsupported) => None,
            Err(e) => {
                log::debug!("[WORKER] liveness probe failed (best-effort): {}", e);
                None
            }
        },
        None => None,
    }
}

/// Crash→respawn engine: slot-serialized, exponential backoff, old
/// child killed first. Independent of the sidecar breaker: no restart
/// counter, no app relaunch; exhaustion only logs + returns Err.
pub(crate) async fn respawn_worker(
    app: &tauri::AppHandle,
    state: &Arc<WorkerState>,
    expected_generation: Option<u64>,
) -> Result<(), String> {
    if state.shutting_down.load(Ordering::SeqCst) {
        return Ok(());
    }
    if !try_claim_restart_slot(&state.respawn_in_progress) {
        log::info!("[WORKER] respawn already in flight: skipping duplicate");
        return Ok(());
    }
    if worker_generation_is_stale(
        expected_generation,
        state.ws_generation.load(Ordering::SeqCst),
    ) {
        log::info!("[WORKER] stale respawn request for an older generation: skipping");
        state.respawn_in_progress.store(false, Ordering::SeqCst);
        return Ok(());
    }
    let inner = AssertUnwindSafe(respawn_worker_inner(app, state))
        .catch_unwind()
        .await;
    match inner {
        Ok(r) => r,
        Err(payload) => {
            let msg = payload
                .downcast_ref::<&'static str>()
                .copied()
                .or_else(|| payload.downcast_ref::<String>().map(|s| s.as_str()))
                .unwrap_or("<non-string panic payload>");
            log::error!("[WORKER] respawn task panicked: {}", msg);
            state.respawn_in_progress.store(false, Ordering::SeqCst);
            Err(format!("worker respawn panicked: {}", msg))
        }
    }
}

async fn respawn_worker_inner(
    app: &tauri::AppHandle,
    state: &Arc<WorkerState>,
) -> Result<(), String> {
    let started = Instant::now();
    let attempts = SUPERVISOR_BACKOFF_MS.len();
    let mut attempt: usize = 0;
    while let Some(delay_ms) = worker_backoff_delay_ms(attempt) {
        if state.shutting_down.load(Ordering::SeqCst) {
            log::info!("[WORKER] shutting down, skipping respawn");
            state.respawn_in_progress.store(false, Ordering::SeqCst);
            return Ok(());
        }
        log::warn!(
            "[WORKER] respawn attempt {} of {} after {}ms",
            attempt + 1,
            attempts,
            delay_ms
        );
        let target = tokio::time::Instant::now() + Duration::from_millis(delay_ms);
        loop {
            if state.shutting_down.load(Ordering::SeqCst) {
                log::info!("[WORKER] shutting down during backoff sleep, aborting respawn");
                state.respawn_in_progress.store(false, Ordering::SeqCst);
                return Ok(());
            }
            let now = tokio::time::Instant::now();
            if now >= target {
                break;
            }
            let remaining = target - now;
            tokio::select! {
                _ = tokio::time::sleep(remaining) => {}
                _ = state.shutdown_notify.notified() => {}
            }
        }
        if state.shutting_down.load(Ordering::SeqCst) {
            log::info!("[WORKER] shutting down (pre-spawn re-check), skipping respawn");
            state.respawn_in_progress.store(false, Ordering::SeqCst);
            return Ok(());
        }
        stop_worker_child(state).await;
        match spawn_worker_and_get_port_with_shutdown(app, state.clone(), &state.shutting_down)
            .await
        {
            Ok((port, child, exit_rx)) => {
                // Capture the fresh pid BEFORE the child is moved into the
                // state, so the respawn can relay the NEW bind to the
                // sidecar. Without this the sidecar keeps the dead port
                // after every crash and the worker hop is unreachable
                // until the app restarts. `child.pid()` is already an
                // `Option<u32>`, which is exactly the relay's signature.
                let fresh_pid: Option<u32> = child.pid();
                let mut child_opt = Some(child);
                let old_handle = {
                    let mut guard = mutex_lock(&state.child);
                    if state.shutting_down.load(Ordering::SeqCst) {
                        None
                    } else {
                        let old = guard.take();
                        if let Some(fresh) = child_opt.take() {
                            *guard = Some(fresh);
                        }
                        old
                    }
                };
                if let Some(orphan) = child_opt {
                    if let Err(e) = orphan.kill_tree().await {
                        log::warn!(
                            "[WORKER] post-spawn shutdown kill failed (best-effort): {}",
                            e
                        );
                    }
                    state.respawn_in_progress.store(false, Ordering::SeqCst);
                    return Ok(());
                }
                if let Some(old) = old_handle {
                    if let Err(e) = old.kill_tree().await {
                        log::warn!("[WORKER] racing old child kill failed (best-effort): {}", e);
                    }
                }
                state.set_active_pack_identity(super::spawn::worker::selected_pack_identity());
                state
                    .worker_handshake_complete
                    .store(true, Ordering::SeqCst);
                *state.child_exit_rx.lock().await =
                    exit_rx.map(|rx| spawn_child_event_drain("[WORKER]", rx));
                state.ws_generation.fetch_add(1, Ordering::SeqCst);
                log::info!(
                    "[WORKER] respawn succeeded on attempt {} (port={}){}",
                    attempt + 1,
                    port,
                    format_duration_suffix(started.elapsed())
                );
                // Relay the NEW bind to the sidecar. The initial spawn does
                // this in `spawn.rs::initialize_worker`; without the mirror
                // here the sidecar would keep targeting the dead worker's
                // port after every crash, so the worker hop stays
                // unreachable until the app restarts.
                // NOTE: see docs/code-notes/worker-port-relay.md#host-emit
                super::spawn::worker::relay_worker_started_to_sidecar(app, fresh_pid, port);
                state.respawn_in_progress.store(false, Ordering::SeqCst);
                return Ok(());
            }
            Err(e) => {
                if e == "shutdown" {
                    log::info!(
                        "[WORKER] spawn loop detected shutting_down: exiting respawn cleanly"
                    );
                    state.respawn_in_progress.store(false, Ordering::SeqCst);
                    return Ok(());
                }
                log::warn!("[WORKER] respawn spawn failed: {}", e);
            }
        }
        attempt += 1;
    }
    log::error!(
        "[WORKER] backoff exhausted after {} attempts{}: worker left stopped (sidecar unaffected, no app relaunch)",
        attempts,
        format_duration_suffix(started.elapsed())
    );
    // Persistent, actionable state: reuse the already-localized
    // `worker_crashed` renderer handler instead of inventing a new event.
    let _ = app.emit(
        "python-event",
        serde_json::json!({
            "type": "worker_crashed",
            "data": {"pid": 0, "exit_code": -1, "persistent": true},
        }),
    );
    state.respawn_in_progress.store(false, Ordering::SeqCst);
    Err("worker respawn backoff exhausted".to_string())
}
