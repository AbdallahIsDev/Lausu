//! Apply `tray_state` payloads once, latest-wins.
//!
//! Python emits a full icon+tooltip payload every elapsed-second tick, but
//! the icon does not change during a recording. `Shell_NotifyIconW` marshals
//! onto the main thread and can time out (os error 1460); one detached
//! blocking task per tick turns one shell stall into a backlog of stale
//! updates and a warning burst. A single worker drains only the newest
//! pending payload and skips fields that already match what was applied.

use super::TrayStatePayload;

#[derive(Debug, Default, Clone, PartialEq, Eq)]
pub(crate) struct TrayApplyState {
    pub(crate) icon: Option<String>,
    pub(crate) tooltip: Option<String>,
}

#[derive(Debug, Default, Clone, PartialEq, Eq)]
pub(crate) struct TrayApplyPlan {
    pub(crate) set_icon: Option<String>,
    pub(crate) set_tooltip: Option<String>,
    pub(crate) applied: TrayApplyState,
}

/// Windows `Shell_NotifyIconW(NIM_MODIFY)` fails while Explorer is being
/// restarted (the tray icon was just removed and is re-added on
/// `TaskbarCreated`). Retry a SHORT, bounded number of times on the existing
/// blocking worker: Python dedups an identical state, so without a retry the
/// icon stays stale until the next state change (2026-12-04 16:35:18).
pub(crate) const APPLY_ATTEMPTS: usize = 3;
pub(crate) const RETRY_DELAY_MS: u64 = 600;

/// Apply only the fields the caller has not marked as already successful.
/// Returns `(icon_ok, tooltip_ok, errors)`; `errors` are raw shell messages,
/// collected so the caller logs ONCE instead of once per retry.
pub(crate) fn apply_plan_with_retry<F, G, S>(
    plan: &TrayApplyPlan,
    mut set_icon: F,
    mut set_tooltip: G,
    mut sleep: S,
) -> (bool, bool, Vec<String>)
where
    F: FnMut(&str) -> Result<(), String>,
    G: FnMut(&str) -> Result<(), String>,
    S: FnMut(),
{
    let mut icon_ok = plan.set_icon.is_none();
    let mut tooltip_ok = plan.set_tooltip.is_none();
    let mut errors = Vec::new();
    for attempt in 1..=APPLY_ATTEMPTS {
        if !icon_ok {
            if let Some(name) = &plan.set_icon {
                match set_icon(name) {
                    Ok(()) => icon_ok = true,
                    Err(e) => errors.push(e),
                }
            }
        }
        if !tooltip_ok {
            if let Some(tip) = &plan.set_tooltip {
                match set_tooltip(tip) {
                    Ok(()) => tooltip_ok = true,
                    Err(e) => errors.push(e),
                }
            }
        }
        if icon_ok && tooltip_ok {
            break;
        }
        if attempt < APPLY_ATTEMPTS {
            sleep();
        }
    }
    (icon_ok, tooltip_ok, errors)
}

pub(crate) fn plan_tray_apply(
    applied: &TrayApplyState,
    payload: &TrayStatePayload,
) -> TrayApplyPlan {
    let set_icon = payload
        .icon
        .clone()
        .filter(|name| applied.icon.as_deref() != Some(name.as_str()));
    let set_tooltip = payload
        .tooltip
        .clone()
        .filter(|tip| applied.tooltip.as_deref() != Some(tip.as_str()));
    TrayApplyPlan {
        applied: TrayApplyState {
            icon: set_icon.clone().or_else(|| applied.icon.clone()),
            tooltip: set_tooltip.clone().or_else(|| applied.tooltip.clone()),
        },
        set_icon,
        set_tooltip,
    }
}

/// Single-flight queue. `enqueue` returns true only when a new worker must
/// start; every other event just replaces the pending payload.
#[derive(Debug, Default)]
pub(crate) struct TrayApplyRuntime {
    pending: Option<TrayStatePayload>,
    worker_active: bool,
    applied: TrayApplyState,
}

impl TrayApplyRuntime {
    pub(crate) fn enqueue(&mut self, payload: TrayStatePayload) -> bool {
        let start_worker = !self.worker_active;
        self.pending = Some(payload);
        self.worker_active = true;
        start_worker
    }

    pub(crate) fn take_pending(&mut self) -> Option<TrayStatePayload> {
        self.pending.take()
    }

    pub(crate) fn release_worker(&mut self) {
        self.worker_active = false;
    }

    pub(crate) fn plan(&self, payload: &TrayStatePayload) -> TrayApplyPlan {
        plan_tray_apply(&self.applied, payload)
    }

    /// Remember ONLY what the OS actually applied. A failed `set_icon` must
    /// stay "not applied" so the next payload can retry it; committing a
    /// failed plan made the planner skip the same icon forever.
    pub(crate) fn commit(&mut self, plan: &TrayApplyPlan, icon_ok: bool, tooltip_ok: bool) {
        if icon_ok {
            if let Some(icon) = &plan.set_icon {
                self.applied.icon = Some(icon.clone());
            }
        }
        if tooltip_ok {
            if let Some(tooltip) = &plan.set_tooltip {
                self.applied.tooltip = Some(tooltip.clone());
            }
        }
    }
}
