/**
 * History header explorations (H1-H5): arrangement-only variants.
 * Same mock pattern as pages/__tests__/History.test.tsx, but the store
 * under test is imported dynamically alongside the page (beforeEach
 * resets modules, so a static store import would be a second instance).
 */
import {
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
	vi.resetModules();
});

afterEach(() => {
	cleanup();
});

describe("exploration store (history fields)", () => {
	it("defaults to default layout + chars; resetHistoryExplorations restores only history fields", async () => {
		const { store } = await loadModules();
		expect(store.getHomeExplorations().historyLayout).toBe("default");
		expect(store.getHomeExplorations().subtitleUnit).toBe("chars");

		store.setHomeExplorations({
			showAssistant: true,
			historyLayout: "h3",
			subtitleUnit: "words",
		});
		store.resetHistoryExplorations();
		expect(store.getHomeExplorations().historyLayout).toBe("default");
		expect(store.getHomeExplorations().subtitleUnit).toBe("chars");
		// Non-history fields untouched by the history-only reset.
		expect(store.getHomeExplorations().showAssistant).toBe(true);

		store.setHomeExplorations({ historyLayout: "h5", subtitleUnit: "words" });
		store.resetHomeExplorations();
		expect(store.getHomeExplorations().historyLayout).toBe("default");
		expect(store.getHomeExplorations().subtitleUnit).toBe("chars");
		expect(store.getHomeExplorations().showAssistant).toBe(false);
	});
});

describe("subtitle builder", () => {
	it("chars: exact pre-exploration string (thousand separators, zero suffix omitted)", async () => {
		const { buildHistoryTodaySubtitle } = await import(
			"@/pages/history-explorations/subtitle"
		);
		expect(buildHistoryTodaySubtitle(stats, "chars")).toBe(
			"2 dictations today (1,234 chars)",
		);
		expect(buildHistoryTodaySubtitle({ ...stats, chars: 0 }, "chars")).toBe(
			"2 dictations today",
		);
	});

	it("words: exact backend total, compact display, singular at 1", async () => {
		const { buildHistoryTodaySubtitle } = await import(
			"@/pages/history-explorations/subtitle"
		);
		expect(buildHistoryTodaySubtitle(stats, "words")).toBe(
			"2 dictations today (42 words)",
		);
		expect(
			buildHistoryTodaySubtitle(
				{ count: 1, chars: 5, word_count: 1, duration: 1 },
				"words",
			),
		).toBe("1 dictations today (1 word)");
		expect(
			buildHistoryTodaySubtitle({ ...stats, word_count: 1234 }, "words"),
		).toBe("2 dictations today (1.2K+ words)");
		expect(
			buildHistoryTodaySubtitle({ ...stats, word_count: 0 }, "words"),
		).toBe("2 dictations today");
		expect(buildHistoryTodaySubtitle(null, "words")).toBe("0 dictations today");
	});
});

describe("History page layouts", () => {
	it("default: today's structure — reload in heading, favorites/clear/sort left, export right", async () => {
		installMock();
		const { HistoryPage } = await loadModules();
		renderPage(HistoryPage);
		await waitFor(() => expect(screen.getByText("newer text")).toBeTruthy());

		expect(screen.getByText("2 dictations today (1,234 chars)")).toBeTruthy();
		assertOrder(reloadBtn(), favBtn(), clearBtn(), sortTrigger(), exportBtn());
		expect(favBtn().textContent?.trim()).toBe(t("history.favorites"));
	});

	it("words unit on the default layout swaps only the subtitle suffix", async () => {
		installMock();
		const { HistoryPage, store } = await loadModules();
		store.setHomeExplorations({ subtitleUnit: "words" });
		renderPage(HistoryPage);
		await waitFor(() => expect(screen.getByText("newer text")).toBeTruthy());
		expect(screen.getByText("2 dictations today (42 words)")).toBeTruthy();
	});

	it("h1: export + reload right of title; favorites + sort left, clear-all far right last", async () => {
		installMock();
		const { HistoryPage, store } = await loadModules();
		store.setHomeExplorations({ historyLayout: "h1" });
		renderPage(HistoryPage);
		await waitFor(() => expect(screen.getByText("newer text")).toBeTruthy());

		assertOrder(exportBtn(), reloadBtn());
		assertOrder(favBtn(), sortTrigger(), clearBtn());

		const user = userEvent.setup();
		await user.click(favBtn());
		await waitFor(() =>
			expect(favBtn().getAttribute("aria-pressed")).toBe("true"),
		);
		expect(mockCall.mock.calls.some(([type]) => type === "get_favorites")).toBe(
			true,
		);
	});

	it("h2: ghost reload after subtitle; favorites handler, sort change, export menu, clear-all confirm", async () => {
		installMock();
		const { HistoryPage, store } = await loadModules();
		store.setHomeExplorations({ historyLayout: "h2" });
		renderPage(HistoryPage);
		await waitFor(() => expect(screen.getByText("newer text")).toBeTruthy());

		const subtitle = screen.getByText("2 dictations today (1,234 chars)");
		assertOrder(subtitle, reloadBtn());
		assertOrder(favBtn(), sortTrigger(), exportBtn(), clearBtn());

		const user = userEvent.setup();

		// Sort change flips row order (oldest first).
		await user.click(sortTrigger());
		await user.click(
			await screen.findByRole("option", { name: t("common.sortOldest") }),
		);
		await waitFor(() => {
			const body = document.body.textContent ?? "";
			expect(body.indexOf("older text")).toBeLessThan(
				body.indexOf("newer text"),
			);
		});

		// Export menu opens with both formats.
		await user.click(exportBtn());
		expect(
			await screen.findByRole("menuitem", { name: t("exportFormat.json") }),
		).toBeTruthy();
		expect(
			screen.getByRole("menuitem", { name: t("exportFormat.csv") }),
		).toBeTruthy();
		await user.keyboard("{Escape}");

		// Clear-all confirmation flow.
		await user.click(clearBtn());
		await screen.findByText(t("history.clearAllHistory"));
		await user.click(
			screen.getByRole("button", { name: t("history.clearAllConfirm") }),
		);
		await waitFor(() =>
			expect(
				mockCall.mock.calls.some(([type]) => type === "clear_history"),
			).toBe(true),
		);
	});

	it("h3: more menu carries export + clear-all; toolbar keeps favorites + sort only", async () => {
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
		assertOrder(reloadBtn(), favBtn(), sortTrigger());

		const user = userEvent.setup();
		await user.click(
			screen.getByRole("button", { name: t("history.moreActions") }),
		);
		const exportItem = await screen.findByRole("menuitem", {
			name: t("exportFormat.export"),
		});
		const clearItem = await screen.findByRole("menuitem", {
			name: t("history.clearAll"),
		});
		assertOrder(exportItem, clearItem);

		await user.click(clearItem);
		await screen.findByText(t("history.clearAllHistory"));
	});

	it("h4: sticky toolbar classes present; layout switch mid-scroll keeps node + scrollTop", async () => {
		installMock();
		const { HistoryPage, store } = await loadModules();
		store.setHomeExplorations({ historyLayout: "h2" });
		render(
			<TooltipProvider delayDuration={200}>
				<div
					data-testid="scroll-box"
					style={{ overflowY: "auto", height: 200 }}
				>
					<HistoryPage />
				</div>
			</TooltipProvider>,
		);
		await waitFor(() => expect(screen.getByText("newer text")).toBeTruthy());

		const box = screen.getByTestId("scroll-box");
		const rowBefore = screen.getByText("newer text");
		box.scrollTop = 120;
		expect(box.scrollTop).toBe(120);

		const { act } = await import("@testing-library/react");
		act(() => store.setHomeExplorations({ historyLayout: "h4" }));

		const toolbar = await screen.findByTestId("history-exploration-toolbar");
		expect(toolbar.className).toContain("sticky");
		expect(toolbar.className).toContain("top-0");
		expect(toolbar.className).toContain("bg-background");

		// Same scroll container node, scroll position and list row node.
		expect(screen.getByTestId("scroll-box")).toBe(box);
		expect(box.scrollTop).toBe(120);
		expect(screen.getByText("newer text")).toBe(rowBefore);
	});

	it("h5: icon-only row right (favorites, sort, export, divider, clear-all, reload last), no title attrs", async () => {
		installMock();
		const { HistoryPage, store } = await loadModules();
		store.setHomeExplorations({ historyLayout: "h5" });
		renderPage(HistoryPage);
		await waitFor(() => expect(screen.getByText("newer text")).toBeTruthy());

		const fav = favBtn();
		const sort = sortTrigger();
		const exp = exportBtn();
		const clear = clearBtn();
		const reload = reloadBtn();
		assertOrder(fav, sort, exp, clear, reload);

		// Icon-only: no visible text on the button controls.
		for (const btn of [fav, exp, clear]) {
			expect(btn.textContent?.trim()).toBe("");
			expect(btn.getAttribute("title")).toBeNull();
		}
		expect(reload.getAttribute("title")).toBeNull();
		expect(fav.getAttribute("aria-pressed")).toBe("false");

		const user = userEvent.setup();
		await user.click(fav);
		await waitFor(() => expect(fav.getAttribute("aria-pressed")).toBe("true"));
	});

	it("reload fires the manual refresh in h1 (shared ReloadButton untouched)", async () => {
		installMock();
		const { HistoryPage, store } = await loadModules();
		store.setHomeExplorations({ historyLayout: "h1" });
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

describe("DebugPanel history section", () => {
	it("layout + subtitle choices update the store; history reset leaves other fields alone", async () => {
		const { DebugPanel } = await import("@/components/debug/DebugPanel");
		const store = await import("@/pages/home-explorations/store");
		store.setHomeExplorations({ panelVisible: true, showAssistant: true });
		render(<DebugPanel />);

		fireEvent.click(screen.getByTestId("debug-history-layout-h3"));
		expect(store.getHomeExplorations().historyLayout).toBe("h3");
		fireEvent.click(screen.getByTestId("debug-history-subtitle-words"));
		expect(store.getHomeExplorations().subtitleUnit).toBe("words");

		fireEvent.click(screen.getByTestId("debug-history-reset"));
		expect(store.getHomeExplorations().historyLayout).toBe("default");
		expect(store.getHomeExplorations().subtitleUnit).toBe("chars");
		expect(store.getHomeExplorations().showAssistant).toBe(true);
	});
});
