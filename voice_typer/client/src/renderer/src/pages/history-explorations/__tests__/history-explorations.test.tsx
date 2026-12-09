/**
 * History header explorations (H3/H5 + default): arrangement-only
 * variants. Same mock pattern as pages/__tests__/History.test.tsx, but
 * the store under test is imported dynamically alongside the page
 * (beforeEach resets modules, so a static store import would be a
 * second instance).
 */
import {
	act,
	cleanup,
	fireEvent,
	render,
	screen,
	waitFor,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

// jsdom lacks PointerEvent capture APIs; Radix Select's trigger needs
// them to open + commit an option (same polyfill as History-date-groups).
if (
	typeof Element !== "undefined" &&
	typeof Element.prototype.hasPointerCapture !== "function"
) {
	Element.prototype.hasPointerCapture = function hasPointerCapture() {
		return false;
	};
	Element.prototype.setPointerCapture = function setPointerCapture() {};
	Element.prototype.releasePointerCapture = function releasePointerCapture() {};
}

import {
	hugeiconsCoreMock,
	hugeiconsReactMock,
	lastUpdatedMock,
	navigationMock,
	nextThemesMock,
	pythonMock,
	resetStableMocks,
	snackbarMock,
	sonnerMock,
	stableMocks,
} from "@/__tests__/helpers/stableMocks";
import { TooltipProvider } from "@/components/ui/tooltip";
import { t } from "@/i18n/i18n";
import type { HistoryRecord, TodayStats } from "@/types/ipc";

const { mockCall } = stableMocks;

vi.mock("@/hooks/usePython", () => pythonMock());
vi.mock("@/hooks/useSnackbar", () => snackbarMock());
vi.mock("@/hooks/useLastUpdated", () => lastUpdatedMock({ withRefresh: true }));
vi.mock("@/hooks/useNavigation", () => navigationMock());
vi.mock("@hugeicons/react", () => hugeiconsReactMock({ spreadProps: true }));
vi.mock("@hugeicons/core-free-icons", () => hugeiconsCoreMock());
vi.mock("sonner", () => sonnerMock());
vi.mock("next-themes", () => nextThemesMock());

// Spy ResizeObserver (toggle-group-ref-stability pattern): records each
// instance's callback + observed element so tests can fire synthetic
// widths at the History shell observer only (ActivityList etc. also
// observe during render).
const observerInstances: Array<{
	callback: ResizeObserverCallback;
	el: Element | null;
}> = [];
class SpyResizeObserver {
	private entry: { callback: ResizeObserverCallback; el: Element | null };
	constructor(callback: ResizeObserverCallback) {
		this.entry = { callback, el: null };
		observerInstances.push(this.entry);
	}
	observe = (el: Element) => {
		this.entry.el = el;
	};
	unobserve = vi.fn();
	disconnect = vi.fn();
}
vi.stubGlobal("ResizeObserver", SpyResizeObserver);

function fireContentWidth(width: number) {
	// The shell carries PAGE_SHELL_CLASS (max-w-4xl).
	const inst = observerInstances.find((o) =>
		o.el?.classList.contains("max-w-4xl"),
	);
	if (!inst) throw new Error("no shell ResizeObserver instance recorded");
	act(() => {
		inst.callback(
			[{ contentRect: { width } } as unknown as ResizeObserverEntry],
			inst as unknown as ResizeObserver,
		);
	});
}

const stats: TodayStats = {
	count: 2,
	chars: 1234,
	word_count: 42,
	duration: 60,
};

function sampleRecord(overrides: Partial<HistoryRecord> = {}): HistoryRecord {
	return {
		id: 1,
		text: "newer text",
		timestamp: new Date().toISOString(),
		duration: 1,
		model: "tiny",
		device: "cpu",
		word_count: 2,
		char_count: 11,
		favorite: 0,
		language: "en",
		...overrides,
	};
}

function installEmptyMock() {
	mockCall.mockImplementation((type: string) => {
		if (type === "get_history") return Promise.resolve([]);
		if (type === "get_favorites") return Promise.resolve([]);
		if (type === "get_today_stats")
			return Promise.resolve({
				count: 0,
				chars: 0,
				word_count: 0,
				duration: 0,
			});
		if (type === "get_history_count") return Promise.resolve({ count: 0 });
		return Promise.resolve({});
	});
}

function installMock(todayStats: TodayStats = stats) {
	mockCall.mockImplementation((type: string) => {
		if (type === "get_history")
			return Promise.resolve([
				sampleRecord({ id: 2, text: "newer text" }),
				sampleRecord({
					id: 1,
					text: "older text",
					timestamp: new Date(Date.now() - 60_000).toISOString(),
				}),
			]);
		if (type === "get_favorites") return Promise.resolve([]);
		if (type === "get_today_stats") return Promise.resolve(todayStats);
		if (type === "get_history_count") return Promise.resolve({ count: 2 });
		if (type === "clear_history") return Promise.resolve({});
		return Promise.resolve({});
	});
}

async function loadModules() {
	const [{ default: HistoryPage }, store] = await Promise.all([
		import("@/pages/History"),
		import("@/pages/home-explorations/store"),
	]);
	return { HistoryPage, store };
}

function renderPage(HistoryPage: React.ComponentType) {
	return render(
		<TooltipProvider delayDuration={200}>
			<HistoryPage />
		</TooltipProvider>,
	);
}

function favBtn() {
	return screen.getByRole("button", { name: t("history.favorites") });
}
function clearBtn() {
	return screen.getByRole("button", { name: t("history.clearAllAria") });
}
function exportBtn() {
	return screen.getByRole("button", { name: t("exportFormat.export") });
}
function reloadBtn() {
	return screen.getByRole("button", { name: t("common.refreshAria") });
}
function sortTrigger() {
	return screen.getByRole("combobox", { name: t("common.sortAria") });
}
function dotsBtn() {
	return screen.getByRole("button", { name: t("history.moreActions") });
}

function assertOrder(...els: HTMLElement[]) {
	for (let i = 0; i + 1 < els.length; i++) {
		const a = els[i] as HTMLElement;
		const b = els[i + 1] as HTMLElement;
		expect(
			a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING,
		).toBeTruthy();
	}
}

beforeEach(() => {
	resetStableMocks();
	localStorage.clear();
	observerInstances.length = 0;
	vi.resetModules();
});

afterEach(() => {
	cleanup();
});

describe("exploration store (history fields)", () => {
	it("defaults to h5 layout; resetHistoryExplorations restores only history fields", async () => {
		const { store } = await loadModules();
		expect(store.getHomeExplorations().historyLayout).toBe("h5");
		expect(store.getHomeExplorations()).not.toHaveProperty("subtitleUnit");

		store.setHomeExplorations({
			showAssistant: true,
			historyLayout: "h3",
		});
		store.resetHistoryExplorations();
		expect(store.getHomeExplorations().historyLayout).toBe("h5");
		// Non-history fields untouched by the history-only reset.
		expect(store.getHomeExplorations().showAssistant).toBe(true);

		store.setHomeExplorations({ historyLayout: "h3" });
		store.resetHomeExplorations();
		expect(store.getHomeExplorations().historyLayout).toBe("h5");
		expect(store.getHomeExplorations().showAssistant).toBe(false);
	});
});

describe("subtitle builder", () => {
	it("words (permanent): exact backend total, compact display, singular at 1", async () => {
		const { buildHistoryTodaySubtitle } = await import(
			"@/pages/history-explorations/subtitle"
		);
		expect(buildHistoryTodaySubtitle(stats)).toBe(
			"2 dictations today (42 words)",
		);
		expect(
			buildHistoryTodaySubtitle({
				count: 1,
				chars: 5,
				word_count: 1,
				duration: 1,
			}),
		).toBe("1 dictations today (1 word)");
		expect(buildHistoryTodaySubtitle({ ...stats, word_count: 1234 })).toBe(
			"2 dictations today (1.2K+ words)",
		);
		expect(buildHistoryTodaySubtitle({ ...stats, word_count: 0 })).toBe(
			"2 dictations today",
		);
		expect(
			buildHistoryTodaySubtitle({
				count: 0,
				chars: 0,
				word_count: 0,
				duration: 0,
			}),
		).toBe("0 dictations today");
		expect(buildHistoryTodaySubtitle(null)).toBe("0 dictations today");
	});
});

describe("History page layouts", () => {
	it("default: today's structure — reload in heading, favorites/clear/sort left, export right", async () => {
		installMock();
		const { HistoryPage, store } = await loadModules();
		store.setHomeExplorations({ historyLayout: "default" });
		renderPage(HistoryPage);
		await waitFor(() => expect(screen.getByText("newer text")).toBeTruthy());

		expect(screen.getByText("2 dictations today (42 words)")).toBeTruthy();
		assertOrder(reloadBtn(), favBtn(), clearBtn(), sortTrigger(), exportBtn());
		expect(favBtn().textContent?.trim()).toBe(t("history.favorites"));
	});

	it("h3: reload alone on heading row (Default props); dots far right of toolbar row, 32px square; menu carries export + clear-all", async () => {
		installMock();
		const { HistoryPage, store } = await loadModules();
		store.setHomeExplorations({ historyLayout: "h3" });
		renderPage(HistoryPage);
		await waitFor(() => expect(screen.getByText("newer text")).toBeTruthy());

		// Neither Export nor Clear All renders as a toolbar button.
		expect(
			screen.queryByRole("button", { name: t("exportFormat.export") }),
		).toBeNull();
		expect(
			screen.queryByRole("button", { name: t("history.clearAllAria") }),
		).toBeNull();
		// DOM order: heading reload (row 1) → favorites → sort → dots (row 2 far right).
		assertOrder(reloadBtn(), favBtn(), sortTrigger(), dotsBtn());

		// Reload keeps the Default LastUpdatedIndicator props: native title
		// tooltip (H5's tooltip-only reload has none).
		expect(reloadBtn().getAttribute("title")).toContain(
			t("common.refreshAria"),
		);

		// Square trigger at the toolbar row height: sort is h-8 (32px) and
		// the dots button is size-8 (32x32); ms-auto pins it far right.
		expect(sortTrigger().className).toContain("data-[size=sm]:h-8");
		expect(dotsBtn().className).toContain("size-8");
		expect(dotsBtn().className).toContain("ms-auto");
		expect(dotsBtn().getAttribute("aria-haspopup")).toBe("menu");
		expect(dotsBtn().getAttribute("aria-expanded")).toBe("false");

		const dots = dotsBtn();
		const user = userEvent.setup();
		await user.click(dots);
		const exportItem = await screen.findByRole("menuitem", {
			name: t("exportFormat.export"),
		});
		const clearItem = await screen.findByRole("menuitem", {
			name: t("history.clearAll"),
		});
		assertOrder(exportItem, clearItem);
		// Shared HistoryMoreMenu: no separator, 2px item gap, both items
		// carry an icon, and Clear All is a NORMAL item (no destructive).
		expect(screen.queryByRole("separator")).toBeNull();
		expect(
			document.querySelector('[data-slot="dropdown-menu-separator"]'),
		).toBeNull();
		const menu = screen.getByRole("menu");
		expect(menu.className).toContain("gap-0.5");
		for (const item of [exportItem, clearItem]) {
			expect(item.querySelector('[data-testid="hugeicon"]')).not.toBeNull();
		}
		expect(clearItem.getAttribute("data-variant")).toBe("default");
		expect(clearItem.className.split(" ")).not.toContain("text-destructive");
		// While the menu is open Radix aria-hides the page outside it, so
		// re-querying the button by role fails; assert on the captured node.
		expect(dots.getAttribute("aria-expanded")).toBe("true");

		await user.click(clearItem);
		await screen.findByText(t("history.clearAllHistory"));
	});

	it("h3 keyboard: ArrowDown opens and focuses first item, arrows move, Escape closes and refocuses dots", async () => {
		installMock();
		const { HistoryPage, store } = await loadModules();
		store.setHomeExplorations({ historyLayout: "h3" });
		renderPage(HistoryPage);
		await waitFor(() => expect(screen.getByText("newer text")).toBeTruthy());

		const dots = dotsBtn();
		const user = userEvent.setup();
		dots.focus();
		await user.keyboard("{ArrowDown}");

		const exportItem = await screen.findByRole("menuitem", {
			name: t("exportFormat.export"),
		});
		const clearItem = await screen.findByRole("menuitem", {
			name: t("history.clearAll"),
		});
		// Keyboard-open (ArrowDown on the trigger) focuses the first item.
		await waitFor(() => expect(exportItem).toHaveFocus());
		await user.keyboard("{ArrowDown}");
		await waitFor(() => expect(clearItem).toHaveFocus());
		// Loop wraps (shared dropdown wrapper loop=true).
		await user.keyboard("{ArrowDown}");
		await waitFor(() => expect(exportItem).toHaveFocus());

		await user.keyboard("{Escape}");
		expect(screen.queryByRole("menu")).toBeNull();
		await waitFor(() => expect(dots).toHaveFocus());
		expect(dots.getAttribute("aria-expanded")).toBe("false");
	});

	it("h3 keyboard: Enter and Space open the menu; Tab from sort reaches dots next", async () => {
		installMock();
		const { HistoryPage, store } = await loadModules();
		store.setHomeExplorations({ historyLayout: "h3" });
		renderPage(HistoryPage);
		await waitFor(() => expect(screen.getByText("newer text")).toBeTruthy());

		const user = userEvent.setup();

		// Tab order follows DOM/visual order: sort → dots (last in row).
		sortTrigger().focus();
		await user.tab();
		expect(dotsBtn()).toHaveFocus();

		await user.keyboard("{Enter}");
		expect(
			await screen.findByRole("menuitem", { name: t("exportFormat.export") }),
		).toBeTruthy();
		await user.keyboard("{Escape}");
		expect(screen.queryByRole("menu")).toBeNull();

		await waitFor(() => expect(dotsBtn()).toHaveFocus());
		await user.keyboard(" ");
		expect(
			await screen.findByRole("menuitem", { name: t("history.clearAll") }),
		).toBeTruthy();
		await user.keyboard("{Escape}");
		expect(screen.queryByRole("menu")).toBeNull();
	});

	it("h3: export submenu and clear-all both disabled at zero records", async () => {
		installEmptyMock();
		const { HistoryPage, store } = await loadModules();
		store.setHomeExplorations({ historyLayout: "h3" });
		renderPage(HistoryPage);
		await waitFor(() =>
			expect(screen.getByText(t("history.noTranscriptions"))).toBeTruthy(),
		);

		const user = userEvent.setup();
		await user.click(dotsBtn());
		const exportItem = await screen.findByRole("menuitem", {
			name: t("exportFormat.export"),
		});
		const clearItem = await screen.findByRole("menuitem", {
			name: t("history.clearAll"),
		});
		expect(exportItem.getAttribute("data-disabled")).not.toBeNull();
		expect(clearItem.getAttribute("data-disabled")).not.toBeNull();
	});

	it("switching default <-> h3 keeps heading reload + list row nodes mounted (spin state survives)", async () => {
		installMock();
		const { HistoryPage, store } = await loadModules();
		store.setHomeExplorations({ historyLayout: "default" });
		renderPage(HistoryPage);
		await waitFor(() => expect(screen.getByText("newer text")).toBeTruthy());

		const reload = reloadBtn();
		const iconSpan = screen.getByTestId("reload-button-icon");
		const row = screen.getByText("newer text");

		const { act } = await import("@testing-library/react");
		act(() => store.setHomeExplorations({ historyLayout: "h3" }));
		expect(reloadBtn()).toBe(reload);
		expect(screen.getByTestId("reload-button-icon")).toBe(iconSpan);
		expect(screen.getByText("newer text")).toBe(row);

		act(() => store.setHomeExplorations({ historyLayout: "default" }));
		expect(reloadBtn()).toBe(reload);
		expect(screen.getByTestId("reload-button-icon")).toBe(iconSpan);
		expect(screen.getByText("newer text")).toBe(row);
	});

	it("h5: row order constant is favorites, sort, reload, more", async () => {
		const { H5_ROW_ORDER } = await import(
			"@/pages/history-explorations/HistoryExplorationHeading"
		);
		expect(H5_ROW_ORDER).toEqual(["favorites", "sort", "reload", "more"]);
	});

	it("h5 compact: icon-only row (favorites, sort, reload, more), no export/clear buttons or divider, no title attrs", async () => {
		installMock();
		const { HistoryPage, store } = await loadModules();
		store.setHomeExplorations({ historyLayout: "h5" });
		renderPage(HistoryPage);
		await waitFor(() => expect(screen.getByText("newer text")).toBeTruthy());

		const fav = favBtn();
		const sort = sortTrigger();
		const reload = reloadBtn();
		const dots = dotsBtn();
		assertOrder(fav, sort, reload, dots);

		// Export and Clear All are NOT row buttons anymore.
		expect(
			screen.queryByRole("button", { name: t("exportFormat.export") }),
		).toBeNull();
		expect(
			screen.queryByRole("button", { name: t("history.clearAllAria") }),
		).toBeNull();
		expect(
			document.querySelector('[data-slot="dropdown-menu-separator"]'),
		).toBeNull();

		// Icon-only: no visible text, no native title tooltips.
		for (const btn of [fav, reload, dots]) {
			expect(btn.textContent?.trim()).toBe("");
			expect(btn.getAttribute("title")).toBeNull();
		}
		expect(fav.getAttribute("aria-pressed")).toBe("false");
		// More trigger: icon-sm square (32px) with menu semantics.
		expect(dots.className).toContain("size-8");
		expect(dots.getAttribute("aria-haspopup")).toBe("menu");
		expect(dots.getAttribute("aria-expanded")).toBe("false");

		const user = userEvent.setup();
		await user.click(fav);
		await waitFor(() => expect(fav.getAttribute("aria-pressed")).toBe("true"));
	});

	it("h5 more menu: Export then Clear All (normal item, icons, no separator), confirm dialog copy + safe focus", async () => {
		installMock();
		const { HistoryPage, store } = await loadModules();
		store.setHomeExplorations({ historyLayout: "h5" });
		renderPage(HistoryPage);
		await waitFor(() => expect(screen.getByText("newer text")).toBeTruthy());

		const dots = dotsBtn();
		const user = userEvent.setup();
		await user.click(dots);
		const exportItem = await screen.findByRole("menuitem", {
			name: t("exportFormat.export"),
		});
		const clearItem = await screen.findByRole("menuitem", {
			name: t("history.clearAll"),
		});
		assertOrder(exportItem, clearItem);
		expect(screen.getByRole("menu").className).toContain("gap-0.5");
		expect(screen.queryByRole("separator")).toBeNull();
		for (const item of [exportItem, clearItem]) {
			expect(item.querySelector('[data-testid="hugeicon"]')).not.toBeNull();
		}
		expect(clearItem.getAttribute("data-variant")).toBe("default");
		expect(clearItem.className.split(" ")).not.toContain("text-destructive");
		expect(dots.getAttribute("aria-expanded")).toBe("true");

		await user.click(clearItem);
		await screen.findByText(t("history.clearAllHistory"));
		expect(screen.getByText(t("history.clearAllMessage"))).toBeTruthy();
		// Safe default: the Cancel (non-destructive) button takes focus.
		await waitFor(() =>
			expect(
				screen.getByRole("button", { name: t("common.cancel") }),
			).toHaveFocus(),
		);
	});

	it("h5 keyboard: Tab from reload reaches more; ArrowDown opens, arrows move, Escape refocuses dots", async () => {
		installMock();
		const { HistoryPage, store } = await loadModules();
		store.setHomeExplorations({ historyLayout: "h5" });
		renderPage(HistoryPage);
		await waitFor(() => expect(screen.getByText("newer text")).toBeTruthy());

		const user = userEvent.setup();
		reloadBtn().focus();
		await user.tab();
		expect(dotsBtn()).toHaveFocus();

		await user.keyboard("{ArrowDown}");
		const exportItem = await screen.findByRole("menuitem", {
			name: t("exportFormat.export"),
		});
		const clearItem = await screen.findByRole("menuitem", {
			name: t("history.clearAll"),
		});
		await waitFor(() => expect(exportItem).toHaveFocus());
		await user.keyboard("{ArrowDown}");
		await waitFor(() => expect(clearItem).toHaveFocus());
		await user.keyboard("{Escape}");
		expect(screen.queryByRole("menu")).toBeNull();
		await waitFor(() => expect(dotsBtn()).toHaveFocus());
	});

	it("reload fires the manual refresh in h3 (shared ReloadButton untouched)", async () => {
		installMock();
		const { HistoryPage, store } = await loadModules();
		store.setHomeExplorations({ historyLayout: "h3" });
		renderPage(HistoryPage);
		await waitFor(() => expect(screen.getByText("newer text")).toBeTruthy());

		const before = mockCall.mock.calls.filter(
			([type]) => type === "get_history",
		).length;
		const user = userEvent.setup();
		await user.click(reloadBtn());
		await waitFor(() => {
			const after = mockCall.mock.calls.filter(
				([type]) => type === "get_history",
			).length;
			expect(after).toBeGreaterThan(before);
		});
	});
});

describe("h5Mode (pure hysteresis)", () => {
	it("table incl flap zone and degenerate widths", async () => {
		const {
			nextH5Mode,
			H5_REGULAR_MIN_CONTENT_PX: BP,
			H5_HYSTERESIS_PX: HY,
		} = await import("@/pages/history-explorations/h5Mode");
		// Widest locale (es) labeled row = 398px at 7px/char + 42 margin.
		expect(BP).toBe(440);
		expect(HY).toBe(8);
		expect(nextH5Mode("compact", BP - 1)).toBe("compact");
		expect(nextH5Mode("compact", BP)).toBe("regular");
		expect(nextH5Mode("compact", 1200)).toBe("regular");
		expect(nextH5Mode("compact", 0)).toBe("compact");
		expect(nextH5Mode("regular", BP - 1)).toBe("regular");
		expect(nextH5Mode("regular", BP - HY)).toBe("regular");
		expect(nextH5Mode("regular", BP - HY - 1)).toBe("compact");
		expect(nextH5Mode("regular", 0)).toBe("compact");
		expect(nextH5Mode("regular", Number.NaN)).toBe("compact");
	});
});

describe("h5 responsive modes", () => {
	it("compact icon row by default; regular labels at >=440 content width; hysteresis holds; pressed preserved", async () => {
		installMock();
		const { HistoryPage, store } = await loadModules();
		store.setHomeExplorations({ historyLayout: "h5" });
		renderPage(HistoryPage);
		await waitFor(() => expect(screen.getByText("newer text")).toBeTruthy());

		const user = userEvent.setup();
		// Compact: icon-only favorites, shared tooltip on hover.
		expect(favBtn().textContent?.trim()).toBe("");
		await user.hover(favBtn());
		expect(await screen.findByRole("tooltip")).toBeTruthy();
		await user.click(favBtn());
		await waitFor(() =>
			expect(favBtn().getAttribute("aria-pressed")).toBe("true"),
		);

		// Regular: labels shown, sort shows the current value's label.
		fireContentWidth(800);
		await waitFor(() =>
			expect(favBtn().textContent?.trim()).toBe(t("history.favorites")),
		);
		expect(sortTrigger().textContent).toContain(t("common.sortNewest"));
		// Reload and More stay icon-only; Export/Clear All are not row buttons.
		expect(reloadBtn().textContent?.trim()).toBe("");
		expect(dotsBtn().textContent?.trim()).toBe("");
		expect(
			screen.queryByRole("button", { name: t("exportFormat.export") }),
		).toBeNull();
		expect(
			screen.queryByRole("button", { name: t("history.clearAllAria") }),
		).toBeNull();
		expect(favBtn().getAttribute("aria-pressed")).toBe("true");
		// No native titles on any row control; labeled buttons carry no
		// shared tooltip (hovering Favorites shows none).
		for (const b of [favBtn(), reloadBtn(), dotsBtn()]) {
			expect(b.getAttribute("title")).toBeNull();
		}
		await user.hover(favBtn());
		expect(screen.queryByRole("tooltip")).toBeNull();
		assertOrder(favBtn(), sortTrigger(), reloadBtn(), dotsBtn());

		// Flap zone: 439 keeps regular; 431 (below BP-8) drops to compact.
		fireContentWidth(439);
		expect(favBtn().textContent?.trim()).toBe(t("history.favorites"));
		fireContentWidth(431);
		await waitFor(() => expect(favBtn().textContent?.trim()).toBe(""));
		expect(favBtn().getAttribute("aria-pressed")).toBe("true");
	});

	it("mode flip keeps the reload node mounted (rotation state survives)", async () => {
		installMock();
		const { HistoryPage, store } = await loadModules();
		store.setHomeExplorations({ historyLayout: "h5" });
		renderPage(HistoryPage);
		await waitFor(() => expect(screen.getByText("newer text")).toBeTruthy());

		const reload = reloadBtn();
		const iconSpan = screen.getByTestId("reload-button-icon");
		const user = userEvent.setup();
		await user.click(reload);

		fireContentWidth(800);
		await waitFor(() =>
			expect(favBtn().textContent?.trim()).toBe(t("history.favorites")),
		);
		expect(reloadBtn()).toBe(reload);
		expect(screen.getByTestId("reload-button-icon")).toBe(iconSpan);

		fireContentWidth(400);
		await waitFor(() => expect(favBtn().textContent?.trim()).toBe(""));
		expect(reloadBtn()).toBe(reload);
		expect(screen.getByTestId("reload-button-icon")).toBe(iconSpan);
	});

	it("regular mode: no export/clear row buttons; more menu items both disabled at zero records", async () => {
		installEmptyMock();
		const { HistoryPage, store } = await loadModules();
		store.setHomeExplorations({ historyLayout: "h5" });
		renderPage(HistoryPage);
		await waitFor(() =>
			expect(screen.getByText(t("history.noTranscriptions"))).toBeTruthy(),
		);

		fireContentWidth(800);
		await waitFor(() =>
			expect(favBtn().textContent?.trim()).toBe(t("history.favorites")),
		);
		expect(
			screen.queryByRole("button", { name: t("exportFormat.export") }),
		).toBeNull();
		expect(
			screen.queryByRole("button", { name: t("history.clearAllAria") }),
		).toBeNull();

		const user = userEvent.setup();
		await user.click(dotsBtn());
		const exportItem = await screen.findByRole("menuitem", {
			name: t("exportFormat.export"),
		});
		const clearItem = await screen.findByRole("menuitem", {
			name: t("history.clearAll"),
		});
		expect(exportItem.getAttribute("data-disabled")).not.toBeNull();
		expect(clearItem.getAttribute("data-disabled")).not.toBeNull();
	});
});

describe("DebugPanel history section", () => {
	it("layout choice updates the store; history reset leaves other fields alone", async () => {
		const { DebugPanel } = await import("@/components/debug/DebugPanel");
		const store = await import("@/pages/home-explorations/store");
		store.setHomeExplorations({ panelVisible: true, showAssistant: true });
		render(<DebugPanel />);

		// H1/H2/H4 layouts and the subtitle-unit control are gone.
		expect(screen.queryByTestId("debug-history-layout-h1")).toBeNull();
		expect(screen.queryByTestId("debug-history-layout-h2")).toBeNull();
		expect(screen.queryByTestId("debug-history-layout-h4")).toBeNull();
		expect(screen.queryByTestId("debug-history-subtitle-words")).toBeNull();
		expect(screen.queryByTestId("debug-history-subtitle-chars")).toBeNull();

		fireEvent.click(screen.getByTestId("debug-history-layout-h3"));
		expect(store.getHomeExplorations().historyLayout).toBe("h3");

		fireEvent.click(screen.getByTestId("debug-history-reset"));
		expect(store.getHomeExplorations().historyLayout).toBe("h5");
		expect(store.getHomeExplorations().showAssistant).toBe(true);
	});
});
