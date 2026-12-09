// History today-subtitle builder. Reads the exact `get_today_stats`
// aggregates (backend SUMs over today's rows, never the loaded rows);
// words display via the shared Analytics/Home compact formatter, plural
// selection via the raw total.
import { formatCompactNumber } from "@/components/dashboard/StatCards";
import { t, tChoice } from "@/i18n/i18n";
import type { TodayStats } from "@/types/ipc";

export function buildHistoryTodaySubtitle(stats: TodayStats | null): string {
	if (!stats) return t("history.noTranscriptionsToday");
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
