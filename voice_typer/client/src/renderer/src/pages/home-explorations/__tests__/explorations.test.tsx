import {
	cleanup,
	fireEvent,
	render,
	screen,
	within,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
	hugeiconsCoreMock,
	hugeiconsReactMock,
} from "@/__tests__/helpers/stableMocks";
import { DebugPanel } from "@/components/debug/DebugPanel";
import { AssistantOrb } from "../AssistantOrb";
import { ClickableKeycap } from "../ClickableKeycap";
import { ExplorationLayout } from "../ExplorationLayout";
import { type HeroVariantProps, HeroVariants } from "../HeroVariants";
import {
	cycleAssistantPreview,
	EXPLORATION_DEFAULTS,
	getHomeExplorations,
	resetHomeExplorations,
	setHomeExplorations,
	useHomeExplorations,
} from "../store";

vi.mock("@hugeicons/react", () => hugeiconsReactMock());
vi.mock("@hugeicons/core-free-icons", () => hugeiconsCoreMock());

function makeHeroProps(
	overrides: Partial<HeroVariantProps> = {},
): HeroVariantProps {
	return {
		dictation: {
			isRecording: false,
			disabled: false,
			onClick: vi.fn(),
			label: "Start dictation",
		},
		hotkey: "Caps Lock",
		hint: null,
		noModelSelected: false,
		onOpenModels: vi.fn(),
		pressText: "Press",
		orClickText: "or click to dictate",
		...overrides,
	};
}

function PreviewProbe() {
	const prefs = useHomeExplorations();
	return <div data-testid="preview-state">{prefs.assistantPreview}</div>;
}

beforeEach(() => {
	resetHomeExplorations();
	localStorage.clear();
});

afterEach(() => {
	cleanup();
	resetHomeExplorations();
	vi.restoreAllMocks();
});

describe("exploration store", () => {
	it("defaults are the shipped Home (all Default, panel hidden)", () => {
		expect(getHomeExplorations()).toEqual(EXPLORATION_DEFAULTS);
		expect(getHomeExplorations().hero).toBe("default");
		expect(getHomeExplorations().cards).toBe("default");
		expect(getHomeExplorations().platform).toBe("actual");
	});

	it("reset restores defaults and writes nothing to localStorage", () => {
		const spy = vi.spyOn(Storage.prototype, "setItem");
		setHomeExplorations({ hero: "v2", cards: "joined", platform: "macos" });
		resetHomeExplorations();
		expect(getHomeExplorations()).toEqual(EXPLORATION_DEFAULTS);
		expect(spy).not.toHaveBeenCalled();
	});

	it("assistant preview cycles Idle <-> Listening only", () => {
		cycleAssistantPreview();
		expect(getHomeExplorations().assistantPreview).toBe("listening");
		cycleAssistantPreview();
		expect(getHomeExplorations().assistantPreview).toBe("idle");
	});
});

describe("ClickableKeycap", () => {
	it("pointer down/up inside triggers once, with press transform", () => {
		const onActivate = vi.fn();
		render(
			<ClickableKeycap aria-label="Dictate" onActivate={onActivate}>
				Caps Lock
			</ClickableKeycap>,
		);
		const el = screen.getByTestId("clickable-keycap");
		fireEvent.pointerDown(el);
		expect(el.style.transform).toContain("translateY(4px)");
		fireEvent.pointerUp(el);
		expect(onActivate).toHaveBeenCalledTimes(1);
		expect(el.style.transform).toBe("");
	});

	it("leaving while down cancels the activation", () => {
		const onActivate = vi.fn();
		render(
			<ClickableKeycap aria-label="Dictate" onActivate={onActivate}>
				Caps Lock
			</ClickableKeycap>,
		);
		const el = screen.getByTestId("clickable-keycap");
		fireEvent.pointerDown(el);
		fireEvent.pointerLeave(el);
		fireEvent.pointerUp(el);
		expect(onActivate).not.toHaveBeenCalled();
	});

	it("Enter and Space trigger from the keyboard (native button click)", () => {
		const onActivate = vi.fn();
		render(
			<ClickableKeycap aria-label="Dictate" onActivate={onActivate}>
				Caps Lock
			</ClickableKeycap>,
		);
		const el = screen.getByRole("button", { name: "Dictate" });
		// Browsers dispatch a native click for Enter/Space on a real
		// <button>; jsdom fireEvent does not, so dispatch both halves.
		fireEvent.keyDown(el, { key: "Enter" });
		fireEvent.click(el);
		fireEvent.keyDown(el, { key: " " });
		fireEvent.keyUp(el, { key: " " });
		fireEvent.click(el);
		expect(onActivate).toHaveBeenCalledTimes(2);
	});

	it("disabled never activates (orb semantics)", () => {
		const onActivate = vi.fn();
		render(
			<ClickableKeycap aria-label="Dictate" onActivate={onActivate} disabled>
				Caps Lock
			</ClickableKeycap>,
		);
		const el = screen.getByTestId("clickable-keycap");
		fireEvent.pointerDown(el);
		fireEvent.pointerUp(el);
		fireEvent.keyDown(el, { key: "Enter" });
		expect(onActivate).not.toHaveBeenCalled();
	});
});

describe("AssistantOrb preview", () => {
	it("click cycles preview and never touches dictation", () => {
		render(
			<>
				<AssistantOrb
					size={80}
					visual="ring-color"
					state={getHomeExplorations().assistantPreview}
					onActivate={cycleAssistantPreview}
				/>
				<PreviewProbe />
			</>,
		);
		const orb = screen.getByLabelText("Talk to assistant (preview)");
		fireEvent.click(orb);
		expect(screen.getByTestId("preview-state").textContent).toBe("listening");
		fireEvent.click(orb);
		expect(screen.getByTestId("preview-state").textContent).toBe("idle");
	});

	it.each([
		"mascot-clover",
		"mascot-flower",
		"mascot-ghost",
		"mascot-square",
	] as const)("renders mascot %s", (visual) => {
		render(
			<AssistantOrb
				size={56}
				visual={visual}
				state="listening"
				frozen
				onActivate={() => {}}
			/>,
		);
		expect(screen.getByLabelText("Talk to assistant (preview)")).toBeTruthy();
	});
});

describe("hero variants", () => {
	it.each(["v1", "v2", "v3", "v4"] as const)(
		"renders %s with real mic button",
		(variant) => {
			const props = makeHeroProps();
			render(<HeroVariants {...props} variant={variant} />);
			expect(screen.getByTestId(`home-exploration-${variant}`)).toBeTruthy();
			expect(screen.getByTestId("mic-toggle-button")).toBeTruthy();
		},
	);

	it("V2 dictation keycap fires the dictation handler; assistant keycap does not", () => {
		const props = makeHeroProps();
		render(<HeroVariants {...props} variant="v2" />);
		const dictationKeycap = screen
			.getAllByLabelText("Start dictation")
			.find((el) => el.getAttribute("data-testid") === "clickable-keycap");
		fireEvent.pointerDown(dictationKeycap as HTMLElement);
		fireEvent.pointerUp(dictationKeycap as HTMLElement);
		expect(props.dictation.onClick).toHaveBeenCalledTimes(1);
		const assistantKeycaps = screen.getAllByLabelText(
			"Talk to assistant (preview)",
		);
		// orb button + keycap both carry the label; activate the keycap one
		const keycap = assistantKeycaps.find(
			(el) => el.getAttribute("data-testid") === "clickable-keycap",
		);
		expect(keycap).toBeTruthy();
		fireEvent.pointerDown(keycap as HTMLElement);
		fireEvent.pointerUp(keycap as HTMLElement);
		expect(props.dictation.onClick).toHaveBeenCalledTimes(1);
		expect(getHomeExplorations().assistantPreview).toBe("listening");
	});

	it("V4 uses today's 80px dictation orb and a 20px frozen assistant icon", () => {
		render(<HeroVariants {...makeHeroProps()} variant="v4" />);
		const wrap = screen.getByTestId("home-exploration-v4");
		expect(within(wrap).getByTestId("scaled-mic-toggle").dataset.size).toBe(
			"80",
		);
		const icon = within(wrap).getByTestId("assistant-orb-static");
		expect(icon.style.width).toBe("20px");
	});
});

describe("ExplorationLayout cards", () => {
	function renderLayout() {
		return render(
			<ExplorationLayout
				{...makeHeroProps()}
				heroDefault={<div>hero-default</div>}
				statsNode={<div>stats-node</div>}
				recentNode={<div>recent-node</div>}
			/>,
		);
	}

	it("default renders slots as-is with no joined wrapper", () => {
		renderLayout();
		expect(screen.queryByTestId("home-cards-joined")).toBeNull();
		expect(screen.getByText("hero-default")).toBeTruthy();
		expect(screen.getByText("stats-node")).toBeTruthy();
		expect(screen.getByText("recent-node")).toBeTruthy();
	});

	it("joined wraps stats+recent in one rounded outer with divider", () => {
		setHomeExplorations({ cards: "joined" });
		renderLayout();
		const outer = screen.getByTestId("home-cards-joined");
		expect(outer.className).toContain("rounded-lg");
		expect(outer.className).toContain("bg-border/10");
		expect(outer.className).toContain("overflow-hidden");
		expect(outer.className).toContain("divide-y");
		expect(within(outer).getByText("stats-node")).toBeTruthy();
		expect(within(outer).getByText("recent-node")).toBeTruthy();
	});
});

describe("DebugPanel", () => {
	it("controls update the store; Reset all restores defaults and stays open", () => {
		setHomeExplorations({ panelVisible: true });
		render(<DebugPanel />);
		expect(screen.getByTestId("debug-panel")).toBeTruthy();
		fireEvent.click(screen.getByTestId("debug-hero-v2"));
		expect(getHomeExplorations().hero).toBe("v2");
		fireEvent.click(screen.getByTestId("debug-cards-joined"));
		expect(getHomeExplorations().cards).toBe("joined");
		fireEvent.click(screen.getByTestId("debug-platform-macos"));
		expect(getHomeExplorations().platform).toBe("macos");
		fireEvent.click(screen.getByTestId("debug-reset-all"));
		expect(getHomeExplorations().hero).toBe("default");
		expect(getHomeExplorations().cards).toBe("default");
		expect(getHomeExplorations().panelVisible).toBe(true);
	});

	it("renders nothing while the panel is toggled off", () => {
		render(<DebugPanel />);
		expect(screen.queryByTestId("debug-panel")).toBeNull();
	});
});
