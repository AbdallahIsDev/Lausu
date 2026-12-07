import { Mic02Icon, TextIcon, Time02Icon } from "@hugeicons/core-free-icons";
import { memo } from "react";
import { DividedCard } from "@/components/common/DividedCard";
import { t } from "@/i18n/i18n";
import { compactNumber, formatDuration } from "@/lib/format";
import type { TodayStats } from "@/types/ipc";
import { StatCard } from "./StatCard";

// "K+" suffix on remainder) AND separately in Dashboard.tsx (with just
// "K"). Both have been replaced by the shared ``compactNumber`` in
// ``lib/format.ts``. The StatCards legacy behaviour (K+ on remainder,
// locale-aware sub-1000 grouping) is preserved by passing
// ``{ plusSuffix: true, localeAware: true }``.
// Exported so the Home page's Words card reuses the SAME
// formatting (K-abbreviation + rounding config) instead of
// reimplementing it.
export function formatCompactNumber(n: number): string {
	return compactNumber(n, { plusSuffix: true, localeAware: true });
}

// English ``"h"`` / ``"m"`` suffixes AND separately in Dashboard.tsx
// with subtly different edge-case handling (the two copies had
// drifted). Both copies are now replaced by the shared
// ``formatDuration`` in ``lib/format.ts``, which resolves the
// ``h`` / ``m`` glyphs through ``t()`` (``analytics.durationHours`` /
// ``durationMinutes`` / ``durationHoursMinutes``; zero renders bare
// ``"0"``) so non-English locales see translated suffixes once F1
// translates the new keys.

// Card labels are i18n-driven. We look up the translation key at
// render time so the active locale is always reflected, the previous
// implementation hard-coded English strings, which broke i18n for es /
// fr / de / ar / hi / zh users.
// Order + labels mirror the Dashboard row: Dictations / Recording
// Time / Words.
const CARDS: {
	labelKey:
		| "dashboard.cards.dictations"
		| "analytics.recordingTime"
		| "analytics.wordsLabel";
	key: keyof TodayStats;
	icon: typeof Mic02Icon;
	format: (v: number) => string;
}[] = [
	{
		labelKey: "dashboard.cards.dictations",
		key: "count",
		icon: Mic02Icon,
		format: formatCompactNumber,
	},
	{
		labelKey: "analytics.recordingTime",
		key: "duration",
		icon: Time02Icon,
		format: formatDuration,
	},
	{
		labelKey: "analytics.wordsLabel",
		key: "word_count",
		icon: TextIcon,
		format: formatCompactNumber,
	},
];

interface StatCardsProps {
	stats: TodayStats;
}

// One joined surface inside the Home parent card: dividers split the
// cells, solid white in light / `bg-border/7` in dark, a 2px margin
// frame (`m-0.5 mt-0` on the inset variant, no border), and `p-3` on this
// container (cells keep only their divider-facing horizontal padding)
// so the dividers stop short of every edge.
function StatCards({ stats }: StatCardsProps) {
	return (
		<DividedCard
			variant="inset"
			axis="x"
			paddingX="px-3"
			paddingY="py-3"
			className="grid grid-cols-3"
		>
			{CARDS.map((card, index) => (
				<StatCard
					key={card.labelKey}
					label={t(card.labelKey)}
					value={card.format(stats[card.key])}
					icon={card.icon}
					inGroup
					flushPosition={
						index === 0
							? "first"
							: index === CARDS.length - 1
								? "last"
								: "middle"
					}
				/>
			))}
		</DividedCard>
	);
}

export default memo(StatCards);
