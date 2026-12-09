/**
 * History page tests, , ,  regression coverage.
 *
 * : Favorites toggle exposes aria-pressed + a stable accessible
 *        name containing the visible "Favorites" text (Label-in-Name).
 *
 * : doExport honours the active search/favorites filter —
 *        branches on searchQuery / favoritesOnly to call search_history
 *        / get_favorites (with paging) instead of always calling
 *        get_history. Fires an info toast when exporting a filtered
 *        subset.
 *
 * : handleClearAll is unambiguous under an active filter —
 *        skips the `records.length === 0` short-circuit using the
 *        cached stats count (visible list may be empty while the
 *        total is not) and shows a clearer confirmation message that
 *        ALL history (including hidden entries) will be deleted.
 *
 * Mock strategy mirrors Home.test.tsx, usePython is mocked so the
 * cache hook's IPC calls are intercepted by `mockCall`, and
 * usePythonEvent is a no-op (the page keeps its debounce wrapper +
 * usePythonEvent calls for the R7-F13 source-level contract).
 *
 *  export tests exercise the `useHistoryExport` hook directly via
 * `renderHook` because the Radix DropdownMenu used by ExportFormatMenu
 * requires real pointer events (fireEvent.click alone doesn't open the
 * menu in the jsdom test environment, a known limitation shared with
 * the pre-existing rw1 "History export null-safe" test).
 */
import {
	act,
	cleanup,
	fireEvent,
	render,
	renderHook,
	screen,
	waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

// Shared stable-mocks preamble (see helpers/stableMocks.tsx): the
// assertable singletons + one vi.mock line per module. useLastUpdated
// carries the withRefresh runner (the export tests exercise it via
// renderHook).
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

const { mockCall, mockPythonEvent } = stableMocks;

vi.mock("@/hooks/usePython", () => pythonMock());
vi.mock("@/hooks/useSnackbar", () => snackbarMock());
vi.mock("@/hooks/useLastUpdated", () => lastUpdatedMock({ withRefresh: true }));
vi.mock("@/hooks/useNavigation", () => navigationMock());
vi.mock("@hugeicons/react", () => hugeiconsReactMock({ spreadProps: true }));
vi.mock("@hugeicons/core-free-icons", () => hugeiconsCoreMock());
vi.mock("sonner", () => sonnerMock());
vi.mock("next-themes", () => nextThemesMock());

import { toast } from "sonner";
import { t } from "@/i18n/i18n";
import arLocales from "@/i18n/translations/ar.json";
import deLocales from "@/i18n/translations/de.json";
import enLocales from "@/i18n/translations/en.json";
import esLocales from "@/i18n/translations/es.json";
import frLocales from "@/i18n/translations/fr.json";
import hiLocales from "@/i18n/translations/hi.json";
import ruLocales from "@/i18n/translations/ru.json";
import zhLocales from "@/i18n/translations/zh.json";
import { useGlobalSearch } from "@/stores/useGlobalSearch";
import type { HistoryRecord, TodayStats, WindowBridge } from "@/types/ipc";

const sampleRecord = (
	overrides: Partial<HistoryRecord> = {},
): HistoryRecord => ({
	id: 1,
	text: "hello world",
	timestamp: new Date().toISOString(),
	duration: 1,
	model: "tiny",
	device: "cpu",
	word_count: 2,
	char_count: 11,
	favorite: 0,
	language: "en",
	...overrides,
});

const zeroStats: TodayStats = {
	count: 0,
	chars: 0,
	word_count: 0,
	duration: 0,
};
beforeEach(() => {
	// Reset the shared singletons (mockCall, mockPythonEvent, toast,
	// showSnack, …), replaces the old clearAllMocks + per-fn resets.
	resetStableMocks();
	localStorage.clear();
	// Reset the global search store, the History page now reads its
	// query from here, so a leaked query between tests would skew
	// filtering/load behavior.
	useGlobalSearch.setState({ query: "" });
	vi.resetModules();
	// Reset the module-level cache so tests don't leak state.
	vi.doMock("@/pages/history/hooks/useHistoryCache", async () => {
		const actual = await vi.importActual<
			typeof import("@/pages/history/hooks/useHistoryCache")
		>("@/pages/history/hooks/useHistoryCache");
		return { ...actual };
	});
});

afterEach(() => {
	cleanup();
	(window as unknown as { window_?: unknown }).window_ = undefined;
});

//

describe("BG-51: Favorites toggle exposes aria-pressed + stable accessible name", () => {
	it("renders the Favorites button with aria-pressed=false initially", async () => {
		mockCall.mockImplementation((type: string) => {
			if (type === "get_history") return Promise.resolve([sampleRecord()]);
			if (type === "get_today_stats") return Promise.resolve(zeroStats);
			return Promise.resolve({});
		});

		const { setHomeExplorations } = await import(
			"@/pages/home-explorations/store"
		);
		setHomeExplorations({ historyLayout: "default" });
		const { default: HistoryPage } = await import("@/pages/History");
		render(<HistoryPage />);

		await waitFor(() => {
			expect(screen.getByText("hello world")).toBeTruthy();
		});

		const favBtn = screen.getByRole("button", { name: t("history.favorites") });
		expect(favBtn).toBeTruthy();
		//aria-pressed conveys the toggle state.
		expect(favBtn.getAttribute("aria-pressed")).toBe("false");
		//the accessible name matches the visible label (Label-in-Name).
		expect(favBtn.textContent?.trim()).toBe(t("history.favorites"));
	});

	it("toggles aria-pressed to true when the favorites filter is activated", async () => {
		// When favoritesOnly is toggled on, load() calls get_favorites.
		// Return an empty list so the EmptyState renders without errors.
		mockCall.mockImplementation((type: string) => {
			if (type === "get_history") return Promise.resolve([sampleRecord()]);
			if (type === "get_favorites") return Promise.resolve([]);
			if (type === "get_today_stats") return Promise.resolve(zeroStats);
			return Promise.resolve({});
		});

		const { setHomeExplorations } = await import(
			"@/pages/home-explorations/store"
		);
		setHomeExplorations({ historyLayout: "default" });
		const { default: HistoryPage } = await import("@/pages/History");
		render(<HistoryPage />);

		await waitFor(() => {
			expect(screen.getByText("hello world")).toBeTruthy();
		});

		const favBtn = screen.getByRole("button", { name: t("history.favorites") });
		expect(favBtn.getAttribute("aria-pressed")).toBe("false");

		fireEvent.click(favBtn);

		// After click, the favorites filter is active, aria-pressed flips
		// to "true" and the accessible name stays "Favorites" (no swap).
		await waitFor(() => {
			expect(favBtn.getAttribute("aria-pressed")).toBe("true");
		});
		expect(favBtn.textContent?.trim()).toBe(t("history.favorites"));
	});
});

//

describe("BG-52: doExport honours active search/favorites filter", () => {
	it("calls get_history when no filter is active (original behavior)", async () => {
		mockCall.mockImplementation((type: string) => {
			if (type === "get_history") return Promise.resolve([sampleRecord()]);
			return Promise.resolve({});
		});

		const exportHistory = vi
			.fn()
			.mockResolvedValue({ success: true, path: "/tmp/history.json" });
		(window as unknown as { window_: Partial<WindowBridge> }).window_ = {
			exportHistory,
		};

		//doExport is extracted to useHistoryExport. We exercise
		// the hook directly so the test doesn't depend on Radix menu
		// pointer-event behaviour (which jsdom doesn't fully simulate).
		const { useHistoryExport } = await import(
			"@/pages/history/hooks/useHistoryExport"
		);
		const { result } = renderHook(() =>
			useHistoryExport({
				call: mockCall,
				records: [sampleRecord()],
				sortOrder: "newest",
				searchQuery: "",
				favoritesOnly: false,
			}),
		);

		await result.current.doExport("json");

		const getHistoryCalls = mockCall.mock.calls.filter(
			(args: unknown[]) => args[0] === "get_history",
		);
		const searchHistoryCalls = mockCall.mock.calls.filter(
			(args: unknown[]) => args[0] === "search_history",
		);
		const getFavoritesCalls = mockCall.mock.calls.filter(
			(args: unknown[]) => args[0] === "get_favorites",
		);
		// get_history is called (export paging).
		expect(getHistoryCalls.length).toBeGreaterThanOrEqual(1);
		// search_history + get_favorites are NEVER called without an active filter.
		expect(searchHistoryCalls.length).toBe(0);
		expect(getFavoritesCalls.length).toBe(0);
		// The predecessor bridge was invoked.
		expect(exportHistory).toHaveBeenCalledTimes(1);
		// No filter toast fires when no filter is active.
		expect(toast.info).not.toHaveBeenCalled();
	});

	it("calls search_history when a search query is active", async () => {
		mockCall.mockImplementation((type: string) => {
			if (type === "search_history")
				return Promise.resolve([sampleRecord({ text: "hello match" })]);
			return Promise.resolve({});
		});

		const exportHistory = vi
			.fn()
			.mockResolvedValue({ success: true, path: "/tmp/history.json" });
		(window as unknown as { window_: Partial<WindowBridge> }).window_ = {
			exportHistory,
		};

		const { useHistoryExport } = await import(
			"@/pages/history/hooks/useHistoryExport"
		);
		const { result } = renderHook(() =>
			useHistoryExport({
				call: mockCall,
				records: [sampleRecord({ text: "hello match" })],
				sortOrder: "newest",
				searchQuery: "hello",
				favoritesOnly: false,
			}),
		);

		await result.current.doExport("json");

		const searchHistoryCalls = mockCall.mock.calls.filter(
			(args: unknown[]) => args[0] === "search_history",
		);
		const getHistoryCalls = mockCall.mock.calls.filter(
			(args: unknown[]) => args[0] === "get_history",
		);
		//search_history is called (export paging under the
		// active search filter), get_history is NOT.
		expect(searchHistoryCalls.length).toBeGreaterThanOrEqual(1);
		expect(getHistoryCalls.length).toBe(0);
		expect(exportHistory).toHaveBeenCalledTimes(1);
	});

	it("calls get_favorites when favorites filter is active", async () => {
		mockCall.mockImplementation((type: string) => {
			if (type === "get_favorites")
				return Promise.resolve([
					sampleRecord({ text: "favorite entry", favorite: 1 }),
				]);
			return Promise.resolve({});
		});

		const exportHistory = vi
			.fn()
			.mockResolvedValue({ success: true, path: "/tmp/history.json" });
		(window as unknown as { window_: Partial<WindowBridge> }).window_ = {
			exportHistory,
		};

		const { useHistoryExport } = await import(
			"@/pages/history/hooks/useHistoryExport"
		);
		const { result } = renderHook(() =>
			useHistoryExport({
				call: mockCall,
				records: [sampleRecord({ text: "favorite entry", favorite: 1 })],
				sortOrder: "newest",
				searchQuery: "",
				favoritesOnly: true,
			}),
		);

		await result.current.doExport("json");

		const getFavoritesCalls = mockCall.mock.calls.filter(
			(args: unknown[]) => args[0] === "get_favorites",
		);
		const getHistoryCalls = mockCall.mock.calls.filter(
			(args: unknown[]) => args[0] === "get_history",
		);
		//get_favorites is called (export paging under the
		// active favorites filter), get_history is NOT.
		expect(getFavoritesCalls.length).toBeGreaterThanOrEqual(1);
		expect(getHistoryCalls.length).toBe(0);
		expect(exportHistory).toHaveBeenCalledTimes(1);
	});

	it("fires an info toast when exporting a filtered subset", async () => {
		mockCall.mockImplementation((type: string) => {
			if (type === "search_history")
				return Promise.resolve([sampleRecord({ text: "hello match" })]);
			return Promise.resolve({});
		});

		const exportHistory = vi
			.fn()
			.mockResolvedValue({ success: true, path: "/tmp/history.json" });
		(window as unknown as { window_: Partial<WindowBridge> }).window_ = {
			exportHistory,
		};

		const { useHistoryExport } = await import(
			"@/pages/history/hooks/useHistoryExport"
		);
		const { result } = renderHook(() =>
			useHistoryExport({
				call: mockCall,
				records: [sampleRecord({ text: "hello match" })],
				sortOrder: "newest",
				searchQuery: "hello",
				favoritesOnly: false,
			}),
		);

		await result.current.doExport("json");

		//filtered export fires an info toast so the user knows the
		// exported file reflects the active filter (not the full history).
		expect(toast.info).toHaveBeenCalledWith(t("history.exportFilteredToast"));
	});
});

//

describe("BG-53: Clear All under active filter is unambiguous", () => {
	it("shows the filter-aware confirmation message when a filter is active", async () => {
		// Visible records: empty (favorites filter active). Total stats: 5.
		//the short-circuit must NOT fire here (totalCount > 0),
		// and the confirmation message must call out hidden entries.
		mockCall.mockImplementation((type: string) => {
			if (type === "get_history") return Promise.resolve([sampleRecord()]);
			if (type === "get_favorites") return Promise.resolve([]);
			if (type === "get_today_stats")
				return Promise.resolve({
					count: 5,
					chars: 50,
					word_count: 10,
					duration: 20,
				});
			return Promise.resolve({});
		});

		const { setHomeExplorations } = await import(
			"@/pages/home-explorations/store"
		);
		setHomeExplorations({ historyLayout: "default" });
		const { default: HistoryPage } = await import("@/pages/History");
		render(<HistoryPage />);

		await waitFor(() => {
			expect(screen.getByText("hello world")).toBeTruthy();
		});

		// Activate the favorites filter, visible list becomes empty
		// but the cached stats still report 5 entries.
		const favBtn = screen.getByRole("button", { name: t("history.favorites") });
		fireEvent.click(favBtn);

		await waitFor(() => {
			expect(favBtn.getAttribute("aria-pressed")).toBe("true");
		});

		// Click Clear All, should open the dialog (NOT short-circuit on
		// records.length === 0, because the stats count is 5).
		const clearBtn = screen.getByRole("button", {
			name: t("history.clearAllAria"),
		});
		fireEvent.click(clearBtn);

		//the dialog message is the filter-aware variant that
		// explicitly calls out hidden entries.
		await waitFor(() => {
			expect(
				screen.getByText(t("history.clearAllWithFilterMessage")),
			).toBeTruthy();
		});
		// The default (non-filter) message must NOT be shown.
		expect(screen.queryByText(t("history.clearAllMessage"))).toBeNull();
	});

	it("skips the short-circuit when filter is active but stats count > 0", async () => {
		// Visible records: empty (favorites filter active). Total stats: 3.
		//Without the  fix, handleClearAll would short-circuit on
		// `records.length === 0` and the dialog would never open.
		mockCall.mockImplementation((type: string) => {
			if (type === "get_history") return Promise.resolve([sampleRecord()]);
			if (type === "get_favorites") return Promise.resolve([]);
			if (type === "get_today_stats")
				return Promise.resolve({
					count: 3,
					chars: 30,
					word_count: 6,
					duration: 12,
				});
			return Promise.resolve({});
		});

		const { setHomeExplorations } = await import(
			"@/pages/home-explorations/store"
		);
		setHomeExplorations({ historyLayout: "default" });
		const { default: HistoryPage } = await import("@/pages/History");
		render(<HistoryPage />);

		await waitFor(() => {
			expect(screen.getByText("hello world")).toBeTruthy();
		});

		const favBtn = screen.getByRole("button", { name: t("history.favorites") });
		fireEvent.click(favBtn);

		await waitFor(() => {
			expect(favBtn.getAttribute("aria-pressed")).toBe("true");
		});

		// No alertdialog should be present yet.
		expect(screen.queryByRole("alertdialog")).toBeNull();

		const clearBtn = screen.getByRole("button", {
			name: t("history.clearAllAria"),
		});
		fireEvent.click(clearBtn);

		//dialog opens because the stats count is > 0 (even
		// though the visible records list is empty under the filter).
		await waitFor(() => {
			expect(screen.getByRole("alertdialog")).toBeTruthy();
		});
	});

	it("still short-circuits when filter is active AND stats count is 0", async () => {
		// Visible records: empty (favorites filter active). Total stats: 0.
		//the short-circuit SHOULD fire here (no history to clear).
		mockCall.mockImplementation((type: string) => {
			if (type === "get_history") return Promise.resolve([]);
			if (type === "get_favorites") return Promise.resolve([]);
			if (type === "get_today_stats") return Promise.resolve(zeroStats);
			return Promise.resolve({});
		});

		const { setHomeExplorations } = await import(
			"@/pages/home-explorations/store"
		);
		setHomeExplorations({ historyLayout: "default" });
		const { default: HistoryPage } = await import("@/pages/History");
		render(<HistoryPage />);

		// Wait for the empty state to render.
		await waitFor(() => {
			expect(screen.getByText(t("history.noTranscriptions"))).toBeTruthy();
		});

		// Activate the favorites filter.
		const favBtn = screen.getByRole("button", { name: t("history.favorites") });
		fireEvent.click(favBtn);

		await waitFor(() => {
			expect(favBtn.getAttribute("aria-pressed")).toBe("true");
		});

		// No alertdialog should be present.
		expect(screen.queryByRole("alertdialog")).toBeNull();

		const clearBtn = screen.getByRole("button", {
			name: t("history.clearAllAria"),
		});
		fireEvent.click(clearBtn);

		// Dialog must NOT open, totalCount is 0, nothing to clear.
		// Wait for any pending state updates to settle, then assert
		// no dialog appeared (waitFor polls until the negative
		// assertion holds stably).
		await waitFor(() => {
			expect(screen.queryByRole("alertdialog")).toBeNull();
		});
	});
});

// Regression coverage for the load-error EmptyState variant.
// The History page distinguishes "backend failed to load" from "history is
// genuinely empty": when loadError is set AND records is empty, it renders an
// EmptyState with variant="error" so the failure is visually distinct from a
// genuine empty list (destructive icon disc + Alert02Icon + role="alert"). This
// matches the Vocabulary/Templates/Microphone load-failure pattern. Removing
// variant="error" would make a backend failure look identical to "no
// transcriptions yet", sending the user down the wrong recovery path.
describe("History load-error EmptyState uses the error variant", () => {
	it('renders role="alert" with destructive styling when the backend load fails', async () => {
		// Every IPC call rejects, useHistoryCache.load() catches,
		// sets loadError, and leaves records as []. The page then
		// renders the load-error EmptyState (variant="error").
		mockCall.mockRejectedValue(new Error("backend unreachable"));

		const { setHomeExplorations } = await import(
			"@/pages/home-explorations/store"
		);
		setHomeExplorations({ historyLayout: "default" });
		const { default: HistoryPage } = await import("@/pages/History");
		render(<HistoryPage />);

		await waitFor(() => {
			expect(screen.getByText(t("history.loadFailedTitle"))).toBeTruthy();
		});

		// The error variant of EmptyState wraps the card in a div with
		// role="alert" (the info variant uses role="status"). This is
		// the assertion that fails if variant="error" is removed.
		const alertRegion = screen.getByRole("alert");
		expect(alertRegion).toBeTruthy();
		// The destructive accent (the tinted icon disc) keeps the failure
		// visually distinct from a genuinely empty list. Asserted
		// behaviorally, not via a class-name pin.
		expect(
			alertRegion.querySelector('[data-slot="empty-state-error-icon"]'),
		).toBeTruthy();
	});
});

// Revisit caching (C-CACHE-2/7): a fresh default-view snapshot makes the
// remount render cached rows with no list refetch. The footer
// get_history_count still fires (true total, not the page window).
describe("History revisit skips the list refetch on a fresh snapshot", () => {
	function stubDefault() {
		mockCall.mockImplementation((type: string) => {
			if (type === "get_history") return Promise.resolve([sampleRecord()]);
			if (type === "get_today_stats") return Promise.resolve(zeroStats);
			if (type === "get_history_count") return Promise.resolve({ count: 1 });
			return Promise.resolve({});
		});
	}

	function listCalls(cmd: string) {
		return mockCall.mock.calls.filter((c) => c[0] === cmd);
	}

	it("second mount first-paints cached rows with no get_history/get_today_stats", async () => {
		stubDefault();
		const { setHomeExplorations } = await import(
			"@/pages/home-explorations/store"
		);
		setHomeExplorations({ historyLayout: "default" });
		const { default: HistoryPage } = await import("@/pages/History");
		const first = render(<HistoryPage />);
		await waitFor(() => {
			expect(screen.getByText("hello world")).toBeTruthy();
		});
		expect(listCalls("get_history").length).toBeGreaterThan(0);
		first.unmount();
		mockCall.mockClear();

		render(<HistoryPage />);
		// Cached rows on first paint (no loading flash).
		expect(screen.getByText("hello world")).toBeTruthy();
		await act(async () => {});
		expect(listCalls("get_history")).toHaveLength(0);
		expect(listCalls("get_today_stats")).toHaveLength(0);
	});

	it("re-races once after a dataless mount failure, then shows rows (cold-start storm)", async () => {
		vi.useFakeTimers();
		try {
			let attempts = 0;
			mockCall.mockImplementation((type: string) => {
				if (type === "get_history") {
					attempts += 1;
					if (attempts === 1) return Promise.reject(new Error("boot storm"));
					return Promise.resolve([sampleRecord()]);
				}
				if (type === "get_today_stats") return Promise.resolve(zeroStats);
				if (type === "get_history_count") return Promise.resolve({ count: 1 });
				return Promise.resolve({});
			});
			const { setHomeExplorations } = await import(
				"@/pages/home-explorations/store"
			);
			setHomeExplorations({ historyLayout: "default" });
			const { default: HistoryPage } = await import("@/pages/History");
			const { unmount } = render(<HistoryPage />);
			await act(async () => {
				await vi.advanceTimersByTimeAsync(0);
			});

			// First attempt failed: error screen owns the page for now.
			expect(screen.getByText(t("history.loadFailedTitle"))).toBeTruthy();

			// The single delayed re-race heals it without manual Retry.
			await act(async () => {
				await vi.advanceTimersByTimeAsync(8000);
			});
			expect(screen.getByText("hello world")).toBeTruthy();

			// Bounded: far-future timers add no further attempts.
			await act(async () => {
				await vi.advanceTimersByTimeAsync(120_000);
			});
			expect(listCalls("get_history")).toHaveLength(2);
			unmount();
		} finally {
			vi.useRealTimers();
		}
	});

	it("stale snapshot revalidates on revisit", async () => {
		stubDefault();
		const { setHomeExplorations } = await import(
			"@/pages/home-explorations/store"
		);
		setHomeExplorations({ historyLayout: "default" });
		const { default: HistoryPage } = await import("@/pages/History");
		const first = render(<HistoryPage />);
		await waitFor(() => {
			expect(screen.getByText("hello world")).toBeTruthy();
		});
		first.unmount();
		// Age the snapshot past the TTL.
		const { peekIpcCache, writeIpcCache } = await import("@/lib/ipcCache");
		const snap = peekIpcCache<Record<string, unknown>>("history.snapshot");
		expect(snap).toBeTruthy();
		writeIpcCache("history.snapshot", {
			...snap,
			fetchedAt: Date.now() - 31_000,
		});
		mockCall.mockClear();

		render(<HistoryPage />);
		// Cached rows stay visible while the background refresh runs.
		expect(screen.getByText("hello world")).toBeTruthy();
		await waitFor(() => {
			expect(listCalls("get_history").length).toBeGreaterThan(0);
		});
	});
});

describe("History favorites star fill", () => {
	it("filled amber when the filter is on, outlined when off", async () => {
		mockCall.mockImplementation((type: string) => {
			if (type === "get_history") return Promise.resolve([sampleRecord()]);
			if (type === "get_today_stats") return Promise.resolve(zeroStats);
			return Promise.resolve({});
		});
		const { setHomeExplorations } = await import(
			"@/pages/home-explorations/store"
		);
		setHomeExplorations({ historyLayout: "default" });
		const { default: HistoryPage } = await import("@/pages/History");
		render(<HistoryPage />);
		await waitFor(() => expect(screen.getByText("hello world")).toBeTruthy());

		const favBtn = screen.getByRole("button", { name: t("history.favorites") });
		const star = favBtn.querySelector('[data-name="StarIcon"]');
		expect(star?.getAttribute("fill")).toBe("none");
		expect(star?.className).not.toContain("text-warning");

		fireEvent.click(favBtn);
		await waitFor(() =>
			expect(favBtn.getAttribute("aria-pressed")).toBe("true"),
		);
		expect(star?.getAttribute("fill")).toBe("currentColor");
		expect(star?.className).toContain("text-warning");
	});
});

describe("History new-row highlight handoff", () => {
	afterEach(() => {
		sessionStorage.removeItem("lausu.history.highlight");
	});

	it("consumes the session key and rings the matching row once", async () => {
		sessionStorage.setItem("lausu.history.highlight", "7");
		mockCall.mockImplementation((type: string) => {
			if (type === "get_history")
				return Promise.resolve([
					sampleRecord({ id: 7, text: "new media transcript" }),
				]);
			if (type === "get_today_stats") return Promise.resolve(zeroStats);
			return Promise.resolve({});
		});
		const { setHomeExplorations } = await import(
			"@/pages/home-explorations/store"
		);
		setHomeExplorations({ historyLayout: "default" });
		const { default: HistoryPage } = await import("@/pages/History");
		const { container } = render(<HistoryPage />);

		await waitFor(() => {
			expect(container.querySelector('[data-history-row-id="7"]')).toBeTruthy();
		});
		expect(
			container.querySelector('[data-history-row-id="7"]')?.className,
		).toContain("ring-primary");
		expect(sessionStorage.getItem("lausu.history.highlight")).toBeNull();
	});
});

// "Translate" (history.translate): shown only for rows whose
// Stage B translation failed or was never attempted (legacy ""), never for
// translated / not-applicable rows. The click queues the backend retry;
// the row itself refreshes only via the history_changed event.
describe("History translate-again row action", () => {
	function stubRecord(record: HistoryRecord) {
		mockCall.mockImplementation((type: string) => {
			if (type === "get_history") return Promise.resolve([record]);
			if (type === "get_today_stats") return Promise.resolve(zeroStats);
			return Promise.resolve({});
		});
	}

	function retryCalls() {
		return mockCall.mock.calls.filter((c) => c[0] === "retry_translation");
	}

	it("shows for a failed row and calls retry_translation once with the row id", async () => {
		stubRecord(sampleRecord({ translation_status: "failed" }));
		const { setHomeExplorations } = await import(
			"@/pages/home-explorations/store"
		);
		setHomeExplorations({ historyLayout: "default" });
		const { default: HistoryPage } = await import("@/pages/History");
		render(<HistoryPage />);
		await waitFor(() => expect(screen.getByText("hello world")).toBeTruthy());

		fireEvent.click(
			screen.getByRole("button", { name: t("history.translate") }),
		);

		await waitFor(() => expect(retryCalls()).toHaveLength(1));
		const [retryCall] = retryCalls();
		expect(retryCall?.[1]).toEqual({ id: 1 });
		// Never re-pastes: no paste command is issued by the retry.
		expect(
			mockCall.mock.calls.filter((c) => c[0] === "repaste_last"),
		).toHaveLength(0);
	});

	it("shows for a legacy empty-status row", async () => {
		stubRecord(sampleRecord({ translation_status: "" }));
		const { setHomeExplorations } = await import(
			"@/pages/home-explorations/store"
		);
		setHomeExplorations({ historyLayout: "default" });
		const { default: HistoryPage } = await import("@/pages/History");
		render(<HistoryPage />);
		await waitFor(() => expect(screen.getByText("hello world")).toBeTruthy());
		expect(
			screen.getByRole("button", { name: t("history.translate") }),
		).toBeTruthy();
	});

	it("hides for a translated row", async () => {
		stubRecord(sampleRecord({ translation_status: "translated" }));
		const { setHomeExplorations } = await import(
			"@/pages/home-explorations/store"
		);
		setHomeExplorations({ historyLayout: "default" });
		const { default: HistoryPage } = await import("@/pages/History");
		render(<HistoryPage />);
		await waitFor(() => expect(screen.getByText("hello world")).toBeTruthy());
		expect(
			screen.queryByRole("button", { name: t("history.translate") }),
		).toBeNull();
	});

	it("hides for a not-applicable row", async () => {
		stubRecord(sampleRecord({ translation_status: "not-applicable" }));
		const { setHomeExplorations } = await import(
			"@/pages/home-explorations/store"
		);
		setHomeExplorations({ historyLayout: "default" });
		const { default: HistoryPage } = await import("@/pages/History");
		render(<HistoryPage />);
		await waitFor(() => expect(screen.getByText("hello world")).toBeTruthy());
		expect(
			screen.queryByRole("button", { name: t("history.translate") }),
		).toBeNull();
	});

	it("ships Translate naming in all 8 locales with no translateAgain keys left", () => {
		const expected: Record<string, string> = {
			en: "Translate",
			zh: "翻译",
			hi: "अनुवाद करें",
			es: "Traducir",
			ar: "ترجمة",
			fr: "Traduire",
			ru: "Перевести",
			de: "Übersetzen",
		};
		const bundles: Record<string, unknown> = {
			en: enLocales,
			zh: zhLocales,
			hi: hiLocales,
			es: esLocales,
			ar: arLocales,
			fr: frLocales,
			ru: ruLocales,
			de: deLocales,
		};
		for (const [name, bundle] of Object.entries(bundles)) {
			const history = (
				bundle as { history: Record<string, string | undefined> }
			).history;
			expect(history.translate, name).toBe(expected[name]);
			expect(history.translateFailed?.length, name).toBeGreaterThan(0);
			expect(history.translateAgain, name).toBeUndefined();
			expect(history.translateAgainFailed, name).toBeUndefined();
			expect(history.translating?.length, name).toBeGreaterThan(0);
		}
	});

	it("spins disabled with Translating text while queued, and stays pending after the queue ack until the row lands", async () => {
		let resolveRetry: (value: unknown) => void = () => {};
		const pending = new Promise((res) => {
			resolveRetry = res;
		});
		let current = sampleRecord({ translation_status: "failed" });
		mockCall.mockImplementation((type: string) => {
			if (type === "get_history") return Promise.resolve([current]);
			if (type === "get_today_stats") return Promise.resolve(zeroStats);
			if (type === "retry_translation") return pending;
			return Promise.resolve({});
		});
		const { setHomeExplorations } = await import(
			"@/pages/home-explorations/store"
		);
		setHomeExplorations({ historyLayout: "default" });
		const { default: HistoryPage } = await import("@/pages/History");
		render(<HistoryPage />);
		await waitFor(() => expect(screen.getByText("hello world")).toBeTruthy());

		fireEvent.click(
			screen.getByRole("button", { name: t("history.translate") }),
		);

		// Accessible name stays "Translate"; the quiet row text and the
		// disabled spinner button carry the in-progress state.
		const busy = await screen.findByRole("button", {
			name: t("history.translate"),
		});
		expect((busy as HTMLButtonElement).disabled).toBe(true);
		expect(screen.getByText(t("history.translating"))).toBeTruthy();
		expect(busy.querySelector(".animate-spin")).toBeTruthy();
		expect(busy.getAttribute("title")).toBeNull();
		expect(retryCalls()).toHaveLength(1);

		// A second click never double-starts.
		fireEvent.click(busy);
		expect(retryCalls()).toHaveLength(1);

		// Queue ack alone does NOT clear pending: the backend thread is
		// still running, so the button stays disabled/spinning.
		resolveRetry({});
		await waitFor(() => expect(retryCalls()).toHaveLength(1));
		expect(
			(
				screen.getByRole("button", {
					name: t("history.translate"),
				}) as HTMLButtonElement
			).disabled,
		).toBe(true);
		expect(screen.getByText(t("history.translating"))).toBeTruthy();

		// Completion arrives via history_changed + the healed row.
		current = sampleRecord({
			text: "translated text",
			translation_status: "translated",
			has_original: true,
		});
		const handlerCall = mockPythonEvent.mock.calls.find(
			(c) => c[0] === "history_changed",
		);
		if (!handlerCall) throw new Error("history_changed handler not registered");
		act(() => {
			(handlerCall[1] as (data: unknown) => void)({
				reason: "translation_self_heal",
			});
		});
		await waitFor(() =>
			expect(screen.queryByText(t("history.translating"))).toBeNull(),
		);
	});

	it("toasts the existing failure pattern when the retry IPC fails", async () => {
		mockCall.mockImplementation((type: string) => {
			if (type === "get_history")
				return Promise.resolve([
					sampleRecord({ translation_status: "failed" }),
				]);
			if (type === "get_today_stats") return Promise.resolve(zeroStats);
			if (type === "retry_translation")
				return Promise.reject(new Error("backend down"));
			return Promise.resolve({});
		});
		const { setHomeExplorations } = await import(
			"@/pages/home-explorations/store"
		);
		setHomeExplorations({ historyLayout: "default" });
		const { default: HistoryPage } = await import("@/pages/History");
		render(<HistoryPage />);
		await waitFor(() => expect(screen.getByText("hello world")).toBeTruthy());

		fireEvent.click(
			screen.getByRole("button", { name: t("history.translate") }),
		);

		await waitFor(() =>
			expect(toast.error).toHaveBeenCalledWith(t("history.translateFailed")),
		);
		// Button restored: enabled, no pending text.
		const restored = screen.getByRole("button", {
			name: t("history.translate"),
		}) as HTMLButtonElement;
		expect(restored.disabled).toBe(false);
		expect(screen.queryByText(t("history.translating"))).toBeNull();
	});

	it("keeps the pending state across unmount/remount (module-level set)", async () => {
		stubRecord(sampleRecord({ translation_status: "failed" }));
		const { setHomeExplorations } = await import(
			"@/pages/home-explorations/store"
		);
		setHomeExplorations({ historyLayout: "default" });
		const { default: HistoryPage } = await import("@/pages/History");
		const first = render(<HistoryPage />);
		await waitFor(() => expect(screen.getByText("hello world")).toBeTruthy());
		fireEvent.click(
			screen.getByRole("button", { name: t("history.translate") }),
		);
		await waitFor(() =>
			expect(
				(
					screen.getByRole("button", {
						name: t("history.translate"),
					}) as HTMLButtonElement
				).disabled,
			).toBe(true),
		);

		first.unmount();
		render(<HistoryPage />);
		await waitFor(() => expect(screen.getByText("hello world")).toBeTruthy());
		// No second click happened, yet the remounted row is still
		// pending: module state survives navigation in this session.
		const remounted = screen.getByRole("button", {
			name: t("history.translate"),
		}) as HTMLButtonElement;
		expect(remounted.disabled).toBe(true);
		expect(screen.getByText(t("history.translating"))).toBeTruthy();
		expect(retryCalls()).toHaveLength(1);
	});

	it("refreshes the row from the history_changed event, not optimistically", async () => {
		let current = sampleRecord({ translation_status: "failed" });
		mockCall.mockImplementation((type: string) => {
			if (type === "get_history") return Promise.resolve([current]);
			if (type === "get_today_stats") return Promise.resolve(zeroStats);
			return Promise.resolve({});
		});
		const { setHomeExplorations } = await import(
			"@/pages/home-explorations/store"
		);
		setHomeExplorations({ historyLayout: "default" });
		const { default: HistoryPage } = await import("@/pages/History");
		render(<HistoryPage />);
		await waitFor(() => expect(screen.getByText("hello world")).toBeTruthy());

		fireEvent.click(
			screen.getByRole("button", { name: t("history.translate") }),
		);
		await waitFor(() => expect(retryCalls()).toHaveLength(1));
		// No optimistic fake: the row still shows the untranslated text
		// and the action stays pending (disabled, Translating text)
		// until the backend event lands.
		expect(screen.getByText("hello world")).toBeTruthy();
		expect(
			(
				screen.getByRole("button", {
					name: t("history.translate"),
				}) as HTMLButtonElement
			).disabled,
		).toBe(true);
		expect(screen.getByText(t("history.translating"))).toBeTruthy();

		current = sampleRecord({
			text: "translated text",
			translation_status: "translated",
		});
		const handlerCall = mockPythonEvent.mock.calls.find(
			(c) => c[0] === "history_changed",
		);
		if (!handlerCall) throw new Error("history_changed handler not registered");
		(handlerCall[1] as (data: unknown) => void)({});

		await waitFor(
			() => expect(screen.getByText("translated text")).toBeTruthy(),
			{ timeout: 4000 },
		);
		expect(
			screen.queryByRole("button", { name: t("history.translate") }),
		).toBeNull();
	});
});
