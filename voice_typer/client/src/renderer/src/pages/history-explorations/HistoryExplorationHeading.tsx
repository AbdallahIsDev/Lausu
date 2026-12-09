// History heading variant H5 (exploration). Arrangement only: the same
// title/subtitle strings, handlers and shared controls as the default
// heading. (H3's heading is the shared default PageHeading in
// History.tsx; only its toolbar row differs.)
import ExportFormatMenu from "@/components/common/ExportFormatMenu";
import PageHeading from "@/components/common/PageHeading";
import { ReloadButton } from "@/components/common/ReloadButton";
import { SortSelect } from "@/components/common/SortSelect";
import {
	Tooltip,
	TooltipContent,
	TooltipTrigger,
} from "@/components/ui/tooltip";
import { t } from "@/i18n/i18n";
import {
	ClearAllButton,
	ClearAllIconButton,
	ExportIconMenu,
	FavoritesButton,
	FavoritesIconButton,
	type HistoryExplorationActions,
	SortIconSelect,
} from "./HistoryExplorationControls";

export interface HistoryExplorationHeadingProps {
	layout: "h5";
	/** Regular = labeled buttons (no tooltips); compact = today's icon row. */
	regular: boolean;
	title: string;
	description: string;
	agoLabel: string;
	onRefresh: () => void;
	refreshing: boolean;
	actions: HistoryExplorationActions;
}

/** H5 icon-only reload (last): primitive directly so the shared Tooltip
 *  replaces the native `title` LastUpdatedIndicator would carry. */
function IconReload({
	agoLabel,
	onRefresh,
	refreshing,
}: Pick<
	HistoryExplorationHeadingProps,
	"agoLabel" | "onRefresh" | "refreshing"
>) {
	const tooltip = `${t("common.lastUpdatedWithValue", { value: agoLabel })} · ${t("common.refreshAria")}`;
	return (
		<Tooltip>
			<TooltipTrigger asChild>
				<ReloadButton
					variant="outline"
					onRefresh={onRefresh}
					refreshing={refreshing}
					ariaLabel={t("common.refreshAria")}
					className="text-muted-foreground hover:text-foreground"
				/>
			</TooltipTrigger>
			<TooltipContent>{tooltip}</TooltipContent>
		</Tooltip>
	);
}

export function HistoryExplorationHeading({
	title,
	description,
	agoLabel,
	onRefresh,
	refreshing,
	regular,
	actions,
}: HistoryExplorationHeadingProps) {
	// One slot per control in both modes: IconReload keeps its index and
	// type across a mode flip, so its rotation state is never remounted.
	return (
		<PageHeading title={title} description={description}>
			{regular ? (
				<FavoritesButton
					favoritesOnly={actions.favoritesOnly}
					onToggleFavorites={actions.onToggleFavorites}
				/>
			) : (
				<FavoritesIconButton
					favoritesOnly={actions.favoritesOnly}
					onToggleFavorites={actions.onToggleFavorites}
				/>
			)}
			{regular ? (
				<SortSelect
					value={actions.sortOrder}
					onValueChange={actions.onSortChange}
				/>
			) : (
				<SortIconSelect
					sortOrder={actions.sortOrder}
					onSortChange={actions.onSortChange}
				/>
			)}
			{regular ? (
				<ExportFormatMenu
					onExport={actions.onExport}
					disabled={actions.exportDisabled}
				/>
			) : (
				<ExportIconMenu
					onExport={actions.onExport}
					exportDisabled={actions.exportDisabled}
				/>
			)}
			<span aria-hidden="true" className="h-5 w-px shrink-0 bg-border/8" />
			{regular ? (
				<ClearAllButton onClearAll={actions.onClearAll} />
			) : (
				<ClearAllIconButton onClearAll={actions.onClearAll} />
			)}
			<IconReload
				agoLabel={agoLabel}
				onRefresh={onRefresh}
				refreshing={refreshing}
			/>
		</PageHeading>
	);
}
