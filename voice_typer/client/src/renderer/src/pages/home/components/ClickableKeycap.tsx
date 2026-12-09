// Clickable keycap: reuses the shipped Kbd chip classes (shadow depth
// D = 4px, see components/common/Kbd.tsx). Down 60ms, up 120ms ease-out.
import type { ReactNode } from "react";
import { useEffect, useRef, useState } from "react";
import { KBD_CHIP_CLASSES } from "@/components/common/Kbd";
import { cn } from "@/lib/utils";

export const KEYCAP_DEPTH_PX = 4;

export interface ClickableKeycapProps {
	label?: string;
	children?: ReactNode;
	ariaLabel?: string;
	"aria-label"?: string;
	onActivate: () => void;
	disabled?: boolean;
}

export function ClickableKeycap({
	label,
	children,
	ariaLabel,
	"aria-label": ariaLabelAttr,
	onActivate,
	disabled = false,
}: ClickableKeycapProps) {
	const [pressed, setPressed] = useState(false);
	const cancelledRef = useRef(false);
	const downRef = useRef(false);
	const suppressClickRef = useRef(false);
	const keyboardTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

	useEffect(() => {
		return () => {
			if (keyboardTimerRef.current) clearTimeout(keyboardTimerRef.current);
		};
	}, []);

	const handlePointerDown = () => {
		if (disabled) return;
		cancelledRef.current = false;
		suppressClickRef.current = false;
		downRef.current = true;
		setPressed(true);
	};

	const handlePointerLeave = () => {
		if (!downRef.current) return;
		cancelledRef.current = true;
		downRef.current = false;
		setPressed(false);
	};

	const handlePointerUp = () => {
		const wasDown = downRef.current;
		downRef.current = false;
		setPressed(false);
		if (disabled || !wasDown || cancelledRef.current) return;
		suppressClickRef.current = true;
		onActivate();
	};

	const handlePointerCancel = () => {
		cancelledRef.current = true;
		downRef.current = false;
		setPressed(false);
	};

	const handleClick = () => {
		if (suppressClickRef.current) {
			suppressClickRef.current = false;
			return;
		}
		if (disabled || cancelledRef.current) return;
		onActivate();
	};

	const handleKeyDown = (e: React.KeyboardEvent) => {
		if (disabled || e.repeat) return;
		if (e.key === "Enter" || e.key === " ") {
			if (keyboardTimerRef.current) clearTimeout(keyboardTimerRef.current);
			setPressed(true);
			keyboardTimerRef.current = setTimeout(() => {
				setPressed(false);
				keyboardTimerRef.current = null;
			}, 120);
		}
	};

	const handleKeyUp = (e: React.KeyboardEvent) => {
		if (e.key === "Enter" || e.key === " ") {
			setPressed(false);
		}
	};

	const content = children ?? label;
	const effectiveAriaLabel =
		ariaLabel ??
		ariaLabelAttr ??
		(typeof content === "string" ? content : undefined);

	return (
		<button
			type="button"
			aria-label={effectiveAriaLabel}
			aria-disabled={disabled || undefined}
			data-testid="clickable-keycap"
			data-pressed={pressed || undefined}
			onPointerDown={handlePointerDown}
			onPointerUp={handlePointerUp}
			onPointerLeave={handlePointerLeave}
			onPointerCancel={handlePointerCancel}
			onClick={handleClick}
			onKeyDown={handleKeyDown}
			onKeyUp={handleKeyUp}
			style={{
				transform: pressed ? `translateY(${KEYCAP_DEPTH_PX}px)` : undefined,
				transitionDuration: pressed ? "60ms" : "120ms",
			}}
			className={cn(
				KBD_CHIP_CLASSES,
				"inline-block cursor-pointer select-none transition-[transform,box-shadow,background-color] ease-out hover:brightness-110 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring",
				pressed &&
					"shadow-[0_1px_0_0_rgb(0_0_0/0.2)] dark:shadow-[0_1px_0_0_rgb(255_255_255/0.2)]",
				disabled && "cursor-not-allowed opacity-50",
			)}
		>
			{content}
		</button>
	);
}

/** Renders one keycap per key ("Caps Lock", "Ctrl+Shift+V") incl. chords. */
export function ClickableKeycaps({
	keys,
	onActivate,
	disabled,
	ariaLabel,
}: {
	keys: string;
	onActivate: () => void;
	disabled?: boolean;
	ariaLabel: string;
}) {
	const alternatives = keys
		.split(" / ")
		.map((alt) =>
			alt
				.split("+")
				.map((k) => k.trim())
				.filter(Boolean),
		)
		.filter((parts) => parts.length > 0);
	return (
		<span className="inline-flex shrink-0 items-center gap-1">
			{alternatives.map((parts, altIndex) => (
				<span key={parts.join("+")} className="inline-flex items-center gap-1">
					{altIndex > 0 && (
						<span aria-hidden className="text-xs text-muted-foreground">
							{" / "}
						</span>
					)}
					{parts.map((part) => (
						<ClickableKeycap
							key={part}
							label={part}
							onActivate={onActivate}
							disabled={disabled}
							ariaLabel={ariaLabel}
						/>
					))}
				</span>
			))}
		</span>
	);
}
