import type { ComponentProps, ElementType, ReactNode } from "react";
import { cn } from "@/lib/utils";

// The plate is palette-independent on purpose (like the caption buttons):
// neutral-100 reads as a keycap in light; in dark the fill is the border
// color at 8% (white-at-8% via the token). text-foreground is
// token-derived so it stays readable across every light/dark/custom preset.
export const KBD_CHIP_CLASSES =
	"mb-1 rounded-md border border-border/15 bg-neutral-100 px-2 py-0.5 font-mono text-xs text-foreground shadow-[0_4px_0_0_rgb(0_0_0/0.2)] dark:bg-border/8 dark:shadow-[0_4px_0_0_rgb(255_255_255/0.2)]";

interface KbdProps {
	children: ReactNode;
	as?: ElementType;
	/** Optional className override / extension. */
	className?: string;
}

export function Kbd({ children, as: Tag = "kbd", className }: KbdProps) {
	return (
		<Tag data-slot="kbd" className={cn(KBD_CHIP_CLASSES, className)}>
			{children}
		</Tag>
	);
}

export function KbdGroup({ className, ...props }: ComponentProps<"kbd">) {
	return (
		<kbd
			data-slot="kbd-group"
			className={cn("inline-flex items-center gap-1", className)}
			{...props}
		/>
	);
}
