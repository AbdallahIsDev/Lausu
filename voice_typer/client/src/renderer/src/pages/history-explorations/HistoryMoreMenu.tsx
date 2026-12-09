// Shared History "more actions" menu for H3 (far-right dots) and H5
// (last in the heading row): Export format submenu, then Clear All
// as a normal (non-destructive) item. The confirm dialog keeps the
// destructive affordance; this menu item does not.
import {
	Delete01Icon,
	Download01Icon,
	MoreHorizontalIcon,
} from "@hugeicons/core-free-icons";
import { HugeiconsIcon } from "@hugeicons/react";
import { Button } from "@/components/ui/button";
import {
	DropdownMenu,
	DropdownMenuContent,
	DropdownMenuItem,
	DropdownMenuSub,
	DropdownMenuSubContent,
	DropdownMenuSubTrigger,
	DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
	Tooltip,
	TooltipContent,
	TooltipTrigger,
} from "@/components/ui/tooltip";
import { t } from "@/i18n/i18n";
import type { ExportFormat } from "../../../../shared/export-format";

export interface HistoryMoreMenuProps {
	onClearAll: () => void;
	onExport: (format: ExportFormat) => void | Promise<void>;
	exportDisabled: boolean;
	/** Defaults to exportDisabled when the caller does not split them. */
	clearDisabled?: boolean;
	/** H3 only: ms-auto pins the dots to the row's far end. */
	farRight?: boolean;
}

export function HistoryMoreMenu({
	onClearAll,
	onExport,
	exportDisabled,
	clearDisabled,
	farRight = false,
}: HistoryMoreMenuProps) {
	const label = t("history.moreActions");
	return (
		<Tooltip>
			<DropdownMenu>
				<TooltipTrigger asChild>
					<DropdownMenuTrigger asChild>
						<Button
							variant="outline"
							size="icon-sm"
							aria-label={label}
							className={`text-muted-foreground hover:text-foreground${farRight ? " ms-auto" : ""}`}
						>
							<HugeiconsIcon
								icon={MoreHorizontalIcon}
								strokeWidth={2}
								className="h-4 w-4"
							/>
						</Button>
					</DropdownMenuTrigger>
				</TooltipTrigger>
				<DropdownMenuContent
					align="end"
					aria-label={label}
					className="flex flex-col gap-0.5"
				>
					<DropdownMenuSub>
						<DropdownMenuSubTrigger
							disabled={exportDisabled}
							className="gap-2.5"
						>
							<HugeiconsIcon
								icon={Download01Icon}
								strokeWidth={2}
								className="h-4 w-4"
							/>
							{t("exportFormat.export")}
						</DropdownMenuSubTrigger>
						<DropdownMenuSubContent>
							<DropdownMenuItem onSelect={() => onExport("json")}>
								{t("exportFormat.json")}
							</DropdownMenuItem>
							<DropdownMenuItem onSelect={() => onExport("csv")}>
								{t("exportFormat.csv")}
							</DropdownMenuItem>
						</DropdownMenuSubContent>
					</DropdownMenuSub>
					<DropdownMenuItem
						disabled={clearDisabled ?? exportDisabled}
						onSelect={onClearAll}
					>
						<HugeiconsIcon
							icon={Delete01Icon}
							strokeWidth={2}
							className="h-4 w-4"
						/>
						{t("history.clearAll")}
					</DropdownMenuItem>
				</DropdownMenuContent>
			</DropdownMenu>
			<TooltipContent>{label}</TooltipContent>
		</Tooltip>
	);
}
