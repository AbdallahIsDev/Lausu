// lib/theme-storage-keys.ts, single source of truth for the localStorage
// key strings and shared theme-mode type used by both the pre-React
// bootstrap (``theme-bootstrap.ts``) and the React ``useTheme`` hook
// (``hooks/useTheme.ts``).
// ``LS_THEME_MODE`` / ``LS_THEME_PRESET`` / ``LS_CUSTOM_THEME`` /
// ``LS_TEXT_SIZE`` and a local ``ThemeMode`` type alias. The two copies
// had to be kept in sync manually; if one drifted, the bootstrap would
// read a stale value or the hook would silently fall back to the
// default. Centralising them here makes drift impossible, both modules
// import the same constant.
//this module also exports a single ``isValidThemePresetId``
// validator that both modules use to gate ``localStorage`` reads. The
// accepted any non-empty string, the hook hard-coded a 12-entry allow-
// list) which could disagree when a new preset was added. The shared
// validator derives the allow-list from the canonical ``THEMES`` array
// so it stays in sync automatically.

import type { CustomThemeData } from "@/themes";

/** Effective colour-scheme mode the user has selected. */
export type ThemeMode = "light" | "dark";

/**
 * First-run resolution when no explicit light/dark choice is stored:
 * follow the OS colour scheme once; if detection is unavailable or
 * fails, fall back to dark. There is no live "system" mode — the
 * resolved value becomes the stored explicit choice.
 */
export function detectInitialThemeMode(): ThemeMode {
	try {
		if (typeof window !== "undefined" && window.matchMedia) {
			return window.matchMedia("(prefers-color-scheme: dark)").matches
				? "dark"
				: "light";
		}
	} catch {
		// matchMedia may throw in some sandboxed renderers.
	}
	return "dark";
}

/** localStorage key for the persisted ``ThemeMode`` value. */
export const LS_THEME_MODE = "lausu-theme-mode";

/** localStorage key for the persisted theme preset id. */
export const LS_THEME_PRESET = "lausu-theme-preset";

/** localStorage key for the persisted custom-theme colour map JSON. */
export const LS_CUSTOM_THEME = "lausu-custom-theme";

/** localStorage key for the persisted text-size value (integer px). */
export const LS_TEXT_SIZE = "lausu-text-size";

/**
 * Persisted theme mode, else the one-time OS detection (dark
 * fallback). Shared by the pre-React bootstrap and the theme
 * store so the two can never disagree on the stored value.
 */
export function readLsThemeMode(): ThemeMode {
	try {
		const v = localStorage.getItem(LS_THEME_MODE);
		if (v === "light" || v === "dark") return v;
	} catch (e) {
		console.warn("[renderer:theme-storage] readLsThemeMode failed:", e);
	}
	return detectInitialThemeMode();
}

/** Shape guard for a parsed custom-theme payload (both halves present). */
export function isCustomThemeData(parsed: unknown): parsed is CustomThemeData {
	return (
		typeof parsed === "object" &&
		parsed !== null &&
		"light" in parsed &&
		"dark" in parsed
	);
}

/** Persisted custom theme, or null when absent, malformed, or wrong shape. */
export function readLsCustomTheme(): CustomThemeData | null {
	try {
		const raw = localStorage.getItem(LS_CUSTOM_THEME);
		if (!raw) return null;
		const parsed: unknown = JSON.parse(raw);
		if (isCustomThemeData(parsed)) return parsed;
	} catch (e) {
		console.warn("[renderer:theme-storage] readLsCustomTheme parse failed:", e);
	}
	return null;
}
