import {
	act,
	cleanup,
	fireEvent,
	render,
	screen,
	within,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@hugeicons/react", () => ({
	HugeiconsIcon: ({ icon }: { icon?: { name?: string } }) => (
		<span data-testid="hugeicon" data-name={icon?.name} />
	),
}));

vi.mock("@hugeicons/core-free-icons", async () => {
	const { createHugeiconsMock } = await import(
		"@/__tests__/helpers/hugeicons-mock"
	);
	return createHugeiconsMock();
});

import { TitleBar } from "@/components/layout/TitleBar";
import { TooltipProvider } from "@/components/ui/tooltip";
import { t } from "@/i18n/i18n";
import type { Page, WindowBridge } from "@/types/ipc";

// TitleBar renders real Radix Tooltips (via HotkeyTooltip on the
// sidebar/back/forward/help buttons), which REQUIRE a TooltipProvider
// ancestor, the app shell provides one (App.tsx:475). Same props as
// App.tsx so tooltip timing in tests mirrors production.
function renderWithProviders(ui: React.ReactElement) {
	return render(
		<TooltipProvider delayDuration={200} skipDelayDuration={500}>
			{ui}
		</TooltipProvider>,
	);
}

const WIN_UA =
	"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36";
const LINUX_UA =
	"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36";
const MAC_UA =
	"Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36";

function makeBridge(overrides: Partial<WindowBridge> = {}): WindowBridge {
	return {
		minimize: vi.fn().mockResolvedValue(undefined),
		toggleMaximize: vi.fn().mockResolvedValue(true),
		close: vi.fn().mockResolvedValue(undefined),
		isMaximized: vi.fn().mockResolvedValue(false),
		onMaximizedChanged: vi.fn().mockReturnValue(() => {}),
		exportHistory: vi.fn().mockResolvedValue({ success: true }),
		exportVocabulary: vi.fn().mockResolvedValue({ success: true }),
		...overrides,
	};
}

interface LoadedTitleBar {
	TitleBar: typeof TitleBar;
	/** The platform constants from the SAME fresh module registry the
	 *  loaded TitleBar instance saw (see loadTitleBarFor). */
	IS_WIN: boolean;
	IS_LINUX: boolean;
	IS_MAC: boolean;
}

async function loadTitleBarFor(ua: string): Promise<LoadedTitleBar> {
	vi.spyOn(window.navigator, "userAgent", "get").mockReturnValue(ua);
	vi.resetModules();
	// Fresh module instances, hotkey-utils re-evaluates its
	// module-load platform constants against the stubbed UA, and
	// TitleBar re-imports them from that same fresh registry.
	const hotkeyUtils = await import("@/components/hotkey/hotkey-utils");
	const { TitleBar: PlatformTitleBar } = await import(
		"@/components/layout/TitleBar"
	);
	return {
		TitleBar: PlatformTitleBar,
		IS_WIN: hotkeyUtils.IS_WIN,
		IS_LINUX: hotkeyUtils.IS_LINUX,
		IS_MAC: hotkeyUtils.IS_MAC,
	};
}

describe("TitleBar, Windows window controls (red close hover)", () => {
	// Reset the module registry after each test so a later block's
	// static `TitleBar` import re-resolves on the default (Linux) UA.
	afterEach(() => {
		vi.restoreAllMocks();
		vi.resetModules();
	});

	it("IS_WIN-pinned: Windows UA resolves IS_WIN=true/IS_LINUX=false and the close button renders the red hover", async () => {
		const {
			TitleBar: WinTitleBar,
			IS_WIN,
			IS_LINUX,
			IS_MAC,
		} = await loadTitleBarFor(WIN_UA);
		// Pin the platform constants FIRST, the red hover below is
		// only correct because the component resolved IS_WIN=true.
		// These assertions guard the UA→constant derivation AND the
		// close-variant gate (`IS_WIN ? "close" : "default"`), so a
		// change to either half of the coupling fails loudly.
		expect(IS_WIN).toBe(true);
		expect(IS_LINUX).toBe(false);
		expect(IS_MAC).toBe(false);

		const bridge = makeBridge();
		(window as unknown as { window_?: WindowBridge }).window_ = bridge;
		renderWithProviders(
			<WinTitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
			/>,
		);
		const closeBtn = screen.getByLabelText("Close");
		const cls = closeBtn.className;
		// Red hover must be present BECAUSE IS_WIN=true.
		expect(cls).toContain("hover:bg-[#e81123]");
		expect(cls).toContain("dark:hover:bg-[#e81123]");
	});

	it("close button is neutral at rest (red appears only on hover/focus)", async () => {
		const { TitleBar: WinTitleBar } = await loadTitleBarFor(WIN_UA);
		const bridge = makeBridge();
		(window as unknown as { window_?: WindowBridge }).window_ = bridge;
		renderWithProviders(
			<WinTitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
			/>,
		);
		const closeBtn = screen.getByLabelText("Close");
		const cls = closeBtn.className;
		// The red must only appear as `hover:bg-[#e81123]` /
		// `focus-visible:bg-[#e81123]`, never as a standalone
		// (resting) `bg-[#e81123]` class or any theme-tinted red wash.
		expect(cls).toContain("hover:bg-[#e81123]");
		expect(cls).not.toMatch(/(^|\s)bg-\[#e81123\](\s|$)/);
		expect(cls).not.toContain("bg-destructive/10");
		expect(cls).not.toContain("bg-destructive/20");
		expect(cls).not.toContain("dark:bg-destructive/20");
	});

	it("whole title bar dims via CONTAINER opacity while the window is UNFOCUSED, restored on refocus", async () => {
		const { TitleBar: WinTitleBar } = await loadTitleBarFor(WIN_UA);
		const bridge = makeBridge();
		(window as unknown as { window_?: WindowBridge }).window_ = bridge;
		const { container } = renderWithProviders(
			<WinTitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
			/>,
		);
		// The dim lives on the bar CONTAINER (opacity scales the
		// theme's own colors, theme-agnostic, safe in light/dark/
		// custom themes) rather than a per-glyph dim color.
		const bar = container.querySelector(".drag-region");
		expect(bar).toBeTruthy();
		// Focused by default → no dim.
		expect(bar?.className).not.toContain("opacity-60");
		// Window loses focus (user clicked another app, e.g. VS Code) →
		// the WHOLE bar dims, every element (sidebar/back/forward/help
		// + all three window controls), while the pure-white glyph
		// color pins stay untouched underneath.
		act(() => {
			window.dispatchEvent(new Event("blur"));
		});
		expect(bar?.className).toContain("opacity-60");
		const minBtn = screen.getByLabelText("Minimize");
		const maxBtn = screen.getByLabelText("Maximize");
		const closeBtn = screen.getByLabelText("Close");
		for (const btn of [minBtn, maxBtn, closeBtn]) {
			expect(btn.className).toContain("text-foreground");
			expect(btn.className).toContain("dark:text-white");
		}
		// Window regains focus → dim removed, full brightness.
		act(() => {
			window.dispatchEvent(new Event("focus"));
		});
		expect(bar?.className).not.toContain("opacity-60");
	});

	it("PROD-9: minimize/maximize buttons keep the neutral hover (not destructive)", async () => {
		const { TitleBar: WinTitleBar } = await loadTitleBarFor(WIN_UA);
		const bridge = makeBridge();
		(window as unknown as { window_?: WindowBridge }).window_ = bridge;
		renderWithProviders(
			<WinTitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
			/>,
		);
		const minBtn = screen.getByLabelText("Minimize");
		const maxBtn = screen.getByLabelText("Maximize");
		expect(minBtn.className).not.toContain("hover:bg-destructive");
		expect(maxBtn.className).not.toContain("hover:bg-destructive");
	});

	it("PROD-9: sidebar toggle button exposes aria-keyshortcuts='Control+B'", async () => {
		const { TitleBar: WinTitleBar } = await loadTitleBarFor(WIN_UA);
		renderWithProviders(
			<WinTitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
			/>,
		);
		const toggle = screen.getByLabelText("Toggle sidebar (Ctrl+B)");
		expect(toggle.tagName).toBe("BUTTON");
		expect(toggle.getAttribute("aria-keyshortcuts")).toBe("Control+B");
	});

	it("renders the sidebar-toggle shortcut as Kbd chips in a Radix tooltip, keeping the aria-label", async () => {
		const { TitleBar: WinTitleBar } = await loadTitleBarFor(WIN_UA);
		renderWithProviders(
			<WinTitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
			/>,
		);
		const toggle = screen.getByLabelText("Toggle sidebar (Ctrl+B)");
		// The plain-text `title` is gone, the shortcut moved into the
		// Radix tooltip as Kbd chips.
		expect(toggle.hasAttribute("title")).toBe(false);
		// Focusing the trigger opens the tooltip (Radix opens on focus).
		toggle.focus();
		const tooltip = await screen.findByRole("tooltip");
		// Label text + one <kbd> chip per key of the combo ("Ctrl+B").
		// (KbdGroup wraps the combo in an outer <kbd>, so we assert the
		// chip texts rather than a fixed element count.)
		expect(within(tooltip).getByText("Toggle sidebar")).toBeTruthy();
		const kbdTexts = Array.from(tooltip.querySelectorAll("kbd")).map(
			(k) => k.textContent,
		);
		expect(kbdTexts).toContain("Ctrl");
		expect(kbdTexts).toContain("B");
		// The accessible name is preserved, aria-label untouched.
		expect(toggle.getAttribute("aria-label")).toBe("Toggle sidebar (Ctrl+B)");
	});

	it("PROD-9: help button exposes aria-keyshortcuts='?'", async () => {
		const { TitleBar: WinTitleBar } = await loadTitleBarFor(WIN_UA);
		renderWithProviders(
			<WinTitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
			/>,
		);
		// en.json: help.openHelp = "Help Overlay"
		const helpBtn = screen.getByLabelText("Help Overlay");
		expect(helpBtn.tagName).toBe("BUTTON");
		expect(helpBtn.getAttribute("aria-keyshortcuts")).toBe("?");
	});

	it("PROD-9: close button still calls bridge.close() on click", async () => {
		const { TitleBar: WinTitleBar } = await loadTitleBarFor(WIN_UA);
		const bridge = makeBridge();
		(window as unknown as { window_?: WindowBridge }).window_ = bridge;
		renderWithProviders(
			<WinTitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
			/>,
		);
		const closeBtn = screen.getByLabelText("Close");
		closeBtn.click();
		expect(bridge.close).toHaveBeenCalledTimes(1);
	});
});

describe("TitleBar, Linux window controls (GNOME/KDE neutral close hover)", () => {
	// jsdom's default UA is Linux; the block below still loads the
	// module explicitly with a Linux UA so the assertions document the
	// Linux platform contract rather than depending on jsdom defaults.
	afterEach(() => {
		vi.restoreAllMocks();
		vi.resetModules();
	});

	it("IS_LINUX-pinned: Linux UA resolves IS_LINUX=true/IS_WIN=false and the close button renders the neutral hover", async () => {
		const {
			TitleBar: LinuxTitleBar,
			IS_WIN,
			IS_LINUX,
			IS_MAC,
		} = await loadTitleBarFor(LINUX_UA);
		// Pin the platform constants FIRST, the neutral hover below
		// is only correct because the component resolved
		// IS_LINUX=true / IS_WIN=false. These assertions guard the
		// UA→constant derivation AND the close-variant gate, so a
		// change to either half of the coupling fails loudly.
		expect(IS_LINUX).toBe(true);
		expect(IS_WIN).toBe(false);
		expect(IS_MAC).toBe(false);

		const bridge = makeBridge();
		(window as unknown as { window_?: WindowBridge }).window_ = bridge;
		renderWithProviders(
			<LinuxTitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
			/>,
		);
		const closeBtn = screen.getByLabelText("Close");
		const cls = closeBtn.className;
		// NO red anywhere, neutral hover because IS_LINUX=true.
		expect(cls).not.toContain("hover:bg-[#e81123]");
		expect(cls).not.toContain("dark:hover:bg-[#e81123]");
		expect(cls).toContain("hover:bg-foreground/10");
		expect(cls).toContain("dark:hover:bg-foreground/10");
	});

	it("minimize/maximize/close buttons render on Linux (only macOS uses traffic lights)", async () => {
		const { TitleBar: LinuxTitleBar } = await loadTitleBarFor(LINUX_UA);
		const bridge = makeBridge();
		(window as unknown as { window_?: WindowBridge }).window_ = bridge;
		renderWithProviders(
			<LinuxTitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
			/>,
		);
		expect(screen.getByLabelText("Minimize")).toBeTruthy();
		expect(screen.getByLabelText("Maximize")).toBeTruthy();
		expect(screen.getByLabelText("Close")).toBeTruthy();
	});

	it("close button still calls bridge.close() on Linux", async () => {
		const { TitleBar: LinuxTitleBar } = await loadTitleBarFor(LINUX_UA);
		const bridge = makeBridge();
		(window as unknown as { window_?: WindowBridge }).window_ = bridge;
		renderWithProviders(
			<LinuxTitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
			/>,
		);
		const closeBtn = screen.getByLabelText("Close");
		closeBtn.click();
		expect(bridge.close).toHaveBeenCalledTimes(1);
	});
});
describe("TitleBar, macOS native traffic-light mode", () => {
	// IS_MAC is a module-load constant computed from navigator.userAgent
	// (hotkey-utils.ts). To exercise the macOS path we stub the UA,
	// wipe the module cache, and re-import TitleBar with a cache-busting
	// query so the platform constants re-evaluate. Reuses the shared
	// `loadTitleBarFor` helper (same spy→resetModules→re-import
	// sequence as the Windows/Linux blocks).
	afterEach(() => {
		vi.restoreAllMocks();
		vi.resetModules();
	});

	async function loadMacTitleBar(): Promise<typeof TitleBar> {
		const { TitleBar: MacTitleBar } = await loadTitleBarFor(MAC_UA);
		return MacTitleBar;
	}

	it("hides the Windows-style minimize/maximize/close buttons on macOS (native traffic lights instead)", async () => {
		const MacTitleBar = await loadMacTitleBar();
		renderWithProviders(
			<MacTitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
			/>,
		);
		expect(screen.queryByLabelText("Minimize")).toBeNull();
		expect(screen.queryByLabelText("Maximize")).toBeNull();
		expect(screen.queryByLabelText("Close")).toBeNull();
		// The rest of the bar content stays.
		expect(screen.getByLabelText("Toggle sidebar (Ctrl+B)")).toBeTruthy();
		expect(screen.getByLabelText("Help Overlay")).toBeTruthy();
	});
});

describe("TitleBar, XA-1 (focus-ring parity + sidebar-toggle hover)", () => {
	// NOTE: this block uses the STATIC `TitleBar` import, which was
	// resolved at module load with jsdom's DEFAULT UA, Linux, so
	// the close button here renders with the neutral (non-red) hover.
	// That's fine: every assertion in this block is platform-neutral
	// (focus rings, sidebar-toggle hover parity). If a future test
	// adds a Windows-specific close-hover assertion, put it in the
	// Windows block above, NOT here.
	beforeEach(() => {
		cleanup();
		(window as unknown as { window_?: unknown }).window_ = undefined;
	});

	afterEach(() => {
		cleanup();
		(window as unknown as { window_?: unknown }).window_ = undefined;
	});

	it("XA-1: sidebar-toggle button has rounded + transition + hover:bg-foreground/5 (parity with back/forward/help)", () => {
		renderWithProviders(
			<TitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
			/>,
		);
		const toggle = screen.getByLabelText("Toggle sidebar (Ctrl+B)");
		const cls = toggle.className;
		// rounded corners + a hover background. The fix brings it in
		// line with its sibling back/forward/help buttons.
		expect(cls).toContain("rounded");
		expect(cls).toContain("transition-colors");
		expect(cls).toContain("duration-150");
		expect(cls).toContain("hover:bg-foreground/5");
	});

	it("XA-1: all four TitleBar icon buttons use the shared focusRing (ring-1, not ring-1)", () => {
		renderWithProviders(
			<TitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
			/>,
		);
		const toggle = screen.getByLabelText("Toggle sidebar (Ctrl+B)");
		const back = screen.getByLabelText("Go back");
		const forward = screen.getByLabelText("Go forward");
		const help = screen.getByLabelText("Help Overlay");
		for (const btn of [toggle, back, forward, help]) {
			const cls = btn.className;
			// Design-system Button uses ring-1; TitleBar matches it via the shared focusRing constant. The ring uses the full-opacity ring-ring token —
			// not ring-ring/30 (see focus-ring-contrast.test.tsx: the 30%
			// alpha ring failed WCAG 2.4.7 focus-visible contrast and was
			// replaced repo-wide with the full-opacity token).
			expect(cls).toContain("focus-visible:ring-1");
			expect(cls).toContain("focus-visible:ring-ring");
			expect(cls).not.toContain("focus-visible:ring-3");
		}
	});

	it("XA-1: window-control TitleBarButtons use ring-1focus ring (matches Button)", () => {
		const bridge = makeBridge();
		(window as unknown as { window_?: WindowBridge }).window_ = bridge;
		renderWithProviders(
			<TitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
			/>,
		);
		const minimize = screen.getByLabelText("Minimize");
		const maximize = screen.getByLabelText("Maximize");
		const close = screen.getByLabelText("Close");
		for (const btn of [minimize, maximize, close]) {
			const cls = btn.className;
			expect(cls).toContain("focus-visible:ring-1");
			expect(cls).not.toContain("focus-visible:ring-3");
		}
	});
});

describe("TitleBar, theme control (icon-only, moved from sidebar)", () => {
	afterEach(() => {
		vi.restoreAllMocks();
		vi.resetModules();
	});

	it("renders a theme icon button in the title bar (icon-only, no visible text label)", async () => {
		const { TitleBar: WinTitleBar } = await loadTitleBarFor(WIN_UA);
		renderWithProviders(
			<WinTitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
			/>,
		);
		// The theme button is reachable by its aria-label (same wording
		// as the sidebar ThemeSwitch used: "Current theme: Light. Click
		// to switch to Dark.").
		const themeBtn = screen.getByLabelText(
			"Current theme: Light. Click to switch to Dark.",
		);
		expect(themeBtn).toBeTruthy();
		// "Dark", or "System" is gone.
		expect(themeBtn.textContent).not.toMatch(/Light|Dark|System/);
	});

	it("theme button aria-label and title update when themeMode changes", async () => {
		const { TitleBar: WinTitleBar } = await loadTitleBarFor(WIN_UA);
		const { rerender } = renderWithProviders(
			<WinTitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
			/>,
		);
		expect(
			screen.getByLabelText("Current theme: Light. Click to switch to Dark."),
		).toBeTruthy();

		// rerender replaces the ROOT element, so the TooltipProvider
		// wrapper must be re-applied (the bar renders real Radix
		// Tooltips via HotkeyTooltip).
		rerender(
			<TooltipProvider delayDuration={200} skipDelayDuration={500}>
				<WinTitleBar
					onToggleSidebar={() => {}}
					isMaximized={false}
					onOpenHelp={() => {}}
					themeMode="dark"
					onThemeChange={() => {}}
				/>
			</TooltipProvider>,
		);
		expect(
			screen.getByLabelText("Current theme: Dark. Click to switch to Light."),
		).toBeTruthy();
	});

	it("clicking the theme button calls onThemeChange with the next mode", async () => {
		const { TitleBar: WinTitleBar } = await loadTitleBarFor(WIN_UA);
		const onThemeChange = vi.fn();
		renderWithProviders(
			<WinTitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={onThemeChange}
			/>,
		);
		const themeBtn = screen.getByLabelText(
			"Current theme: Light. Click to switch to Dark.",
		);
		themeBtn.click();
		expect(onThemeChange).toHaveBeenCalledTimes(1);
		expect(onThemeChange).toHaveBeenCalledWith("dark");
	});

	it("theme button is positioned before the minimize/close window controls (on Windows)", async () => {
		const { TitleBar: WinTitleBar } = await loadTitleBarFor(WIN_UA);
		const bridge = makeBridge();
		(window as unknown as { window_?: WindowBridge }).window_ = bridge;
		renderWithProviders(
			<WinTitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
			/>,
		);
		const themeBtn = screen.getByLabelText(
			"Current theme: Light. Click to switch to Dark.",
		);
		const minimizeBtn = screen.getByLabelText("Minimize");
		// The theme button must be a previous sibling of the minimize
		// button (in the same parent container, the drag-region bar).
		const bar = themeBtn.closest(".drag-region");
		expect(bar).toBeTruthy();
		if (bar) {
			const allButtons = Array.from(bar.querySelectorAll("[aria-label]"));
			const themeIdx = allButtons.indexOf(themeBtn);
			const minIdx = allButtons.indexOf(minimizeBtn);
			expect(themeIdx).toBeGreaterThanOrEqual(0);
			expect(minIdx).toBeGreaterThan(themeIdx);
		}
	});

	it("theme button carries the no-drag class so it does not interfere with window dragging", async () => {
		const { TitleBar: WinTitleBar } = await loadTitleBarFor(WIN_UA);
		renderWithProviders(
			<WinTitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
			/>,
		);
		const themeBtn = screen.getByLabelText(
			"Current theme: Light. Click to switch to Dark.",
		);
		expect(themeBtn.className).toContain("no-drag");
	});
});

describe("TitleBar, Tauri drag region (data-tauri-drag-region)", () => {
	afterEach(() => {
		delete (window as unknown as { __TAURI__?: unknown }).__TAURI__;
		cleanup();
	});

	it("renders WITHOUT data-tauri-drag-region under jsdom (attribute is Tauri-only)", () => {
		const { container } = renderWithProviders(
			<TitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
			/>,
		);
		const bar = container.querySelector(".drag-region");
		expect(bar).toBeTruthy();
		// predecessor relies on the `-webkit-app-region: drag` CSS class
		// (index.css `.drag-region`); the `data-tauri-drag-region`
		// attribute must NOT be present.
		expect(bar?.getAttribute("data-tauri-drag-region")).toBeNull();
	});

	it("renders data-tauri-drag-region on the bar inside the Tauri webview", () => {
		// Simulate the Tauri global injected when `withGlobalTauri: true`
		// (tauri.conf.json), `isTauri()` returns true iff
		// `window.__TAURI__.core.invoke` exists (tauri-bridge/detect.ts).
		(window as unknown as { __TAURI__?: unknown }).__TAURI__ = {
			core: { invoke: vi.fn() },
		};
		const { container } = renderWithProviders(
			<TitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
			/>,
		);
		const bar = container.querySelector(".drag-region");
		expect(bar).toBeTruthy();
		// The attribute marks the bar as a drag region for Tauri's
		// drag-region handling. It applies ONLY to the element it sits
		// on (not children), so the window-control / sidebar buttons
		// inside the bar stay clickable.
		expect(bar?.getAttribute("data-tauri-drag-region")).toBe("");
	});
});

describe("TitleBar, per-page controls follow page visibility", () => {
	afterEach(() => {
		cleanup();
	});

	function renderBar(showPageControls?: boolean) {
		return renderWithProviders(
			<TitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
				currentPage="analytics"
				{...(showPageControls === undefined ? {} : { showPageControls })}
			/>,
		);
	}

	it("shows the analytics range control when the routed page is visible", () => {
		// Default (prop omitted): existing call sites keep their controls.
		renderBar();
		expect(
			screen.getByRole("radiogroup", { name: t("analytics.rangeAria") }),
		).toBeTruthy();
	});

	it("hides the middle-strip controls while a status screen owns the main column", () => {
		// App.tsx passes showPageControls=false whenever main shows
		// ConnectionStatusScreen (boot / restarting / lost backend):
		// route-matched controls would be dead buttons above a status card.
		renderBar(false);
		expect(
			screen.queryByRole("radiogroup", {
				name: t("analytics.rangeAria"),
			}),
		).toBeNull();
	});
});

describe("TitleBar, minimal chrome on status screens", () => {
	afterEach(() => {
		cleanup();
	});

	function renderMinimal() {
		return renderWithProviders(
			<TitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
				currentPage="analytics"
				showPageControls={false}
				minimalChrome
			/>,
		);
	}

	it("drops the toolbar group but keeps theme + drag region", () => {
		const { container } = renderMinimal();
		// Sidebar toggle, back/forward, help: nothing up here works
		// without a page behind it.
		expect(
			screen.queryByRole("button", { name: /toggle sidebar/i }),
		).toBeNull();
		expect(screen.queryByRole("button", { name: "Go back" })).toBeNull();
		expect(screen.queryByRole("button", { name: "Go forward" })).toBeNull();
		expect(screen.queryByLabelText("Help Overlay")).toBeNull();
		// Theme switch stays (users flip appearance from anywhere).
		expect(
			screen.getByLabelText("Current theme: Light. Click to switch to Dark."),
		).toBeTruthy();
		// Card-colored bottom rule separates bar from status card.
		const bar = container.querySelector(".drag-region");
		expect(bar?.className).toContain("border-b");
	});

	it("full chrome has no bottom rule", () => {
		const { container } = renderWithProviders(
			<TitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
				currentPage="analytics"
			/>,
		);
		const bar = container.querySelector(".drag-region");
		expect(bar?.className).not.toContain("border-b");
	});
});

describe("TitleBar, Home status pill owns the center slot only on Home", () => {
	afterEach(() => {
		cleanup();
	});

	function renderBar(
		currentPage: Page,
		showPageControls = true,
		sidebarCollapsed = false,
	) {
		return renderWithProviders(
			<TitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
				currentPage={currentPage}
				showPageControls={showPageControls}
				sidebarCollapsed={sidebarCollapsed}
			/>,
		);
	}

	it("shows the Home pill in the center while Home is active", () => {
		renderBar("home");
		expect(screen.getByTestId("home-title-status")).toBeTruthy();
	});

	it("centers the Home pill over the page segment, past the sidebar", () => {
		renderBar("home");
		// Expanded rail is w-55 (220px): the overlay starts there, so
		// the pill centers over the page (above the record button),
		// not over the whole window.
		expect(screen.getByTestId("home-title-status-overlay").style.left).toBe(
			"220px",
		);
		cleanup();
		renderBar("home", true, true);
		// Collapsed rail is w-12 (48px): still over the page segment.
		expect(screen.getByTestId("home-title-status-overlay").style.left).toBe(
			"48px",
		);
	});

	it("keeps the pill out of the center on other pages (search keeps its slot)", () => {
		renderBar("history");
		expect(screen.queryByTestId("home-title-status")).toBeNull();
	});

	it("hides the pill with the other page controls on status screens", () => {
		renderBar("home", false);
		expect(screen.queryByTestId("home-title-status")).toBeNull();
	});
});

// ── Real macOS layout + simulated traffic lights ──────────────────
// Real mac: native traffic lights in the w-18 gutter (OS-drawn, never
// replaced), sidebar/back/forward left WITHOUT help, then theme, then
// help far right. Windows/Linux keep the shipped order byte-identical
// (back/forward/sidebar/help left, help before theme). The macPreview
// dots are simulation-only: native style colors at rest and greys when
// unfocused; muted style rests grey and colors on group hover.
describe("TitleBar, real macOS order (help far right after theme)", () => {
	afterEach(() => {
		cleanup();
		vi.restoreAllMocks();
		vi.resetModules();
	});

	function ariaOrder(container: HTMLElement): (string | null)[] {
		const bar = container.querySelector(".drag-region");
		expect(bar).toBeTruthy();
		return Array.from(bar?.querySelectorAll("[aria-label]") ?? []).map((el) =>
			el.getAttribute("aria-label"),
		);
	}

	const SIDEBAR = "Toggle sidebar (Ctrl+B)";
	const BACK = "Go back";
	const FORWARD = "Go forward";
	const HELP = "Help Overlay";
	const THEME = "Current theme: Light. Click to switch to Dark.";

	it("IS_MAC (macPreview off): gutter spacer kept, sidebar/back/forward left without help, help after theme on the right", async () => {
		const { TitleBar: MacTitleBar, IS_MAC } = await loadTitleBarFor(MAC_UA);
		expect(IS_MAC).toBe(true);
		const { container } = renderWithProviders(
			<MacTitleBar
				onToggleSidebar={() => {}}
				onGoBack={() => {}}
				onGoForward={() => {}}
				canGoBack
				canGoForward
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
			/>,
		);
		// Native gutter unchanged, no simulated dots on the real path.
		expect(container.querySelector(".w-18")).toBeTruthy();
		expect(screen.queryByTestId("mac-preview-dots")).toBeNull();
		const order = ariaOrder(container);
		const idx = (label: string) => order.indexOf(label);
		expect(idx(SIDEBAR)).toBeGreaterThanOrEqual(0);
		expect(idx(SIDEBAR)).toBeLessThan(idx(BACK));
		expect(idx(BACK)).toBeLessThan(idx(FORWARD));
		// Help is far right: after the theme toggle, exactly one help.
		expect(idx(THEME)).toBeLessThan(idx(HELP));
		expect(screen.getAllByLabelText(HELP)).toHaveLength(1);
		// Right-side help is a no-drag toolbar button like the others.
		expect(screen.getByLabelText(HELP).className).toContain("no-drag");
		// No Windows-style caption buttons on real macOS.
		expect(screen.queryByLabelText("Minimize")).toBeNull();
		expect(screen.queryByLabelText("Close")).toBeNull();
	});

	it("real mac gating preserved: help hides with sidebarVisible=false and with minimalChrome", async () => {
		const { TitleBar: MacTitleBar } = await loadTitleBarFor(MAC_UA);
		renderWithProviders(
			<MacTitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
				sidebarVisible={false}
			/>,
		);
		expect(screen.queryByLabelText(HELP)).toBeNull();
		cleanup();
		renderWithProviders(
			<MacTitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
				minimalChrome
			/>,
		);
		expect(screen.queryByLabelText(HELP)).toBeNull();
		// Theme stays in minimal chrome.
		expect(screen.getByLabelText(THEME)).toBeTruthy();
	});

	it.each([
		["Windows", WIN_UA],
		["Linux", LINUX_UA],
	])(
		"%s order unchanged: back/forward/sidebar/help left, help before theme, no far-right help, no gutter/dots",
		async (_name, ua) => {
			const { TitleBar: PlatformBar } = await loadTitleBarFor(ua);
			const bridge = makeBridge();
			(window as unknown as { window_?: WindowBridge }).window_ = bridge;
			const { container } = renderWithProviders(
				<PlatformBar
					onToggleSidebar={() => {}}
					onGoBack={() => {}}
					onGoForward={() => {}}
					canGoBack
					canGoForward
					isMaximized={false}
					onOpenHelp={() => {}}
					themeMode="light"
					onThemeChange={() => {}}
				/>,
			);
			expect(container.querySelector(".w-18")).toBeNull();
			expect(screen.queryByTestId("mac-preview-dots")).toBeNull();
			const order = ariaOrder(container);
			const idx = (label: string) => order.indexOf(label);
			expect(idx(BACK)).toBeLessThan(idx(FORWARD));
			expect(idx(FORWARD)).toBeLessThan(idx(SIDEBAR));
			expect(idx(SIDEBAR)).toBeLessThan(idx(HELP));
			// Help stays in the left cluster: well before the theme toggle.
			expect(idx(HELP)).toBeLessThan(idx(THEME));
			expect(screen.getAllByLabelText(HELP)).toHaveLength(1);
		},
	);
});

describe("TitleBar, simulated traffic lights (macPreview only)", () => {
	afterEach(() => {
		cleanup();
		vi.restoreAllMocks();
		vi.resetModules();
	});

	const DOT_COLORS = [
		["red", "bg-[#ff5f57]", "group-hover:bg-[#ff5f57]", "×"],
		["yellow", "bg-[#febc2e]", "group-hover:bg-[#febc2e]", "−"],
		["green", "bg-[#28c840]", "group-hover:bg-[#28c840]", "+"],
	] as const;

	async function renderPreview(
		props: { simulatedTrafficLights?: "native" | "muted" } = {},
	) {
		const { TitleBar: WinTitleBar } = await loadTitleBarFor(WIN_UA);
		const bridge = makeBridge();
		(window as unknown as { window_?: WindowBridge }).window_ = bridge;
		renderWithProviders(
			<WinTitleBar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
				macPreview
				{...props}
			/>,
		);
		return screen.getByTestId("mac-preview-dots");
	}

	it("native style (default): colored dots at rest while focused, symbols reveal on group hover, decorative aria-hidden", async () => {
		const dots = await renderPreview();
		expect(dots.className).toContain("group");
		expect(dots.getAttribute("aria-hidden")).toBe("true");
		expect(dots.querySelector("button")).toBeNull();
		for (const [key, bgClass, , symbol] of DOT_COLORS) {
			const dot = dots.querySelector(`[data-traffic-light="${key}"]`);
			expect(dot).toBeTruthy();
			expect(dot?.className).toContain(bgClass);
			expect(dot?.className).not.toContain("bg-muted-foreground/40");
			expect(dot?.className).toContain("transition-colors");
			expect(dot?.className).toContain("duration-[120ms]");
			const glyph = dot?.querySelector("span");
			expect(glyph?.textContent).toBe(symbol);
			expect(glyph?.className).toContain("opacity-0");
			expect(glyph?.className).toContain("group-hover:opacity-100");
		}
	});

	it("native style unfocused: all three dots go muted grey and symbols stay hidden; refocus restores color", async () => {
		const dots = await renderPreview();
		act(() => {
			window.dispatchEvent(new Event("blur"));
		});
		for (const [key, bgClass] of DOT_COLORS) {
			const dot = dots.querySelector(`[data-traffic-light="${key}"]`);
			expect(dot?.className).toContain("bg-muted-foreground/40");
			expect(dot?.className).not.toContain(bgClass);
			expect(dot?.querySelector("span")?.className).not.toContain(
				"group-hover:opacity-100",
			);
		}
		act(() => {
			window.dispatchEvent(new Event("focus"));
		});
		for (const [key, bgClass] of DOT_COLORS) {
			const dot = dots.querySelector(`[data-traffic-light="${key}"]`);
			expect(dot?.className).toContain(bgClass);
			expect(dot?.className).not.toContain("bg-muted-foreground/40");
		}
	});

	it("muted style: grey at rest, each dot takes its own color + symbol on group hover (120ms); unfocused hover colors nothing", async () => {
		const dots = await renderPreview({ simulatedTrafficLights: "muted" });
		for (const [key, , hoverBgClass] of DOT_COLORS) {
			const dot = dots.querySelector(`[data-traffic-light="${key}"]`);
			expect(dot?.className).toContain("bg-muted-foreground/40");
			expect(dot?.className).toContain(hoverBgClass);
			expect(dot?.className).toContain("duration-[120ms]");
			expect(dot?.querySelector("span")?.className).toContain(
				"group-hover:opacity-100",
			);
		}
		act(() => {
			window.dispatchEvent(new Event("blur"));
		});
		for (const [key, , hoverBgClass] of DOT_COLORS) {
			const dot = dots.querySelector(`[data-traffic-light="${key}"]`);
			expect(dot?.className).not.toContain(hoverBgClass);
			expect(dot?.className).toContain("bg-muted-foreground/40");
		}
	});

	it("macPreview does not affect the IS_MAC real path: real mac keeps gutter + far-right help and shows no dots even with a simulated style", async () => {
		const { TitleBar: MacTitleBar, IS_MAC } = await loadTitleBarFor(MAC_UA);
		expect(IS_MAC).toBe(true);
		const { container } = renderWithProviders(
			<MacTitleBar
				onToggleSidebar={() => {}}
				onGoBack={() => {}}
				onGoForward={() => {}}
				canGoBack
				canGoForward
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
				simulatedTrafficLights="muted"
			/>,
		);
		expect(screen.queryByTestId("mac-preview-dots")).toBeNull();
		expect(container.querySelector(".w-18")).toBeTruthy();
		const order = Array.from(
			container
				.querySelector(".drag-region")
				?.querySelectorAll("[aria-label]") ?? [],
		).map((el) => el.getAttribute("aria-label"));
		const idx = (label: string) => order.indexOf(label);
		expect(idx("Toggle sidebar (Ctrl+B)")).toBeLessThan(idx("Go back"));
		expect(idx("Current theme: Light. Click to switch to Dark.")).toBeLessThan(
			idx("Help Overlay"),
		);
		cleanup();
		// macPreview on a real-mac UA: dots replace the gutter, order kept.
		renderWithProviders(
			<MacTitleBar
				onToggleSidebar={() => {}}
				onGoBack={() => {}}
				onGoForward={() => {}}
				canGoBack
				canGoForward
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
				macPreview
			/>,
		);
		expect(screen.getByTestId("mac-preview-dots")).toBeTruthy();
		expect(screen.queryByLabelText("Help Overlay")).toBeTruthy();
	});
});

// ── Double-click must never maximize from a control ─────────────────
// Owner report: double-clicking the "?" help button toggled the window
// size. The cluster wrappers (padding/gaps around buttons) carried no
// no-drag, and the "?" glyph span (the actual hit target) had none
// either, so those hits fell through to the drag region. The bar root
// now swallows dblclick on interactive targets; empty bar area keeps
// the native drag-region maximize (an OS behavior, not a bridge call,
// so toggleMaximize must simply never fire from the dblclick path).
describe("TitleBar, double-click on controls never toggles maximize", () => {
	afterEach(() => {
		cleanup();
		(window as unknown as { window_?: unknown }).window_ = undefined;
	});

	function renderBar(onOpenHelp = vi.fn()) {
		const bridge = makeBridge();
		(window as unknown as { window_?: WindowBridge }).window_ = bridge;
		const utils = renderWithProviders(
			<TitleBar
				onToggleSidebar={() => {}}
				onGoBack={() => {}}
				onGoForward={() => {}}
				canGoBack
				canGoForward
				isMaximized={false}
				onOpenHelp={onOpenHelp}
				themeMode="light"
				onThemeChange={() => {}}
			/>,
		);
		return { bridge, onOpenHelp, ...utils };
	}

	it("dblclick on the help button is swallowed and never calls toggleMaximize; a plain click still opens help", () => {
		const { bridge, onOpenHelp } = renderBar();
		const helpBtn = screen.getByLabelText("Help Overlay");
		// fireEvent returns false when defaultPrevented.
		expect(fireEvent.doubleClick(helpBtn)).toBe(false);
		expect(bridge.toggleMaximize).not.toHaveBeenCalled();
		// The glyph span is the hit target: same protection there.
		const glyph = helpBtn.querySelector("span");
		expect(glyph?.className).toContain("no-drag");
		expect(fireEvent.doubleClick(glyph as HTMLElement)).toBe(false);
		expect(bridge.toggleMaximize).not.toHaveBeenCalled();
		// Click semantics unchanged: one click opens the overlay.
		helpBtn.click();
		expect(onOpenHelp).toHaveBeenCalledTimes(1);
	});

	it("dblclick on sidebar toggle, theme, back/forward and caption buttons is swallowed", () => {
		const { bridge } = renderBar();
		for (const label of [
			"Toggle sidebar (Ctrl+B)",
			"Current theme: Light. Click to switch to Dark.",
			"Go back",
			"Go forward",
			"Minimize",
			"Close",
		]) {
			expect(fireEvent.doubleClick(screen.getByLabelText(label))).toBe(false);
		}
		expect(bridge.toggleMaximize).not.toHaveBeenCalled();
	});

	it("dblclick on empty bar area is NOT swallowed (native maximize path preserved)", () => {
		const { bridge, container } = renderBar();
		const bar = container.querySelector(".drag-region");
		expect(bar).toBeTruthy();
		expect(fireEvent.doubleClick(bar as HTMLElement)).toBe(true);
		// Not bridge-driven: the OS drag-region behavior handles it.
		expect(bridge.toggleMaximize).not.toHaveBeenCalled();
	});

	it("every control wrapper carries no-drag (cluster, theme cluster, caption cluster)", () => {
		const { container } = renderBar();
		const toolbar = container.querySelector('[role="toolbar"]');
		expect(toolbar?.className).toContain("no-drag");
		const themeBtn = screen.getByLabelText(
			"Current theme: Light. Click to switch to Dark.",
		);
		expect(themeBtn.parentElement?.className).toContain("no-drag");
		const closeBtn = screen.getByLabelText("Close");
		expect(closeBtn.parentElement?.className).toContain("no-drag");
		// Dblclick landing on the wrapper padding is swallowed too.
		expect(fireEvent.doubleClick(toolbar as HTMLElement)).toBe(false);
		expect(fireEvent.doubleClick(themeBtn.parentElement as HTMLElement)).toBe(
			false,
		);
	});
});
