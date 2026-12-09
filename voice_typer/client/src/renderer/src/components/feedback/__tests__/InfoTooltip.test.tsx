import {
	cleanup,
	fireEvent,
	render,
	screen,
	waitFor,
} from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { InfoTooltip } from "@/components/feedback/InfoTooltip";
import { TooltipProvider } from "@/components/ui/tooltip";

/** Wrap a node in the shared TooltipProvider so isolated tests can mount. */
function withProvider(node: React.ReactNode) {
	return <TooltipProvider delayDuration={200}>{node}</TooltipProvider>;
}

describe("InfoTooltip, contextLabel disambiguation (BG-R13)", () => {
	afterEach(() => {
		cleanup();
	});

	it("renders the trigger button with the generic 'More info' aria-label when contextLabel is omitted", () => {
		render(withProvider(<InfoTooltip text="Some help text" />));
		// en.json: a11y.moreInfo = "More info"
		const trigger = screen.getByRole("button", { name: "More info" });
		expect(trigger).toBeInTheDocument();
	});

	it("renders the trigger button with the specific 'More info about {label}' aria-label when contextLabel is provided", () => {
		render(
			withProvider(
				<InfoTooltip
					text="Adjusts how aggressively the voice activity detector filters out background noise."
					contextLabel="VAD aggressiveness"
				/>,
			),
		);
		// en.json: a11y.moreInfoAbout = "More info about {label}"
		// Interpolated: "More info about VAD aggressiveness"
		const trigger = screen.getByRole("button", {
			name: "More info about VAD aggressiveness",
		});
		expect(trigger).toBeInTheDocument();
	});

	it("renders distinct accessible names for multiple InfoTooltips on the same page when contextLabel is provided", () => {
		render(
			withProvider(
				<div>
					<InfoTooltip
						text="Help for setting A"
						contextLabel="VAD aggressiveness"
					/>
					<InfoTooltip
						text="Help for setting B"
						contextLabel="Noise gate threshold"
					/>
					<InfoTooltip
						text="Help for setting C"
						contextLabel="Compressor ratio"
					/>
				</div>,
			),
		);
		// All three triggers are distinguishable by their accessible names —
		// a screen-reader user tabbing through them hears each field name
		// instead of "More info, More info, More info".
		expect(
			screen.getByRole("button", {
				name: "More info about VAD aggressiveness",
			}),
		).toBeInTheDocument();
		expect(
			screen.getByRole("button", {
				name: "More info about Noise gate threshold",
			}),
		).toBeInTheDocument();
		expect(
			screen.getByRole("button", { name: "More info about Compressor ratio" }),
		).toBeInTheDocument();
	});

	it("renders the help text inside the tooltip content when the trigger is focused", async () => {
		// The Radix Tooltip content is portaled to document.body and only
		// mounts when the trigger is focused/hovered. Focusing the trigger
		// opens the tooltip, which exposes the text via the portaled
		// role="tooltip" element. We query by role instead of by text
		// because Radix renders the text in two places (the visible
		// tooltip bubble and a visually-hidden twin for SR) which makes
		// exact-string text matching flaky.
		render(
			withProvider(
				<InfoTooltip text="Detailed help text" contextLabel="Some field" />,
			),
		);
		const trigger = screen.getByRole("button", {
			name: "More info about Some field",
		});
		trigger.focus();
		// Wait for the portaled tooltip (role="tooltip") to mount.
		const tooltip = await screen.findByRole("tooltip");
		expect(tooltip).toBeInTheDocument();
		expect(tooltip.textContent).toContain("Detailed help text");
	});

	it("inline variant renders a role-less focusable span that stops propagation", async () => {
		// The inline variant exists for triggers INSIDE another button
		// (accordion trigger): a nested real <button> is invalid DOM and
		// its activation would toggle the ancestor.
		const onClickAncestor = vi.fn();
		const onKeyAncestor = vi.fn();
		render(
			withProvider(
				// biome-ignore lint/a11y/noStaticElementInteractions: the div STANDS IN for the accordion trigger button, the test asserts the inline span's events never reach it.
				<div onClick={onClickAncestor} onKeyDown={onKeyAncestor}>
					<InfoTooltip
						text="Header help"
						contextLabel="Microphone Quality"
						triggerAs="inline"
					/>
				</div>,
			),
		);
		const trigger = screen.getByLabelText("More info about Microphone Quality");
		expect(trigger.tagName).toBe("SPAN");
		expect(trigger.getAttribute("tabindex")).toBe("0");
		expect(trigger).not.toHaveAttribute("role");

		// Focus still opens the tooltip (Radix opens on focus regardless
		// of element type).
		trigger.focus();
		await waitFor(() =>
			expect(screen.getAllByRole("tooltip").length).toBeGreaterThan(0),
		);

		// Clicks and keys never reach the wrapping interactive ancestor.
		fireEvent.click(trigger);
		expect(onClickAncestor).not.toHaveBeenCalled();
		fireEvent.keyDown(trigger, { key: "Enter" });
		expect(onKeyAncestor).not.toHaveBeenCalled();
	});

	it("clicking the trigger while hovered does not dismiss the tooltip, leaving closes it", async () => {
		render(
			withProvider(
				<InfoTooltip text="Hover help" contextLabel="Hover field" />,
			),
		);
		const trigger = screen.getByRole("button", {
			name: "More info about Hover field",
		});
		fireEvent.pointerMove(trigger, { pointerType: "mouse" });
		await screen.findByRole("tooltip");
		expect(trigger.getAttribute("aria-describedby")).toBeTruthy();

		fireEvent.pointerDown(trigger, { pointerType: "mouse" });
		fireEvent.click(trigger);
		// Still open and described-by right after the click sequence.
		expect(screen.getByRole("tooltip")).toBeInTheDocument();
		expect(trigger.getAttribute("aria-describedby")).toBeTruthy();

		fireEvent.pointerLeave(trigger, { pointerType: "mouse" });
		fireEvent.pointerMove(document, {
			pointerType: "mouse",
			clientX: 999,
			clientY: 999,
		});
		await waitFor(() =>
			expect(trigger.getAttribute("aria-describedby")).toBeFalsy(),
		);
	});

	it("clicking the trigger while focused does not dismiss it, and Escape still closes it", async () => {
		render(
			withProvider(
				<InfoTooltip text="Focus help" contextLabel="Focus field" />,
			),
		);
		const trigger = screen.getByRole("button", {
			name: "More info about Focus field",
		});
		trigger.focus();
		await screen.findByRole("tooltip");

		fireEvent.pointerDown(trigger, { pointerType: "mouse" });
		fireEvent.click(trigger);
		expect(screen.getByRole("tooltip")).toBeInTheDocument();
		expect(trigger.getAttribute("aria-describedby")).toBeTruthy();

		fireEvent.keyDown(document, { key: "Escape" });
		await waitFor(() =>
			expect(trigger.getAttribute("aria-describedby")).toBeFalsy(),
		);
	});

	it("blur still closes a focus-opened tooltip", async () => {
		render(
			withProvider(<InfoTooltip text="Blur help" contextLabel="Blur field" />),
		);
		const trigger = screen.getByRole("button", {
			name: "More info about Blur field",
		});
		trigger.focus();
		await screen.findByRole("tooltip");

		trigger.blur();
		await waitFor(() =>
			expect(trigger.getAttribute("aria-describedby")).toBeFalsy(),
		);
	});

	it("inline variant: clicking while focused keeps the tooltip and still stops propagation", async () => {
		const onClickAncestor = vi.fn();
		const onKeyAncestor = vi.fn();
		render(
			withProvider(
				// biome-ignore lint/a11y/noStaticElementInteractions: stands in for the accordion trigger button.
				<div onClick={onClickAncestor} onKeyDown={onKeyAncestor}>
					<InfoTooltip
						text="Inline help"
						contextLabel="Inline field"
						triggerAs="inline"
					/>
				</div>,
			),
		);
		const trigger = screen.getByLabelText("More info about Inline field");
		trigger.focus();
		await screen.findByRole("tooltip");

		fireEvent.pointerDown(trigger, { pointerType: "mouse" });
		fireEvent.click(trigger);
		expect(onClickAncestor).not.toHaveBeenCalled();
		expect(screen.getByRole("tooltip")).toBeInTheDocument();
		expect(trigger.getAttribute("aria-describedby")).toBeTruthy();
	});

	it("mouse-out closes the tooltip even when the click focused the trigger", async () => {
		render(
			withProvider(<InfoTooltip text="Pin help" contextLabel="Pin field" />),
		);
		const trigger = screen.getByRole("button", {
			name: "More info about Pin field",
		});
		fireEvent.pointerMove(trigger, { pointerType: "mouse" });
		await screen.findByRole("tooltip");

		// Real browser order for a mouse click: pointerdown, then the
		// press focuses the button, then click.
		fireEvent.pointerDown(trigger, { pointerType: "mouse" });
		trigger.focus();
		fireEvent.click(trigger);
		expect(screen.getByRole("tooltip")).toBeInTheDocument();
		expect(trigger.getAttribute("aria-describedby")).toBeTruthy();

		fireEvent.pointerLeave(trigger, { pointerType: "mouse" });
		// A real mouse-out continues with a move away; Radix's grace-area
		// tracking closes the tooltip on that move (shared ui/tooltip).
		fireEvent.pointerMove(document, {
			pointerType: "mouse",
			clientX: 999,
			clientY: 999,
		});
		await waitFor(() =>
			expect(trigger.getAttribute("aria-describedby")).toBeFalsy(),
		);
	});

	it("re-hovering after a click-focused mouse-out reopens the tooltip", async () => {
		render(
			withProvider(
				<InfoTooltip text="Rehover help" contextLabel="Rehover field" />,
			),
		);
		const trigger = screen.getByRole("button", {
			name: "More info about Rehover field",
		});
		fireEvent.pointerMove(trigger, { pointerType: "mouse" });
		await screen.findByRole("tooltip");

		fireEvent.pointerDown(trigger, { pointerType: "mouse" });
		trigger.focus();
		fireEvent.click(trigger);
		fireEvent.pointerLeave(trigger, { pointerType: "mouse" });
		fireEvent.pointerMove(document, {
			pointerType: "mouse",
			clientX: 999,
			clientY: 999,
		});
		await waitFor(() =>
			expect(trigger.getAttribute("aria-describedby")).toBeFalsy(),
		);

		fireEvent.pointerMove(trigger, { pointerType: "mouse" });
		await waitFor(() =>
			expect(trigger.getAttribute("aria-describedby")).toBeTruthy(),
		);
	});

	it("keyboard focus without a pointer press stays open on click and closes on blur", async () => {
		render(
			withProvider(<InfoTooltip text="Keys help" contextLabel="Keys field" />),
		);
		const trigger = screen.getByRole("button", {
			name: "More info about Keys field",
		});
		trigger.focus();
		await screen.findByRole("tooltip");

		// Enter/Space activation: a click with no preceding pointerdown.
		fireEvent.click(trigger);
		expect(screen.getByRole("tooltip")).toBeInTheDocument();
		expect(trigger.getAttribute("aria-describedby")).toBeTruthy();

		trigger.blur();
		await waitFor(() =>
			expect(trigger.getAttribute("aria-describedby")).toBeFalsy(),
		);
	});

	it("Escape closes a click-focused tooltip", async () => {
		render(
			withProvider(<InfoTooltip text="Esc help" contextLabel="Esc field" />),
		);
		const trigger = screen.getByRole("button", {
			name: "More info about Esc field",
		});
		fireEvent.pointerMove(trigger, { pointerType: "mouse" });
		await screen.findByRole("tooltip");

		fireEvent.pointerDown(trigger, { pointerType: "mouse" });
		trigger.focus();
		fireEvent.click(trigger);
		expect(trigger.getAttribute("aria-describedby")).toBeTruthy();

		fireEvent.keyDown(document, { key: "Escape" });
		await waitFor(() =>
			expect(trigger.getAttribute("aria-describedby")).toBeFalsy(),
		);
	});

	it("ZU-32: does NOT mount its own <TooltipProvider data-slot='tooltip-provider'> (per-caller provider removed)", () => {
		// The per-caller provider defeated skipDelayDuration across
		//multiple InfoTooltip callers on the same page. After ,
		// the component renders <Tooltip> directly and relies on an
		// App-root provider (supplied here via the test wrapper).
		const { container } = render(
			withProvider(<InfoTooltip text="Help" contextLabel="Some field" />),
		);
		// Radix Tooltip's data-slot="tooltip-provider" should NOT be
		// rendered inside the InfoTooltip subtree, the wrapper owns it.
		const innerProviders = container.querySelectorAll(
			'[data-slot="tooltip-provider"]',
		);
		expect(innerProviders.length).toBe(0);
	});
});
