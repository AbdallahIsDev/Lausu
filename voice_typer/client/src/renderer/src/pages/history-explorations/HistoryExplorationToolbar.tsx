// History toolbar variants H1-H4 (explorations). H5 renders no toolbar:
// all controls live in the heading's icon row. H4 is the H2 arrangement
// made sticky within the app scroll container (App.tsx main
// `flex-1 overflow-y-auto`), page-bg fill, bottom border only once the
// container has scrolled. Day-section titles are NOT made sticky here:
// they render inside ActivityList's `overflow-hidden` sections, so a
// clean sticky needs that component (out of exploration scope).
import { useEffect, useRef, useState } from "react";
import ExportFormatMenu from "@/components/common/ExportFormatMenu";
import { SortSelect } from "@/components/common/SortSelect";
import { cn } from "@/lib/utils";
import type { HistoryLayoutPreview } from "@/pages/home-explorations/store";
import {
	ClearAllButton,
	FavoritesButton,
	type HistoryExplorationActions,
} from "./HistoryExplorationControls";

function useScrolledPastTop(ref: React.RefObject<HTMLDivElement | null>) {
	const [scrolled, setScrolled] = useState(false);
	useEffect(() => {
		const el = ref.current;
		if (!el) return;
		let container: HTMLElement | null = null;
		let node: HTMLElement | null = el.parentElement;
		while (node) {
			const overflowY = window.getComputedStyle(node).overflowY;
			if (overflowY === "auto" || overflowY === "scroll") {
				container = node;
				break;
			}
			node = node.parentElement;
		}
		const onScroll = () =>
			setScrolled(container ? container.scrollTop > 0 : window.scrollY > 0);
		onScroll();
		const target: HTMLElement | Window = container ?? window;
		target.addEventListener("scroll", onScroll, { passive: true });
		return () => target.removeEventListener("scroll", onScroll);
	}, [ref]);
	return scrolled;
}

export function HistoryExplorationToolbar({
	layout,
	actions,
}: {
	layout: Exclude<HistoryLayoutPreview, "default">;
	actions: HistoryExplorationActions;
}) {
	const toolbarRef = useRef<HTMLDivElement>(null);
	const scrolled = useScrolledPastTop(toolbarRef);

	if (layout === "h5") return null;

	const favoritesAndSort = (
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
	);
	const exportAndClear = (
		<div className="flex flex-wrap items-center gap-2">
			<ExportFormatMenu
				onExport={actions.onExport}
				disabled={actions.exportDisabled}
			/>
			<ClearAllButton onClearAll={actions.onClearAll} />
		</div>
	);

	if (layout === "h1") {
		return (
			<div className="flex w-full flex-wrap items-center justify-between gap-6">
				{favoritesAndSort}
				<ClearAllButton onClearAll={actions.onClearAll} />
			</div>
		);
	}

	if (layout === "h3") {
		return (
			<div className="flex w-full flex-wrap items-center gap-2">
				{favoritesAndSort}
			</div>
		);
	}

	// h2 arrangement; h4 adds the sticky treatment.
	return (
		<div
			ref={toolbarRef}
			data-testid="history-exploration-toolbar"
			className={cn(
				"flex w-full flex-wrap items-center justify-between gap-2",
				layout === "h4" && [
					"sticky top-0 z-10 bg-background py-2",
					scrolled && "border-b border-border/8",
				],
			)}
		>
			{favoritesAndSort}
			{exportAndClear}
		</div>
	);
}
