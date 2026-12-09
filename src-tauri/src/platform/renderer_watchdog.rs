use std::sync::Mutex;
use std::time::{Duration, Instant};

pub(crate) const HEARTBEAT_INTERVAL_SECS: u64 = 10;

pub(crate) const STALL_THRESHOLD_SECS: u64 = 30;

/// A stale gap beyond this (10x the stall threshold) is treated as a
/// suspend/resume or a long freeze that already recovered: the stall
/// clock is rebased instead of reporting a stall. Still silent after
/// the rebase reports normally one threshold later.
pub(crate) const LONG_GAP_REBASE_SECS: u64 = STALL_THRESHOLD_SECS * 10;

/// How often the watchdog evaluates the heartbeat.
const WATCHDOG_TICK_SECS: u64 = 5;

/// Latest observed renderer state, updated by the `renderer_heartbeat`
/// command and read by the watchdog task.
#[derive(Debug, Default)]
pub(crate) struct HeartbeatState {
    /// Newest heartbeat timestamp, `None` until the renderer's first beat.
    last: Mutex<Option<Instant>>,
    /// Whether the current stall episode has already been logged (one
    /// ERROR per episode, cleared when heartbeats resume).
    stalled: Mutex<bool>,
    /// True while the OS reports the machine suspended (power
    /// monitor): the watchdog skips evaluation entirely.
    suspended: Mutex<bool>,
}

impl HeartbeatState {
    pub(crate) fn new() -> Self {
        Self::default()
    }

    /// Record a heartbeat from the renderer.
    pub(crate) fn record(&self) {
        *crate::state::lock(&self.last) = Some(Instant::now());
    }

    /// Snapshot of (last heartbeat, already-stalled flag).
    fn snapshot(&self) -> (Option<Instant>, bool) {
        (
            *crate::state::lock(&self.last),
            *crate::state::lock(&self.stalled),
        )
    }

    fn mark_stalled(&self) {
        *crate::state::lock(&self.stalled) = true;
    }

    fn clear_stalled(&self) -> bool {
        let mut flag = crate::state::lock(&self.stalled);
        let was = *flag;
        *flag = false;
        was
    }

    pub(crate) fn set_suspended(&self, suspended: bool) {
        *crate::state::lock(&self.suspended) = suspended;
    }

    pub(crate) fn is_suspended(&self) -> bool {
        *crate::state::lock(&self.suspended)
    }

    /// Reduce a long-gap heartbeat timestamp to now (suspend/freeze
    /// recovery): the pre-sleep age must not read as a fresh stall.
    fn rebase_clock(&self) {
        *crate::state::lock(&self.last) = Some(Instant::now());
    }

    /// OS resume: monotonic time kept counting through suspend, so
    /// restart the stall clock from now and clear any episode state.
    /// A state with no heartbeat yet stays untouched (the first beat
    /// establishes the clock normally).
    pub(crate) fn rebase_on_resume(&self) {
        if crate::state::lock(&self.last).is_some() {
            self.rebase_clock();
        }
        *crate::state::lock(&self.stalled) = false;
        self.set_suspended(false);
    }
}

/// What the watchdog should do on one tick. Pure so the policy is
/// unit-testable without a Tauri runtime or real timers.
#[derive(Debug, PartialEq, Eq)]
pub(crate) enum WatchdogAction {
    /// Nothing observable: no heartbeat yet, window not eligible, or the
    /// heartbeat is fresh.
    Idle,
    /// The window is visible/un-minimized and the heartbeat is stale:
    /// log the stall (once per episode).
    ReportStall {
        /// Seconds since the last heartbeat (for the log line).
        stale_secs: u64,
    },
    /// Heartbeats resumed after a reported stall: log the recovery.
    ReportRecovery,
    /// The silence is far past any plausible stall (suspend/freeze
    /// recovery): rebase the stall clock, log a warning, and report
    /// only if the silence continues past a fresh threshold.
    RebaseGap {
        /// Seconds since the last heartbeat (for the log line).
        stale_secs: u64,
    },
}

pub(crate) fn watchdog_decision(
    last: Option<Instant>,
    already_stalled: bool,
    eligible: bool,
    now: Instant,
    threshold: Duration,
) -> WatchdogAction {
    let Some(last) = last else {
        // No beat since host start (the window may still be booting, or
        // the renderer never installed the heartbeat): nothing to judge.
        return WatchdogAction::Idle;
    };
    let stale = now.duration_since(last);
    if !eligible {
        return WatchdogAction::Idle;
    }
    if stale > threshold {
        if already_stalled {
            WatchdogAction::Idle
        } else if stale.as_secs() > LONG_GAP_REBASE_SECS {
            WatchdogAction::RebaseGap {
                stale_secs: stale.as_secs(),
            }
        } else {
            WatchdogAction::ReportStall {
                stale_secs: stale.as_secs(),
            }
        }
    } else if already_stalled {
        WatchdogAction::ReportRecovery
    } else {
        WatchdogAction::Idle
    }
}

pub(crate) fn spawn_watchdog(app: &tauri::AppHandle) {
    use tauri::Manager;

    let state = app
        .state::<std::sync::Arc<HeartbeatState>>()
        .inner()
        .clone();
    let app = app.clone();
    tauri::async_runtime::spawn(async move {
        let threshold = Duration::from_secs(STALL_THRESHOLD_SECS);
        loop {
            tokio::time::sleep(Duration::from_secs(WATCHDOG_TICK_SECS)).await;
            // Eligibility: main window exists, is visible, not minimized.
            let eligible = match app.get_webview_window("main") {
                Some(window) => {
                    let visible = window.is_visible().unwrap_or(false);
                    let minimized = window.is_minimized().unwrap_or(false);
                    visible && !minimized && !state.is_suspended()
                }
                None => false,
            };
            let (last, stalled) = state.snapshot();
            match watchdog_decision(last, stalled, eligible, Instant::now(), threshold) {
                WatchdogAction::Idle => {}
                WatchdogAction::ReportStall { stale_secs } => {
                    state.mark_stalled();
                    log::error!(
                        "[RENDERER-WATCHDOG] webview unresponsive: no heartbeat for {}s \
                         while the main window is visible (interval={}s, threshold={}s) \
                         -- stalled renderer / GPU failure, UI may be blank or frozen",
                        stale_secs,
                        HEARTBEAT_INTERVAL_SECS,
                        STALL_THRESHOLD_SECS
                    );
                }
                WatchdogAction::ReportRecovery => {
                    state.clear_stalled();
                    log::info!("[RENDERER-WATCHDOG] webview heartbeats resumed");
                }
                WatchdogAction::RebaseGap { stale_secs } => {
                    state.rebase_clock();
                    log::warn!(
                        "[RENDERER-WATCHDOG] long heartbeat gap {}s (threshold={}s) \
                         -- likely suspend/resume or a recovered freeze; stall clock \
                         rebased, will report if heartbeats stay silent",
                        stale_secs,
                        STALL_THRESHOLD_SECS
                    );
                }
            }
        }
    });
}

// Sibling test module (C-TEST-5: no inline `#[cfg(test)] mod tests` in
// production source).
#[cfg(test)]
#[path = "renderer_watchdog_tests.rs"]
mod renderer_watchdog_tests;
