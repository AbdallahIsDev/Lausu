// History heading variant H5 (exploration). Arrangement only: the same
// title/subtitle strings, handlers and shared controls as the default
// heading. (H3's heading is the shared default PageHeading in
// History.tsx; only its toolbar row differs.)
import { Fragment, type ReactNode } from "react";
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
	FavoritesButton,
	FavoritesIconButton,
	type HistoryExplorationActions,
	SortIconSelect,
} from "./HistoryExplorationControls";
import { HistoryMoreMenu } from "./HistoryMoreMenu";

/** H5 row order: Favorites, Sort, Reload, More. Drives render order. */
export const H5_ROW_ORDER = ["favorites", "sort", "reload", "more"] as const;
export type H5RowSlot = (typeof H5_ROW_ORDER)[number];

export interface HistoryExplorationHeadingProps {
	layout: "h5";
	/** Regular = labeled buttons (no tooltips); compact = icon row. */
	regular: boolean;
	title: string;
	description: string;
	agoLabel: string;
	onRefresh: () => void;
	refreshing: boolean;
	actions: HistoryExplorationActions;
}

/** H5 reload: primitive directly so the shared Tooltip replaces the
 *  native `title` LastUpdatedIndicator would carry. Same component in
 *  both modes, so its rotation state survives a mode flip. */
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
	const slots: Record<H5RowSlot, ReactNode> = {
		favorites: regular ? (
			<FavoritesButton
				favoritesOnly={actions.favoritesOnly}
				onToggleFavorites={actions.onToggleFavorites}
			/>
		) : (
			<FavoritesIconButton
				favoritesOnly={actions.favoritesOnly}
				onToggleFavorites={actions.onToggleFavorites}
			/>
		),
		sort: regular ? (
			<SortSelect
				value={actions.sortOrder}
				onValueChange={actions.onSortChange}
			/>
		) : (
			<SortIconSelect
				sortOrder={actions.sortOrder}
				onSortChange={actions.onSortChange}
			/>
		),
		reload: (
			<IconReload
				agoLabel={agoLabel}
				onRefresh={onRefresh}
				refreshing={refreshing}
			/>
		),
		more: (
			<HistoryMoreMenu
				onClearAll={actions.onClearAll}
				onExport={actions.onExport}
				exportDisabled={actions.exportDisabled}
				clearDisabled={actions.clearDisabled}
			/>
		),
	};
	// Keyed slots: the reload button keeps its DOM node across a
	// compact<->regular flip (rotation state), the labeled/icon
	// variants of the other slots swap in place.
	return (
		<PageHeading title={title} description={description}>
			{H5_ROW_ORDER.map((slot) => (
				<Fragment key={slot}>{slots[slot]}</Fragment>
			))}
		</PageHeading>
	);
}
