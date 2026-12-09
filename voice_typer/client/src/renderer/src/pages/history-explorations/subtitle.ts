// History today-subtitle builder (exploration). Both units read the exact
// `get_today_stats` aggregates (count/chars/word_count are backend SUMs
// over today's rows, never derived from the loaded/sample-capped rows).
// The chars branch reproduces the pre-exploration expression verbatim so
// the default layout + default unit stay byte-identical. Words reuse the
// Analytics/Home compact formatter (`formatCompactNumber`, StatCards.tsx)
// for the displayed value while plural selection uses the raw total.
import { formatCompactNumber } from "@/components/dashboard/StatCards";
import { getLocale, t, tChoice } from "@/i18n/i18n";
import type { HistorySubtitleUnit } from "@/pages/home-explorations/store";
import type { TodayStats } from "@/types/ipc";

export function buildHistoryTodaySubtitle(
	stats: TodayStats | null,
	unit: HistorySubtitleUnit,
): string {
	if (!stats) return t("history.noTranscriptionsToday");
	if (unit === "words") {
		return t("history.transcriptionsToday", {
			count: String(stats.count),
			chars:
				stats.word_count > 0
					? tChoice("history.wordsSuffix", stats.word_count, {
							count: formatCompactNumber(stats.word_count),
						})
					: "",
		});
	}
	return t("history.transcriptionsToday", {
		count: String(stats.count),
		chars:
			stats.chars > 0
				? t("history.charsSuffix", {
						count: stats.chars.toLocaleString(getLocale()),
					})
				: "",
	});
}
