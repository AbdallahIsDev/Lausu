// Zustand store for the degradation-toast cooldown timestamps
// (``llm_polish_failed`` / ``asr_backend_disabled`` / the backend-load,
// mic-permission, tray-fallback, cloud-fallback and paste-deferred
// toasts).
// Same pattern + rationale as ``lastResortToastStore.ts``: cooldown
// timestamps live at module scope in a SEPARATE file so Vite HMR of the
// hook modules does NOT reset them, editing a toast hook while the app
// runs must not clear the cooldown and immediately re-nag the user.
// Scope is deliberately small (a few timestamps); the cooldown
// arithmetic stays in the hooks, this store owns the state. Event
// handlers read/write via ``useDegradationToastStore.getState()`` —
// never subscribe a component to it; nothing renders from it.

import { create } from "zustand";

interface DegradationToastState {
	llmPolishFailedAt: number | null;
	asrBackendDisabledAt: Record<string, number>;
	asrBackendLoadFailedAt: number | null;
	micPermissionRevokedAt: number | null;
	trayFallbackShownAt: number | null;
	cloudFallbackUsedAt: number | null;
	pasteDeferredAt: number | null;
	lastAnyToastShownAt: number | null;
	setLlmPolishFailedAt: (timestamp: number) => void;
	setAsrBackendDisabledAt: (backend: string, timestamp: number) => void;
	setAsrBackendLoadFailedAt: (timestamp: number) => void;
	setMicPermissionRevokedAt: (timestamp: number) => void;
	setTrayFallbackShownAt: (timestamp: number) => void;
	setCloudFallbackUsedAt: (timestamp: number) => void;
	setPasteDeferredAt: (timestamp: number) => void;
	setLastAnyToastShownAt: (timestamp: number) => void;
	/** Test seam, reset every field. */
	resetForTest: () => void;
}

export const useDegradationToastStore = create<DegradationToastState>(
	(set) => ({
		llmPolishFailedAt: null,
		asrBackendDisabledAt: {},
		asrBackendLoadFailedAt: null,
		micPermissionRevokedAt: null,
		trayFallbackShownAt: null,
		cloudFallbackUsedAt: null,
		pasteDeferredAt: null,
		lastAnyToastShownAt: null,
		setLlmPolishFailedAt: (timestamp) => set({ llmPolishFailedAt: timestamp }),
		setAsrBackendDisabledAt: (backend, timestamp) =>
			set((state) => ({
				asrBackendDisabledAt: {
					...state.asrBackendDisabledAt,
					[backend]: timestamp,
				},
			})),
		setAsrBackendLoadFailedAt: (timestamp) =>
			set({ asrBackendLoadFailedAt: timestamp }),
		setMicPermissionRevokedAt: (timestamp) =>
			set({ micPermissionRevokedAt: timestamp }),
		setTrayFallbackShownAt: (timestamp) =>
			set({ trayFallbackShownAt: timestamp }),
		setCloudFallbackUsedAt: (timestamp) =>
			set({ cloudFallbackUsedAt: timestamp }),
		setPasteDeferredAt: (timestamp) => set({ pasteDeferredAt: timestamp }),
		setLastAnyToastShownAt: (timestamp) =>
			set({ lastAnyToastShownAt: timestamp }),
		resetForTest: () =>
			set({
				llmPolishFailedAt: null,
				asrBackendDisabledAt: {},
				asrBackendLoadFailedAt: null,
				micPermissionRevokedAt: null,
				trayFallbackShownAt: null,
				cloudFallbackUsedAt: null,
				pasteDeferredAt: null,
				lastAnyToastShownAt: null,
			}),
	}),
);

/**
 * Shared cooldown claim for the degradation toasts: false while cooling
 * down (nothing stamped); otherwise stamps this toast's slot plus the
 * global last-shown marker and returns true. With `dedupeMs`, the global
 * marker is ALSO checked first (either window blocks, neither stamps).
 * `now` is caller-read so multi-check hooks share one clock read.
 */
export function claimDegradationSlot(
	select: (s: DegradationToastState) => number | null | undefined,
	stamp: (s: DegradationToastState, ts: number) => void,
	cooldownMs: number,
	now: number,
	dedupeMs?: number,
): boolean {
	const store = useDegradationToastStore.getState();
	const last = select(store);
	if (last != null && now - last < cooldownMs) return false;
	if (dedupeMs !== undefined) {
		const lastShown = store.lastAnyToastShownAt;
		if (lastShown !== null && now - lastShown < dedupeMs) return false;
	}
	stamp(store, now);
	store.setLastAnyToastShownAt(now);
	return true;
}
