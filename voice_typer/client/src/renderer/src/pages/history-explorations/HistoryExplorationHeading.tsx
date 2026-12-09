// History heading variant H5 (exploration). Arrangement only: the same
// title/subtitle strings, handlers and shared controls as the default
// heading. (H3's heading is the shared default PageHeading in
// History.tsx; only its toolbar row differs.)
import PageHeading from "@/components/common/PageHeading";
import { ReloadButton } from "@/components/common/ReloadButton";
import {
	Tooltip,
	TooltipContent,
	TooltipTrigger,
} from "@/components/ui/tooltip";
import { t } from "@/i18n/i18n";
import {
	ClearAllIconButton,
	ExportIconMenu,
	FavoritesIconButton,
	type HistoryExplorationActions,
	SortIconSelect,
} from "./HistoryExplorationControls";

export interface HistoryExplorationHeadingProps {
	layout: "h5";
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
	actions,
}: HistoryExplorationHeadingProps) {
	// h5: every control icon-only on the heading's right row.
	return (
		<PageHeading title={title} description={description}>
			<FavoritesIconButton
				favoritesOnly={actions.favoritesOnly}
				onToggleFavorites={actions.onToggleFavorites}
			/>
			<SortIconSelect
				sortOrder={actions.sortOrder}
				onSortChange={actions.onSortChange}
			/>
			<ExportIconMenu
				onExport={actions.onExport}
				exportDisabled={actions.exportDisabled}
			/>
			<span aria-hidden="true" className="h-5 w-px shrink-0 bg-border/8" />
			<ClearAllIconButton onClearAll={actions.onClearAll} />
			<IconReload
				agoLabel={agoLabel}
				onRefresh={onRefresh}
				refreshing={refreshing}
			/>
		</PageHeading>
	);
}
