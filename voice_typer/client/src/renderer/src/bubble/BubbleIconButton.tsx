import type { ReactNode } from "react";
import { BUBBLE_BUTTON_CLASS } from "./constants";

/** Shared shell for the bubble's three icon affordances (mic / stop / dismiss). */
export function BubbleIconButton({
	label,
	onClick,
	disabled,
	children,
}: {
	label: string;
	onClick: () => void;
	disabled?: boolean;
	children: ReactNode;
}) {
	return (
		<button
			type="button"
			onClick={onClick}
			disabled={disabled}
			aria-label={label}
			title={label}
			aria-disabled={disabled}
			className={BUBBLE_BUTTON_CLASS}
		>
			{children}
		</button>
	);
}
