// Clickable keycap for Home explorations: reuses the shipped Kbd chip
// classes (shadow depth D = 4px, see components/common/Kbd.tsx).
// Press: translateY(D) + shadow collapses to ~1px, total height constant.
// Down ~60ms ease-out, up ~120ms ease-out. Up-inside triggers; leaving
// while down cancels; Enter/Space trigger (keyboard focusable).
import type { ReactNode } from "react";
import { useEffect, useRef, useState } from "react";
import { KBD_CHIP_CLASSES } from "@/components/common/Kbd";
import { cn } from "@/lib/utils";

export const KEYCAP_DEPTH_PX = 4;

interface ClickableKeycapProps {
	children: ReactNode;
	/** Activation handler: dictation = MicToggleButton path, assistant = preview cycle. */
	onActivate: () => void;
	/** Same disabled semantics as the dictation orb (aria-disabled, never activates). */
	disabled?: boolean;
	"aria-label": string;
	/** Smaller variant (V3 assistant keycaps). */
	small?: boolean;
}

export function ClickableKeycap({
	children,
	onActivate,
	disabled = false,
	"aria-label": ariaLabel,
	small = false,
}: ClickableKeycapProps) {
	const [pressed, setPressed] = useState(false);
	const cancelledRef = useRef(false);
	const downRef = useRef(false);
	// Pointer-up activates (leave-while-down cancels); the native click
	// that follows a pointer press must not double-fire. Keyboard
	// activation arrives as a native click with no pointer press.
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

	return (
		<button
			type="button"
			tabIndex={disabled ? -1 : undefined}
			aria-label={ariaLabel}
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
				// mb-1 in the base class reserves the 4px shadow space; keep it
				// so press never reflows the hint line.
				"inline-block cursor-pointer select-none transition-[transform,box-shadow,background-color] ease-out hover:brightness-110 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring",
				pressed &&
					"shadow-[0_1px_0_0_rgb(0_0_0/0.2)] dark:shadow-[0_1px_0_0_rgb(255_255_255/0.2)]",
				small && "px-1.5 text-[11px]",
				disabled && "cursor-not-allowed opacity-50",
			)}
		>
			{children}
		</button>
	);
}

/** Renders a hotkey string ("Caps Lock", "Alt + Space") as clickable keycaps. */
export function ClickableKeycaps({
	keys,
	onActivate,
	disabled,
	ariaLabel,
	small,
}: {
	keys: string;
	onActivate: () => void;
	disabled?: boolean;
	ariaLabel: string;
	small?: boolean;
}) {
	const parts = keys
		.split("+")
		.map((k) => k.trim())
		.filter(Boolean);
	return (
		<span className="inline-flex items-center gap-1">
			{parts.map((part) => (
				<ClickableKeycap
					key={part}
					onActivate={onActivate}
					disabled={disabled}
					aria-label={ariaLabel}
					small={small}
				>
					{part}
				</ClickableKeycap>
			))}
		</span>
	);
}
