import {
	cleanup,
	fireEvent,
	render,
	screen,
	waitFor,
} from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import {
	Tooltip,
	TooltipContent,
	TooltipProvider,
	TooltipTrigger,
} from "@/components/ui/tooltip";

function Harness({ onClick }: { onClick?: () => void }) {
	return (
		<Tooltip>
			<TooltipTrigger asChild>
				<button type="button" aria-label="Trigger" onClick={onClick}>
					T
				</button>
			</TooltipTrigger>
			<TooltipContent side="top">Help text</TooltipContent>
		</Tooltip>
	);
}

function renderTooltip(onClick?: () => void) {
	render(
		<TooltipProvider delayDuration={200}>
			<Harness onClick={onClick} />
		</TooltipProvider>,
	);
	return screen.getByRole("button", { name: "Trigger" });
}

function moveAway() {
	fireEvent.pointerMove(document, {
		pointerType: "mouse",
		clientX: 999,
		clientY: 999,
	});
}

describe("shared ui/tooltip intent merging", () => {
	afterEach(() => cleanup());

	it("hover opens after the delay", async () => {
		const trigger = renderTooltip();
		fireEvent.pointerMove(trigger, { pointerType: "mouse" });
		await screen.findByRole("tooltip");
		expect(trigger.getAttribute("aria-describedby")).toBeTruthy();
	});

	it("click while hovered fires the trigger action once and keeps the tooltip open", async () => {
		const onClick = vi.fn();
		const trigger = renderTooltip(onClick);
		fireEvent.pointerMove(trigger, { pointerType: "mouse" });
		await screen.findByRole("tooltip");

		fireEvent.pointerDown(trigger, { pointerType: "mouse" });
		fireEvent.click(trigger);
		expect(onClick).toHaveBeenCalledTimes(1);
		expect(screen.getByRole("tooltip")).toBeInTheDocument();
		expect(trigger.getAttribute("aria-describedby")).toBeTruthy();
	});

	it("pointer leaving trigger and moving away closes it", async () => {
		const trigger = renderTooltip();
		fireEvent.pointerMove(trigger, { pointerType: "mouse" });
		await screen.findByRole("tooltip");

		fireEvent.pointerLeave(trigger, { pointerType: "mouse" });
		moveAway();
		await waitFor(() =>
			expect(trigger.getAttribute("aria-describedby")).toBeFalsy(),
		);
	});

	it("hovering the content keeps it open; leaving both closes it", async () => {
		const trigger = renderTooltip();
		fireEvent.pointerMove(trigger, { pointerType: "mouse" });
		await screen.findByRole("tooltip");
		const content = document.querySelector(
			'[data-slot="tooltip-content"]',
		) as HTMLElement;
		expect(content).toBeTruthy();

		fireEvent.pointerLeave(trigger, { pointerType: "mouse" });
		fireEvent.pointerEnter(content, { pointerType: "mouse" });
		moveAway();
		// Radix grace-area close arrives, but content hover vetoes it.
		expect(trigger.getAttribute("aria-describedby")).toBeTruthy();

		fireEvent.pointerLeave(content, { pointerType: "mouse" });
		moveAway();
		await waitFor(() =>
			expect(trigger.getAttribute("aria-describedby")).toBeFalsy(),
		);
	});

	it("keyboard focus + Enter (click) stays open; blur closes", async () => {
		const onClick = vi.fn();
		const trigger = renderTooltip(onClick);
		trigger.focus();
		await screen.findByRole("tooltip");

		// Enter on a focused button dispatches a click with no pointerdown.
		fireEvent.click(trigger);
		expect(onClick).toHaveBeenCalledTimes(1);
		expect(screen.getByRole("tooltip")).toBeInTheDocument();

		trigger.blur();
		await waitFor(() =>
			expect(trigger.getAttribute("aria-describedby")).toBeFalsy(),
		);
	});

	it("blur while hovered stays open; leaving then closes", async () => {
		const trigger = renderTooltip();
		fireEvent.pointerMove(trigger, { pointerType: "mouse" });
		await screen.findByRole("tooltip");

		trigger.focus();
		trigger.blur();
		expect(screen.getByRole("tooltip")).toBeInTheDocument();

		fireEvent.pointerLeave(trigger, { pointerType: "mouse" });
		moveAway();
		await waitFor(() =>
			expect(trigger.getAttribute("aria-describedby")).toBeFalsy(),
		);
	});

	it("Escape closes even while hovered and focused", async () => {
		const trigger = renderTooltip();
		fireEvent.pointerMove(trigger, { pointerType: "mouse" });
		await screen.findByRole("tooltip");
		trigger.focus();

		fireEvent.keyDown(document, { key: "Escape" });
		await waitFor(() =>
			expect(trigger.getAttribute("aria-describedby")).toBeFalsy(),
		);
	});

	it("click during the open delay still opens (and fires once)", async () => {
		const onClick = vi.fn();
		const trigger = renderTooltip(onClick);
		fireEvent.pointerMove(trigger, { pointerType: "mouse" });
		// No wait for the 200ms delay: click lands while Radix would cancel.
		fireEvent.pointerDown(trigger, { pointerType: "mouse" });
		fireEvent.click(trigger);
		expect(onClick).toHaveBeenCalledTimes(1);
		await screen.findByRole("tooltip");
	});

	it("touch tap opens; a second tap closes", async () => {
		const trigger = renderTooltip();
		const tap = () => {
			fireEvent.pointerDown(trigger, { pointerType: "touch" });
			trigger.focus();
			fireEvent.pointerUp(trigger, { pointerType: "touch" });
			fireEvent.click(trigger);
		};
		tap();
		await screen.findByRole("tooltip");
		expect(trigger.getAttribute("aria-describedby")).toBeTruthy();

		tap();
		await waitFor(() =>
			expect(trigger.getAttribute("aria-describedby")).toBeFalsy(),
		);
	});

	it("window blur closes an open tooltip", async () => {
		const trigger = renderTooltip();
		fireEvent.pointerMove(trigger, { pointerType: "mouse" });
		await screen.findByRole("tooltip");

		fireEvent.blur(window);
		await waitFor(() =>
			expect(trigger.getAttribute("aria-describedby")).toBeFalsy(),
		);
	});

	it("rapid enter/leave/re-enter reopens", async () => {
		const trigger = renderTooltip();
		fireEvent.pointerMove(trigger, { pointerType: "mouse" });
		fireEvent.pointerLeave(trigger, { pointerType: "mouse" });
		moveAway();
		fireEvent.pointerMove(trigger, { pointerType: "mouse" });
		await screen.findByRole("tooltip");
	});
});
