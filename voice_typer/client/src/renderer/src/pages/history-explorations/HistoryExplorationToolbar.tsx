// History toolbar variant H3 (exploration): Favorites + sort on the
// left, the "more" (Export/Clear All) menu pinned far right by ms-auto
// (stays at the line end when the row wraps). H5 renders no toolbar:
// all controls live in the heading's icon row.
import { SortSelect } from "@/components/common/SortSelect";
import {
	FavoritesButton,
	type HistoryExplorationActions,
	MoreActionsMenu,
} from "./HistoryExplorationControls";

export function HistoryExplorationToolbar({
	layout,
	actions,
}: {
	layout: "h3" | "h5";
	actions: HistoryExplorationActions;
}) {
	if (layout === "h5") return null;

	return (
		<div className="flex w-full flex-wrap items-center gap-2">
			<div className="flex flex-wrap items-center gap-2">
				<FavoritesButton
					favoritesOnly={actions.favoritesOnly}
					onToggleFavorites={actions.onToggleFavorites}
				/>
				<SortSelect
					value={actions.sortOrder}
					onValueChange={actions.onSortChange}
				/>
			</div>
			<MoreActionsMenu
				onClearAll={actions.onClearAll}
				onExport={actions.onExport}
				exportDisabled={actions.exportDisabled}
			/>
		</div>
	);
}
