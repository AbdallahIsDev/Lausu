import { PanelLeftIcon } from "@hugeicons/core-free-icons";
import { HugeiconsIcon } from "@hugeicons/react";
import { memo, useEffect, useState } from "react";
import { IS_LINUX, IS_MAC, IS_WIN } from "@/components/hotkey/hotkey-utils";
import { SHORTCUTS } from "@/components/hotkey/shortcuts";
import { AnalyticsRangeSwitcher } from "@/components/layout/AnalyticsRangeSwitcher";
import { GlobalSearchBar } from "@/components/layout/GlobalSearchBar";
import { HomeStatusIndicator } from "@/components/layout/HomeStatusIndicator";
import { ModelsTabSwitcher } from "@/components/layout/ModelsTabSwitcher";
import {
	nextThemeMode,
	ThemeSwitch,
	themeCycleEntry,
} from "@/components/layout/ThemeSwitch";
import {
	CloseIcon,
	MaximizeIcon,
	MinimizeIcon,
	RestoreIcon,
} from "@/components/layout/titlebar/captionGlyphs";
import { ToolbarClusterTooltip } from "@/components/layout/titlebar/ToolbarClusterTooltip";
import {
	NavChevronButton,
	TitleBarButton,
	ToolbarButton,
} from "@/components/layout/titlebar/titleBarButtons";
import { useT } from "@/i18n/i18n";
import { isTauri } from "@/lib/tauri-bridge/detect";
import { cn } from "@/lib/utils";
import {
	type ResolvedLinuxWindowButtons,
	resolveLinuxWindowButtons,
} from "@/lib/utils/windowButtons";
import type { LausuConfig } from "@/types/config";
import type { Page, WindowBridge } from "@/types/ipc";

// Focus-aware title bar: native OS title bars DIM their whole bar
// while the window is unfocused (the user clicked another app, e.g.
// VS Code, so the window is visible but inactive), and restore it to
// full brightness on refocus. We mirror that using the DOM
// `focus`/`blur` events on `window`, which fire in BOTH runtimes with
// zero IPC / main-process code: the predecessor's Chromium, and the Tauri
// webviews (WebView2 on Windows, WKWebView on macOS, WebKitGTK on
// Linux). The dim is CONTAINER OPACITY (see TitleBarInner), not a
// specific dim color, so it scales whatever colors the active theme
// resolves and cannot break light/dark/custom themes.
function useWindowFocused(): boolean {
	// Start FOCUSED: a window opens focused, and the blur/focus events
	// below are the source of truth from there on. Deliberately NOT
	// synced from `document.hasFocus()` at mount, that call returns
	// false in jsdom and varies across webviews, which would start the
	// glyphs dimmed in tests; the event-driven state is deterministic.
	const [focused, setFocused] = useState(true);
	useEffect(() => {
		if (typeof window === "undefined") return;
		const onFocus = () => setFocused(true);
		const onBlur = () => setFocused(false);
		window.addEventListener("focus", onFocus);
		window.addEventListener("blur", onBlur);
		return () => {
			window.removeEventListener("focus", onFocus);
			window.removeEventListener("blur", onBlur);
		};
	}, []);
	return focused;
}

interface TitleBarProps {
	onToggleSidebar?: () => void;
	onGoBack?: () => void;
	onGoForward?: () => void;
	canGoBack?: boolean;
	canGoForward?: boolean;
	// ``onMaximizedChanged`` subscription as a fallback for when the
	// prop was undefined, duplicating the subscription already living
	// in App.tsx (App.tsx:161-189) which always passes the prop. The
	// duplicate subscription is deleted; App.tsx is the single owner of
	// the maximize-state subscription.
	isMaximized: boolean;
	// overlay was only reachable via the "?" key, invisible to users
	// who never discover that shortcut. Exposing a TitleBar button
	// makes the overlay discoverable for mouse + keyboard users alike.
	onOpenHelp?: () => void;
	// THEME CONTROL LIVES IN THE TITLE BAR (moved out of the sidebar).
	// The icon-only theme button sits in the window-control cluster so
	// it is part of the bar's control language. App.tsx passes the
	// SAME state + change handler the sidebar's ThemeSwitch used, no
	// second theme implementation.
	themeMode: LausuConfig["theme_mode"];
	onThemeChange: (mode: LausuConfig["theme_mode"]) => void;
	/** Linux-only: the resolved window-button layout (side, visibility,
	 *  circle-vs-square shell). App.tsx computes it from the
	 *  `linux_window_buttons` config + the sidecar's
	 *  `linux_window_buttons_system` snapshot via
	 *  `resolveLinuxWindowButtons`. Optional, omitted (undefined)
	 *  falls back to the classic right-side trio, and the prop is
	 *  ignored entirely on Windows/macOS. */
	linuxWindowButtons?: ResolvedLinuxWindowButtons;
	/** Active route, drives the global search bar's per-page
	 *  placeholder + visibility. Optional so existing TitleBar call
	 *  sites (tests, splash) render without the search bar. */
	currentPage?: Page;
	/** Minimal chrome for the connection-status screens (boot /
	 *  restarting / lost backend): the bar stays visible (drag, theme,
	 *  window buttons) but the toolbar group and the middle strip go
	 *  away, and a card-colored bottom rule separates it from the
	 *  status card below. App.tsx sets this whenever the main column
	 *  shows ConnectionStatusScreen instead of a page. Defaults false. */
	minimalChrome?: boolean;
	/** False on every sidebar-less screen (onboarding and the
	 *  connection-status screens): the bar gains the border-b rule
	 *  and sidebar-owned controls (sidebar toggle, help button)
	 *  hide with the sidebar. Back/forward stay — they belong to
	 *  route history, which onboarding still has; status screens
	 *  hide the whole group via minimalChrome instead. App.tsx
	 *  passes its single sidebarVisible flag. Defaults true. */
	sidebarVisible?: boolean;
	/** Per-page middle-strip controls (search, models tabs, analytics
	 *  range) render only while the routed page is actually visible.
	 *  App.tsx sets this false whenever the main column shows the
	 *  connection-status screen instead of the page (boot / restarting
	 *  / lost-backend), so dead controls never linger above an error
	 *  card. Defaults true to preserve existing call sites. */
	showPageControls?: boolean;
	/** Sidebar rail state. The Home status overlay centers over the
	 *  PAGE segment of the bar (right of the sidebar), so it needs the
	 *  rail width: collapsed `w-12`, expanded `w-55`. App owns the
	 *  state; defaults expanded for existing call sites. */
	sidebarCollapsed?: boolean;
	/** DEV-only macOS chrome preview (home explorations): decorative
	 *  traffic-light dots + sidebar/back/forward left, help far right,
	 *  real window controls hidden. Default false = shipped behavior;
	 *  real IS_MAC/IS_LINUX/IS_WIN detection is untouched. */
	macPreview?: boolean;
	/** Simulation-only traffic-light style (macPreview dots): "native"
	 *  = colored at rest, grey while unfocused; "muted" = grey at rest,
	 *  colored on group hover. Ignored outside macPreview; real macOS
	 *  traffic lights are drawn by the OS. Default "native". */
	simulatedTrafficLights?: "native" | "muted";
}

/** Simulated macOS traffic lights (macPreview only, decorative). Colors
 *  are the stock macOS dot colors the preview shipped with; the muted
 *  resting state reuses the app's inactive-dot token
 *  `bg-muted-foreground/40` (PluginCard inactive dot). */
const SIMULATED_TRAFFIC_LIGHTS = [
	{
		key: "red",
		bgClass: "bg-[#ff5f57]",
		hoverBgClass: "group-hover:bg-[#ff5f57]",
		symbol: "×",
	},
	{
		key: "yellow",
		bgClass: "bg-[#febc2e]",
		hoverBgClass: "group-hover:bg-[#febc2e]",
		symbol: "−",
	},
	{
		key: "green",
		bgClass: "bg-[#28c840]",
		hoverBgClass: "group-hover:bg-[#28c840]",
		symbol: "+",
	},
] as const;

/** Stable ids for the toolbar cluster's shared tooltip entries. */
const TOOLBAR_IDS = {
	back: "back",
	forward: "forward",
	sidebar: "sidebar",
	help: "help",
	theme: "theme",
} as const;

function TitleBarInner({
	onToggleSidebar,
	onGoBack,
	onGoForward,
	canGoBack,
	canGoForward,
	isMaximized,
	onOpenHelp,
	themeMode,
	onThemeChange,
	linuxWindowButtons,
	currentPage,
	showPageControls = true,
	minimalChrome = false,
	sidebarVisible = true,
	sidebarCollapsed = false,
	macPreview = false,
	simulatedTrafficLights = "native",
}: TitleBarProps) {
	const t = useT();
	// When the window is unfocused (user clicked another app), the
	// WHOLE title bar dims like native OS title bars (container
	// opacity below).
	const windowFocused = useWindowFocused();
	// Labels for the shared toolbar tooltip. The row renders its own buttons
	// (icons only), so the cluster needs the localized copy up front; the
	// sidebar-owned entries (sidebar, help) drop whenever the sidebar
	// itself is hidden.
	const toolbarEntries = [
		{
			id: TOOLBAR_IDS.back,
			label: t("titleBar.back"),
			keys: SHORTCUTS.navBack.keys,
		},
		{
			id: TOOLBAR_IDS.forward,
			label: t("titleBar.forward"),
			keys: SHORTCUTS.navForward.keys,
		},
		{
			id: TOOLBAR_IDS.sidebar,
			label: t("a11y.toggleSidebar"),
			keys: SHORTCUTS.toggleSidebar.keys,
		},
		{
			id: TOOLBAR_IDS.help,
			label: t("help.openHelp"),
			keys: SHORTCUTS.openHelp.keys,
		},
	].filter(
		(entry) =>
			sidebarVisible || (entry.id !== "sidebar" && entry.id !== "help"),
	);
	// Compact current → next label for the cluster tooltip. The button's
	// aria-label keeps the full sentence for screen readers.
	const themeTooltip = t("theme.switchTitle", {
		mode: t(themeCycleEntry(themeMode).labelKey),
		next: t(themeCycleEntry(nextThemeMode(themeMode)).labelKey),
	});
	const bridge =
		typeof window !== "undefined"
			? (window.window_ as WindowBridge)
			: undefined;

	const handleMinimize = () =>
		bridge
			?.minimize()
			.catch((err) =>
				console.warn(
					"[renderer:TitleBar] window control failed: minimize:",
					err,
				),
			);
	const handleToggleMaximize = () =>
		bridge
			?.toggleMaximize()
			.catch((err) =>
				console.warn(
					"[renderer:TitleBar] window control failed: toggleMaximize:",
					err,
				),
			);
	const handleClose = () =>
		bridge
			?.close()
			.catch((err) =>
				console.warn("[renderer:TitleBar] window control failed: close:", err),
			);

	// ── Linux window-button layout (option: system / custom / KDE) ──
	// Resolved from the config + sidecar snapshot by App.tsx; undefined
	// falls back to the classic right-side trio. Only the IS_LINUX
	// cluster below consumes this, Windows keeps its fixed native
	// convention and macOS has no custom buttons at all.
	const linuxButtons =
		linuxWindowButtons ?? resolveLinuxWindowButtons(undefined, undefined);

	const linuxButtonDefs = [
		{
			key: "minimize",
			show: linuxButtons.showMinimize,
			label: t("titleBar.minimize"),
			onClick: handleMinimize,
			glyph: <MinimizeIcon />,
		},
		{
			key: "maximize",
			show: linuxButtons.showMaximize,
			label: isMaximized ? t("titleBar.restore") : t("titleBar.maximize"),
			onClick: handleToggleMaximize,
			glyph: isMaximized ? <RestoreIcon /> : <MaximizeIcon />,
		},
		{
			key: "close",
			show: linuxButtons.showClose,
			label: t("titleBar.close"),
			onClick: handleClose,
			glyph: <CloseIcon />,
		},
	].filter((button) => button.show);

	const renderLinuxCluster = (side: "left" | "right") => (
		<div
			className={cn(
				// Wrapper carries no-drag too: padding/gaps around the
				// buttons are part of the control, not empty drag area.
				"no-drag flex items-center gap-2",
				// Right side: ms-1 separates from the theme switch and pe-2
				// keeps the close button off the window's right edge.
				// Left side: mirrored insets (the bar is pinned dir="ltr",
				// so these are PHYSICAL sides, see the root's LTR pin).
				side === "right" ? "ms-1 pe-2" : "me-1 ps-2",
			)}
		>
			{linuxButtonDefs.map((button) => (
				<TitleBarButton
					key={button.key}
					onClick={button.onClick}
					ariaLabel={button.label}
					shape={linuxButtons.buttonStyle}
				>
					{button.glyph}
				</TitleBarButton>
			))}
		</div>
	);

	return (
		// biome-ignore lint/a11y/noStaticElementInteractions: the bar is a drag container, not a control; onDoubleClick only swallows dblclick bubbling from interactive descendants so it cannot maximize, empty area untouched.
		<div
			// PHYSICAL-SIDE PINNING: the bar is forced LTR so the window
			// chrome keeps its platform-conventional geometry regardless
			// of the document direction. Under dir=rtl a plain flex row
			// would mirror the whole bar, the macOS traffic-light gutter
			// would flip to the right edge and the Windows/Linux
			// minimize/maximize/close cluster to the left, both wrong:
			// native window controls never move when the UI language is
			// RTL. With dir="ltr" the gutter stays physically left, the
			// control cluster physically right, in every locale. Content
			// inside the buttons is icon-only (no text to mirror); the
			// Back/Forward chevrons are physical too and deliberately opt
			// OUT of mirroring, so they stay fixed like the caption glyphs.
			dir="ltr"
			{...(isTauri() ? { "data-tauri-drag-region": "" } : {})}
			// Double-click on a control must never reach the native
			// drag-region maximize (the "?" button reported exactly
			// that). Interactive targets swallow the dblclick here;
			// empty bar area keeps the native maximize untouched.
			onDoubleClick={(e) => {
				const target = e.target instanceof Element ? e.target : null;
				if (
					target?.closest(
						'button, a, input, textarea, select, [role="button"], [data-no-dblclick-max], .no-drag',
					)
				) {
					e.preventDefault();
					e.stopPropagation();
				}
			}}
			className={cn(
				"drag-region relative flex w-full shrink-0 items-center select-none h-9 transition-opacity duration-150",
				// Sidebar-less screens (status screens, onboarding): a
				// card-colored bottom rule (C-DESIGN-2 8% default)
				// separates the bar from the content below, same border
				// the cards themselves wear.
				(minimalChrome || !sidebarVisible) && "border-b border-border/8",
				// Native OS title bars dim the WHOLE bar while the window
				// is unfocused, every element (sidebar toggle, back,
				// forward, help, and all three window controls) tones
				// down together. Opacity is THE theme-agnostic dim: it
				// scales whatever colors the active theme resolves
				// (light/dark/custom), so the pure-white glyph pins and
				// hover colors stay intact underneath and nothing can
				// "break" under a custom theme.
				!windowFocused && "opacity-60",
			)}
		>
			{/* macOS traffic-light gutter: the native red/yellow/green dots
                            are drawn by the OS at trafficLightPosition x:12 spanning
                            ~52px, reserve 72px so the bar's buttons never collide
                            with them. Windows/Linux don't need it (their window
                            controls are the custom ones on the right). */}
			{/* Linux window controls pinned to the LEFT edge, either the
                            desktop's own button-layout says so (gsettings, "follow
                            system" mode) or the user picked "Left" in Settings →
                            Appearance. Rendered BEFORE the toolbar group so the app
                            buttons start after them. The bar is pinned dir="ltr", so
                            this is the physical left edge in every locale. */}
			{IS_LINUX &&
				!macPreview &&
				linuxButtons.side === "left" &&
				renderLinuxCluster("left")}
			{IS_MAC && !macPreview && (
				<div className="h-9 w-18 shrink-0" aria-hidden="true" />
			)}
			{macPreview && import.meta.env.DEV && (
				<div
					aria-hidden="true"
					data-testid="mac-preview-dots"
					className="group flex shrink-0 items-center gap-2 ps-4 pe-1"
				>
					{SIMULATED_TRAFFIC_LIGHTS.map((dot) => {
						// Native style colors at rest only while the window is
						// focused (real macOS greys all three when inactive);
						// muted style rests grey and colors on group hover.
						const coloredAtRest =
							simulatedTrafficLights === "native" && windowFocused;
						const coloredOnHover =
							simulatedTrafficLights === "muted" && windowFocused;
						return (
							<span
								key={dot.key}
								data-traffic-light={dot.key}
								className={cn(
									"flex h-3 w-3 items-center justify-center rounded-full transition-colors duration-[120ms]",
									coloredAtRest ? dot.bgClass : "bg-muted-foreground/40",
									coloredOnHover && dot.hoverBgClass,
								)}
							>
								<span
									aria-hidden="true"
									className={cn(
										"text-[8px] leading-none font-medium text-black/60 opacity-0 transition-opacity duration-[120ms]",
										windowFocused && "group-hover:opacity-100",
									)}
								>
									{dot.symbol}
								</span>
							</span>
						);
					})}
				</div>
			)}
			{/* Toolbar button group, sidebar/back/forward/help wrapped in
                            a p-1 (4px) padded flex container so no button takes the
                            full 36px bar height; the 4px padding gives breathing room
                            top/bottom/left/right, and gap-1 separates the buttons.
                            Hidden entirely in minimal chrome (status screens):
                            nothing up here is usable without a page behind it. */}
			{!minimalChrome && (
				// ONE tooltip for the whole row (see ToolbarClusterTooltip):
				// the buttons keep their individual labels, but crossing from
				// one to the next swaps the text in a tooltip that stays put
				// instead of closing and reopening, and anchoring to the row
				// keeps it off the window's leading edge.
				<ToolbarClusterTooltip
					entries={toolbarEntries}
					// no-drag on the cluster container itself: its padding
					// and gaps around the buttons must not act as drag area.
					className="no-drag flex items-center gap-1 p-1"
				>
					{(bind) => {
						const backButton = (
							<NavChevronButton
								tooltipLabel={t("titleBar.back")}
								shortcutKeys={SHORTCUTS.navBack.keys}
								ariaLabel={t("a11y.goBack")}
								onClick={onGoBack}
								disabled={!canGoBack}
								path="M10 12L6 8L10 4"
								clusterBind={bind(TOOLBAR_IDS.back)}
							/>
						);
						const forwardButton = (
							<NavChevronButton
								tooltipLabel={t("titleBar.forward")}
								shortcutKeys={SHORTCUTS.navForward.keys}
								ariaLabel={t("a11y.goForward")}
								onClick={onGoForward}
								disabled={!canGoForward}
								path="M6 4L10 8L6 12"
								clusterBind={bind(TOOLBAR_IDS.forward)}
							/>
						);
						const sidebarButton = sidebarVisible ? (
							<ToolbarButton
								onClick={onToggleSidebar}
								ariaLabel={t("a11y.toggleSidebarWithShortcut", {
									shortcut: SHORTCUTS.toggleSidebar.keys,
								})}
								ariaKeyshortcuts={SHORTCUTS.toggleSidebar.ariaKeyshortcuts}
								{...bind(TOOLBAR_IDS.sidebar)}
							>
								<HugeiconsIcon
									icon={PanelLeftIcon}
									strokeWidth={2}
									className="h-4 w-4"
								/>
							</ToolbarButton>
						) : null;
						const helpButton = sidebarVisible ? (
							<ToolbarButton
								onClick={onOpenHelp}
								ariaLabel={t("help.openHelp")}
								ariaKeyshortcuts={SHORTCUTS.openHelp.ariaKeyshortcuts}
								{...bind(TOOLBAR_IDS.help)}
							>
								<span
									aria-hidden
									// The span is the hit target for the "?" glyph:
									// it needs its own no-drag, button-level
									// exclusion alone was not enough.
									className="no-drag text-xs-plus font-medium leading-none"
								>
									?
								</span>
							</ToolbarButton>
						) : null;
						// Default order: back/forward LEFT of the sidebar toggle
						// (owner decision 2026-11-18), help last. Real macOS
						// and the macOS preview (dev only): sidebar first,
						// then back/forward; help moves to the far right
						// (rendered beside the theme, below).
						if (macPreview || (IS_MAC && !macPreview)) {
							return (
								<>
									{sidebarButton}
									{backButton}
									{forwardButton}
								</>
							);
						}
						return (
							<>
								{backButton}
								{forwardButton}
								{sidebarButton}
								{helpButton}
							</>
						);
					}}
				</ToolbarClusterTooltip>
			)}

			{/* Per-page controls, centered in the middle of the title bar.
                            Global search renders on the searchable pages (history,
                            templates, vocabulary, settings*); Models swaps in the
                            Local/Cloud segmented control; Analytics swaps in the
                            time-range control (all same middle strip, so the
                            control stays put while the page scrolls). Each
                            center component gates itself by route. Home's status
                            pill + timer overlay the PAGE segment instead (see
                            below), so they sit above the big record button. On
                            other pages the flex-1 spacer keeps the toolbar left +
                            controls right. Suppressed entirely while
                            showPageControls is false (boot/restart/error screens
                            own the main column, so route-matched controls would
                            be dead buttons above a status card). */}
			<div className="flex min-w-0 flex-1 items-center justify-center p-1 h-full">
				{currentPage && showPageControls ? (
					<>
						<GlobalSearchBar currentPage={currentPage} />
						<ModelsTabSwitcher currentPage={currentPage} />
						<AnalyticsRangeSwitcher currentPage={currentPage} />
					</>
				) : null}
			</div>

			{/* Home status pill + recording timer, centered over the PAGE
			    segment of the bar (right of the sidebar) so it stays above
			    the big record button in both rail states: expanded `w-55`
			    (220px), collapsed `w-12` (48px), gliding with the sidebar's
			    own 200ms width transition. Centering only — the overlay
			    takes no clicks and the bar's drag region still works. */}
			{currentPage === "home" && showPageControls && (
				<div
					data-testid="home-title-status-overlay"
					className="pointer-events-none absolute inset-y-0 flex items-center justify-center transition-[left] duration-200 ease-out"
					style={{ left: sidebarCollapsed ? 48 : 220, right: 0 }}
				>
					<HomeStatusIndicator currentPage={currentPage} />
				</div>
			)}

			{/* Theme control, icon-only, in its OWN p-1 (4px) padded
                            container (separate from the toolbar group). It sits on
                            the right edge of the bar, immediately LEFT of the window
                            controls. The 4px padding insets the 24px button from the
                            full bar height AND keeps its hover background from
                            touching the window-control cluster (e.g. the Linux
                            minimize circle, whose always-visible background the theme
                            hover would otherwise collide with). On macOS the native
                            traffic lights occupy the left gutter and there are no
                            window controls, the button anchors the bar's right edge
                            instead. The accessible name + hover title carry the
                            current→next theme info (no visible text). */}
			<ToolbarClusterTooltip
				entries={[{ id: TOOLBAR_IDS.theme, label: themeTooltip }]}
				className="no-drag flex items-center p-1"
			>
				{(bind) => (
					<ThemeSwitch
						themeMode={themeMode}
						onThemeChange={onThemeChange}
						clusterBind={bind(TOOLBAR_IDS.theme)}
						className={cn(
							"no-drag press-scale h-6 w-6 rounded-lg",
							"text-muted-foreground hover:text-foreground",
						)}
					/>
				)}
			</ToolbarClusterTooltip>

			{/* macOS only (real or preview): help "?" far right, after the
			    theme. Windows/Linux keep help in the left cluster. Same
			    gating as the left-cluster help: sidebarVisible and not
			    minimalChrome (the left cluster itself is !minimalChrome). */}
			{((macPreview && import.meta.env.DEV) || (IS_MAC && !macPreview)) &&
				sidebarVisible &&
				!minimalChrome && (
					<div className="no-drag flex items-center p-1">
						<ToolbarButton
							onClick={onOpenHelp}
							ariaLabel={t("help.openHelp")}
							ariaKeyshortcuts={SHORTCUTS.openHelp.ariaKeyshortcuts}
							title={t("help.openHelp")}
						>
							<span
								aria-hidden
								className="no-drag text-xs-plus font-medium leading-none"
							>
								?
							</span>
						</ToolbarButton>
					</div>
				)}

			{/* Window controls, Windows/Linux only. macOS uses the native
                            traffic lights (titleBarStyle: 'hiddenInset' in the main
                            window), so rendering Windows-style buttons there would
                            duplicate the chrome with wrong-style buttons.
                            Windows: the fixed 46×36 edge-to-edge trio, the layout is
                            NOT user-configurable on Windows (native convention).
                            Linux: the resolved cluster (side/visibility/shape from
                            the linux_window_buttons setting + system snapshot); the
                            LEFT-side variant renders before the toolbar group (see
                            the mirror block at the top of the bar). */}
			{IS_WIN && !macPreview && (
				<div
					className={cn(
						// ms-1 separates the cluster from the theme switch —
						// 4px here + the theme wrapper's 4px padding = an
						// 8px icon-to-icon gap. Windows square buttons are
						// edge-to-edge (no gap).
						"no-drag ms-1 flex items-center",
					)}
				>
					<TitleBarButton
						onClick={handleMinimize}
						ariaLabel={t("titleBar.minimize")}
					>
						<MinimizeIcon />
					</TitleBarButton>
					<TitleBarButton
						onClick={handleToggleMaximize}
						ariaLabel={
							isMaximized ? t("titleBar.restore") : t("titleBar.maximize")
						}
					>
						{isMaximized ? <RestoreIcon /> : <MaximizeIcon />}
					</TitleBarButton>
					<TitleBarButton
						onClick={handleClose}
						ariaLabel={t("titleBar.close")}
						// Red close hover is a WINDOWS convention (the native
						// close button turns solid red); Linux never passes
						// the "close" variant.
						variant="close"
					>
						<CloseIcon />
					</TitleBarButton>
				</div>
			)}
			{IS_LINUX &&
				!macPreview &&
				linuxButtons.side === "right" &&
				renderLinuxCluster("right")}
		</div>
	);
}

//wrap in React.memo so stable callbacks from App.tsx can
// short-circuit re-renders when no props have changed.
export const TitleBar = memo(TitleBarInner);
