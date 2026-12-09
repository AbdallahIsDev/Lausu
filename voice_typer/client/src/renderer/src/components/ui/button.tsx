import { cva, type VariantProps } from "class-variance-authority";
import { Slot } from "radix-ui";
import type * as React from "react";

import { cn } from "#utils";

// Borderless pair for variants that must paint NO border in EITHER
// scheme: `dark:border-transparent` stays alongside the plain one
// so no scheme rule can resurrect the base border.
const borderless = "border-transparent dark:border-transparent";

const buttonVariants = cva(
	// PERF: enumerated `transition` property list instead of
	// `transition-all`. The Button actually transitions colors
	// (hover/aria-expanded backgrounds, text, border), box-shadow
	// (focus-visible ring), opacity (disabled), and transform
	// (active:translate-y-px), exactly Tailwind's default `transition`
	// set. `transition-all` would additionally watch every other
	// animatable property (width/height/padding changes from variant
	// swaps), promoting needless main-thread style recalculation.
	// RADIUS 8px (2026-10-02): buttons are 0.5rem while panels/cards
	// stay on the 10px --radius; a button is a smaller object and the
	// tighter corner reads as "control", not "surface".
	// BORDER: 1px, base border color at 12% light / 8% dark.
	// The accent blue variant opts out via `borderless`.
	"group/button inline-flex shrink-0 items-center justify-center rounded-lg border border-border/[0.12] dark:border-border/[0.08] bg-clip-padding text-sm font-medium leading-[1.3] whitespace-nowrap transition outline-hidden select-none cursor-pointer focus-visible:border-ring focus-visible:ring-1 focus-visible:ring-ring active:not-aria-[haspopup]:translate-y-px disabled:cursor-not-allowed disabled:pointer-events-none disabled:opacity-50 aria-invalid:border-destructive aria-invalid:ring-1 aria-invalid:ring-destructive/20 dark:aria-invalid:border-destructive/50 dark:aria-invalid:ring-destructive/40 [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-4",
	{
		variants: {
			variant: {
				// Accent blue: the one button with NO border (2026-10-02);
				// `borderless` covers both schemes.
				default: `${borderless} bg-primary text-primary-foreground hover:bg-primary/80`,
				// Neutral button (2026-10-02): fill #FFFFFF/5 in dark and
				// #000000/5 in light — one class, `bg-border/5`, because the
				// border token flips with the scheme. Hover is the same token
				// at 8%.
				outline:
					"bg-border/5 text-foreground hover:bg-border/8 aria-expanded:bg-border/8 aria-expanded:text-foreground",
				secondary:
					"bg-border/5 text-foreground hover:bg-border/8 aria-expanded:bg-border/8 aria-expanded:text-foreground",
				ghost: `${borderless} hover:bg-border/8 hover:text-foreground aria-expanded:bg-border/8 aria-expanded:text-foreground`,
				destructive:
					"bg-destructive/10 text-destructive hover:bg-destructive/20 focus-visible:border-destructive/40 focus-visible:ring-destructive/20 dark:bg-destructive/20 dark:hover:bg-destructive/30 dark:focus-visible:ring-destructive/40",
				// warning variant for mid-tier destructive actions
				// (e.g. ConfirmDialog variant="warning", skip onboarding,
				// discard draft). Less alarming than destructive (amber, not
				// red) but visually distinct from default. Uses the --warning
				// design token from the status-token palette so the tint
				// tracks the active theme (light/dark/custom).
				warning:
					"bg-warning/15 text-warning hover:bg-warning/25 focus-visible:border-warning/40 focus-visible:ring-warning/20",
				// No border/box: `link` is a text affordance, not a control.
				link: `${borderless} px-0 text-primary underline-offset-4 hover:underline`,
			},
			size: {
				default:
					// Fixed heights, no py-*: xs 28, sm/default 32, lg 36, xl 40.
					// Icon sizes are square at the same heights (icon-xs 24 pre-existing).
					"h-8 w-fit gap-2 px-3",
				xs: "h-7 w-fit gap-1 px-2.5 text-xs [&_svg:not([class*='size-'])]:size-3",
				sm: "h-8 w-fit gap-1 px-3",
				lg: "h-9 w-fit gap-2 px-4",
				xl: "h-10 w-fit gap-2 px-4",
				icon: "size-9",
				"icon-xs": "size-6 [&_svg:not([class*='size-'])]:size-3",
				"icon-sm": "size-8",
				"icon-lg": "size-10",
				// Intentional exceptions — preserved dimensions:
				// titlebar = ToolbarButton's 24px square (titleBarButtons.tsx).
				titlebar: "size-6",
				// row-action = icon-xs's 24px square with 12px glyphs.
				"row-action": "size-6 [&_svg:not([class*='size-'])]:size-3",
				// compact = 24px dense text button (toggle-segment height).
				compact:
					"h-6 w-fit gap-1 px-2.5 text-xs [&_svg:not([class*='size-'])]:size-3",
			},
		},
		defaultVariants: {
			variant: "default",
			size: "default",
		},
	},
);

function Button({
	className,
	variant = "default",
	size = "default",
	asChild = false,
	children,
	...props
}: React.ComponentProps<"button"> &
	VariantProps<typeof buttonVariants> & {
		asChild?: boolean;
	}) {
	const Comp = asChild ? Slot.Root : "button";

	// Dev-mode a11y warning: an interactive control with no accessible name
	// (no text children, no aria-label, no aria-labelledby) is invisible to
	// screen readers. Surfaces the gap during development only.
	if (
		process.env.NODE_ENV !== "production" &&
		!children &&
		!props["aria-label"] &&
		!props["aria-labelledby"]
	) {
		console.warn(
			"[renderer:Button] no `aria-label`/`aria-labelledby` or text content",
		);
	}

	return (
		<Comp
			data-slot="button"
			data-variant={variant}
			data-size={size}
			className={cn(buttonVariants({ variant, size, className }))}
			{...props}
		>
			{children}
		</Comp>
	);
}

export { Button, buttonVariants };
