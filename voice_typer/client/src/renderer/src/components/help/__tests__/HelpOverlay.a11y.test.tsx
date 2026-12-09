import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { HelpOverlay } from "@/components/help/HelpOverlay";

// Real Modal/Radix (unlike HelpOverlay.test.tsx, which stubs Modal):
// Escape closing, the focus trap, initial focus and focus return are
// Radix behaviors and can only be pinned against the real dialog.
describe("HelpOverlay, real-dialog keyboard behavior", () => {
	afterEach(() => {
		cleanup();
	});

	const baseProps = {
		onClose: vi.fn(),
		dictationLabel: "Caps Lock",
		repasteLabel: "Ctrl+Alt+V",
	};

	it("Escape alone closes; Shift+Escape also closes", async () => {
		const user = userEvent.setup();
		const onClose = vi.fn();
		render(<HelpOverlay {...baseProps} open onClose={onClose} />);
		await screen.findByRole("dialog");
		await user.keyboard("{Escape}");
		expect(onClose).toHaveBeenCalledTimes(1);

		cleanup();
		const onCloseShift = vi.fn();
		render(<HelpOverlay {...baseProps} open onClose={onCloseShift} />);
		await screen.findByRole("dialog");
		await user.keyboard("{Shift>}{Escape}{/Shift}");
		expect(onCloseShift).toHaveBeenCalledTimes(1);
	});

	it("initial focus lands on the title (SR orientation) with no outline and no tab stop", async () => {
		render(<HelpOverlay {...baseProps} open />);
		const dialog = await screen.findByRole("dialog");
		// Two sections share the "Keyboard Shortcuts" name, so select
		// the dialog title by its slot instead of by accessible name.
		const title = dialog.querySelector<HTMLElement>(
			'[data-slot="dialog-title"]',
		);
		expect(title).toBeTruthy();
		// Programmatic focus target only: tabIndex -1 keeps it out of
		// the tab order, and it must never paint a focus outline.
		expect(title?.tabIndex).toBe(-1);
		expect(title?.className ?? "").toContain("outline-none");
		expect(document.activeElement).toBe(title);
	});

	it("Tab cycles between the close button and the scrollable list, never leaving the dialog", async () => {
		const user = userEvent.setup();
		render(<HelpOverlay {...baseProps} open />);
		await screen.findByRole("dialog");
		const closeBtn = screen.getByRole("button", { name: "Close" });
		const scrollRegion = screen.getByTestId("help-overlay-scroll");
		expect(scrollRegion.tabIndex).toBe(0);
		expect(scrollRegion.tagName).toBe("SECTION");
		expect(scrollRegion.getAttribute("aria-label")).toBeTruthy();

		closeBtn.focus();
		await user.tab();
		expect(document.activeElement).toBe(scrollRegion);
		await user.tab();
		expect(document.activeElement).toBe(closeBtn);
		// Shift+Tab walks the same cycle backwards.
		await user.tab({ shift: true });
		expect(document.activeElement).toBe(scrollRegion);
	});

	it("focus returns to the opener when the dialog closes", async () => {
		const user = userEvent.setup();
		function Harness() {
			const [open, setOpen] = useState(false);
			return (
				<>
					<button type="button" onClick={() => setOpen(true)}>
						Open help
					</button>
					<HelpOverlay
						{...baseProps}
						open={open}
						onClose={() => setOpen(false)}
					/>
				</>
			);
		}
		render(<Harness />);
		const opener = screen.getByRole("button", { name: "Open help" });
		opener.focus();
		await user.click(opener);
		await screen.findByRole("dialog");
		expect(document.activeElement).not.toBe(opener);

		await user.keyboard("{Escape}");
		expect(opener).toBe(document.activeElement);
	});

	it("panel padding is p-6 and every shortcut row is desc-flex / keys-shrink (no justify-between)", async () => {
		render(<HelpOverlay {...baseProps} open />);
		const dialog = await screen.findByRole("dialog");
		expect(dialog.className).toContain("p-6");

		const scroll = screen.getByTestId("help-overlay-scroll");
		const rows = Array.from(scroll.querySelectorAll("li"));
		expect(rows.length).toBeGreaterThan(0);
		for (const row of rows) {
			expect(row.className).not.toContain("justify-between");
		}
		// First list, first row: description takes the flex share,
		// keys group never shrinks (long text wraps inside its share).
		const desc = rows[0]?.querySelector("span");
		expect(desc?.className).toContain("flex-1");
		expect(desc?.className).toContain("min-w-0");
	});
});
