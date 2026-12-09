import { lazy, Suspense, useCallback, useEffect, useState } from "react";
import { A11yLiveRegions } from "@/components/common/A11yLiveRegions";
import ConsentGateDialog from "@/components/consent/ConsentGateDialog";
import { ErrorBoundary } from "@/components/feedback/ErrorBoundary";
import { HelpOverlay } from "@/components/help/HelpOverlay";
import { configHotkeyLabels } from "@/components/hotkey/hotkey-utils";
import { ConnectionStatusScreen } from "@/components/layout/ConnectionStatusScreen";
import { Sidebar } from "@/components/layout/Sidebar";
import { TitleBar } from "@/components/layout/TitleBar";
import { AppSkulletProvider } from "@/components/skullet/AppSkulletProvider";
import { Toaster } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { useAsrBackendDisabledToast } from "@/hooks/useAsrBackendDisabledToast";
import { useAsrBackendLoadToast } from "@/hooks/useAsrBackendLoadToast";
import { useCloudFallbackToast } from "@/hooks/useCloudFallbackToast";
import { useConnectingProgress } from "@/hooks/useConnectingProgress";
import { useConnection } from "@/hooks/useConnection";
import { useConnectionToasts } from "@/hooks/useConnectionToasts";
import { useConsentRequiredEvent } from "@/hooks/useConsentRequiredEvent";
import { useCudaInstallToast } from "@/hooks/useCudaInstallToast";
import { useDeveloperModeUnlock } from "@/hooks/useDeveloperModeUnlock";
import { useDeviceLostToast } from "@/hooks/useDeviceLostToast";
import { useDocumentTitle } from "@/hooks/useDocumentTitle";
import { useFilterCollapseToast } from "@/hooks/useFilterCollapseToast";
import { useGlobalKeyboardShortcuts } from "@/hooks/useGlobalKeyboardShortcuts";
import { useHelpOverlayShortcut } from "@/hooks/useHelpOverlayShortcut";
import { useHistoryIntegrityToast } from "@/hooks/useHistoryIntegrityToast";
import { useLastResortUnloadedToast } from "@/hooks/useLastResortUnloadedToast";
import { useLinuxWindowButtons } from "@/hooks/useLinuxWindowButtons";
import { useLlmPolishFailedToast } from "@/hooks/useLlmPolishFailedToast";
import { useMicGuardToast } from "@/hooks/useMicGuardToast";
import { useMicPermissionRevokedToast } from "@/hooks/useMicPermissionRevokedToast";
import { useMicrophoneDisconnectedToast } from "@/hooks/useMicrophoneDisconnectedToast";
import { useModelLanguageUnsupportedToast } from "@/hooks/useModelLanguageUnsupportedToast";
import { useNavigateEvent } from "@/hooks/useNavigateEvent";
import { useNavigation } from "@/hooks/useNavigation";
import { useNetworkOnline } from "@/hooks/useNetworkOnline";
import { useOnboardingComplete } from "@/hooks/useOnboardingComplete";
import { useOnboardingRouteGuard } from "@/hooks/useOnboardingRouteGuard";
import {
	PACK_DETAILS_ROUTE,
	usePackUpdateToast,
} from "@/hooks/usePackUpdateToast";
import { usePasteDeferredToast } from "@/hooks/usePasteDeferredToast";
import { usePasteFailedToast } from "@/hooks/usePasteFailedToast";
import { usePluginsUnlocked } from "@/hooks/usePluginCatalog";
import { usePluginFailureToast } from "@/hooks/usePluginFailureToast";
import { usePython } from "@/hooks/usePython";
import { useRendererHeartbeat } from "@/hooks/useRendererHeartbeat";
import { useRouteChangeFocus } from "@/hooks/useRouteChangeFocus";
import { useSidebarAutoCollapse } from "@/hooks/useSidebarAutoCollapse";
import { useSoundFeedback } from "@/hooks/useSoundFeedback";
import { useTheme } from "@/hooks/useTheme";
import { useTrayFallbackToast } from "@/hooks/useTrayFallbackToast";
import { useWindowMaximized } from "@/hooks/useWindowMaximized";
import { getLocale, isRtlLocale, setLocale, useT } from "@/i18n/i18n";
import { cn } from "@/lib/utils";
import { useHomeExplorations } from "@/pages/home-explorations/store";
import { PageSwitch } from "@/router/PageSwitch";
import { prefetchRouteChunks } from "@/router/prefetch";
import { useAppStore } from "@/stores/appStore";

// DEV-only exploration panel: the lazy branch exists only when
// import.meta.env.DEV is true at build time (production drops it).
const DevDebugPanel = import.meta.env.DEV
	? lazy(() =>
			import("@/components/debug/DebugPanel").then((m) => ({
				default: m.DebugPanel,
			})),
		)
	: null;

import type { WindowBridge } from "@/types/ipc";

export default function App() {
	const t = useT();
	// A child render crash keeps the chrome mounted and adds the same
	// bottom rule status screens use, so the failure reads as a state.
	const [hasError, setHasError] = useState(false);

	useNetworkOnline();

	const {
		currentPage,
		navigate,
		replace,
		goBack,
		goForward,
		canGoBack,
		canGoForward,
	} = useNavigation();

	// Back/forward stay usable on the crash screen: navigating away
	// clears the boundary first so the destination actually mounts.
	const handleGoBack = useCallback(() => {
		if (hasError) setHasError(false);
		goBack();
	}, [goBack, hasError]);
	const handleGoForward = useCallback(() => {
		if (hasError) setHasError(false);
		goForward();
	}, [goForward, hasError]);

	useOnboardingRouteGuard({ currentPage, replace });

	const hotkeyFromConfig = useAppStore((s) => s.config?.hotkey);
	const repasteHotkeyFromConfig = useAppStore((s) => s.config?.repaste_hotkey);

	// C-BG-1: if the window is still hidden after a grace period with
	// Microphone mounted (close-to-tray / hidden autostart), leave for
	// Home so live mic monitoring never runs in the background.
	useEffect(() => {
		if (typeof document === "undefined") return;
		if (currentPage !== "microphone") return;
		if (document.visibilityState === "visible") return;
		let cancelled = false;
		const timer = setTimeout(() => {
			if (
				!cancelled &&
				typeof document !== "undefined" &&
				document.visibilityState !== "visible"
			) {
				replace("home");
			}
		}, 900);
		const onVisible = () => {
			if (document.visibilityState === "visible") {
				cancelled = true;
				clearTimeout(timer);
				document.removeEventListener("visibilitychange", onVisible);
			}
		};
		document.addEventListener("visibilitychange", onVisible);
		return () => {
			cancelled = true;
			clearTimeout(timer);
			document.removeEventListener("visibilitychange", onVisible);
		};
	}, [currentPage, replace]);

	useDocumentTitle({ currentPage, t });

	// Push the restored locale to native dialogs + the Python tray.
	useEffect(() => {
		setLocale(getLocale());
	}, []);

	useEffect(() => {
		prefetchRouteChunks();
	}, []);

	useRouteChangeFocus(currentPage);
	useSoundFeedback();

	const { showHelpOverlay, openHelp, closeHelp } = useHelpOverlayShortcut();
	const { sidebarCollapsed, setSidebarCollapsed } = useSidebarAutoCollapse();
	const { call } = usePython();

	// While the help dialog is open it owns Escape: pause the backend
	// ESC-cancel (same gate hotkey capture uses) so the first Esc closes
	// the dialog only; closing resumes it, so a second Esc cancels an
	// active recording exactly as before.
	useEffect(() => {
		if (!showHelpOverlay) return;
		void window.python?.call({
			type: "set_esc_cancel_paused",
			data: { paused: true },
		});
		return () => {
			void window.python?.call({
				type: "set_esc_cancel_paused",
				data: { paused: false },
			});
		};
	}, [showHelpOverlay]);

	// Hidden owner unlock (Ctrl+Shift+Alt+D x3). Undocumented by design; the
	// Plugins surface stays out of every user's navigation until it is typed.
	useDeveloperModeUnlock(call);
	const pluginsUnlocked = usePluginsUnlocked();

	// A page persisted from a previous session (or a stale in-app route) must
	// not keep the hidden surface reachable once the flag is off. The nav item
	// is hidden separately; this covers the route itself.
	useEffect(() => {
		if (!pluginsUnlocked && currentPage === "plugins") replace("models");
	}, [currentPage, pluginsUnlocked, replace]);

	const {
		themeMode,
		handleThemeChange,
		reloadThemeFromConfig,
		textSize,
		setTextSize,
	} = useTheme(call);
	const { recordingState, connectionStatus, handleRetryConnection } =
		useConnection({ call, currentPage, navigate });

	// Nav only when the backend is usable, not in onboarding, and no
	// render failure is holding the screen (dead controls must vanish).
	const sidebarVisible =
		currentPage !== "onboarding" &&
		connectionStatus === "connected" &&
		!hasError;

	const prevConnectionRef = useConnectionToasts({
		connectionStatus,
		reloadThemeFromConfig,
		t,
	});

	const explorations = useHomeExplorations();

	const bridge =
		typeof window !== "undefined"
			? (window.window_ as WindowBridge)
			: undefined;
	const isMaximized = useWindowMaximized(bridge);

	useGlobalKeyboardShortcuts({
		navigate,
		textSize,
		setTextSize,
		call,
		t,
		setSidebarCollapsed,
	});

	useNavigateEvent({ navigate });
	useRendererHeartbeat();
	usePasteFailedToast(t);
	useDeviceLostToast(t, () => navigate("microphone"));
	useLlmPolishFailedToast(t);
	useAsrBackendDisabledToast(t, () => navigate("models"));
	useAsrBackendLoadToast(t, () => navigate("models"));
	useMicrophoneDisconnectedToast(t, () => navigate("microphone"));
	useMicPermissionRevokedToast(t);
	// Spoken language outside the active model's own language list: the
	// backend refused the start, so the fix is a different model.
	useModelLanguageUnsupportedToast(t, () => navigate("models"));
	usePluginFailureToast(t);
	useTrayFallbackToast(t);
	useCloudFallbackToast(t);
	useHistoryIntegrityToast(t);
	usePasteDeferredToast(t);
	useLastResortUnloadedToast(t, () => navigate("models"));
	// Pack failures point at the card that owns the pack (Settings > Advanced),
	// never at Privacy: "View details" used to land on a page with no pack
	// controls at all (round 12i).
	usePackUpdateToast(t, () => navigate(PACK_DETAILS_ROUTE));
	// GPU switch: the sticky CUDA-install toast plus the automatic respawn
	// and GPU confirmation that follows a finished download.
	useCudaInstallToast(t);
	// Mic guard: sticky [Back to 100%] note when an outside write lowered the
	// OS capture knob and the backend could not put it back itself.
	useMicGuardToast(t);
	// Filter divergence: the chain removed speech and the take was delivered
	// unfiltered. Owner report 2026-11-01.
	useFilterCollapseToast(t, () => navigate("microphone"));
	useConsentRequiredEvent({ call });

	const connectingProgress = useConnectingProgress(connectionStatus);

	const handleToggleSidebar = useCallback(
		() => setSidebarCollapsed((c) => !c),
		[setSidebarCollapsed],
	);

	const handleOnboardingComplete = useOnboardingComplete({
		navigate,
		call,
		reloadThemeFromConfig,
	});

	const { dictationLabel, repasteLabel } = configHotkeyLabels({
		hotkey: hotkeyFromConfig,
		repaste_hotkey: repasteHotkeyFromConfig,
	});

	const linuxWindowButtons = useLinuxWindowButtons();

	// Window radius lives on the native Tauri shell (html.is-maximized);
	// the React shell is a flat full-bleed column.
	return (
		<TooltipProvider delayDuration={200} skipDelayDuration={500}>
			<a
				href="#main-content"
				className="sr-only focus:not-sr-only focus:fixed focus:inset-s-4 focus:top-4 focus:z-100 focus:rounded-lg focus:bg-primary focus:px-4 focus:py-2 focus:text-primary-foreground"
			>
				{t("a11y.skipToMain")}
			</a>
			<div className="flex h-screen flex-col overflow-hidden bg-sidebar font-sans text-foreground">
				<TitleBar
					onToggleSidebar={handleToggleSidebar}
					onGoBack={handleGoBack}
					onGoForward={handleGoForward}
					canGoBack={canGoBack}
					canGoForward={canGoForward}
					isMaximized={isMaximized}
					onOpenHelp={openHelp}
					themeMode={themeMode}
					onThemeChange={handleThemeChange}
					linuxWindowButtons={linuxWindowButtons}
					currentPage={currentPage}
					// The routed page renders only while connected (the main
					// column shows ConnectionStatusScreen otherwise), so its
					// title-bar controls must hide with it. Same condition
					// as sidebarVisible, which owns the identical invariant
					// for the sidebar.
					showPageControls={sidebarVisible}
					// Sidebar-less screens (onboarding + status): the bar
					// gains its bottom rule and sidebar-owned controls
					// (toggle, help) hide with the sidebar.
					sidebarVisible={sidebarVisible}
					sidebarCollapsed={sidebarCollapsed}
					// Status screens keep a visible bar (drag / theme /
					// window buttons) but drop everything else, plus a
					// card-colored bottom rule. Exactly the states where
					// the main column is NOT a page. The crash screen is
					// NOT minimal: back/forward stay (a page exists
					// behind it), sidebar-owned controls still hide via
					// sidebarVisible above.
					minimalChrome={connectionStatus !== "connected"}
					macPreview={import.meta.env.DEV && explorations.platform === "macos"}
					simulatedTrafficLights={explorations.trafficLights}
				/>
				{/* Pinned LTR so the sidebar keeps its physical left edge in
					    every locale; only the main column mirrors with the UI. */}
				<div className="flex min-h-0 flex-1" dir="ltr">
					{sidebarVisible && (
						<Sidebar
							currentPage={currentPage}
							onNavigate={navigate}
							collapsed={sidebarCollapsed}
						/>
					)}

					<div
						className="flex min-w-0 flex-1 flex-col"
						dir={isRtlLocale(getLocale()) ? "rtl" : "ltr"}
					>
						<main
							id="main-content"
							tabIndex={-1}
							// Inset frame only beside the sidebar; full-bleed when
							// chrome is hidden (boot/error cards).
							className={cn(
								"flex-1 overflow-y-auto bg-background focus:outline-none",
								sidebarVisible &&
									"rounded-l-lg border-t border-l border-border/8",
							)}
							style={{ scrollbarGutter: "stable" }}
						>
							<AppSkulletProvider>
								<ErrorBoundary
									onError={() => setHasError(true)}
									onReset={() => setHasError(false)}
								>
									{connectionStatus === "connected" ? (
										<PageSwitch
											page={currentPage}
											navigate={navigate}
											onOnboardingComplete={handleOnboardingComplete}
										/>
									) : (
										<ConnectionStatusScreen
											status={connectionStatus}
											onRetry={handleRetryConnection}
											connectingProgress={connectingProgress}
										/>
									)}
								</ErrorBoundary>
							</AppSkulletProvider>
						</main>
					</div>
				</div>
				<Toaster />
				{import.meta.env.DEV && DevDebugPanel && (
					<Suspense fallback={null}>
						<DevDebugPanel />
					</Suspense>
				)}
				<ConsentGateDialog />
				<HelpOverlay
					open={showHelpOverlay}
					onClose={closeHelp}
					dictationLabel={dictationLabel}
					repasteLabel={repasteLabel}
				/>
				<A11yLiveRegions
					recordingState={recordingState}
					currentPage={currentPage}
					connectionStatus={connectionStatus}
					prevConnectionRef={prevConnectionRef}
				/>
			</div>
		</TooltipProvider>
	);
}
