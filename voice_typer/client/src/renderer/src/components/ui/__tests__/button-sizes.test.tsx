import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { Button, buttonVariants } from "@/components/ui/button";

afterEach(() => {
	cleanup();
});

function has(cls: string, token: string): boolean {
	return cls.split(/\s+/).includes(token);
}

const HEIGHTS = [
	["default", "h-8"],
	["xs", "h-7"],
	["sm", "h-8"],
	["lg", "h-9"],
	["xl", "h-10"],
] as const;

describe("Button fixed height scale", () => {
	it.each(HEIGHTS)(
		"size %s carries fixed height %s, no py-*/h-fit",
		(size, h) => {
			const cls = buttonVariants({ size });
			expect(has(cls, h)).toBe(true);
			expect(cls.split(/\s+/).some((t) => t.startsWith("py-"))).toBe(false);
			expect(has(cls, "h-fit")).toBe(false);
			expect(has(cls, "whitespace-nowrap")).toBe(true);
		},
	);

	it("default and sm share h-8; lg/icon share 36px tier, xl/icon-lg 40px", () => {
		expect(has(buttonVariants({ size: "sm" }), "h-8")).toBe(true);
		expect(has(buttonVariants({ size: "icon" }), "size-9")).toBe(true);
		expect(has(buttonVariants({ size: "icon-sm" }), "size-8")).toBe(true);
		expect(has(buttonVariants({ size: "icon-lg" }), "size-10")).toBe(true);
	});

	it("icon-xs stays 24px with 12px glyphs (pre-existing exception)", () => {
		const cls = buttonVariants({ size: "icon-xs" });
		expect(has(cls, "size-6")).toBe(true);
		expect(cls).toContain("[&_svg:not([class*='size-'])]:size-3");
	});

	it("xs keeps 12px glyphs; default keeps base 16px glyph rule", () => {
		expect(buttonVariants({ size: "xs" })).toContain(
			"[&_svg:not([class*='size-'])]:size-3",
		);
		expect(buttonVariants({ size: "default" })).toContain(
			"[&_svg:not([class*='size-'])]:size-4",
		);
	});

	it("exception variants keep their preserved dimensions", () => {
		const titlebar = buttonVariants({ size: "titlebar" });
		expect(has(titlebar, "size-6")).toBe(true);
		const rowAction = buttonVariants({ size: "row-action" });
		expect(has(rowAction, "size-6")).toBe(true);
		expect(rowAction).toContain("[&_svg:not([class*='size-'])]:size-3");
		const compact = buttonVariants({ size: "compact" });
		expect(has(compact, "h-6")).toBe(true);
		expect(has(compact, "text-xs")).toBe(true);
	});

	it("every size renders with data-size and no vertical padding", () => {
		for (const size of [
			"default",
			"xs",
			"sm",
			"lg",
			"xl",
			"icon",
			"icon-xs",
			"icon-sm",
			"icon-lg",
			"titlebar",
			"row-action",
			"compact",
		] as const) {
			const { container } = render(<Button size={size}>x</Button>);
			const btn = container.querySelector("button");
			expect(btn?.getAttribute("data-size")).toBe(size);
			expect(
				(btn?.className ?? "").split(/\s+/).some((t) => t.startsWith("py-")),
			).toBe(false);
			cleanup();
		}
	});
});

describe("Button border opacity (12% light / 8% dark)", () => {
	it("base border uses the exact arbitrary alphas", () => {
		const cls = buttonVariants({ variant: "outline" });
		expect(has(cls, "border-border/[0.12]")).toBe(true);
		expect(has(cls, "dark:border-border/[0.08]")).toBe(true);
	});

	it("borderless variants keep transparent in both schemes", () => {
		for (const variant of ["default", "ghost", "link"] as const) {
			const cls = buttonVariants({ variant });
			expect(has(cls, "border-transparent")).toBe(true);
			expect(has(cls, "dark:border-transparent")).toBe(true);
		}
	});

	it("aria-invalid border stays destructive (unchanged by B3)", () => {
		const cls = buttonVariants({ variant: "outline" });
		expect(has(cls, "aria-invalid:border-destructive")).toBe(true);
	});
});
