// Shared History toolbar controls for the header-layout explorations.
// Text variants copy the pre-exploration History toolbar buttons verbatim
// (same handlers, icons, tokens, hover treatments); icon variants reuse
// the shared ui/tooltip + Radix menu/select primitives directly.
import { Sorting01Icon, StarIcon } from "@hugeicons/core-free-icons";
import { HugeiconsIcon } from "@hugeicons/react";
import { Button } from "@/components/ui/button";
import {
	Select,
	SelectContent,
	SelectItem,
	SelectTrigger,
	SelectValue,
} from "@/components/ui/select";
import {
	Tooltip,
	TooltipContent,
	TooltipTrigger,
} from "@/components/ui/tooltip";
import { t } from "@/i18n/i18n";
import type { ExportFormat } from "../../../../shared/export-format";
import type { HistorySortOrder } from "../history/utils/historySort";

export interface HistoryExplorationActions {
	favoritesOnly: boolean;
	onToggleFavorites: () => void;
	sortOrder: HistorySortOrder;
	onSortChange: (value: HistorySortOrder) => void;
	onClearAll: () => void;
	onExport: (format: ExportFormat) => void | Promise<void>;
	exportDisabled: boolean;
	clearDisabled: boolean;
}

const FAVORITES_ACTIVE_CLASSES =
	"bg-warning/15 text-warning border-warning/30 hover:bg-warning/25";
const FAVORITES_IDLE_CLASSES = "text-muted-foreground hover:text-foreground";

export function FavoritesButton({
	favoritesOnly,
	onToggleFavorites,
}: Pick<HistoryExplorationActions, "favoritesOnly" | "onToggleFavorites">) {
	return (
		<Button
			variant="outline"
			size="sm"
			onClick={onToggleFavorites}
			aria-pressed={favoritesOnly}
			aria-label={t("history.favorites")}
			className={`gap-2 ${favoritesOnly ? FAVORITES_ACTIVE_CLASSES : FAVORITES_IDLE_CLASSES}`}
		>
			<HugeiconsIcon
				icon={StarIcon}
				strokeWidth={2}
				fill={favoritesOnly ? "currentColor" : "none"}
				className={`h-4 w-4 ${favoritesOnly ? "text-warning" : ""}`}
			/>
			{t("history.favorites")}
		</Button>
	);
}

export function FavoritesIconButton({
	favoritesOnly,
	onToggleFavorites,
}: Pick<HistoryExplorationActions, "favoritesOnly" | "onToggleFavorites">) {
	const label = t("history.favorites");
	return (
		<Tooltip>
			<TooltipTrigger asChild>
				<Button
					variant="outline"
					size="icon"
					onClick={onToggleFavorites}
					aria-pressed={favoritesOnly}
					aria-label={label}
					className={
						favoritesOnly ? FAVORITES_ACTIVE_CLASSES : FAVORITES_IDLE_CLASSES
					}
				>
					<HugeiconsIcon
						icon={StarIcon}
						strokeWidth={2}
						fill={favoritesOnly ? "currentColor" : "none"}
						className={`h-4 w-4 ${favoritesOnly ? "text-warning" : ""}`}
					/>
				</Button>
			</TooltipTrigger>
			<TooltipContent>{label}</TooltipContent>
		</Tooltip>
	);
}

export function SortIconSelect({
	sortOrder,
	onSortChange,
}: Pick<HistoryExplorationActions, "sortOrder" | "onSortChange">) {
	return (
		<Select
			value={sortOrder}
			onValueChange={(v) => onSortChange(v as HistorySortOrder)}
		>
			<Tooltip>
				<TooltipTrigger asChild>
					<SelectTrigger
						size="sm"
						hideChevron
						aria-label={t("common.sortAria")}
						className="size-9 justify-center px-0 text-muted-foreground transition-[color,box-shadow,background-color] hover:text-foreground"
					>
						<HugeiconsIcon
							icon={Sorting01Icon}
							strokeWidth={2}
							aria-hidden="true"
							className="size-4"
						/>
						<span className="sr-only">
							<SelectValue />
						</span>
					</SelectTrigger>
				</TooltipTrigger>
				<TooltipContent>{t("common.sortAria")}</TooltipContent>
			</Tooltip>
			<SelectContent
				position="popper"
				align="start"
				className="rounded-lg border border-border/8 bg-surface"
			>
				<SelectItem value="newest">{t("common.sortNewest")}</SelectItem>
				<SelectItem value="oldest">{t("common.sortOldest")}</SelectItem>
				<SelectItem value="az">{t("common.sortAZ")}</SelectItem>
				<SelectItem value="za">{t("common.sortZA")}</SelectItem>
			</SelectContent>
		</Select>
	);
}
