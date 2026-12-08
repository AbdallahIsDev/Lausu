// Shared data-reload rotation. One full 600ms turn minimum per click:
// a fast refresh must never cut the icon mid-turn, and a slow one keeps
// turning in whole turns, ending upright on a turn boundary.

import { RefreshIcon } from "@hugeicons/core-free-icons";
import { HugeiconsIcon } from "@hugeicons/react";
import type * as React from "react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { useMediaQuery } from "@/hooks/useMediaQuery";

/** One full rotation. The minimum spin a single click always completes. */
export const RELOAD_TURN_MS = 600;
/** Reduced-motion stand-in: a single opacity pulse of this length. */
export const RELOAD_REDUCED_PULSE_MS = 300;

export interface ReloadRotation {
	/** True from click until the icon settles upright on a turn boundary. */
	spinning: boolean;
	/** Style for the wrapper around the glyph being rotated/pulsed. */
	iconStyle: React.CSSProperties;
	/**
	 * Start a spin. Returns false (no-op) when one is already running, so
	 * rapid extra clicks neither restart nor queue a second reload.
	 */
	begin: () => boolean;
}

/**
 * Rotation state for a reload glyph. Starts on `begin()` or when
 * `refreshing` flips true; stops only on a full-turn boundary once
 * `refreshing` is false again, so an instantly-resolving refresh still
 * shows one complete 360° turn and a long one ends upright.
 * Reduced motion swaps the rotation for a ~300ms opacity pulse.
 */
export function useReloadRotation(refreshing = false): ReloadRotation {
	const reducedMotion = useMediaQuery("(prefers-reduced-motion: reduce)");
	const [spinning, setSpinning] = useState(false);
	const [rotation, setRotation] = useState(0);
	const spinningRef = useRef(false);
	const refreshingRef = useRef(refreshing);
	refreshingRef.current = refreshing;
	const reducedRef = useRef(reducedMotion);
	reducedRef.current = reducedMotion;
	const timerRef = useRef<number | null>(null);

	const scheduleBoundary = useCallback(function scheduleBoundary() {
		const turnMs = reducedRef.current
			? RELOAD_REDUCED_PULSE_MS
			: RELOAD_TURN_MS;
		timerRef.current = window.setTimeout(() => {
			timerRef.current = null;
			if (refreshingRef.current) {
				if (!reducedRef.current) setRotation((r) => r + 360);
				scheduleBoundary();
			} else {
				// Settled on a boundary: 360° multiples render upright, so
				// dropping the transition and resetting to 0 is invisible.
				spinningRef.current = false;
				setSpinning(false);
				setRotation(0);
			}
		}, turnMs);
	}, []);

	const begin = useCallback((): boolean => {
		if (spinningRef.current) return false;
		spinningRef.current = true;
		setSpinning(true);
		setRotation(360);
		scheduleBoundary();
		return true;
	}, [scheduleBoundary]);

	// Parent-driven refreshes (no click through this button) spin too.
	useEffect(() => {
		if (refreshing) begin();
	}, [refreshing, begin]);

	useEffect(
		() => () => {
			if (timerRef.current !== null) window.clearTimeout(timerRef.current);
		},
		[],
	);

	const iconStyle: React.CSSProperties = reducedMotion
		? {
				opacity: spinning ? 0.4 : 1,
				transition: `opacity ${RELOAD_REDUCED_PULSE_MS}ms ease-in-out`,
			}
		: {
				transform: `rotate(${rotation}deg)`,
				transition: spinning
					? `transform ${RELOAD_TURN_MS}ms ease-in-out`
					: "none",
			};

	return { spinning, iconStyle, begin };
}

export interface ReloadButtonProps {
	/** Reload callback (the page's `load*` function). */
	onRefresh: () => void;
	/** True while the parent-driven refresh is in flight. */
	refreshing?: boolean;
	/** Disabled without spinning (no data to refresh yet). */
	disabled?: boolean;
	ariaLabel: string;
	title?: string;
	variant?: "outline" | "ghost";
	className?: string;
}

/** Icon-only data-reload button: full-turn rotation per click (see above). */
export function ReloadButton({
	onRefresh,
	refreshing = false,
	disabled = false,
	ariaLabel,
	title,
	variant = "outline",
	className,
}: ReloadButtonProps) {
	const { spinning, iconStyle, begin } = useReloadRotation(refreshing);

	const handleClick = () => {
		// While spinning, extra clicks are ignored outright — never queued
		// as a second reload (same as the old disabled-while-refreshing).
		if (begin()) onRefresh();
	};

	return (
		<Button
			variant={variant}
			size="icon"
			onClick={handleClick}
			disabled={disabled || spinning}
			aria-label={ariaLabel}
			title={title}
			className={className}
		>
			<span
				aria-hidden="true"
				data-testid="reload-button-icon"
				className="inline-flex h-4 w-4 shrink-0 items-center justify-center"
				style={iconStyle}
			>
				<HugeiconsIcon
					icon={RefreshIcon}
					strokeWidth={1.625}
					aria-hidden="true"
					className="h-4 w-4 shrink-0"
				/>
			</span>
		</Button>
	);
}
