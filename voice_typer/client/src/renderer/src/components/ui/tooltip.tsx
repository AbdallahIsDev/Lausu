import { Tooltip as TooltipPrimitive } from "radix-ui";
import * as React from "react";

import { cn } from "#utils";

// Radix closes the tooltip on trigger pointerdown (only if open) and on
// every trigger click, which cancels a click's own action tooltip and any
// pending delayed open. We own the open state and veto Radix close
// requests via onOpenChange while hover/focus intent holds; the trigger's
// own click handler still runs (nothing is prevented or stopped here).
interface TooltipIntent {
	pointerOverTriggerRef: React.RefObject<boolean>;
	pointerOverContentRef: React.RefObject<boolean>;
	keyboardFocusedRef: React.RefObject<boolean>;
	touchHeldRef: React.RefObject<boolean>;
	pointerDownRef: React.RefObject<boolean>;
	touchPressRef: React.RefObject<boolean>;
	wasOpenAtDownRef: React.RefObject<boolean>;
	dismissedRef: React.RefObject<boolean>;
	getOpen: () => boolean;
	instantOpen: () => void;
}

const TooltipIntentContext = React.createContext<TooltipIntent | null>(null);

function TooltipProvider({
	...props
}: React.ComponentProps<typeof TooltipPrimitive.Provider>) {
	return <TooltipPrimitive.Provider data-slot="tooltip-provider" {...props} />;
}

function Tooltip({
	open: openProp,
	defaultOpen,
	onOpenChange,
	children,
	...props
}: React.ComponentProps<typeof TooltipPrimitive.Root>) {
	const externallyControlled = openProp !== undefined;
	const [internalOpen, setInternalOpen] = React.useState(defaultOpen ?? false);
	const open = externallyControlled ? openProp : internalOpen;
	const openRef = React.useRef(open);
	const onOpenChangeRef = React.useRef(onOpenChange);
	const pointerOverTriggerRef = React.useRef(false);
	const pointerOverContentRef = React.useRef(false);
	const keyboardFocusedRef = React.useRef(false);
	const touchHeldRef = React.useRef(false);
	const pointerDownRef = React.useRef(false);
	const touchPressRef = React.useRef(false);
	const wasOpenAtDownRef = React.useRef(false);
	const dismissedRef = React.useRef(false);

	React.useEffect(() => {
		openRef.current = open;
	}, [open]);
	React.useEffect(() => {
		onOpenChangeRef.current = onOpenChange;
	}, [onOpenChange]);

	const applyOpen = React.useCallback(
		(next: boolean) => {
			if (!externallyControlled) {
				setInternalOpen(next);
				openRef.current = next;
			}
			onOpenChangeRef.current?.(next);
		},
		[externallyControlled],
	);

	const handleOpenChange = React.useCallback(
		(next: boolean) => {
			if (next) {
				if (!dismissedRef.current) applyOpen(true);
				return;
			}
			const intentHolds =
				pointerOverTriggerRef.current ||
				pointerOverContentRef.current ||
				keyboardFocusedRef.current ||
				touchHeldRef.current;
			if (dismissedRef.current || !intentHolds) applyOpen(false);
		},
		[applyOpen],
	);

	const instantOpen = React.useCallback(() => {
		if (!externallyControlled && !openRef.current && !dismissedRef.current) {
			applyOpen(true);
		}
	}, [applyOpen, externallyControlled]);

	// Window blur closes every tooltip: no intent survives losing the window.
	React.useEffect(() => {
		if (!open) return;
		const onWindowBlur = () => {
			dismissedRef.current = true;
			keyboardFocusedRef.current = false;
			touchHeldRef.current = false;
			applyOpen(false);
		};
		window.addEventListener("blur", onWindowBlur);
		return () => window.removeEventListener("blur", onWindowBlur);
	}, [open, applyOpen]);

	const intent: TooltipIntent = React.useMemo(
		() => ({
			pointerOverTriggerRef,
			pointerOverContentRef,
			keyboardFocusedRef,
			touchHeldRef,
			pointerDownRef,
			touchPressRef,
			wasOpenAtDownRef,
			dismissedRef,
			getOpen: () => openRef.current,
			instantOpen,
		}),
		[instantOpen],
	);

	return (
		<TooltipIntentContext.Provider value={intent}>
			<TooltipPrimitive.Root
				data-slot="tooltip"
				open={open}
				onOpenChange={handleOpenChange}
				{...props}
			>
				{children}
			</TooltipPrimitive.Root>
		</TooltipIntentContext.Provider>
	);
}

function TooltipTrigger({
	onPointerEnter,
	onPointerMove,
	onPointerDown,
	onPointerUp,
	onPointerLeave,
	onFocus,
	onBlur,
	onClick,
	...props
}: React.ComponentProps<typeof TooltipPrimitive.Trigger>) {
	const intent = React.useContext(TooltipIntentContext);
	if (!intent) {
		return (
			<TooltipPrimitive.Trigger
				data-slot="tooltip-trigger"
				onPointerEnter={onPointerEnter}
				onPointerMove={onPointerMove}
				onPointerDown={onPointerDown}
				onPointerUp={onPointerUp}
				onPointerLeave={onPointerLeave}
				onFocus={onFocus}
				onBlur={onBlur}
				onClick={onClick}
				{...props}
			/>
		);
	}
	const {
		pointerOverTriggerRef,
		keyboardFocusedRef,
		touchHeldRef,
		pointerDownRef,
		touchPressRef,
		wasOpenAtDownRef,
		dismissedRef,
	} = intent;
	return (
		<TooltipPrimitive.Trigger
			data-slot="tooltip-trigger"
			onPointerEnter={(event) => {
				onPointerEnter?.(event);
				if (event.pointerType !== "touch") {
					pointerOverTriggerRef.current = true;
					dismissedRef.current = false;
				}
			}}
			onPointerMove={(event) => {
				onPointerMove?.(event);
				if (event.pointerType !== "touch") {
					pointerOverTriggerRef.current = true;
				}
			}}
			onPointerDown={(event) => {
				onPointerDown?.(event);
				pointerDownRef.current = true;
				wasOpenAtDownRef.current = intent.getOpen();
				if (event.pointerType === "touch") {
					touchPressRef.current = true;
				} else {
					pointerOverTriggerRef.current = true;
				}
			}}
			onPointerUp={(event) => {
				onPointerUp?.(event);
				pointerDownRef.current = false;
			}}
			onPointerLeave={(event) => {
				onPointerLeave?.(event);
				pointerOverTriggerRef.current = false;
				dismissedRef.current = false;
				touchPressRef.current = false;
				pointerDownRef.current = false;
			}}
			onFocus={(event) => {
				onFocus?.(event);
				// Focus after a pointer press is pointer-driven; only
				// keyboard focus (Tab) holds the tooltip against mouse-out.
				keyboardFocusedRef.current = !pointerDownRef.current;
				pointerDownRef.current = false;
				dismissedRef.current = false;
			}}
			onBlur={(event) => {
				onBlur?.(event);
				keyboardFocusedRef.current = false;
				touchHeldRef.current = false;
				dismissedRef.current = false;
				pointerDownRef.current = false;
				touchPressRef.current = false;
			}}
			onClick={(event) => {
				onClick?.(event);
				if (event.defaultPrevented) return;
				if (touchPressRef.current) {
					// Touch has no hover: a tap on a closed tooltip opens it
					// and holds until blur/Escape/second tap; Radix's own
					// click-close then arrives and is vetoed by touchHeld.
					touchPressRef.current = false;
					if (!wasOpenAtDownRef.current && !dismissedRef.current) {
						touchHeldRef.current = true;
						intent.instantOpen();
					} else if (wasOpenAtDownRef.current) {
						touchHeldRef.current = false;
					}
				} else if (
					pointerOverTriggerRef.current &&
					!intent.getOpen() &&
					!dismissedRef.current
				) {
					// Click during Radix's open delay: its click-close would
					// clear the pending timer, so open now (still vetoed close).
					intent.instantOpen();
				}
			}}
			{...props}
		/>
	);
}

function TooltipContent({
	className,
	sideOffset = 4,
	onPointerEnter,
	onPointerMove,
	onPointerLeave,
	onEscapeKeyDown,
	...props
}: React.ComponentProps<typeof TooltipPrimitive.Content>) {
	const intent = React.useContext(TooltipIntentContext);
	return (
		<TooltipPrimitive.Portal>
			<TooltipPrimitive.Content
				data-slot="tooltip-content"
				sideOffset={sideOffset}
				className={cn(
					"z-50 max-w-64 rounded-lg bg-surface px-3 py-2 text-xs text-foreground ring-1 ring-foreground/8 outline-hidden duration-100 data-[side=bottom]:slide-in-from-top-1 data-[side=left]:slide-in-from-right-1 data-[side=right]:slide-in-from-left-1 data-[side=top]:slide-in-from-bottom-1 dark:ring-foreground/10 data-open:animate-in data-open:fade-in-0 data-open:zoom-in-95 data-closed:animate-out data-closed:fade-out-0 data-closed:zoom-out-95 leading-relaxed",
					className,
				)}
				onPointerEnter={(event) => {
					onPointerEnter?.(event);
					if (intent && event.pointerType !== "touch") {
						intent.pointerOverContentRef.current = true;
					}
				}}
				onPointerMove={(event) => {
					onPointerMove?.(event);
					if (intent && event.pointerType !== "touch") {
						intent.pointerOverContentRef.current = true;
					}
				}}
				onPointerLeave={(event) => {
					onPointerLeave?.(event);
					if (intent) {
						intent.pointerOverContentRef.current = false;
						intent.dismissedRef.current = false;
					}
				}}
				onEscapeKeyDown={(event) => {
					onEscapeKeyDown?.(event);
					// Marks Radix's following dismiss as an Escape dismissal,
					// which the shared veto always accepts.
					if (intent && !event.defaultPrevented) {
						intent.dismissedRef.current = true;
					}
				}}
				{...props}
			/>
		</TooltipPrimitive.Portal>
	);
}

export { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger };
