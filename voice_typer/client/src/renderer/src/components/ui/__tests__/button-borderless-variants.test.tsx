import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { Button, buttonVariants } from "@/components/ui/button";

afterEach(() => {
	cleanup();
});

/**
 * Solid-fill / borderless-intent variants must neutralize the Button
 * base's border in BOTH colour schemes.
 *
 * The base contributes `border-border/[0.12] dark:border-border/[0.08]`.
 * Every borderless variant carries the shared
 * `border-transparent dark:border-transparent` pair so no scheme
 * rule can resurrect the base border.
 */
const BORDERLESS_VARIANTS = ["default", "ghost", "link"] as const;

describe("borderless button variants neutralize the base border", () => {
	it.each(BORDERLESS_VARIANTS)(
		"variant %s opts out of the border in light AND dark",
		(variant) => {
			const cls = buttonVariants({ variant });
			expect(cls).toMatch(/(^|\s)border-transparent(\s|$)/);
			expect(cls).toMatch(/(^|\s)dark:border-transparent(\s|$)/);
		},
	);

	it("still inherits the base border token the neutralizer overrides", () => {
		// Guards the premise of the contract above: the base DOES paint a
		// border, so a variant that drops the borderless pair
		// silently regresses every theme.
		const cls = buttonVariants({ variant: "outline" });
		expect(cls).toMatch(/(^|\s)border-border\/\[0\.12\](\s|$)/);
		expect(cls).toMatch(/(^|\s)dark:border-border\/\[0\.08\](\s|$)/);
		expect(cls).not.toMatch(/(^|\s)border-border\/(\s|$)/);
		expect(cls).not.toMatch(/(^|\s)dark:border-border\/(\s|$)/);
	});

	it("the blue primary variant stays a blue fill (borderless, not restyled)", () => {
		const cls = buttonVariants({ variant: "default" });
		expect(cls).toMatch(/(^|\s)bg-primary(\s|$)/);
		expect(cls).toMatch(/(^|\s)text-primary-foreground(\s|$)/);
	});

	it("rendered primary Button carries the dark neutralizer", () => {
		const { container } = render(<Button variant="default">OK</Button>);
		const cls = container.querySelector("button")?.className ?? "";
		expect(cls).toMatch(/dark:border-transparent/);
	});
});
