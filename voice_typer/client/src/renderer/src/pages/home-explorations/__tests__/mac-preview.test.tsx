import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { TooltipProvider } from "@/components/ui/tooltip";

const WIN_UA =
	"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36";

async function loadTitleBarFor(ua: string) {
	vi.spyOn(window.navigator, "userAgent", "get").mockReturnValue(ua);
	vi.resetModules();
	const { TitleBar } = await import("@/components/layout/TitleBar");
	return TitleBar;
}

function renderBar(TitleBar: never, macPreview?: boolean) {
	const Bar = TitleBar as React.ComponentType<Record<string, unknown>>;
	return render(
		<TooltipProvider delayDuration={200} skipDelayDuration={500}>
			<Bar
				onToggleSidebar={() => {}}
				isMaximized={false}
				onOpenHelp={() => {}}
				themeMode="light"
				onThemeChange={() => {}}
				macPreview={macPreview}
			/>
		</TooltipProvider>,
	);
}

describe("TitleBar macPreview (dev exploration prop)", () => {
	afterEach(() => {
		cleanup();
		vi.restoreAllMocks();
		vi.resetModules();
	});

	it("default (prop omitted) shows Windows controls and no dots", async () => {
		const TitleBar = await loadTitleBarFor(WIN_UA);
		renderBar(TitleBar as never);
		expect(screen.queryByTestId("mac-preview-dots")).toBeNull();
		expect(screen.getByLabelText("Close")).toBeTruthy();
	});

	it("macPreview=true hides Windows controls and shows decorative dots", async () => {
		const TitleBar = await loadTitleBarFor(WIN_UA);
		renderBar(TitleBar as never, true);
		expect(screen.getByTestId("mac-preview-dots")).toBeTruthy();
		expect(screen.queryByLabelText("Close")).toBeNull();
	});
});
