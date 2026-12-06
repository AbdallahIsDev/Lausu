/**
 * Tests for the Home page.
 *
 * Home is the landing page of the app: a record/stop toggle button, a
 * single dynamic status line under it (default hotkey hint / preparing /
 * red error text), today's stats (StatCards), and a recent activity list
 * (ActivityList). Data is fetched on mount via usePython and cached in
 * module-level + localStorage so re-visits are instant.
 *
 * We mock the Python bridge and re-import Home freshly in each test
 * (via vi.resetModules + dynamic import) so the module-level caches
 * (_cachedStats, _cachedRecent) don't leak between tests.
 */
import {
	act,
	cleanup,
	fireEvent,
	render,
	screen,
	waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
// Shared stable-mocks preamble (see helpers/stableMocks.tsx): the
// assertable singletons + one vi.mock line per module.
import {
	hugeiconsCoreMock,
	hugeiconsReactMock,
	navigationMock,
	pythonMock,
	resetStableMocks,
	stableMocks,
} from "@/__tests__/helpers/stableMocks";
import { TooltipProvider } from "@/components/ui/tooltip";

const { mockCall, mockPythonEvent, mockNavigate } = stableMocks;

vi.mock("@/hooks/usePython", () => pythonMock());
vi.mock("@/hooks/useNavigation", () => navigationMock());
vi.mock("@hugeicons/react", () => hugeiconsReactMock());
vi.mock("@hugeicons/core-free-icons", () => hugeiconsCoreMock());

describe("Home page", () => {
	beforeEach(() => {
		// Reset the shared singletons (mockCall, mockPythonEvent, …).
		resetStableMocks();
		localStorage.clear();
		// Reset the module registry so Home's module-level caches
		// (_cachedStats, _cachedRecent) are re-initialised on each test.
		vi.resetModules();
	});

	afterEach(() => {
		cleanup();
	});

	it("mounts without crashing", async () => {
		// Keep the backend calls pending so no async state updates fire
		// during the test (avoids spurious act() warnings). We only need
		// to verify the initial render is non-empty.
		mockCall.mockImplementation(() => new Promise(() => {}));
		const { default: Home } = await import("@/pages/Home");
		render(<TooltipProvider>{<Home />}</TooltipProvider>);

		// The dynamic status line shows the default hotkey hint for the
		// idle state (config still loading, no error, no preparing state).
		expect(screen.getByText("or click to dictate")).toBeTruthy();
		// The hotkey chip renders the default "F2" value.
		expect(screen.getByText("F2")).toBeTruthy();
	});

	it("renders the config hotkey via formatHotkey (Caps Lock, not CAPS_LOCK)", async () => {
		mockCall.mockImplementation((cmd: string) => {
			if (cmd === "get_config") {
				return Promise.resolve({ hotkey: "<caps_lock>", model_size: "tiny" });
			}
			return new Promise(() => {});
		});
		const { default: Home } = await import("@/pages/Home");
		render(<TooltipProvider>{<Home />}</TooltipProvider>);

		// formatHotkey maps <caps_lock> to the localized "Caps Lock"
		// label (same as Settings / Help / tray). The old uppercase
		// underscore form must not appear.
		expect(await screen.findByText("Caps Lock")).toBeTruthy();
		expect(screen.queryByText("CAPS_LOCK")).toBeNull();
		expect(screen.queryByText("caps_lock")).toBeNull();
	});

	it("shows measured skeletons while initial data is loading", async () => {
		// A never-resolving promise keeps `initialLoading` true forever,
		// so the stats and recent-activity skeletons stay mounted.
		mockCall.mockImplementation(() => new Promise(() => {}));
		const { default: Home } = await import("@/pages/Home");
		render(<TooltipProvider>{<Home />}</TooltipProvider>);

		// Both measured wraps announce the shared loading label.
		expect(screen.getAllByText("Loading")).toHaveLength(2);
		expect(
			document.querySelectorAll('[skullet-reveal][aria-busy="true"]'),
		).toHaveLength(2);
	});

	it("renders StatCards when today's stats are provided via cache", async () => {
		// Pre-populate the localStorage cache so Home initialises `stats`
		// from cache on the very first render (no async wait needed).
		const stats = { count: 5, chars: 250, word_count: 50, duration: 120 };
		localStorage.setItem("vt_home_stats_cache", JSON.stringify(stats));
		// Keep the backend call pending so the effect doesn't overwrite
		// the cached stats before we assert.
		mockCall.mockImplementation(() => new Promise(() => {}));
		const { default: Home } = await import("@/pages/Home");
		render(<TooltipProvider>{<Home />}</TooltipProvider>);

		//StatCards renders three labelled cards. : card labels
		// are i18n-driven (dashboard.cards.dictations +
		// analytics.recordingTime/wordsLabel, same sources as
		// Dashboard). Order mirrors the Dashboard row: Dictations /
		// Recording Time / Words.
		const dictations = screen.getByText("Dictations");
		const recordingTime = screen.getByText("Recording Time");
		const words = screen.getByText("Words dictated");
		expect(dictations).toBeTruthy();
		expect(recordingTime).toBeTruthy();
		expect(words).toBeTruthy();
		expect(
			dictations.compareDocumentPosition(recordingTime) &
				Node.DOCUMENT_POSITION_FOLLOWING,
		).toBeTruthy();
		expect(
			recordingTime.compareDocumentPosition(words) &
				Node.DOCUMENT_POSITION_FOLLOWING,
		).toBeTruthy();
		// The "Today's Stats" heading is shown above the cards.
		expect(screen.getByText(/Today's Stats/i)).toBeTruthy();
	});

	it("wraps stats and recent sections in grouped parents when layout is grouped", async () => {
		const stats = { count: 5, chars: 250, word_count: 50, duration: 120 };
		localStorage.setItem("vt_home_stats_cache", JSON.stringify(stats));
		localStorage.setItem("lausu-ui-debug-stats-layout", "grouped");
		mockCall.mockImplementation(() => new Promise(() => {}));
		const { default: Home } = await import("@/pages/Home");
		render(<TooltipProvider>{<Home />}</TooltipProvider>);

		const statsGroup = screen.getByTestId("home-stats-grouped");
		const recentGroup = screen.getByTestId("home-recent-grouped");
		expect(statsGroup.className).toBe(
			"rounded-lg border border-border/8 bg-surface-subtle p-3",
		);
		expect(recentGroup.className).toBe(
			"rounded-lg border border-border/8 bg-surface-subtle p-3",
		);
		expect(statsGroup.firstElementChild?.className).toBe("flex flex-col gap-3");
		expect(recentGroup.firstElementChild?.className).toBe(
			"flex flex-col gap-3",
		);
		const heading = screen.getByText(/Today's Stats/i);
		expect(heading.className).toBe("text-xs font-medium text-foreground");
		expect(heading.className).not.toContain("text-muted-foreground");
	});

	it("wraps stats and recent in grouped-joined parents, title-only header, joined surface", async () => {
		const stats = { count: 5, chars: 250, word_count: 50, duration: 120 };
		localStorage.setItem("vt_home_stats_cache", JSON.stringify(stats));
		localStorage.setItem("lausu-ui-debug-stats-layout", "groupedJoined");
		mockCall.mockImplementation(() => new Promise(() => {}));
		const { default: Home } = await import("@/pages/Home");
		render(<TooltipProvider>{<Home />}</TooltipProvider>);

		const statsGroup = screen.getByTestId("home-stats-grouped-joined");
		const recentGroup = screen.getByTestId("home-recent-grouped-joined");
		expect(statsGroup.className).toBe(
			"overflow-hidden rounded-lg border border-border/8 bg-border/5 p-0",
		);
		expect(recentGroup.className).toBe(
			"overflow-hidden rounded-lg border border-border/8 bg-border/5 p-0",
		);
		expect(statsGroup.className).not.toContain("p-3");
		expect(recentGroup.className).not.toContain("p-3");
		expect(statsGroup.firstElementChild?.className).toBe("flex flex-col gap-0");
		expect(recentGroup.firstElementChild?.className).toBe("flex flex-col");
		// Flush inner surfaces: bg-border/10, no border of their own.
		const empty = screen.getByText("No recent activity").parentElement;
		expect(empty?.className).toContain("bg-border/10");
		expect(empty?.className ?? "").not.toContain("border-border/8");
		const heading = screen.getByText(/Today's Stats/i);
		expect(heading.className).toBe("text-xs font-medium text-foreground");
		expect(heading.className).not.toContain("text-muted-foreground");
		// Title-only header: RefreshShareActions omitted entirely.
		expect(screen.queryByRole("button", { name: "Share stats" })).toBeNull();
		expect(screen.queryByRole("button", { name: "Refresh data" })).toBeNull();
		expect(screen.queryByTestId("last-updated-indicator")).toBeNull();
		// Joined surface inside the parent.
		const joined = statsGroup.querySelector(".divide-x");
		expect(joined).not.toBeNull();
		expect(joined?.className ?? "").toContain("divide-x");
		expect(joined?.className ?? "").not.toContain("gap-3");
	});

	it("renders no grouped parents in the default layout", async () => {
		const stats = { count: 5, chars: 250, word_count: 50, duration: 120 };
		localStorage.setItem("vt_home_stats_cache", JSON.stringify(stats));
		mockCall.mockImplementation(() => new Promise(() => {}));
		const { default: Home } = await import("@/pages/Home");
		render(<TooltipProvider>{<Home />}</TooltipProvider>);

		expect(screen.queryByTestId("home-stats-grouped")).toBeNull();
		expect(screen.queryByTestId("home-recent-grouped")).toBeNull();
		expect(screen.getByText(/Today's Stats/i).className).toBe(
			"text-xs font-medium text-muted-foreground capitalize tracking-wide",
		);
	});

	it("navigates to 'history' when the View all button is clicked", async () => {
		// Pre-populate the recent-records cache so ActivityList renders
		// with a "View all" button.
		const recent = [
			{
				id: 1,
				text: "hello world",
				timestamp: new Date().toISOString(),
				duration: 1,
				model: "parakeet",
				device: "cpu",
				word_count: 2,
				char_count: 11,
				favorite: 0,
				language: "en",
			},
		];
		localStorage.setItem("vt_home_recent_cache", JSON.stringify(recent));
		mockCall.mockImplementation(() => new Promise(() => {}));
		const { default: Home } = await import("@/pages/Home");
		render(<TooltipProvider>{<Home />}</TooltipProvider>);

		// The "View all" button is rendered by ActivityList.
		const viewAllButton = screen.getByText("View all");
		fireEvent.click(viewAllButton);
		expect(mockNavigate).toHaveBeenCalledTimes(1);
		expect(mockNavigate).toHaveBeenCalledWith("history");
	});

	// ── BG-6 (PVT-047, retired with the preview card 2026-09-13): the
	// transcription_preview card is gone; transcription_final must NOT
	// render raw text on Home (transcriptions live in History).

	it("BG-6: transcription_final does not render preview text on Home", async () => {
		// Pre-populate the stats cache so the page renders without the
		// stats spinner; we don't need real stats for this test.
		const stats = { count: 0, chars: 0, word_count: 0, duration: 0 };
		localStorage.setItem("vt_home_stats_cache", JSON.stringify(stats));
		mockCall.mockImplementation(() => new Promise(() => {}));
		const { default: Home } = await import("@/pages/Home");
		render(<TooltipProvider>{<Home />}</TooltipProvider>);

		// The transcription_final handler was captured by mockPythonEvent
		// when Home mounted. Find it and invoke it with a fake result.
		const transcriptionFinalCall = mockPythonEvent.mock.calls.find(
			(c) => c[0] === "transcription_final",
		);
		expect(transcriptionFinalCall).toBeDefined();
		// `expect(...).toBeDefined()` doesn't narrow the TS type, so use
		// a non-null assertion. The preceding expect guards the runtime
		// case; this assertion only silences the static-type check.
		const handler = transcriptionFinalCall?.[1];

		await act(async () => {
			handler({ text: "hello world" });
		});

		// No preview card: the raw text must NOT appear on the page.
		expect(screen.queryByText("hello world")).toBeNull();
	});

	// ── BG-7: ActivityList empty-state must render when recent is empty AND !initialLoading ──

	it("BG-7: renders ActivityList empty-state (not a blank gap) when recent is empty and not loading", async () => {
		// Pre-populate the stats cache so `initialLoading` initialises
		// to false (because loadCachedStats() !== null), but leave the
		// recent-activity cache empty. Before the BG-7 fix this produced
		// a blank gap below the stats because Home short-circuited on
		// `recent.length > 0` and the spinner branch was gated on
		// `initialLoading` (false here). The fix renders ActivityList
		// unconditionally, letting its empty-state branch surface the
		// "No recent activity" message + "View all" navigation link.
		const stats = { count: 0, chars: 0, word_count: 0, duration: 0 };
		localStorage.setItem("vt_home_stats_cache", JSON.stringify(stats));
		mockCall.mockImplementation(() => new Promise(() => {}));
		const { default: Home } = await import("@/pages/Home");
		render(<TooltipProvider>{<Home />}</TooltipProvider>);

		// ActivityList's empty-state branch renders both the
		// "No recent activity" hint AND the "View all" link.
		expect(screen.getByText("No recent activity")).toBeTruthy();
		expect(screen.getByText("View all")).toBeTruthy();
	});

	// ── BG-10 (partial): Share Stats button uses canShareStats helper ──

	// Minimal config mock, Home.tsx only reads `hotkey` and `asr_backend`
	// from the cfg object, so we provide just those fields. The mock is
	// cast to `any` at the call site (call<LausuConfig>) so the
	// partial shape is fine for the test.
	const MOCK_CFG = { hotkey: "<f2>", asr_backend: "parakeet" };

	it("BG-10: Share Stats button is disabled when todayCount=0 and no recent history", async () => {
		// Stats cache: today's count is 0.
		const stats = { count: 0, chars: 0, word_count: 0, duration: 0 };
		localStorage.setItem("vt_home_stats_cache", JSON.stringify(stats));
		// Recent cache is empty (no past transcriptions).
		// mockCall: resolve get_config so cfg loads; never resolve
		// get_today_stats / get_history so the cached values persist.
		mockCall.mockImplementation((type: string) => {
			if (type === "get_config") return Promise.resolve(MOCK_CFG);
			return new Promise(() => {});
		});
		const { default: Home } = await import("@/pages/Home");
		render(<TooltipProvider>{<Home />}</TooltipProvider>);

		// Wait for cfg to load (the button's disabled state depends on it).
		await waitFor(() => {
			const shareButton = screen.getByRole("button", { name: "Share stats" });
			// todayCount=0 AND recent.length=0 → canShareStats returns
			// false → button must be disabled.
			expect(shareButton).toBeDisabled();
		});
	});

	it("BG-10: Share Stats button is ENABLED when todayCount=0 but recent history exists", async () => {
		// Stats cache: today's count is 0 (user hasn't dictated today).
		const stats = { count: 0, chars: 0, word_count: 0, duration: 0 };
		localStorage.setItem("vt_home_stats_cache", JSON.stringify(stats));
		// Recent cache has one record → recent.length > 0 → the BG-10
		// fix treats this as "has past transcriptions" and enables the
		// button via canShareStats({ todayCount: 0, totalCount: 1 }).
		const recent = [
			{
				id: 1,
				text: "past dictation",
				timestamp: new Date().toISOString(),
				duration: 1,
				model: "parakeet",
				device: "cpu",
				word_count: 2,
				char_count: 14,
				favorite: 0,
				language: "en",
			},
		];
		localStorage.setItem("vt_home_recent_cache", JSON.stringify(recent));
		mockCall.mockImplementation((type: string) => {
			if (type === "get_config") return Promise.resolve(MOCK_CFG);
			return new Promise(() => {});
		});
		const { default: Home } = await import("@/pages/Home");
		render(<TooltipProvider>{<Home />}</TooltipProvider>);

		await waitFor(() => {
			const shareButton = screen.getByRole("button", { name: "Share stats" });
			// todayCount=0 BUT recent.length > 0 → canShareStats
			// returns true → button must NOT be disabled. This is
			// the BG-10 regression fix: previously the button was
			// gated on `stats.count === 0` alone, hiding it on the
			// first run of the day even when past history existed.
			expect(shareButton).not.toBeDisabled();
		});
	});

	it("BG-10: Share Stats button is ENABLED when todayCount > 0 (regardless of recent)", async () => {
		// Stats cache: today's count is 5 (user has dictated today).
		const stats = { count: 5, chars: 250, word_count: 50, duration: 120 };
		localStorage.setItem("vt_home_stats_cache", JSON.stringify(stats));
		// Recent cache is empty, but todayCount > 0 is sufficient for
		// canShareStats to return true.
		mockCall.mockImplementation((type: string) => {
			if (type === "get_config") return Promise.resolve(MOCK_CFG);
			return new Promise(() => {});
		});
		const { default: Home } = await import("@/pages/Home");
		render(<TooltipProvider>{<Home />}</TooltipProvider>);

		await waitFor(() => {
			const shareButton = screen.getByRole("button", { name: "Share stats" });
			expect(shareButton).not.toBeDisabled();
		});
	});
});
