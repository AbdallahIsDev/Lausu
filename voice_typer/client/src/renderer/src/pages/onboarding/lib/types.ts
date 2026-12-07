// step components, the wizard hook, and the permissions-probe hook can all
// reference the same contracts without duplicating definitions.

export interface StepInfo {
	step: number;
	total_steps: number;
	step_name: string;
}

export interface ModelOption {
	name: string;
	display_name?: string;
	size: string;
	/** Registry byte count in MB, when the backend supplies it. The
	 *  renderer never curates sizes; the catalogue value wins. */
	download_size_mb?: number;
	speed: string;
	description: string;
	//VRAM requirement (in GB) and language coverage, so the
	// Model step can surface per-option badges (e.g. "~1 GB VRAM" /
	// "EN" / "Multilingual") to help users compare options. Both
	// fields are optional, older backends don't return them.
	vram_gb?: number;
	languages?: string[] | null;
	// The `asr_backend` this entry activates (`ModelMetadata.backend` in
	// the backend registry, mirrored on the curated `MODEL_OPTIONS`).
	// Optional so an older backend that omits it still type-checks; the
	// wizard falls back to "whisper" for those entries.
	backend?: string;
	// Single recommended entry for the onboarding Model step
	// (`MODEL_OPTIONS` carries `recommended: true` on exactly one
	// entry). Optional so older backends / test mocks without the
	// flag still type-check; the wizard shows the legacy full
	// accordion when no entry is flagged.
	recommended?: boolean;
}

// `PermissionsResult` (and its `instructions` shape) is consolidated
// into the CANONICAL type at `@/types/ipc/permissions`, the
// backend emits `title_key`/`steps_keys` i18n keys plus optional
// literal `title`/`steps` for older backends, and the canonical type
// now declares all of them. Do NOT re-declare a divergent copy here;
// import from `@/types/ipc` instead.

export type PermissionsTestState =
	| { kind: "idle" }
	| { kind: "listening" }
	| { kind: "success" }
	| { kind: "failure" };
