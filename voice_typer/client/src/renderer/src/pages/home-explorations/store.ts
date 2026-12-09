// In-memory-only Home exploration state (DEV panel driven).
// No localStorage / persistence: app restart always returns to Default,
// which must stay pixel-identical to the shipped Home.
import { useSyncExternalStore } from "react";

export type HeroVariant = "default" | "v1" | "v2" | "v3" | "v4" | "v5";
export type CardsMode = "default" | "joined";
export type AssistantVisual =
	| "ring-color"
	| "ring-mono"
	| "mascot-clover"
	| "mascot-flower"
	| "mascot-ghost"
	| "mascot-square";
export type PlatformPreview = "actual" | "macos";
export type AssistantPreviewState =
	| "idle"
	| "listening"
	| "processing"
	| "speaking";

export interface HomeExplorations {
	hero: HeroVariant;
	cards: CardsMode;
	assistantVisual: AssistantVisual;
	platform: PlatformPreview;
	assistantPreview: AssistantPreviewState;
	panelVisible: boolean;
}

export const EXPLORATION_DEFAULTS: HomeExplorations = {
	hero: "default",
	cards: "default",
	assistantVisual: "ring-color",
	platform: "actual",
	assistantPreview: "idle",
	panelVisible: false,
};

/** Placeholder assistant hotkey (exploration only, no backend binding). */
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

export function useHomeExplorations(): HomeExplorations {
	return useSyncExternalStore(
		subscribeHomeExplorations,
		getHomeExplorations,
		getHomeExplorations,
	);
}
