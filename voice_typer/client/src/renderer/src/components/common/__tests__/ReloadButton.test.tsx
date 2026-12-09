import {
	act,
	cleanup,
	fireEvent,
	render,
	screen,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@hugeicons/react", () => ({
	HugeiconsIcon: ({
		icon,
		strokeWidth,
		...rest
	}: {
		icon?: { name?: string };
		strokeWidth?: number;
	} & React.HTMLAttributes<HTMLSpanElement>) => (
		<span
			data-testid="hugeicon"
			data-name={icon?.name}
			data-stroke-width={strokeWidth}
			{...rest}
		/>
	),
}));

vi.mock("@hugeicons/core-free-icons", async () => {
	const { createHugeiconsMock } = await import(
		"@/__tests__/helpers/hugeicons-mock"
	);
	return createHugeiconsMock();
});

import {
	RELOAD_REDUCED_PULSE_MS,
	RELOAD_TURN_MS,
	ReloadButton,
} from "@/components/common/ReloadButton";

function iconWrap(): HTMLElement {
	return screen.getByTestId("reload-button-icon");
}

function button(): HTMLElement {
	return screen.getByRole("button", { name: "Refresh data" });
}

describe("ReloadButton rotation", () => {
	beforeEach(() => {
		vi.useFakeTimers();
	});

	afterEach(() => {
		cleanup();
		vi.useRealTimers();
	});

	it("instant refresh still completes one full 600ms turn and ends upright", () => {
		const onRefresh = vi.fn();
		render(<ReloadButton onRefresh={onRefresh} ariaLabel="Refresh data" />);

		fireEvent.click(button());
		expect(onRefresh).toHaveBeenCalledTimes(1);
		// One full turn in flight, button held disabled while turning.
		expect(iconWrap().style.transform).toBe("rotate(360deg)");
		expect(iconWrap().style.transition).toContain(
			`transform ${RELOAD_TURN_MS}ms ease-in-out`,
		);
		expect(button()).toHaveProperty("disabled", true);

		// Just before the boundary it must NOT have settled early.
		act(() => {
			vi.advanceTimersByTime(RELOAD_TURN_MS - 1);
		});
		expect(iconWrap().style.transform).toBe("rotate(360deg)");
		expect(button()).toHaveProperty("disabled", true);

		// On the boundary: settled upright, no transition, re-enabled.
		act(() => {
			vi.advanceTimersByTime(1);
		});
		expect(iconWrap().style.transform).toBe("rotate(0deg)");
		expect(iconWrap().style.transition).toBe("none");
		expect(button()).toHaveProperty("disabled", false);
	});

	it("slow refresh keeps turning in whole turns and ends on a boundary", () => {
		const onRefresh = vi.fn();
		const { rerender } = render(
			<ReloadButton
				onRefresh={onRefresh}
				ariaLabel="Refresh data"
				refreshing={false}
			/>,
		);

		fireEvent.click(button());
		// Parent flips refreshing on and keeps it there past one turn.
		rerender(
			<ReloadButton
				onRefresh={onRefresh}
				ariaLabel="Refresh data"
				refreshing={true}
			/>,
		);
		act(() => {
			vi.advanceTimersByTime(RELOAD_TURN_MS);
		});
		// Second whole turn, still going.
		expect(iconWrap().style.transform).toBe("rotate(720deg)");
		expect(button()).toHaveProperty("disabled", true);

		// Refresh finishes mid-second-turn: settles at that turn's end.
		rerender(
			<ReloadButton
				onRefresh={onRefresh}
				ariaLabel="Refresh data"
				refreshing={false}
			/>,
		);
		act(() => {
			vi.advanceTimersByTime(RELOAD_TURN_MS);
		});
		expect(iconWrap().style.transform).toBe("rotate(0deg)");
		expect(button()).toHaveProperty("disabled", false);
	});

	it("rapid clicks while spinning are ignored: no restart, no queue", () => {
		const onRefresh = vi.fn();
		render(<ReloadButton onRefresh={onRefresh} ariaLabel="Refresh data" />);

		fireEvent.click(button());
		fireEvent.click(button());
		fireEvent.click(button());
		expect(onRefresh).toHaveBeenCalledTimes(1);
		expect(iconWrap().style.transform).toBe("rotate(360deg)");

		act(() => {
			vi.advanceTimersByTime(RELOAD_TURN_MS);
		});
		// The ignored clicks did not queue a second reload after settling.
		expect(onRefresh).toHaveBeenCalledTimes(1);

		// A fresh click after settling reloads again.
		fireEvent.click(button());
		expect(onRefresh).toHaveBeenCalledTimes(2);
		expect(iconWrap().style.transform).toBe("rotate(360deg)");
	});

	it("parent-driven refreshing (no click) spins and settles upright", () => {
		const onRefresh = vi.fn();
		const { rerender } = render(
			<ReloadButton
				onRefresh={onRefresh}
				ariaLabel="Refresh data"
				refreshing={true}
			/>,
		);
		expect(iconWrap().style.transform).toBe("rotate(360deg)");
		expect(onRefresh).not.toHaveBeenCalled();

		rerender(
			<ReloadButton
				onRefresh={onRefresh}
				ariaLabel="Refresh data"
				refreshing={false}
			/>,
		);
		act(() => {
			vi.advanceTimersByTime(RELOAD_TURN_MS);
		});
		expect(iconWrap().style.transform).toBe("rotate(0deg)");
	});

	it("reduced motion: no rotation, a ~300ms opacity pulse instead", () => {
		const original = window.matchMedia;
		window.matchMedia = ((query: string) => ({
			matches: query.includes("prefers-reduced-motion"),
			media: query,
			onchange: null,
			addListener: () => {},
			removeListener: () => {},
			addEventListener: () => {},
			removeEventListener: () => {},
			dispatchEvent: () => false,
		})) as unknown as typeof window.matchMedia;

		const onRefresh = vi.fn();
		render(<ReloadButton onRefresh={onRefresh} ariaLabel="Refresh data" />);

		fireEvent.click(button());
		expect(onRefresh).toHaveBeenCalledTimes(1);
		// No turn: transform untouched, opacity pulses down over 300ms.
		expect(iconWrap().style.transform).toBe("");
		expect(iconWrap().style.opacity).toBe("0.4");
		expect(iconWrap().style.transition).toContain(
			`opacity ${RELOAD_REDUCED_PULSE_MS}ms ease-in-out`,
		);

		act(() => {
			vi.advanceTimersByTime(RELOAD_REDUCED_PULSE_MS);
		});
		expect(iconWrap().style.opacity).toBe("1");
		expect(button()).toHaveProperty("disabled", false);

		window.matchMedia = original;
	});

	it("reload glyph renders at strokeWidth 2 (same weight as header siblings) and h-4 w-4", () => {
		render(<ReloadButton onRefresh={vi.fn()} ariaLabel="Refresh data" />);
		const glyph = screen.getByTestId("hugeicon");
		expect(glyph.getAttribute("data-name")).toBe("RefreshIcon");
		expect(glyph.getAttribute("data-stroke-width")).toBe("2");
		expect(glyph.className).toContain("h-4");
		expect(glyph.className).toContain("w-4");
	});

	it("externally disabled button never fires or spins", () => {
		const onRefresh = vi.fn();
		render(
			<ReloadButton onRefresh={onRefresh} ariaLabel="Refresh data" disabled />,
		);
		fireEvent.click(button());
		expect(onRefresh).not.toHaveBeenCalled();
		expect(iconWrap().style.transform).toBe("rotate(0deg)");
	});
});
