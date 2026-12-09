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
import { formatHotkey } from "@/components/hotkey/hotkey-utils";
import { AssistantOrb } from "@/pages/home/components/AssistantOrb";
import { ClickableKeycap } from "@/pages/home/components/ClickableKeycap";
import {
	ORB_TEXT_GAP,
	TwinOrbHero,
	type TwinOrbHeroProps,
} from "@/pages/home/components/TwinOrbHero";
import {
	ASSISTANT_UI_ENABLED,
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
	overrides: Partial<TwinOrbHeroProps> = {},
): TwinOrbHeroProps {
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
		...overrides,
	};
}

function PreviewProbe() {
	const prefs = useHomeExplorations();
	return <div data-testid="preview-state">{prefs.assistantPreview}</div>;
}

function keycapsIn(el: HTMLElement): HTMLElement[] {
	return within(el).getAllByTestId("clickable-keycap");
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
	it("defaults: assistant hidden, actual platform, no traffic-light field", () => {
		expect(getHomeExplorations()).toEqual(EXPLORATION_DEFAULTS);
		expect(ASSISTANT_UI_ENABLED).toBe(false);
		expect(getHomeExplorations().showAssistant).toBe(false);
		expect(Object.keys(getHomeExplorations()).sort()).toEqual(
			[
				"assistantPreview",
				"historyLayout",
				"panelVisible",
				"platform",
				"showAssistant",
				"subtitleUnit",
			].sort(),
		);
		expect(getHomeExplorations().platform).toBe("actual");
		expect(getHomeExplorations().assistantPreview).toBe("idle");
		expect(getHomeExplorations()).not.toHaveProperty("hero");
		expect(getHomeExplorations()).not.toHaveProperty("cards");
		expect(getHomeExplorations()).not.toHaveProperty("assistantVisual");
	});

	it("reset restores defaults and writes nothing to localStorage", () => {
		const spy = vi.spyOn(Storage.prototype, "setItem");
		setHomeExplorations({
			showAssistant: true,
			platform: "macos",
			assistantPreview: "speaking",
		});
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
			<ClickableKeycap
				label="Caps Lock"
				ariaLabel="Dictate"
				onActivate={onActivate}
			/>,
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
			<ClickableKeycap
				label="Caps Lock"
				ariaLabel="Dictate"
				onActivate={onActivate}
			/>,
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
			<ClickableKeycap
				label="Caps Lock"
				ariaLabel="Dictate"
				onActivate={onActivate}
			/>,
		);
		const el = screen.getByRole("button", { name: "Dictate" });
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
			<ClickableKeycap
				label="Caps Lock"
				ariaLabel="Dictate"
				onActivate={onActivate}
				disabled
			/>,
		);
		const el = screen.getByTestId("clickable-keycap");
		fireEvent.pointerDown(el);
		fireEvent.pointerUp(el);
		fireEvent.keyDown(el, { key: "Enter" });
		expect(onActivate).not.toHaveBeenCalled();
	});
});

describe("AssistantOrb placeholder", () => {
	it("click cycles preview and never touches dictation", () => {
		const dictationOnClick = vi.fn();
		render(
			<>
				<MicProbe onClick={dictationOnClick} />
				<AssistantOrb
					size={80}
					state={getHomeExplorations().assistantPreview}
					onClick={cycleAssistantPreview}
				/>
				<PreviewProbe />
			</>,
		);
		const orb = screen.getByLabelText("Talk to assistant (preview)");
		fireEvent.click(orb);
		expect(screen.getByTestId("preview-state").textContent).toBe("listening");
		expect(dictationOnClick).not.toHaveBeenCalled();
		fireEvent.click(orb);
		expect(screen.getByTestId("preview-state").textContent).toBe("idle");
	});

	it.each(["idle", "listening", "processing", "speaking"] as const)(
		"renders state %s as a button with the given size",
		(state) => {
			render(<AssistantOrb size={80} state={state} onClick={() => {}} />);
			const orb = screen.getByTestId("assistant-orb");
			expect(orb.getAttribute("data-state")).toBe(state);
			expect(orb.parentElement?.style.width).toBe("80px");
		},
	);

	it("renders static (no button) without onClick", () => {
		render(<AssistantOrb size={80} state="idle" />);
		expect(screen.getByTestId("assistant-orb-static")).toBeTruthy();
		expect(screen.queryByTestId("assistant-orb")).toBeNull();
	});
});

function MicProbe({ onClick }: { onClick: () => void }) {
	return (
		<button type="button" onClick={onClick}>
			dictation-probe
		</button>
	);
}

describe("TwinOrbHero", () => {
	it("flag off + preview off: assistant column absent, dictation alone", () => {
		render(<TwinOrbHero {...makeHeroProps()} />);
		const dictation = screen.getByTestId("home-dictation-column");
		expect(dictation).toBeTruthy();
		expect(screen.queryByTestId("home-assistant-column")).toBeNull();
		expect(screen.getByTestId("mic-toggle-button")).toBeTruthy();
		expect(within(dictation).getByText("Press")).toBeTruthy();
		expect(within(dictation).getByText("Caps Lock")).toBeTruthy();
		// en value for home.toDictate trails the keycaps.
		expect(within(dictation).getByText("to dictate")).toBeTruthy();
		expect(document.body.textContent).not.toContain("or click");
	});

	it("preview on: two columns, assistant hint splits Alt + Space", () => {
		setHomeExplorations({ showAssistant: true });
		render(<TwinOrbHero {...makeHeroProps()} />);
		const assistant = screen.getByTestId("home-assistant-column");
		expect(assistant).toBeTruthy();
		// en value for home.forAssist trails the assistant keycaps; the
		// hint line is exactly Press + keycaps + trailing text, so the
		// old literal cannot be present.
		expect(within(assistant).getByText("for assist")).toBeTruthy();
		expect(
			within(assistant).getByTestId("home-assistant-hint").textContent,
		).toBe("PressAltSpacefor assist");
		const caps = keycapsIn(assistant).map((el) => el.textContent);
		expect(caps).toEqual(["Alt", "Space"]);
		expect(screen.getByTestId("assistant-orb")).toBeTruthy();
	});

	it("dictation keycap calls the dictation handler; assistant keycap does not", () => {
		setHomeExplorations({ showAssistant: true });
		const props = makeHeroProps();
		render(<TwinOrbHero {...props} />);
		const dictationCap = keycapsIn(
			screen.getByTestId("home-dictation-column"),
		)[0] as HTMLElement;
		fireEvent.pointerDown(dictationCap);
		fireEvent.pointerUp(dictationCap);
		expect(props.dictation.onClick).toHaveBeenCalledTimes(1);
		expect(getHomeExplorations().assistantPreview).toBe("idle");

		const assistantCap = keycapsIn(
			screen.getByTestId("home-assistant-column"),
		)[0] as HTMLElement;
		fireEvent.pointerDown(assistantCap);
		fireEvent.pointerUp(assistantCap);
		expect(props.dictation.onClick).toHaveBeenCalledTimes(1);
		expect(getHomeExplorations().assistantPreview).toBe("listening");
	});

	it("chord hotkey renders one keycap per key", () => {
		render(<TwinOrbHero {...makeHeroProps({ hotkey: "Ctrl+Shift+V" })} />);
		const caps = keycapsIn(screen.getByTestId("home-dictation-column")).map(
			(el) => el.textContent,
		);
		expect(caps).toEqual(["Ctrl", "Shift", "V"]);
	});

	it("hotkey-unset keeps the formatted label and the to-dictate trailing text", () => {
		render(<TwinOrbHero {...makeHeroProps({ hotkey: formatHotkey("") })} />);
		const caps = keycapsIn(screen.getByTestId("home-dictation-column")).map(
			(el) => el.textContent,
		);
		expect(caps).toEqual([formatHotkey("")]);
		expect(screen.getByText("to dictate")).toBeTruthy();
		expect(document.body.textContent).not.toContain("or click");
	});

	it("recording state keeps the Press hint (no or-click text)", () => {
		render(
			<TwinOrbHero
				{...makeHeroProps({
					dictation: {
						isRecording: true,
						disabled: false,
						onClick: vi.fn(),
						label: "Stop dictation",
					},
				})}
			/>,
		);
		expect(screen.getByText("Press")).toBeTruthy();
		expect(screen.getByText("to dictate")).toBeTruthy();
		expect(document.body.textContent).not.toContain("or click");
	});

	it("trailing hint text follows the keycaps in both columns", () => {
		setHomeExplorations({ showAssistant: true });
		render(<TwinOrbHero {...makeHeroProps()} />);
		for (const [columnId, trailing] of [
			["home-dictation-column", "to dictate"],
			["home-assistant-column", "for assist"],
		] as const) {
			const column = screen.getByTestId(columnId);
			const cap = keycapsIn(column)[0] as HTMLElement;
			const trailingEl = within(column).getByText(trailing);
			expect(
				cap.compareDocumentPosition(trailingEl) &
					Node.DOCUMENT_POSITION_FOLLOWING,
			).toBeTruthy();
			expect(trailingEl.className).toContain("whitespace-nowrap");
		}
	});

	it("layout: columns size to content (no flex-1), responsive row gap, column gap 12px", () => {
		setHomeExplorations({ showAssistant: true });
		render(<TwinOrbHero {...makeHeroProps()} />);
		expect(ORB_TEXT_GAP).toBe(12);
		const hero = screen.getByTestId("home-twin-orb-hero");
		expect(hero.className).toContain("gap-16");
		expect(hero.className).toContain("lg:gap-24");
		for (const id of ["home-dictation-column", "home-assistant-column"]) {
			const column = screen.getByTestId(id);
			expect(column.className).not.toContain("flex-1");
			expect(column.style.gap).toBe("12px");
		}
	});

	it.each([
		["status", "Transcribing… please wait"],
		["status", "Loading model…"],
	] as const)(
		"status hint %s renders verbatim, no keycaps",
		(variant, text) => {
			render(<TwinOrbHero {...makeHeroProps({ hint: { variant, text } })} />);
			const line = screen.getByText(text);
			expect(line.closest("output")).not.toBeNull();
			expect(
				within(screen.getByTestId("home-dictation-column")).queryByTestId(
					"clickable-keycap",
				),
			).toBeNull();
			expect(document.body.textContent).not.toContain("or click");
		},
	);

	it("error hint renders verbatim as an alert", () => {
		render(
			<TwinOrbHero
				{...makeHeroProps({
					hint: { variant: "error", text: "Device unavailable" },
				})}
			/>,
		);
		const output = screen.getByText("Device unavailable").closest("output");
		expect(output?.getAttribute("role")).toBe("alert");
		expect(document.body.textContent).not.toContain("or click");
	});

	it("no-model hint is a button that opens Models", () => {
		const props = makeHeroProps({
			hint: {
				variant: "error",
				text: "No model selected. Go to the models page to select a model.",
			},
			noModelSelected: true,
		});
		render(<TwinOrbHero {...props} />);
		fireEvent.click(
			screen.getByRole("button", {
				name: "No model selected. Go to the models page to select a model.",
			}),
		);
		expect(props.onOpenModels).toHaveBeenCalledTimes(1);
	});
});

describe("DebugPanel", () => {
	it("controls update the store; Reset all restores defaults and stays open", () => {
		setHomeExplorations({ panelVisible: true });
		render(<DebugPanel />);
		expect(screen.getByTestId("debug-panel")).toBeTruthy();
		// The panel never outgrows the window: capped height with an
		// internal scroll region for the controls below the header.
		expect(screen.getByTestId("debug-panel").className).toContain(
			"max-h-[calc(100dvh-2rem)]",
		);
		expect(screen.getByTestId("debug-panel-scroll").className).toContain(
			"overflow-y-auto",
		);
		expect(screen.queryByTestId("debug-hero-v2")).toBeNull();
		expect(screen.queryByTestId("debug-cards-joined")).toBeNull();

		fireEvent.click(screen.getByTestId("debug-show-assistant"));
		expect(getHomeExplorations().showAssistant).toBe(true);
		fireEvent.click(screen.getByTestId("debug-preview-listening"));
		expect(getHomeExplorations().assistantPreview).toBe("listening");
		fireEvent.click(screen.getByTestId("debug-platform-macos"));
		expect(getHomeExplorations().platform).toBe("macos");
		expect(screen.queryByTestId("debug-traffic-lights-muted")).toBeNull();
		expect(screen.queryByTestId("debug-traffic-lights-native")).toBeNull();

		fireEvent.click(screen.getByTestId("debug-reset-all"));
		expect(getHomeExplorations()).toEqual({
			...EXPLORATION_DEFAULTS,
			panelVisible: true,
		});
		expect(screen.getByTestId("debug-panel")).toBeTruthy();
	});

	it("renders nothing while the panel is toggled off", () => {
		render(<DebugPanel />);
		expect(screen.queryByTestId("debug-panel")).toBeNull();
	});
});
