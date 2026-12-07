import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("@/i18n/i18n", async (importOriginal) => {
	const actual = await importOriginal<typeof import("@/i18n/i18n")>();
	return {
		...actual,
		t: (key: string, params?: Record<string, string>) => actual.t(key, params),
	};
});

import { StatsShareImage } from "@/components/dashboard/StatsShareImage";
import type { StatsThemePalette } from "@/lib/theme-palette";
import type { ShareStats } from "@/types/stats";

const stats: ShareStats = {
	minutesSaved: 18,
	minutesSavedDisplay: "18",
	dictations: "1,204",
	activeDays: "87",
	activeDaysDetail: "5-day streak",
	words: "24,510",
	recordingTime: "9h 40m",
};

const palette: StatsThemePalette = {
	background: "#101014",
	surface: "#17171c",
	foreground: "#ececf1",
	mutedForeground: "#9a9aa5",
	primary: "#7aa2f7",
	border: "#23232b",
	success: "#22c55e",
	warning: "#f59e0b",
	destructive: "#ef4444",
	charts: ["#7aa2f7", "#bb9af7", "#9ece6a", "#e0af68", "#f7768e"],
};

describe("StatsShareImage, redesigned themed card", () => {
	afterEach(() => {
		cleanup();
	});

	it("renders the real metrics from ShareStats", () => {
		render(<StatsShareImage stats={stats} palette={palette} />);

		// No WPM card in the redesigned joined surface.
		expect(screen.queryByText("WPM")).toBeNull();
		expect(screen.getByText("18")).toBeTruthy();
		expect(screen.getByText("Minutes saved")).toBeTruthy();
		expect(screen.getByText("1,204")).toBeTruthy();
		expect(screen.getByText("Dictations")).toBeTruthy();
		expect(screen.getByText("87")).toBeTruthy();
		expect(screen.getByText("Active days")).toBeTruthy();
		expect(screen.getByText("5-day streak")).toBeTruthy();
		expect(screen.getByText("24,510")).toBeTruthy();
		expect(screen.getByText("Words")).toBeTruthy();
		expect(screen.getByText("9h 40m")).toBeTruthy();
		expect(screen.getByText("Recording time")).toBeTruthy();
		// No mode chip and no model/device footer in the redesigned image.
		expect(screen.queryByText("Cloud")).toBeNull();
		expect(screen.queryByText(/parakeet/i)).toBeNull();
	});

	it("zero-data state carries no WPM card and no faster-than-avg claim", () => {
		const zeroToday: ShareStats = {
			...stats,
			minutesSaved: 0,
			minutesSavedDisplay: "0",
		};
		render(<StatsShareImage stats={zeroToday} palette={palette} />);

		expect(screen.queryByText("WPM")).toBeNull();
		// No "0% faster than avg typer" claim.
		expect(screen.queryByText(/faster than avg/i)).toBeNull();
		// The remaining cells still render.
		expect(screen.getByText("Dictations")).toBeTruthy();
	});

	it("applies the theme palette colours to the card surfaces", () => {
		const { container } = render(
			<StatsShareImage stats={stats} palette={palette} />,
		);

		// Root background uses the theme background token (jsdom
		// normalizes the hex to rgb()).
		const root = container.firstChild as HTMLElement;
		expect(root.style.background).toBe("rgb(16, 16, 20)");
		expect(root.style.color).toBe("rgb(236, 236, 241)");
	});

	it("falls back to the stock palette without a palette prop", () => {
		const { container } = render(<StatsShareImage stats={stats} />);
		const root = container.firstChild as HTMLElement;
		// The fallback palette is a module constant, never empty.
		// #131313 → rgb(19, 19, 19) in jsdom.
		expect(root.style.background).toBe("rgb(19, 19, 19)");
	});

	it("carries no exported-from watermark in the footer", () => {
		render(<StatsShareImage stats={stats} palette={palette} />);
		expect(screen.queryByText(/Exported from/i)).toBeNull();
	});
});
