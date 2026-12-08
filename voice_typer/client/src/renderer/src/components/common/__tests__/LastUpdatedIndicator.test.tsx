import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("@hugeicons/react", () => ({
	HugeiconsIcon: ({
		icon,
		...rest
	}: {
		icon?: { name?: string };
	} & React.HTMLAttributes<HTMLSpanElement>) => (
		<span data-testid="hugeicon" data-name={icon?.name} {...rest} />
	),
}));

vi.mock("@hugeicons/core-free-icons", async () => {
	const { createHugeiconsMock } = await import(
		"@/__tests__/helpers/hugeicons-mock"
	);
	return createHugeiconsMock();
});

import { LastUpdatedIndicator } from "@/components/common/LastUpdatedIndicator";
import { t } from "@/i18n/i18n";

describe("LastUpdatedIndicator refresh visual", () => {
	afterEach(() => {
		cleanup();
	});

	it("idle: refresh icon renders at normal size with no spin and the button keeps its accessible name", () => {
		render(<LastUpdatedIndicator agoLabel="5s ago" onRefresh={() => {}} />);

		const button = screen.getByRole("button", {
			name: t("common.refreshAria"),
		});
		expect(button).toBeTruthy();
		expect(button.hasAttribute("disabled")).toBe(false);

		const icon = screen.getByTestId("hugeicon");
		expect(icon.className).toContain("h-4");
		expect(icon.className).toContain("w-4");
		expect(icon.className).not.toContain("animate-spin");

		// Settled upright: no rotation, no transition.
		const wrap = screen.getByTestId("reload-button-icon");
		expect(wrap.style.transform).toBe("rotate(0deg)");
		expect(wrap.style.transition).toBe("none");
	});

	it("refreshing: the SAME icon turns a full 600ms turn in place, no element swap, no size change, accessible name intact", () => {
		render(
			<LastUpdatedIndicator
				agoLabel="5s ago"
				onRefresh={() => {}}
				refreshing
			/>,
		);

		const button = screen.getByRole("button", {
			name: t("common.refreshAria"),
		});
		expect(button).toBeTruthy();
		expect(button.hasAttribute("disabled")).toBe(true);

		// The icon keeps its box (h-4/w-4) and only gains rotation —
		// no Spinner (role="img") is mounted in its place, and the old
		// 1s linear animate-spin (cut short whenever `refreshing`
		// flipped back) is gone.
		const icon = screen.getByTestId("hugeicon");
		expect(icon.className).toContain("h-4");
		expect(icon.className).toContain("w-4");
		expect(icon.className).not.toContain("animate-spin");
		const wrap = screen.getByTestId("reload-button-icon");
		expect(wrap.style.transform).toBe("rotate(360deg)");
		expect(wrap.style.transition).toContain("transform 600ms ease-in-out");
		expect(screen.queryByRole("img")).toBeNull();
	});

	it("click fires onRefresh when idle; rapid extra clicks while turning are ignored", () => {
		const onRefresh = vi.fn();
		render(<LastUpdatedIndicator agoLabel="5s ago" onRefresh={onRefresh} />);

		const btn = screen.getByRole("button", { name: t("common.refreshAria") });
		fireEvent.click(btn);
		expect(onRefresh).toHaveBeenCalledTimes(1);
		// One full turn is in flight: the button is held disabled and a
		// second click neither restarts the turn nor queues a reload.
		fireEvent.click(btn);
		fireEvent.click(btn);
		expect(onRefresh).toHaveBeenCalledTimes(1);
		const wrap = screen.getByTestId("reload-button-icon");
		expect(wrap.style.transform).toBe("rotate(360deg)");
	});
});
