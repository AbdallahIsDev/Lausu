import type { ReactNode } from "react";
import { useContext } from "react";
import { cn } from "@/lib/utils";
import { DividedCardContext } from "./DividedCard";

type ReadonlyRowVariant = "value-emphasized" | "label-emphasized";

interface ReadonlyRowProps {
	/** Static label text (always a string, never markup). */
	label: string;
	/** Value content. May be a string, number, or ReactNode (e.g. a
	 *  `<StatusDot>` or `<CacheStatusBadge>`). */
	value: ReactNode;
	/** Visual emphasis. Defaults to `value-emphasized`. See the
	 *  component-level JSDoc for the rationale per variant. */
	variant?: ReadonlyRowVariant;
}

export function ReadonlyRow({
	label,
	value,
	variant = "value-emphasized",
}: ReadonlyRowProps) {
	const labelEmphasized = variant === "label-emphasized";
	// Inside a DividedCard the container owns horizontal padding;
	// standalone rows keep px-4 (same contract as SettingRow).
	const divided = useContext(DividedCardContext);
	return (
		<div
			className={cn(
				"flex items-center justify-between py-2.5",
				divided ? "px-0" : "px-4",
				labelEmphasized ? "gap-6" : "gap-4",
			)}
		>
			<span
				className={cn(
					"text-sm",
					labelEmphasized
						? "font-medium text-foreground"
						: "text-muted-foreground",
				)}
			>
				{label}
			</span>
			<span
				className={cn(
					"text-sm",
					labelEmphasized
						? "shrink-0 text-end text-muted-foreground"
						: "font-medium text-foreground",
				)}
			>
				{value}
			</span>
		</div>
	);
}
