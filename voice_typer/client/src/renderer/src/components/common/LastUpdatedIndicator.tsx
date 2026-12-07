import { RefreshIcon } from "@hugeicons/core-free-icons";
import { HugeiconsIcon } from "@hugeicons/react";
import { SEGMENTED_ACTION_BUTTON } from "@/components/common/ActionButtonsGroup";
import { Button } from "@/components/ui/button";
import { t } from "@/i18n/i18n";
import { cn } from "@/lib/utils";

interface LastUpdatedIndicatorProps {
	/** Localized relative label, e.g. "5s ago" or "Just now" (from useLastUpdated). */
	agoLabel: string;
	/** Refresh callback, calls the page's `load*` function. */
	onRefresh: () => void;
	/** True while the refresh is in-flight (disables the button + shows a spinner). */
	refreshing?: boolean;
	/** Disabled without the in-flight spinner (no data to refresh yet). */
	disabled?: boolean;
	/** Optional className override for the wrapping container. */
	className?: string;
	/** Render the trigger as a bare member of `ActionButtonsGroup`. */
	segmented?: boolean;
	/** Bare 28px box + 16px icon, title-bar style (grouped-joined header). */
	compact?: boolean;
}

export function LastUpdatedIndicator({
	agoLabel,
	onRefresh,
	refreshing = false,
	disabled = false,
	className,
	segmented = false,
	compact = false,
}: LastUpdatedIndicatorProps) {
	return (
		<div
			className={cn(
				"flex items-center text-xs text-muted-foreground",
				className,
			)}
			data-testid="last-updated-indicator"
		>
			{/* No visible text: the elapsed time is redundant next to the data
			    it describes, and the label made this control read as a
			    status line rather than the refresh action it is. The
			    relative time is still announced to assistive tech (and
			    still exposed in the title) so the freshness information is
			    not lost, only de-emphasised visually.
			    While a refresh is in flight the SAME icon spins in place
			    (animate-spin on the unchanged glyph). Swapping in a
			    different element here (e.g. a border-2 Spinner at a
			    different box size) reads as a size/color jump on every
			    click; rotating the mounted icon keeps the box, stroke,
			    and color identical so the only motion is the rotation.
			    The button stays disabled while refreshing (muted +
			    pointer-events-none per the Button base), and its
			    aria-label/title are untouched. */}
			{/* No live region before first data (disabled): first paint is
			    the skeleton, which carries zero live regions. */}
			{!disabled && (
				<span aria-live="polite" className="sr-only">
					{t("common.lastUpdatedWithValue", { value: agoLabel })}
				</span>
			)}
			{/* Same box + treatment as the adjacent share trigger
			    (`variant="outline" size="icon"`), so the two controls in
			    this cluster read as one row instead of two different
			    sized boxes. */}
			<Button
				variant={segmented ? "ghost" : "outline"}
				size="icon"
				onClick={onRefresh}
				disabled={refreshing || disabled}
				aria-label={t("common.refreshAria")}
				title={`${t("common.lastUpdatedWithValue", { value: agoLabel })} · ${t("common.refreshAria")}`}
				className={cn(
					"text-muted-foreground hover:text-foreground",
					segmented && SEGMENTED_ACTION_BUTTON,
					compact && "h-7 w-7 rounded-lg",
				)}
			>
				<HugeiconsIcon
					icon={RefreshIcon}
					strokeWidth={1.625}
					aria-hidden="true"
					className={cn("h-4 w-4 shrink-0", refreshing && "animate-spin")}
				/>
			</Button>
		</div>
	);
}
