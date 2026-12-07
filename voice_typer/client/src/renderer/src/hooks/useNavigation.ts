/**
 * Navigation hook + shared Zustand store (single source of truth so in-page
 * navigate() updates App router). Persists vt_nav_state to localStorage.
 */

import { useEffect } from "react";
import { create } from "zustand";
import { useShallow } from "zustand/react/shallow";
import type { DictionaryTab } from "@/router/routes";
import { isKnownPage, resolvePageAlias } from "@/router/routes";
import type { Page } from "@/types/ipc";

const STORAGE_KEY_NAV = "vt_nav_state";

const MAX_NAV_HISTORY = 50;

// Set by loadNavState() when a restored legacy route carries a tab; the
// nav store seeds its one-shot tab intent from it. Not persisted.
let pendingTabOnLoad: DictionaryTab | null = null;

interface NavState {
	page: Page;
	history: Page[];
	index: number;
}

function defaultNavState(): NavState {
	return { page: "home", history: ["home"], index: 0 };
}

function loadNavState(): NavState {
	try {
		const raw = localStorage.getItem(STORAGE_KEY_NAV);
		if (raw) {
			const parsed = JSON.parse(raw) as {
				page?: unknown;
				history?: unknown;
				index?: unknown;
			};
			if (
				isKnownPage(parsed.page) &&
				Array.isArray(parsed.history) &&
				parsed.history.length > 0 &&
				parsed.history.every(isKnownPage) &&
				typeof parsed.index === "number" &&
				parsed.index >= 0 &&
				parsed.index < parsed.history.length
			) {
				// Privacy (C-BG-1): never restore a cold start onto the
				if (parsed.page === "microphone") {
					return defaultNavState();
				}
				// A saved legacy route (old Settings section, old
				// collection page, About) resolves to its current home on
				// restore, so a deep link from an older build lands on
				// real content instead of a dead end.
				const resolved = resolvePageAlias(parsed.page);
				const history = (parsed.history as Page[]).map(
					(oldPage) => resolvePageAlias(oldPage).page,
				);
				if (resolved.dictionaryTab) {
					pendingTabOnLoad = resolved.dictionaryTab;
				}
				return {
					page: resolved.page,
					history,
					index: parsed.index,
				};
			}
		}
	} catch (e) {
		console.warn(
			"[renderer:useNavigation] loadNavState failed, using default:",
			e,
		);
	}
	return defaultNavState();
}

function saveNavState(state: NavState): void {
	try {
		localStorage.setItem(STORAGE_KEY_NAV, JSON.stringify(state));
	} catch (e) {
		console.warn("[renderer:useNavigation] saveNavState failed:", e);
	}
}

/**
 * Optional navigation parameters for {@link NavStore.navigate}.
 *
 */
export interface NavigateOptions {
	/**
	 * The Config consent-field name (e.g. ``"voice_biometric_consent"``)
	 * to deep-link to in Settings, highlighting that row in the Privacy &
	 * Consent section page (``settingsPrivacy``).
	 *
	 * The consent deep-link is only CONSUMED there (see
	 * ``useSettingsDeepLinks``), so callers must route to
	 * ``settingsPrivacy``, not the ``"settings"`` hub. The backend
	 * ``navigate`` event applies the same remap in ``useNavigateEvent``.
	 */
	consentField?: string;
	/**
	 * Cross-page Settings search deep-link target. Carries an
	 * optional row hint (e.g. the matched label string) so the
	 */
	settingsScrollTarget?: { rowHint?: string };
	/**
	 * Which half of the merged Dictionary & Snippets page to show. Set by
	 * legacy `templates`/`vocabulary` routes and by in-app links; consumed
	 * once by the page (like the consent deep-link).
	 */
	dictionaryTab?: DictionaryTab;
}

interface NavStore extends NavState {
	navigate: (page: Page, opts?: NavigateOptions) => void;
	replace: (page: Page, opts?: NavigateOptions) => void;
	goBack: () => void;
	goForward: () => void;
	/**
	 * Page-local back/forward traps (the onboarding wizard registers
	 * while mounted: back steps the wizard instead of exiting to the
	 * previous page, forward is swallowed — the wizard has no redo).
	 * Return true when handled. NOT persisted.
	 */
	backInterceptor: (() => boolean) | null;
	forwardInterceptor: (() => boolean) | null;
	setBackInterceptor: (fn: (() => boolean) | null) => void;
	setForwardInterceptor: (fn: (() => boolean) | null) => void;
	clearBackInterceptor: (fn: () => boolean) => void;
	clearForwardInterceptor: (fn: () => boolean) => void;
	/**
	 * Transient consent deep-link target (see {@link NavigateOptions}).
	 * NOT persisted to localStorage (it's a one-shot navigation intent,
	 */
	pendingConsentField: string | null;
	/**
	 * Transient cross-page Settings search deep-link target (see
	 * {@link NavigateOptions.settingsScrollTarget}). NOT persisted.
	 */
	pendingSettingsScrollTarget: { rowHint?: string } | null;
	/** One-shot tab target for the merged Dictionary & Snippets page. */
	pendingDictionaryTab: DictionaryTab | null;
	/**
	 * Read-and-clear the pending consent deep-link target. Returns the
	 * field (or ``null``) and resets it to ``null`` so a stale target
	 */
	consumeConsentField: () => string | null;
	/**
	 * Read-and-clear the pending Settings search deep-link target.
	 * Mirrors {@link consumeConsentField}, one-shot consumption.
	 */
	consumeSettingsScrollTarget: () => { rowHint?: string } | null;
	/** Read-and-clear the one-shot Dictionary & Snippets tab target. */
	consumeDictionaryTab: () => DictionaryTab | null;
}

const useNavStore = create<NavStore>()((set, get) => {
	/**
	 * Apply a new nav state + persist it to localStorage.
	 */
	const apply = (next: NavState): void => {
		set(next);
		saveNavState(next);
	};

	return {
		...loadNavState(),
		pendingConsentField: null,
		pendingSettingsScrollTarget: null,
		pendingDictionaryTab: pendingTabOnLoad,
		backInterceptor: null,
		forwardInterceptor: null,
		setBackInterceptor: (fn) => set({ backInterceptor: fn }),
		setForwardInterceptor: (fn) => set({ forwardInterceptor: fn }),
		clearBackInterceptor: (fn) => {
			if (get().backInterceptor === fn) set({ backInterceptor: null });
		},
		clearForwardInterceptor: (fn) => {
			if (get().forwardInterceptor === fn) set({ forwardInterceptor: null });
		},
		navigate: (page, opts) => {
			const { page: current, history, index } = get();
			const resolved = resolvePageAlias(page);
			const destination = resolved.page;
			const tab = opts?.dictionaryTab ?? resolved.dictionaryTab;
			if (opts?.consentField) {
				set({ pendingConsentField: opts.consentField });
			}
			if (opts?.settingsScrollTarget) {
				set({ pendingSettingsScrollTarget: opts.settingsScrollTarget });
			}
			if (tab) {
				set({ pendingDictionaryTab: tab });
			}
			if (destination === current) return;

			let nextHistory = [...history.slice(0, index + 1), destination];
			let nextIndex = index + 1;

			if (nextHistory.length > MAX_NAV_HISTORY) {
				const overflow = nextHistory.length - MAX_NAV_HISTORY;
				nextHistory = nextHistory.slice(overflow);
				nextIndex = Math.max(0, nextIndex - overflow);
			}

			apply({ page: destination, history: nextHistory, index: nextIndex });
		},
		/**
		 * pushing a new entry onto the stack. Mirrors
		 * route guards that should NOT appear in the back/forward
		 */
		replace: (page, opts) => {
			const { page: current, history, index } = get();
			const resolved = resolvePageAlias(page);
			const tab = opts?.dictionaryTab ?? resolved.dictionaryTab;
			if (tab) set({ pendingDictionaryTab: tab });
			if (resolved.page === current) return;
			const nextHistory = [...history];
			nextHistory[index] = resolved.page;
			apply({ page: resolved.page, history: nextHistory, index });
		},
		goBack: () => {
			if (get().backInterceptor?.()) return;
			const { history, index } = get();
			if (index <= 0) return;
			const target = history[index - 1];
			if (target === undefined) return;
			apply({ page: target, history, index: index - 1 });
		},
		goForward: () => {
			if (get().forwardInterceptor?.()) return;
			const { history, index } = get();
			if (index >= history.length - 1) return;
			const target = history[index + 1];
			if (target === undefined) return;
			apply({ page: target, history, index: index + 1 });
		},
		consumeConsentField: () => {
			const field = get().pendingConsentField;
			if (field) {
				set({ pendingConsentField: null });
			}
			return field;
		},
		consumeSettingsScrollTarget: () => {
			const target = get().pendingSettingsScrollTarget;
			if (target) {
				set({ pendingSettingsScrollTarget: null });
			}
			return target;
		},
		consumeDictionaryTab: () => {
			const tab = get().pendingDictionaryTab;
			if (tab) set({ pendingDictionaryTab: null });
			return tab;
		},
	};
});

/**
 * Test seam, re-read localStorage into the shared store.
 *
 */
export function _resetNavigationForTest(): void {
	useNavStore.setState({
		...loadNavState(),
		pendingConsentField: null,
		pendingSettingsScrollTarget: null,
		pendingDictionaryTab: pendingTabOnLoad,
		backInterceptor: null,
		forwardInterceptor: null,
	});
	documentListenersInstalled = false;
}

/**
 * Register page-local back/forward traps (see NavStore interceptors).
 * Returns an unregister that only clears its own registrations, so a
 * stale cleanup never evicts a newer page's trap.
 */
export function registerNavInterceptors(traps: {
	back?: () => boolean;
	forward?: () => boolean;
}): () => void {
	const s = useNavStore.getState();
	if (traps.back) s.setBackInterceptor(traps.back);
	if (traps.forward) s.setForwardInterceptor(traps.forward);
	return () => {
		const cur = useNavStore.getState();
		if (traps.back) cur.clearBackInterceptor(traps.back);
		if (traps.forward) cur.clearForwardInterceptor(traps.forward);
	};
}

let documentListenersInstalled = false;

function ensureDocumentListeners(): void {
	if (documentListenersInstalled) return;
	if (typeof document === "undefined") return;
	documentListenersInstalled = true;

	const mouseHandler = (e: MouseEvent) => {
		if (e.button === 3) {
			e.preventDefault();
			useNavStore.getState().goBack();
		} else if (e.button === 4) {
			e.preventDefault();
			useNavStore.getState().goForward();
		}
	};
	const keyHandler = (e: KeyboardEvent) => {
		if (!e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
		if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;

		const target = e.target as HTMLElement | null;
		const tag = target?.tagName?.toLowerCase() ?? "";
		const typing =
			tag === "input" ||
			tag === "textarea" ||
			tag === "select" ||
			target?.isContentEditable === true;
		if (typing) return;

		e.preventDefault();
		if (e.key === "ArrowLeft") {
			useNavStore.getState().goBack();
		} else {
			useNavStore.getState().goForward();
		}
	};

	document.addEventListener("mouseup", mouseHandler);
	document.addEventListener("keydown", keyHandler);
	// Note: we deliberately do NOT register a cleanup that removes
}

/**
 * Navigation hook: subscribes to the shared navigation store (current
 * and wires mouse forward/back buttons (X1/X2) + Alt+Arrow to act like
 */
export function useNavigation() {
	const currentPage = useNavStore((s) => s.page);
	const history = useNavStore((s) => s.history);
	const index = useNavStore((s) => s.index);
	// Transient consent deep-link target, consumed by the Settings
	const pendingConsentField = useNavStore((s) => s.pendingConsentField);
	const pendingSettingsScrollTarget = useNavStore(
		(s) => s.pendingSettingsScrollTarget,
	);
	const pendingDictionaryTab = useNavStore((s) => s.pendingDictionaryTab);
	const {
		navigate,
		replace,
		goBack,
		goForward,
		consumeConsentField,
		consumeSettingsScrollTarget,
		consumeDictionaryTab,
	} = useNavStore(
		useShallow((s) => ({
			navigate: s.navigate,
			replace: s.replace,
			goBack: s.goBack,
			goForward: s.goForward,
			consumeConsentField: s.consumeConsentField,
			consumeSettingsScrollTarget: s.consumeSettingsScrollTarget,
			consumeDictionaryTab: s.consumeDictionaryTab,
		})),
	);

	useEffect(() => {
		ensureDocumentListeners();
	}, []);

	return {
		currentPage,
		navigate,
		replace,
		goBack,
		goForward,
		canGoBack: index > 0,
		canGoForward: index < history.length - 1,
		pendingConsentField,
		consumeConsentField,
		pendingSettingsScrollTarget,
		consumeSettingsScrollTarget,
		pendingDictionaryTab,
		consumeDictionaryTab,
	};
}
