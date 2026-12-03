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

    pub(crate) fn commit(&mut self, plan: TrayApplyPlan) {
        self.applied = plan.applied;
    }
}
