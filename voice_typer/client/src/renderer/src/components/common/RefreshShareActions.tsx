// ONE joined refresh + share control. Owned by this shared component so Home,
// Dashboard and any future surface render the same group: the group carries the
// surface and radius, the members stay bare, and the divider comes from the
// group's child rule (see ActionButtonsGroup).

import { ActionButtonsGroup } from "@/components/common/ActionButtonsGroup";
import { LastUpdatedIndicator } from "@/components/common/LastUpdatedIndicator";
import {
	type ShareStatsActions,
	ShareStatsDialog,
} from "@/components/dashboard/ShareStatsDialog";
import type { StatsThemePalette } from "@/lib/theme-palette";
import type { ShareStats } from "@/types/stats";

export interface RefreshShareActionsProps {
	agoLabel: string;
	onRefresh: () => void;
	refreshing?: boolean;
	/** Pages that show freshness only once data exists pass false until then. */
	showRefresh?: boolean;
	/** Refresh mounted but disabled (no data yet) instead of hidden. */
	refreshDisabled?: boolean;
	actions: ShareStatsActions;
	stats: ShareStats | null;
	palette: StatsThemePalette;
	shareDisabled?: boolean;
	className?: string;
	/**
	 * Bare ghost icon buttons with a gap between them — no group surface
	 * or border (grouped-joined experiment header, title-bar style).
	 * Keeps a wide 28px touch box per button.
	 */
	compact?: boolean;
}

export function RefreshShareActions({
	agoLabel,
	onRefresh,
	refreshing = false,
	refreshDisabled = false,
	showRefresh = true,
	actions,
	stats,
	palette,
	shareDisabled = false,
	className,
	compact = false,
}: RefreshShareActionsProps) {
	const buttons = (
		<>
			{showRefresh && (
				<LastUpdatedIndicator
					agoLabel={agoLabel}
					onRefresh={onRefresh}
					refreshing={refreshing}
					disabled={refreshDisabled}
					segmented
					compact={compact}
				/>
			)}
			<ShareStatsDialog
				actions={actions}
				stats={stats}
				palette={palette}
				segmented
				compact={compact}
				disabled={shareDisabled}
			/>
		</>
	);

	if (compact) {
		return <div className="flex items-center gap-1">{buttons}</div>;
	}
	return (
		<ActionButtonsGroup className={className}>{buttons}</ActionButtonsGroup>
	);
}
