// Composes Home's hero slot + stats/recent cards for explorations.
// Default/Default renders the exact shipped nodes (no extra DOM):
// heroDefault, then today's two separate grouped wrappers (applied
// by Home's render props), in the same parent flex-col gap-4.
import type { ReactNode } from "react";
import {
	HeroV5Left,
	type HeroVariantProps,
	HeroVariants,
} from "./HeroVariants";
import { useHomeExplorations } from "./store";

interface ExplorationLayoutProps extends HeroVariantProps {
	heroDefault: ReactNode;
	statsNode: ReactNode;
	recentNode: ReactNode;
}

const JOINED_OUTER =
	"overflow-hidden rounded-lg bg-border/10 p-0 dark:bg-border/5 w-full";

export function ExplorationLayout({
	heroDefault,
	statsNode,
	recentNode,
	...heroProps
}: ExplorationLayoutProps) {
	const { hero, cards } = useHomeExplorations();
	const joined = cards === "joined";

	if (hero === "v5") {
		const heroLeft = <HeroV5Left props={heroProps} />;
		const grid = (
			<div className="grid w-full grid-cols-[320px_minmax(0,1fr)] gap-4 max-[899px]:grid-cols-1">
				<div className="w-[320px] max-w-full min-w-0 max-[899px]:w-full">
					{heroLeft}
				</div>
				<div className="min-w-0">{statsNode}</div>
			</div>
		);
		if (joined) {
			return (
				<div
					data-testid="home-cards-joined"
					className={`${JOINED_OUTER} flex flex-col gap-0`}
				>
					{grid}
					<div aria-hidden className="border-t border-border/8" />
					{recentNode}
				</div>
			);
		}
		return (
			<>
				{grid}
				{recentNode}
			</>
		);
	}

	const heroNode =
		hero === "default" ? (
			heroDefault
		) : (
			<HeroVariants {...heroProps} variant={hero} />
		);

	if (joined) {
		return (
			<>
				{heroNode}
				<div
					data-testid="home-cards-joined"
					className={`${JOINED_OUTER} flex flex-col gap-0 divide-y divide-border/10 dark:divide-border/8`}
				>
					{statsNode}
					{recentNode}
				</div>
			</>
		);
	}

	return (
		<>
			{heroNode}
			{statsNode}
			{recentNode}
		</>
	);
}
