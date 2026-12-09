import { memo, type ReactNode, useEffect, useRef } from "react";
import { Modal } from "@/components/common/Modal";
import { PunctuationCheatSheet } from "@/components/help/PunctuationCheatSheet";
import { HotkeyChips } from "@/components/hotkey/HotkeyChips";
import {
	ALT_SEPARATOR_GAP,
	IN_APP_SHORTCUTS,
	SHORTCUTS,
} from "@/components/hotkey/shortcuts";
import {
	DialogDescription,
	DialogHeader,
	DialogTitle,
} from "@/components/ui/dialog";
import { useT } from "@/i18n/i18n";

interface HelpOverlayProps {
	/** Whether the overlay Modal is open. */
	open: boolean;
	/** Called when the user dismisses the overlay (Esc, backdrop click). */
	onClose: () => void;
	/** Pre-formatted dictation hotkey label (e.g. "Caps Lock"). */
	dictationLabel: string;
	/** Pre-formatted repaste hotkey label (e.g. "Ctrl+Alt+V"). */
	repasteLabel: string;
}

function HelpOverlayInner({
	open,
	onClose,
	dictationLabel,
	repasteLabel,
}: HelpOverlayProps) {
	const t = useT();

	// Radix only returns focus to a DialogTrigger; this dialog is
	// controlled (opened by state), so track the last outside focus
	// and restore it on close.
	const openerRef = useRef<HTMLElement | null>(null);
	useEffect(() => {
		if (open) return;
		const onFocusIn = (e: FocusEvent) => {
			const target = e.target;
			if (
				target instanceof HTMLElement &&
				!target.closest('[data-slot="dialog-content"]')
			) {
				openerRef.current = target;
			}
		};
		document.addEventListener("focusin", onFocusIn);
		return () => document.removeEventListener("focusin", onFocusIn);
	}, [open]);
	useEffect(() => {
		if (!open) return;
		const opener = openerRef.current;
		return () => {
			if (opener && document.contains(opener)) opener.focus();
		};
	}, [open]);

	// First shortcut list. The combined back/forward row renders two
	// chip groups joined by "/" with ALT_SEPARATOR_GAP on each side.
	const shortcutRows: Array<{
		desc: string;
		keys: string;
		keysNode?: ReactNode;
	}> = [
		{ keys: dictationLabel, desc: t("help.dictation") },
		{
			keys: SHORTCUTS.cancel.keys,
			desc: t(SHORTCUTS.cancel.labelKey),
		},
		{ keys: repasteLabel, desc: t("help.repaste") },
		{
			keys: SHORTCUTS.navigate.keys,
			desc: t(SHORTCUTS.navigate.labelKey),
		},
		{ keys: SHORTCUTS.toggle.keys, desc: t(SHORTCUTS.toggle.labelKey) },
		{
			keys: SHORTCUTS.activate.keys,
			desc: t(SHORTCUTS.activate.labelKey),
		},
		{
			keys: SHORTCUTS.toggleDictation.keys,
			desc: t(SHORTCUTS.toggleDictation.labelKey),
		},
		{
			keys: SHORTCUTS.dismissBubble.keys,
			desc: t(SHORTCUTS.dismissBubble.labelKey),
		},
		{
			keys: SHORTCUTS.openHelp.keys,
			desc: t(SHORTCUTS.openHelp.labelKey),
		},
		{
			// Combined back/forward row, built from the two catalog
			// entries so it can't drift from the TitleBar tooltips.
			keys: `${SHORTCUTS.navBack.keys} / ${SHORTCUTS.navForward.keys}`,
			desc: t(SHORTCUTS.navBack.labelKey),
			keysNode: (
				<>
					<HotkeyChips keys={SHORTCUTS.navBack.keys} />
					<span
						aria-hidden="true"
						className="text-xs text-muted-foreground"
						style={{ marginInline: ALT_SEPARATOR_GAP }}
					>
						/
					</span>
					<HotkeyChips keys={SHORTCUTS.navForward.keys} />
				</>
			),
		},
	];

	return (
		<Modal
			open={open}
			onClose={onClose}
			// max-w-xs (320px) at every breakpoint, leaving the
			// shortcut list + cheat sheet cramped.
			size="lg"
			// The PANEL clips (overflow-hidden) instead of scrolling:
			// an internal scrollbar on a rounded panel escapes the
			// corner radius on Windows classic scrollbars (Chromium
			// "scrollbars escaping border-radius"). The title, body,
			// and footer scroll together in the inner wrapper below —
			// there is no pinned header row (grid row 1 is the single
			// scrollable region). shadow-none: the popup's drop shadow
			// p-6 scopes the 24px panel padding to this dialog only (the
			// shared DialogContent base stays p-4 for every other dialog);
			// the scroll wrapper's -mx-6/-mb-6 exactly cancels it.
			className="max-h-[85vh] overflow-hidden shadow-none grid-rows-[minmax(0,1fr)] p-6"
		>
			{/* Scroll wrapper: the single grid row holds the header
				    (title + description) AND the body so the whole modal
				    scrolls naturally as one unit. Negative horizontal/bottom
				    margins cancel the panel padding so the scrollbar sits
				    flush at the panel edge, where the panel's
				    overflow-hidden + rounded corners clip it to the corner
				    curves (no more scrollbar escaping the rounded shape). */}
			<section
				data-testid="help-overlay-scroll"
				// biome-ignore lint/a11y/noNoninteractiveTabindex: a labelled scrollable region must be tabbable so keyboard users can scroll it (arrows/PageUp/PageDown) and Tab can cycle close button <-> list inside the trap.
				tabIndex={0}
				aria-label={t("help.title")}
				className="-mx-6 -mb-6 flex min-h-0 flex-col gap-6 overflow-y-auto px-6 pb-6 focus-visible:outline-hidden focus-visible:ring-1 focus-visible:ring-ring"
			>
				{/* Dialog header lives INSIDE the scroll area (no pinned
				    header row): the title/description scroll away with the
				    content. Radix wires aria-labelledby/aria-describedby to
				    these as long as they render inside DialogContent, and
				    DialogContent's onOpenAutoFocus still targets the title. */}
				<DialogHeader>
					{/* The shared DialogContent focuses the title on open
					    (tabIndex -1, programmatic only) for SR orientation;
					    a heading must never show a focus outline. */}
					<DialogTitle className="outline-none focus-visible:outline-hidden">
						{t("help.title")}
					</DialogTitle>
					<DialogDescription>{t("help.description")}</DialogDescription>
				</DialogHeader>

				{/* The punctuation cheat sheet lives ONCE in this overlay
				    (bottom section). The standalone PunctuationCheatSheetButton
				    (a second `?` that opened its own cheat-sheet popup) is
				    deliberately NOT mounted here, the only help affordance
				    is the title-bar `?` which opens exactly this overlay. */}
				<ul className="flex flex-col gap-2 text-sm">
					{shortcutRows.map((shortcut) => (
						<li key={shortcut.keys} className="flex items-center gap-4">
							<span className="min-w-0 flex-1 text-muted-foreground">
								{shortcut.desc}
							</span>
							<span className="shrink-0">
								{shortcut.keysNode ?? <HotkeyChips keys={shortcut.keys} />}
							</span>
						</li>
					))}
				</ul>

				{/* In-app keyboard shortcuts, sourced from the
				`IN_APP_SHORTCUTS` array in `components/hotkey/shortcuts.ts`
				(the same catalog TitleBar and Sidebar render from).
				Rendering from the same array keeps the overlay in
				lock-step with the actual key bindings. */}
				<div className="flex flex-col gap-2">
					<h3 className="text-sm font-medium text-foreground">
						{t("help.shortcuts.title")}
					</h3>
					<ul className="flex flex-col gap-2 text-sm">
						{IN_APP_SHORTCUTS.map((shortcut) => (
							<li
								key={`${shortcut.category}-${shortcut.keys}`}
								className="flex items-center gap-4"
							>
								<span className="min-w-0 flex-1 text-muted-foreground">
									{t(shortcut.labelKey)}
								</span>
								<span className="shrink-0">
									<HotkeyChips keys={shortcut.keys} />
								</span>
							</li>
						))}
					</ul>
				</div>

				<PunctuationCheatSheet />
				<p className="text-xs text-muted-foreground">
					{t("help.closeHint", { key: SHORTCUTS.cancel.keys })}
				</p>
			</section>
		</Modal>
	);
}

// Wrap in React.memo so stable callbacks from App.tsx can
// short-circuit re-renders when no props have changed.
export const HelpOverlay = memo(HelpOverlayInner);
