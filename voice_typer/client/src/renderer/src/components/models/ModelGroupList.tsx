import type { ComponentProps, ReactNode } from "react";
import { useContext } from "react";
import {
	DividedCard,
	DividedCardContext,
} from "@/components/common/DividedCard";
import {
	Accordion,
	AccordionContent,
	AccordionItem,
	AccordionTrigger,
} from "@/components/ui/accordion";
import { cn } from "@/lib/utils";

// ── Group shell ───────────────────────────────────────────────────────

/**
 * The accordion container shared by Local Models + Cloud Models.
 * Matches the pre-overhaul Local Models treatment
 * (rounded-lg border bg-subtle) so both tabs read as the same
 * surface.
 */
export function ModelGroupAccordion({
	className,
	...props
}: ComponentProps<typeof Accordion>) {
	return (
		<Accordion
			className={cn(
				"rounded-lg border border-border/8 bg-surface-subtle",
				className,
			)}
			{...props}
		/>
	);
}

export function ModelGroupItem({
	className,
	...props
}: ComponentProps<typeof AccordionItem>) {
	return (
		<AccordionItem
			className={cn("border-border/8 data-open:bg-transparent", className)}
			{...props}
		/>
	);
}

export function ModelGroupTrigger({
	className,
	children,
	actions,
	...props
}: ComponentProps<typeof AccordionTrigger>) {
	return (
		<AccordionTrigger
			headingLevel={2}
			className={cn(
				// Full-width row: the primitive spreads its two groups with
				// `justify-between` — the left content group below against
				// the trailing action+chevron group. The trigger button is
				// the single hover surface (`hover:bg-foreground/5`).
				"items-center justify-between gap-2 px-4 py-2.5 text-sm font-medium text-foreground hover:bg-foreground/5 hover:no-underline data-open:bg-transparent",
				className,
			)}
			// The Cloud tab's provider-level Configure button rides in
			// the trigger's trailing group, inside the button, immediately
			// LEFT of the disclosure chevron. Its click is stopped before
			// it can toggle the panel (see the primitive).
			actions={actions}
			{...props}
		>
			<div className="flex min-w-0 flex-1 items-center gap-2">{children}</div>
		</AccordionTrigger>
	);
}

/** The expanded-group content wrapper: rows separated by hairline dividers. */
export function ModelGroupContent({
	className,
	children,
	...props
}: ComponentProps<typeof AccordionContent>) {
	return (
		<AccordionContent className={cn("px-0 pb-0", className)} {...props}>
			<DividedCard variant="plain">{children}</DividedCard>
		</AccordionContent>
	);
}

// ── Single model/plan row ─────────────────────────────────────────────

export interface ModelVariantRowProps {
	/** Row heading (the model/plan display name). The accordion group
	 *  header is an <h2>, so rows are <h3> (also valid under a page-level
	 *  TTS <h2>). Callers may request <h4> for a deeper nesting. */
	name: string;
	/** Heading element level, 3 by default. */
	headingLevel?: 3 | 4;
	/** Optional badges rendered inline next to the heading. */
	headingExtra?: ReactNode;
	/** Metadata line: `MetadataPair` values + icon-only metadata chips. */
	meta?: ReactNode;
	/** Right-side actions (e.g. `ModelCardActions`, a Configure button). */
	actions?: ReactNode;
}

export function ModelVariantRow({
	name,
	headingLevel = 3,
	headingExtra,
	meta,
	actions,
}: ModelVariantRowProps) {
	// Inside a DividedCard the container owns horizontal padding;
	// standalone renders keep px-4.
	const divided = useContext(DividedCardContext);
	const Heading = headingLevel === 3 ? "h3" : "h4";
	return (
		<div
			className={cn(
				"flex items-center gap-3 py-2.5",
				divided ? "px-0" : "px-4",
			)}
		>
			<div className="flex min-w-0 flex-1 flex-col gap-1">
				<div className="flex items-center gap-2">
					<Heading
						className="truncate text-sm font-medium text-foreground"
						title={name}
					>
						{name}
					</Heading>
					{headingExtra}
				</div>
				{meta && (
					<div className="flex flex-wrap items-center gap-x-3 gap-y-1.5 text-xs">
						{meta}
					</div>
				)}
			</div>
			{actions && (
				<div className="flex shrink-0 items-center gap-2">{actions}</div>
			)}
		</div>
	);
}

// ── Metadata primitives (point 6) ─────────────────────────────────────

/**
 * Label+value pair: the LABEL word renders muted/secondary, then a
 * colon, then the VALUE in the primary text color, visually a
 * "named metric with a measured value" (e.g. "VRAM: ~512 MB",
 * "WER: 5.0%").
 */
export function MetadataPair({
	label,
	value,
}: {
	label: string;
	value: string;
}) {
	return (
		<span className="inline-flex items-baseline gap-1">
			<span className="text-muted-foreground">{label}</span>
			<span className="text-muted-foreground">: {value}</span>
		</span>
	);
}
