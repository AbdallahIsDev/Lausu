import type { ComponentType, CSSProperties, ReactNode } from "react";
import { createContext } from "react";
import { cn } from "@/lib/utils";

/**
 * True inside a DividedCard: the container owns the horizontal
 * padding, so rows drop their own `px-*` and the `divide-*` lines
 * inset from the card edges instead of stretching edge to edge.
 * Row primitives (SettingRow, ReadonlyRow, ModelVariantRow, ...)
 * read it to switch `px-4` <-> `px-0`.
 */
export const DividedCardContext = createContext(false);

export type DividedCardVariant = "standard" | "inset" | "plain";

export interface DividedCardProps {
	children: ReactNode;
	/** `standard`: the settings-card surface. `inset`: the flush
	 *  inner surface (solid white in light) used inside the
	 *  grouped-joined parents on Home/History; it carries a 2px
	 *  margin frame (`m-0.5 mt-0`, flush under the header) instead
	 *  of a border, so the parent fill shows around it in both
	 *  modes. `plain`: no
	 *  border/background/radius (nested lists, onboarding rows). */
	variant?: DividedCardVariant;
	/** Divider axis. `y` (default) stacks rows; `x` splits columns. */
	axis?: "y" | "x";
	/** Set false for composite cards whose sections keep their own
	 *  structural borders (the container then only owns the padding
	 *  inset, and those borders inset with it). */
	dividers?: boolean;
	/** Container horizontal padding — this is what insets the
	 *  dividers. Pass `""` when an ancestor already pads. */
	paddingX?: string;
	/** Container vertical padding. Rows normally own their vertical
	 *  padding, so the default is none; flush lists pass `py-2.5`. */
	paddingY?: string;
	/** Extra container classes (layout, overflow, test hooks).
	 *  Merged after the variant classes, so e.g. `bg-surface`
	 *  overrides the standard fill. */
	className?: string;
	/** Rendered element. `div` default; `section`/`ul` keep the
	 *  landmark/list semantics of the surfaces being migrated. */
	as?: "div" | "section" | "ul";
	/** Only with `as="section"`: accessible name for the landmark. */
	"aria-label"?: string;
	"data-testid"?: string;
	/** Settings-search row marker, forwarded to the container. */
	"data-settings-row-label"?: string;
}

const VARIANT_CLASSES: Record<DividedCardVariant, string> = {
	// Dark mode drops the parent border (the fill alone separates the
	// card from the page); light keeps the 1px outline.
	standard: "rounded-lg border border-border/8 bg-surface-subtle dark:border-0",
	// No border: a 2px margin frame lets the grouped-joined parent's
	// fill show around the inner surface in both modes (a border in
	// the parent's fill color blended unpredictably where the inner
	// fill meets the page background). Top margin is 0: the inner
	// surface sits flush under the parent's header row. Radius is the
	// parent's `rounded-lg` minus the 2px frame (inline style below so
	// the `rounded-lg` squircle-gate class stays; both radius regimes
	// — 10px circular, 26px squircle — shrink by the same 2px).
	inset: "m-0.5 mt-0 overflow-hidden rounded-lg bg-white dark:bg-border/7",
	plain: "",
};

export function DividedCard({
	children,
	variant = "standard",
	axis = "y",
	dividers = true,
	paddingX = "px-4",
	paddingY = "",
	className,
	as = "div",
	"aria-label": ariaLabel,
	"data-testid": testId,
	"data-settings-row-label": settingsRowLabel,
}: DividedCardProps) {
	const Tag = as as unknown as ComponentType<{
		className?: string;
		style?: CSSProperties;
		children?: ReactNode;
		"aria-label"?: string;
		"data-testid"?: string;
		"data-settings-row-label"?: string;
	}>;
	const divider = !dividers
		? ""
		: axis === "y"
			? variant === "inset"
				? "divide-y divide-border/10 dark:divide-border/8"
				: "divide-y divide-border/8"
			: variant === "inset"
				? "divide-x divide-border/10 dark:divide-border/8"
				: "divide-x divide-border/8";
	return (
		<DividedCardContext.Provider value={true}>
			<Tag
				style={
					variant === "inset"
						? { borderRadius: "calc(var(--radius-lg) - 2px)" }
						: undefined
				}
				className={cn(
					VARIANT_CLASSES[variant],
					paddingX,
					paddingY,
					divider,
					className,
				)}
				aria-label={ariaLabel}
				data-testid={testId}
				data-settings-row-label={settingsRowLabel}
			>
				{children}
			</Tag>
		</DividedCardContext.Provider>
	);
}
