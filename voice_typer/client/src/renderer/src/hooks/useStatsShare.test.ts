import { describe, expect, it } from "vitest";

import { computeShareStats } from "./useStatsShare";

describe("computeShareStats", () => {
	it("computes saved minutes and totals from the given window", () => {
		const stats = computeShareStats(
			{ count: 3, chars: 600, word_count: 120, duration: 60 },
			{
				totalCount: 40,
				totalWords: 8_000,
				totalDuration: 3_600,
				activeDays: 12,
				currentStreak: 4,
			},
		);

		expect(stats).toEqual({
			minutesSaved: 2,
			minutesSavedDisplay: "2",
			dictations: "40",
			activeDays: "12",
			activeDaysDetail: "4-day streak",
			words: "8K",
			recordingTime: "1h",
		});
	});

	it("handles zero-duration stats without division artifacts", () => {
		const stats = computeShareStats({
			count: 0,
			chars: 0,
			word_count: 0,
			duration: 0,
		});

		expect(stats.minutesSaved).toBe(0);
		expect(stats.dictations).toBe("0");
		expect(stats.activeDaysDetail).toBeNull();
	});

	it("defaults lifetime fields to the window's values when extras are omitted", () => {
		const stats = computeShareStats({
			count: 5,
			chars: 250,
			word_count: 50,
			duration: 120,
		});

		expect(stats.dictations).toBe("5");
		expect(stats.words).toBe("50");
		expect(stats.recordingTime).toBe("2m");
		// No extras → no streak line.
		expect(stats.activeDaysDetail).toBeNull();
	});

	it("suppresses the streak line when there is no current streak", () => {
		const stats = computeShareStats(
			{ count: 2, chars: 100, word_count: 20, duration: 60 },
			{ currentStreak: 0, activeDays: 3 },
		);

		expect(stats.activeDays).toBe("3");
		expect(stats.activeDaysDetail).toBeNull();
	});
});
