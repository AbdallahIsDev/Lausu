// mixing layout, data-fetching, business logic, and 4 inline
// sub-components + 1 inline hook. It is now a thin composition root
// that imports the extracted pieces from `./home/`:
//   - `./home/lib/constants.ts`   , cache keys, timing constants, STATUS_COLORS
//   - `./home/lib/status.ts`      , statusLabelFor, statusKeyFor
//   - `./home/lib/cache.ts`       , loadCachedRecent/Stats, persistRecent/Stats
//   - `./home/hooks/useFirstRecordingCelebration.ts`, first-run celebration
//   - `./home/hooks/useForceCancel.ts`, "Force cancel" state machine
//       (status_change transitions + reveal delay + store sync + cancel IPC)
//   - `./home/hooks/useDownloadProgressEvent.ts`, download-progress bar
//   - `./home/hooks/useDictationToggle.ts`, consent-gated dictation toggle
//   - `./home/components/MicToggleButton.tsx`        , mic toggle button
//   - `./home/components/RecordingStatusPill.tsx`    , status pill
// Status is kept minimal: the coloured status pill + a live MM:SS
// timer live in the title-bar center (HomeStatusIndicator, Home page
// only), and a single dynamic line below the mic button swaps between
// the default hotkey hint and red error text
// (e.g. "No model selected") based on the current state. Pack
// progress never renders here, it is a toast (usePackUpdateToast).
// The `export default function Home` signature is unchanged so App.tsx
// routing and existing tests (Home.test.tsx, pages-improvements.test.tsx
// changes.
// Wiring note: the `usePythonEvent` subscriptions stay in this
// composition root (the source-guard regression tests grep Home.tsx for
// them), except `download_progress` (owned by
// useDownloadProgressEvent), whose subscription lives inside its hook.
// contract: `debouncedRefreshFromEvent` is declared via
// `useCallback` and passed to BOTH the `transcription_final` and
// `history_changed` `usePythonEvent` subscriptions (single callback
// identity). The regression test greps Home.tsx source for this pattern, so
// it stays here in the composition root rather than moving into a hook.

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Skeleton } from "skullet/react";
import { RefreshShareActions } from "@/components/common/RefreshShareActions";
import ActivityList from "@/components/dashboard/ActivityList";
import StatCards from "@/components/dashboard/StatCards";
import { StatsShareImage } from "@/components/dashboard/StatsShareImage";
import { MeasuredSkeleton } from "@/components/feedback/MeasuredSkeleton";
import { skeletonLoadingLabel } from "@/components/feedback/skeletons";
import { HotkeyChips } from "@/components/hotkey/HotkeyChips";
import { formatHotkey } from "@/components/hotkey/hotkey-utils";
import { useLastUpdated } from "@/hooks/useLastUpdated";
import { useLatestRef } from "@/hooks/useLatestRef";
import { useNavigation } from "@/hooks/useNavigation";
import { usePython, usePythonEvent } from "@/hooks/usePython";
import {
	canShareStats,
	computeShareStats,
	useStatsShare,
} from "@/hooks/useStatsShare";
import { t } from "@/i18n/i18n";
import { useThemePalette } from "@/lib/theme-palette";
import { isNoModelSelected } from "@/lib/utils/models";
import { useHistoryTextFetcher } from "@/pages/history/hooks/useHistoryTextFetcher";
import { HOTKEY_DEFAULT } from "@/pages/onboarding/lib/constants";
import { useAppStore } from "@/stores/appStore";
import type { LausuConfig } from "@/types/config";
import type { HistoryRecord, TodayStats } from "@/types/ipc";
import { MicToggleButton } from "./home/components/MicToggleButton";
import { useDictationToggle } from "./home/hooks/useDictationToggle";
import { useDownloadProgressEvent } from "./home/hooks/useDownloadProgressEvent";
import { useFirstRecordingCelebration } from "./home/hooks/useFirstRecordingCelebration";
import { useForceCancel } from "./home/hooks/useForceCancel";
import {
	loadCachedRecent,
	loadCachedStats,
	persistRecent,
	persistStats,
} from "./home/lib/cache";
import { SAMPLE_HOME_RECENT, SAMPLE_TODAY_STATS } from "./home/lib/sample";
import { ExplorationLayout } from "./home-explorations/ExplorationLayout";
import { useHomeExplorations } from "./home-explorations/store";

export default function Home() {
	// Subscribe to the store directly instead of receiving
	// recordingState / lastError as props from App.tsx.
	const recordingState = useAppStore((s) => s.recordingState);
	const lastError = useAppStore((s) => s.lastError);
	//obtain `navigate` directly from the navigation hook
	// instead of receiving it as an `onNavigate` prop from App.tsx.
	const { navigate } = useNavigation();
	const { call } = usePython();
	// Same modal, same data as the History page: without these the
	// viewer only has the truncated list text and the
	// Final/Original/Compare control never renders.
	const { handleFetchFullText, handleFetchFullRecord } =
		useHistoryTextFetcher(call);

	// Ref mirrors of `call` / `markUpdated` so the mount-load effect
	// keeps `[]` deps. Both are useCallback-stable in production, but
	// test mocks return FRESH functions per render, depending on them
	// re-fires the initial load (get_config/get_today_stats/get_history
	// → setState → re-render → new call → loop → worker OOM). Same
	// pattern as useVocabulary.ts.
	const callRef = useLatestRef(call);
	const celebrateFirstRecording = useFirstRecordingCelebration(call);

	// Hotkey chip derives from the shared app-store config: hydrated
	// once at connect, kept fresh by every config_changed push and by
	// Settings saves (mergeConfig), so revisiting Home paints the real
	// hotkey first frame — no per-visit get_config, no chip flash.
	// DEV exploration state (in-memory; Default = shipped Home below).
	const explorations = useHomeExplorations();
	const joinedCards = explorations.cards === "joined";
	const storeHotkey = useAppStore((s) => s.config?.hotkey);
	const hotkey = formatHotkey(storeHotkey ?? HOTKEY_DEFAULT);
	// The live MM:SS recording timer renders in the title bar
	// (HomeStatusIndicator + RecordingTimer), ticking from the backend
	// recording start — no per-second state in this tree.
	const isRecording = recordingState === "recording";
	// `let _cachedRecent` / `let _cachedStats` mutable bindings).
	const cachedRecentRef = useRef<HistoryRecord[]>([]);
	const cachedStatsRef = useRef<TodayStats | null>(null);
	const [stats, setStats] = useState<TodayStats | null>(() =>
		loadCachedStats(cachedStatsRef),
	);
	const [recent, setRecent] = useState<HistoryRecord[]>(() =>
		loadCachedRecent(cachedRecentRef),
	);
	// Only show a loading spinner when we have NO cached data to render.
	// Derived from the two state values above: re-invoking the loaders here
	// would re-read localStorage on an empty cache (the refs stay empty).
	const [initialLoading, setInitialLoading] = useState(
		() => stats === null && recent.length === 0,
	);
	// Seed from the shared store when it already holds a full snapshot
	// (the same completeness test useConnection uses: `model_size`
	// is present in a full get_config, never in a partial push), so a
	// revisit renders config-derived surfaces instantly.
	const [cfg, setCfg] = useState<LausuConfig | null>(() => {
		const c = useAppStore.getState().config;
		return c && c.model_size !== undefined ? (c as LausuConfig) : null;
	});

	// ── Extracted event-concern hooks (./home/hooks/) ──
	// root: the download-progress bar, the ephemeral last-
	// transcription preview (text + quality + auto-clear timer +
	// card actions), the force-cancel state machine, and the
	// consent-gated dictation toggle. `useDictationToggle` needs
	// `cfg` (the gate reads `voice_biometric_consent`), so the
	// wiring sits after the config state above.
	const downloadPct = useDownloadProgressEvent(recordingState);
	const forceCancel = useForceCancel(call);
	const { handleToggle, toggling } = useDictationToggle(call, cfg);
	const { agoLabel, markUpdated } = useLastUpdated();
	// Ref mirror of `markUpdated` (declared above via useLastUpdated) so
	// the mount-load effect keeps `[]` deps, see the callRef comment.
	const markUpdatedRef = useRef(markUpdated);
	useEffect(() => {
		markUpdatedRef.current = markUpdated;
	}, [markUpdated]);
	const [refreshing, setRefreshing] = useState(false);

	// Pack progress is NOT rendered here: local whisper / Parakeet
	// transcription degrades silently to "silent download starts,
	// toast, then works" when the pack isn't ready (§4.9), surfaced
	// by the App-level usePackUpdateToast. Cloud transcription
	// (Groq/OpenAI/Deepgram) never needs the pack (§4.9: "works,
	// cloud never needs the pack").
	const {
		imageRef,
		downloadImage,
		saveImageAs,
		copyImageToClipboard,
		revealInFolder,
	} = useStatsShare();
	// Live theme palette for the share image, re-reads when the theme
	// changes so the exported PNG always matches the active preset.
	const themePalette = useThemePalette();

	// Track mount state so async callbacks that
	// outlive the component (notably `handleManualRefresh` below, which is
	// a useCallback and therefore cannot use the local-`cancelled`-plus-
	// cleanup-return pattern that the mount-time load effect above uses)
	// can short-circuit their setState calls after unmount. `useRef` avoids
	// the extra render a `useState` flip would cause.
	const mountedRef = useRef(true);
	useEffect(() => {
		mountedRef.current = true;
		return () => {
			mountedRef.current = false;
		};
	}, []);

	//timer ref declared BEFORE the usePythonEvent handlers
	// that use it (avoids temporal-dead-zone errors).
	const refreshTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

	// stale-data flag. Set to `true` when a `transcription_final`
	// or `history_changed` event arrives while the window is hidden
	// (document.visibilityState !== "visible"). The visibilitychange
	// listener below checks this flag on focus and triggers a single
	// debounced refresh, so background events don't fire 2 IPC calls
	// each (get_history + get_today_stats) while the user isn't looking
	// at the page. The next focus collapses the backlog into ONE fetch.
	const staleRef = useRef(false);

	// Shared refresh routine, used by both `transcription_final` and
	// `history_changed` handlers (refresh consolidation).
	// declared via `useCallback` and passed to BOTH usePythonEvent
	// subscriptions below so they share a single callback identity (the
	// test greps Home.tsx for this declaration).
	// biome-ignore lint/correctness/useExhaustiveDependencies: callRef is a useLatestRef mirror: reading .current in a stale closure is the hook's documented contract, .current must NOT become a dep
	const debouncedRefreshFromEvent = useCallback(():
		| (() => void)
		| undefined => {
		// skip the IPC round-trips when the window is hidden.
		// The visibilitychange listener below will trigger a single
		// refresh when the user returns to the page.
		if (
			typeof document !== "undefined" &&
			document.visibilityState !== "visible"
		) {
			staleRef.current = true;
			return undefined;
		}
		if (refreshTimer.current) clearTimeout(refreshTimer.current);
		refreshTimer.current = setTimeout(async () => {
			try {
				// Read the freshest bridge via the callRef mirror above —
				// keeps this callback's identity STABLE ([] deps) so the
				// visibilitychange effect below (deps
				// [debouncedRefreshFromEvent]) doesn't re-attach its
				// listener on every render under unstable test mocks.
				const [newRecent, newStats] = await Promise.all([
					callRef.current<HistoryRecord[]>("get_history", { limit: 5 }),
					callRef.current<TodayStats>("get_today_stats"),
				]);
				if (newRecent) {
					persistRecent(cachedRecentRef, newRecent);
					setRecent(newRecent);
				}
				if (newStats) {
					persistStats(cachedStatsRef, newStats);
					setStats(newStats);
				}
			} catch (e) {
				// Silently ignore, next manual load picks up fresh data.
				console.warn(
					"[renderer:Home] event refresh (get_history/get_today_stats) failed:",
					e,
				);
			}
		}, 500);
		return undefined;
	}, []);

	// refresh on focus when stale. When the window regains
	// visibility AND a stale flag was set by a background event, fire
	// a single debounced refresh. This collapses the "triple
	// subscription per dictation" pattern (Home + History + Dashboard
	// all subscribed to transcription_final) into at most ONE active
	// refresh, only the page the user is actually looking at refreshes.
	useEffect(() => {
		const onVisibility = () => {
			if (document.visibilityState === "visible" && staleRef.current) {
				staleRef.current = false;
				debouncedRefreshFromEvent();
			}
		};
		document.addEventListener("visibilitychange", onVisibility);
		return () => {
			document.removeEventListener("visibilitychange", onVisibility);
		};
	}, [debouncedRefreshFromEvent]);

	// ── Initial data load (config + today stats + recent history) ──
	// Parallelized, the three IPC calls are independent, so running
	// them concurrently cuts initial-load wall time from 3 sequential
	// round-trips (~15-150ms) to one (~5-50ms). Each call updates its
	// own state as soon as it settles (so e.g. `cfg`/`hotkey` aren't
	// blocked on a slow `get_history`), and `Promise.allSettled` is
	// mirroring the parallel-fetch pattern in `handleManualRefresh`.
	// biome-ignore lint/correctness/useExhaustiveDependencies: callRef is a useLatestRef mirror: reading .current in a stale closure is the hook's documented contract, .current must NOT become a dep
	useEffect(() => {
		let cancelled = false;
		// Config comes from the shared store when it already holds a
		// full snapshot (revisit: no request at all); only an
		// incomplete store triggers the hydration fetch, whose result
		// also freshens the store for every other surface.
		const snapshot = useAppStore.getState().config;
		const cfgSettled = (
			snapshot && snapshot.model_size !== undefined
				? Promise.resolve(snapshot)
				: callRef.current<LausuConfig>("get_config")
		)
			.then((cfg) => {
				if (cancelled) return;
				setCfg(cfg as LausuConfig);
				useAppStore.getState().setConfig(cfg as LausuConfig);
			})
			.catch((e) =>
				console.warn("[renderer:Home] initial get_config failed:", e),
			);
		const statsSettled = callRef
			.current<TodayStats>("get_today_stats")
			.then((s) => {
				if (cancelled) return;
				if (s) {
					persistStats(cachedStatsRef, s);
					setStats(s);
				}
			})
			.catch((e) =>
				console.warn("[renderer:Home] initial get_today_stats failed:", e),
			);
		const historySettled = callRef
			.current<HistoryRecord[]>("get_history", {
				limit: 4,
			})
			.then((h) => {
				if (cancelled) return;
				const recs = h ?? [];
				persistRecent(cachedRecentRef, recs);
				setRecent(recs);
			})
			.catch((e) =>
				console.warn("[renderer:Home] initial get_history failed:", e),
			);
		Promise.allSettled([cfgSettled, statsSettled, historySettled]).then(() => {
			if (cancelled) return;
			setInitialLoading(false);
			markUpdatedRef.current();
		});
		return () => {
			cancelled = true;
		};
	}, []);

	// F4: manual refresh handler for the LastUpdatedIndicator button.
	const handleManualRefresh = useCallback(async () => {
		setRefreshing(true);
		try {
			const [cfgTry, sTry, hTry] = await Promise.allSettled([
				call<LausuConfig>("get_config"),
				call<TodayStats>("get_today_stats"),
				call<HistoryRecord[]>("get_history", { limit: 5 }),
			]);
			// Guard against setState-after-unmount.
			if (!mountedRef.current) return;
			if (cfgTry.status === "fulfilled") {
				setCfg(cfgTry.value);
				useAppStore.getState().setConfig(cfgTry.value);
			}
			if (sTry.status === "fulfilled" && sTry.value) {
				persistStats(cachedStatsRef, sTry.value);
				setStats(sTry.value);
			}
			if (hTry.status === "fulfilled") {
				const recs = hTry.value ?? [];
				persistRecent(cachedRecentRef, recs);
				setRecent(recs);
			}
			markUpdated();
		} finally {
			if (mountedRef.current) setRefreshing(false);
		}
	}, [call, markUpdated]);

	// status_change listener, delegates to the force-cancel state
	// machine (tracks entry into "transcribing" so the "Force cancel"
	// affordance can reveal after FORCE_CANCEL_DELAY_MS). The hotkey
	// is NOT re-fetched here, see the `config_changed` handler
	// below: `status_change` fires on every recording → transcribing
	// → idle transition, so a per-event `get_config` round-trip
	// would be wasted work.
	usePythonEvent("status_change", (data): (() => void) | undefined => {
		forceCancel.applyStatusChange(data);
		return undefined;
	});

	// config_changed listener: the push payload is the applied partial
	// config. The app-level handler (themeSync) already merges it into
	// the shared store — which is where the hotkey chip above reads —
	// so here we only mirror the same partial into the local ``cfg``
	// snapshot, keeping the GDPR ``voice_biometric_consent`` gate in
	// ``handleToggle`` fresh (consent granted in Settings must unblock
	// dictation immediately even if Home stays mounted). A payload-less
	// push falls back to the previous full refetch.
	usePythonEvent(
		"config_changed",
		(data: Record<string, unknown> | undefined): (() => void) | undefined => {
			if (data && Object.keys(data).length > 0) {
				const partial = data as Partial<LausuConfig>;
				useAppStore.getState().mergeConfig(partial);
				setCfg((prev) => (prev ? { ...prev, ...partial } : prev));
				return undefined;
			}
			let cancelled = false;
			const reloadCfg = async () => {
				try {
					const cfg = await call<LausuConfig>("get_config");
					if (cancelled) return;
					setCfg(cfg);
					useAppStore.getState().setConfig(cfg);
				} catch (e) {
					console.warn(
						"[renderer:Home] config_changed reloadCfg get_config failed:",
						e,
					);
				}
			};
			reloadCfg();
			return () => {
				cancelled = true;
			};
		},
	);

	// transcription_final: celebrate the first accepted transcription
	// here (non-empty text only); the data refresh half stays below so
	// the shared `debouncedRefreshFromEvent` identity contract is
	// preserved (the source-guard tests grep this root for it).
	usePythonEvent("transcription_final", (data): (() => void) | undefined => {
		if (typeof data?.text === "string" && data.text.trim()) {
			celebrateFirstRecording();
		}
		debouncedRefreshFromEvent();
		return undefined;
	});

	usePythonEvent("history_changed", debouncedRefreshFromEvent);

	// Clean up the pending refresh timer on unmount.
	useEffect(() => {
		return () => {
			if (refreshTimer.current) clearTimeout(refreshTimer.current);
		};
	}, []);

	const shareActions = {
		downloadImage,
		saveImageAs,
		copyImageToClipboard,
		revealInFolder,
	};

	// Stable callback for ActivityList's `onViewAll` so the
	// memo'd ActivityList (default export, React.memo) doesn't
	// `onViewAll={() => navigate("history")}` allocated a fresh
	// closure per render, defeating ActivityList's memo.
	const handleViewAllHistory = useCallback(() => {
		navigate("history");
	}, [navigate]);

	// Memoise the ShareStats object so its identity is stable
	// across unrelated re-renders (e.g. recordingState transitions,
	// hotkey changes). Without this, every Home re-render produced
	// a fresh `computeShareStats(...)` return value, defeating the
	// React.memo wrapper on StatsShareImage. Keyed on `stats`, the
	// only input `computeShareStats` reads (Home shares today).
	const shareImageStats = useMemo(
		() => (stats && cfg ? computeShareStats(stats) : null),
		[stats, cfg],
	);

	// Inline status text shown in the dynamic status line below the mic
	// button. The mic button is disabled during `transcribing` and
	// `loading`, so without an inline hint the user has no visual
	// explanation for why the button is unresponsive. The hint also
	// doubles as the `disabledReason` passed to MicToggleButton so
	// screen readers announce the same explanation on focus.
	// - `transcribing` → "Transcribing… please wait"
	// - `loading` + download percentage arriving → the progressbar
	//   below takes over (inline hint suppressed to avoid duplication).
	// - `loading` + no download percentage → "Loading model…": the
	//   model is loading from disk, NOT downloading (a download always
	//   pushes `download_progress`, which would have set `downloadPct`).
	let inlineStatus: string | null = null;
	if (recordingState === "transcribing") {
		inlineStatus = t("home.transcribingHint");
	} else if (recordingState === "loading" && downloadPct === null) {
		inlineStatus = t("home.loadingModel");
	}
	const micDisabled =
		toggling ||
		recordingState === "loading" ||
		recordingState === "transcribing";
	// `toggling` is a short in-flight click guard with no visual state;
	// only `loading` / `transcribing` need a textual reason.
	const micDisabledReason = micDisabled && !toggling ? inlineStatus : undefined;

	// Single dynamic status line under the mic button, ONE element that
	// swaps its content (and color) based on the current state:
	//   1. No model selected (neither a local model nor a cloud provider
	//      chosen as the backend) → red "No model selected…" error.
	//   2. Recording error with a message → red error text.
	//   3. Transcribing / loading model → the inline status hint.
	//   4. Otherwise → "Press <hotkey> or click to dictate".
	// Pack progress is deliberately NOT a branch here, it is a toast
	// (usePackUpdateToast), so a background download never pushes
	// this line around.
	// The check is `isNoModelSelected`, NOT `cfg.model_size === ""`: an
	// active CLOUD model leaves `model_size` untouched, so the raw check
	// told cloud users their model was missing while dictation worked.
	const noModelSelected = isNoModelSelected(cfg);
	let hint:
		| { variant: "error"; text: string }
		| { variant: "status"; text: string }
		| null = null;
	if (noModelSelected) {
		hint = { variant: "error", text: t("home.noModelSelectedHint") };
	} else if (recordingState === "error" && lastError) {
		hint = { variant: "error", text: lastError };
	} else if (inlineStatus) {
		hint = { variant: "status", text: inlineStatus };
	}

	// PILL/DESCRIPTION INVARIANT: the title-bar pill (HomeStatusIndicator,
	// via the shared `homeStatusKey`) and this description line MUST be
	// derived from the same underlying state pair (`recordingState` +
	// `lastError`, hydrated atomically by `applyStatusWithReason` in
	// useConnection.ts) — see `homeStatusKey` in ./home/lib/status.ts.

	const heroDefaultNode = (
		<>
			<MicToggleButton
				isRecording={isRecording}
				disabled={micDisabled}
				onClick={handleToggle}
				label={isRecording ? t("home.stopDictation") : t("home.startDictation")}
				disabledReason={micDisabledReason ?? undefined}
				error={recordingState === "error" && !!lastError}
			/>

			{/* Single dynamic status line under the mic button, see the
	                                `hint` computation above for the state → content mapping.
	                                This is Home's ONE status live region: the title-bar pill is a
	                                plain <div> (no implicit `status` role) and the recording
	                                timer is role="timer" with explicit aria-live="off", so a
	                                state change announces exactly once here, no double
	                                announcements. Coarse transitions ("Recording started." /
	                                "Ready." / …) are additionally covered by App.tsx's sr-only
	                                region (app-level, visible on every page). Errors switch to
	                                `role="alert"` so they're announced as alerts. */}
			<output
				aria-live="polite"
				role={hint?.variant === "error" ? "alert" : undefined}
				className={`flex items-center gap-2 text-xs-plus animate-fade-in ${
					hint?.variant === "error"
						? "text-destructive"
						: "text-muted-foreground"
				}`}
			>
				{hint ? (
					noModelSelected && hint.variant === "error" ? (
						<button
							type="button"
							onClick={() => navigate("models")}
							className="inline-flex items-center gap-1 text-destructive underline decoration-destructive/50 underline-offset-4 transition-colors hover:decoration-destructive cursor-pointer"
						>
							{hint.text}
						</button>
					) : (
						hint.text
					)
				) : (
					<>
						<span>{t("home.press")}</span>
						<HotkeyChips keys={hotkey} />
						<span>{t("home.pressOrClick")}</span>
					</>
				)}
			</output>
		</>
	);
	const statsNode = (
		<>
			{/* Measured wrap: the stats header + cards render from the sample
				while stats is null. Share stays mounted (disabled) via
				C-CACHE-6 since it must never unmount with the data. */}
			{(stats || initialLoading) && (
				<MeasuredSkeleton
					className="w-full"
					stackClassName="gap-3"
					data={stats}
					sample={SAMPLE_TODAY_STATS}
					id="home-stats"
					label={skeletonLoadingLabel()}
				>
					{(d) => {
						const statsContent = (
							<>
								<div className="flex items-end justify-between ps-4 py-1.5 pe-2">
									<span className="text-xs font-medium text-foreground pb-1">
										{t("home.todayStats")}
									</span>
									{/* One control, two actions: the shared component owns
									    the group surface + radius and both actions. */}
									<RefreshShareActions
										compact
										agoLabel={agoLabel}
										onRefresh={handleManualRefresh}
										refreshing={refreshing}
										actions={shareActions}
										stats={shareImageStats}
										palette={themePalette}
										shareDisabled={
											!cfg ||
											!canShareStats({
												todayCount: d.count,
												totalCount: recent.length > 0 ? 1 : 0,
											})
										}
									/>
								</div>
								<StatCards stats={d} />
							</>
						);
						if (joinedCards) {
							return <div className="flex flex-col gap-0">{statsContent}</div>;
						}
						return (
							<div
								data-testid="home-stats-grouped-joined"
								className="overflow-hidden rounded-lg bg-border/10 p-0 dark:bg-border/5"
							>
								<div className="flex flex-col gap-0">{statsContent}</div>
							</div>
						);
					}}
				</MeasuredSkeleton>
			)}
		</>
	);
	const recentNode = (
		<>
			{/* Measured wrap: null only while the first load is in flight with
				nothing cached, so a loaded-but-empty list still shows its
				empty state instead of a skeleton. */}
			<Skeleton
				className="w-full"
				data={initialLoading && recent.length === 0 ? null : recent}
				sample={SAMPLE_HOME_RECENT}
				id="home-recent"
				label={skeletonLoadingLabel()}
			>
				{(d) => {
					const activityList = (
						<ActivityList
							flush
							items={d}
							lineClamp={2}
							title={t("home.recentActivity")}
							showViewAll
							onViewAll={handleViewAllHistory}
							onFetchFullText={handleFetchFullText}
							onFetchFullRecord={handleFetchFullRecord}
						/>
					);
					if (joinedCards) {
						return <div className="flex flex-col">{activityList}</div>;
					}
					return (
						<div
							data-testid="home-recent-grouped-joined"
							className="overflow-hidden rounded-lg bg-border/10 p-0 dark:bg-border/5"
						>
							<div className="flex flex-col">{activityList}</div>
						</div>
					);
				}}
			</Skeleton>
		</>
	);

	return (
		<div className="mx-auto flex min-h-full w-full max-w-4xl flex-col items-center justify-center gap-4 px-16 py-4">
			{downloadPct !== null && (
				<div
					className="h-0.5 w-32 rounded-full bg-surface-subtle"
					role="progressbar"
					aria-valuemin={0}
					aria-valuemax={100}
					aria-valuenow={Math.round(downloadPct)}
					aria-label={t("home.downloadingModel")}
				>
					<div
						style={{ width: `${downloadPct}%` }}
						className="h-0.5 rounded-full bg-warning"
					/>
				</div>
			)}

			{forceCancel.showForceCancel && recordingState === "transcribing" && (
				<button
					type="button"
					onClick={forceCancel.handleForceCancel}
					className="rounded-lg text-xs text-warning hover:text-warning/80 hover:underline transition-colors focus-visible:ring-1 focus-visible:ring-ring focus-visible:outline-none"
					aria-label={t("home.forceCancelHint")}
				>
					{t("home.forceCancelHint")}
				</button>
			)}

			<ExplorationLayout
				heroDefault={heroDefaultNode}
				statsNode={statsNode}
				recentNode={recentNode}
				dictation={{
					isRecording,
					disabled: micDisabled,
					onClick: handleToggle,
					label: isRecording
						? t("home.stopDictation")
						: t("home.startDictation"),
					disabledReason: micDisabledReason ?? undefined,
					error: recordingState === "error" && !!lastError,
				}}
				hotkey={hotkey}
				hint={hint}
				noModelSelected={noModelSelected}
				onOpenModels={() => navigate("models")}
				pressText={t("home.press")}
				orClickText={t("home.pressOrClick")}
			/>

			{/* Capture target portaled to <body> off-screen: no ancestor
			    stacking context can ever paint it on screen. */}
			{createPortal(
				<div
					ref={imageRef}
					aria-hidden
					style={{
						position: "fixed",
						top: 0,
						left: -10000,
						pointerEvents: "none",
					}}
				>
					{shareImageStats && (
						<StatsShareImage stats={shareImageStats} palette={themePalette} />
					)}
				</div>,
				document.body,
			)}
		</div>
	);
}
