// In-memory-only Home assistant preview state (DEV panel driven).
// No localStorage / persistence: app restart always returns to defaults.
import { useSyncExternalStore } from "react";

export type PlatformPreview = "actual" | "macos";
export type TrafficLightsMode = "native" | "muted";
export type AssistantPreviewState =
	| "idle"
	| "listening"
	| "processing"
	| "speaking";
export type HistoryLayoutPreview = "default" | "h1" | "h2" | "h3" | "h4" | "h5";
export type HistorySubtitleUnit = "chars" | "words";

export interface HomeExplorations {
	showAssistant: boolean;
	trafficLights: TrafficLightsMode;
	platform: PlatformPreview;
	assistantPreview: AssistantPreviewState;
	panelVisible: boolean;
	historyLayout: HistoryLayoutPreview;
	subtitleUnit: HistorySubtitleUnit;
}

export const EXPLORATION_DEFAULTS: HomeExplorations = {
	showAssistant: false,
	trafficLights: "native",
	platform: "actual",
	assistantPreview: "idle",
	panelVisible: false,
	historyLayout: "default",
	subtitleUnit: "chars",
};

/** Flips when live assistant ships. */
export const ASSISTANT_UI_ENABLED = false;

/** Placeholder assistant hotkey (preview only, no backend binding). */
export const ASSISTANT_HOTKEY_LABEL = "Alt + Space";

let state: HomeExplorations = { ...EXPLORATION_DEFAULTS };
const listeners = new Set<() => void>();

function emit() {
	for (const listener of listeners) listener();
}

export function getHomeExplorations(): HomeExplorations {
	return state;
}

export function subscribeHomeExplorations(listener: () => void): () => void {
	listeners.add(listener);
	return () => {
		listeners.delete(listener);
	};
}

export function setHomeExplorations(patch: Partial<HomeExplorations>): void {
	state = { ...state, ...patch };
	emit();
}

/** Assistant click cycles preview Idle <-> Listening only (never audio). */
export function cycleAssistantPreview(): void {
	setHomeExplorations({
		assistantPreview:
			state.assistantPreview === "listening" ? "idle" : "listening",
	});
}

export function resetHomeExplorations(): void {
	state = { ...EXPLORATION_DEFAULTS };
	emit();
}

/** History section only: restores header layout + subtitle unit to defaults. */
export function resetHistoryExplorations(): void {
	setHomeExplorations({
		historyLayout: EXPLORATION_DEFAULTS.historyLayout,
		subtitleUnit: EXPLORATION_DEFAULTS.subtitleUnit,
	});
}

export function useHomeExplorations(): HomeExplorations {
	return useSyncExternalStore(
		subscribeHomeExplorations,
		getHomeExplorations,
		getHomeExplorations,
	);
}
