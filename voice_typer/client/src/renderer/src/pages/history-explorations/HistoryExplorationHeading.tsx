// History heading variants H1-H5 (explorations). Arrangement only: the
// same title/subtitle strings, handlers and shared controls as the default
// heading. H1/H3/H5 reuse PageHeading; H2/H4 build the subtitle row
// (subtitle text + ghost reload) because PageHeading has no slot there —
// promoting H2/H4 means extending PageHeading, see README.md.
import ExportFormatMenu from "@/components/common/ExportFormatMenu";
import { LastUpdatedIndicator } from "@/components/common/LastUpdatedIndicator";
import PageHeading from "@/components/common/PageHeading";
import { ReloadButton } from "@/components/common/ReloadButton";
import {
	Tooltip,
	TooltipContent,
	TooltipTrigger,
} from "@/components/ui/tooltip";
import { t } from "@/i18n/i18n";
import type { HistoryLayoutPreview } from "@/pages/home-explorations/store";
import {
	ClearAllIconButton,
	ExportIconMenu,
	FavoritesIconButton,
	type HistoryExplorationActions,
	MoreActionsMenu,
	SortIconSelect,
} from "./HistoryExplorationControls";

export interface HistoryExplorationHeadingProps {
	layout: Exclude<HistoryLayoutPreview, "default">;
	title: string;
	description: string;
	agoLabel: string;
	onRefresh: () => void;
	refreshing: boolean;
	actions: HistoryExplorationActions;
}

/** Ghost reload on the subtitle line (H2/H4), shared ReloadButton as-is. */
function SubtitleReload({
	agoLabel,
	onRefresh,
	refreshing,
}: Pick<
	HistoryExplorationHeadingProps,
	"agoLabel" | "onRefresh" | "refreshing"
>) {
	return (
		<>
			<span aria-live="polite" className="sr-only">
				{t("common.lastUpdatedWithValue", { value: agoLabel })}
			</span>
			<ReloadButton
				variant="ghost"
				onRefresh={onRefresh}
				refreshing={refreshing}
				ariaLabel={t("common.refreshAria")}
				className="text-muted-foreground hover:text-foreground"
			/>
		</>
	);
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
	layout,
	title,
	description,
	agoLabel,
	onRefresh,
	refreshing,
	actions,
}: HistoryExplorationHeadingProps) {
	if (layout === "h2" || layout === "h4") {
		return (
			<div className="flex flex-col">
				<h1 className="font-sans text-2xl font-medium tracking-tight text-foreground">
					{title}
				</h1>
				<div className="flex items-center gap-2">
					<p className="text-sm text-muted-foreground text-balance">
						{description}
					</p>
					<SubtitleReload
						agoLabel={agoLabel}
						onRefresh={onRefresh}
						refreshing={refreshing}
					/>
				</div>
			</div>
		);
	}

	if (layout === "h1") {
		return (
			<PageHeading title={title} description={description}>
				<ExportFormatMenu
					onExport={actions.onExport}
					disabled={actions.exportDisabled}
				/>
				<LastUpdatedIndicator
					agoLabel={agoLabel}
					onRefresh={onRefresh}
					refreshing={refreshing}
				/>
			</PageHeading>
		);
	}

	if (layout === "h3") {
		return (
			<PageHeading title={title} description={description}>
				<LastUpdatedIndicator
					agoLabel={agoLabel}
					onRefresh={onRefresh}
					refreshing={refreshing}
				/>
				<MoreActionsMenu
					onClearAll={actions.onClearAll}
					onExport={actions.onExport}
					exportDisabled={actions.exportDisabled}
				/>
			</PageHeading>
		);
	}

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
