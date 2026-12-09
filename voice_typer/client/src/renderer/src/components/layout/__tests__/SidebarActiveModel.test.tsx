import {
	act,
	cleanup,
	fireEvent,
	render,
	screen,
} from "@testing-library/react";
import type * as React from "react";
import { afterEach, describe, expect, it } from "vitest";
import { SidebarActiveModel } from "@/components/layout/SidebarActiveModel";
import { TooltipProvider } from "@/components/ui/tooltip";

// The dot's tooltip needs the same provider the App shell mounts; this
// unit file renders the caption bare, so the helper supplies it.
function renderCaption(ui: React.ReactElement) {
	return render(<TooltipProvider delayDuration={200}>{ui}</TooltipProvider>);
}

import { applyStatusWithReason } from "@/hooks/connectionStatus";
import { DEFAULT_STATUS_COLOR, STATUS_COLORS } from "@/lib/dictationStatus";
import { cloudDefaultModel, cloudModelLabel } from "@/lib/utils/cloudCatalog";
import { useAppStore } from "@/stores/appStore";

function setConfigSnapshot(config: Record<string, unknown> | null) {
	useAppStore.setState({ config: config as never });
}

afterEach(() => {
	cleanup();
	// `recordingState` is process-wide: a test that drives the status dot
	// must not leave the next test's caption coloured for the wrong state.
	useAppStore.setState({
		config: null,
		recordingState: "idle",
		lastError: null,
	});
});

/** The status dot's rendered colour (the caption's only state readout). */
function dotColor(): string | undefined {
	const dot = screen.getByTestId("sidebar-active-model-dot");
	return (dot as HTMLElement).style.backgroundColor;
}

describe("SidebarActiveModel", () => {
	it("names the active PLUGIN instead of the local model", () => {
		// A selected plugin owns dictation: the model is not transcribing, so
		// showing "Parakeet Ultra" would be a lie about what is running.
		setConfigSnapshot({
			asr_backend: "parakeet",
			model_size: "large-v3",
			active_plugin: "anthropic_stt",
			active_plugin_name: "Claude STT",
		});
		renderCaption(<SidebarActiveModel />);

		const label = screen.getByTestId("sidebar-active-model");
		expect(label.textContent).toContain("Claude STT");
	});

	it("never paints a loading dot for a plugin engine", () => {
		setConfigSnapshot({
			asr_backend: "parakeet",
			model_size: "parakeet",
			active_plugin: "anthropic_stt",
			active_plugin_name: "Claude STT",
		});
		useAppStore.setState({ recordingState: "loading" });
		renderCaption(<SidebarActiveModel />);

		const label = screen.getByTestId("sidebar-active-model");
		expect(label.textContent).toContain("Claude STT");
		expect(dotColor()).not.toBe(STATUS_COLORS.loading);
		expect(dotColor()).toBe(STATUS_COLORS.idle);
	});

	it("shows the live state as a DOT beside the name, never as a word", () => {
		setConfigSnapshot({
			asr_backend: "parakeet",
			active_plugin: "anthropic_stt",
			active_plugin_name: "Claude STT",
		});
		useAppStore.setState({ recordingState: "recording" });
		renderCaption(<SidebarActiveModel />);

		// The visible row is the dot + the engine name only.
		const row = screen.getByTestId("sidebar-active-model");
		expect(row.textContent).toBe("Claude STTrecording");
		expect(row.querySelector("[data-testid]")?.textContent).toBe("");
		expect(dotColor()).toBe(STATUS_COLORS.recording);
	});

	it("follows the status_change writer for a plugin cycle", () => {
		// The canonical writer is fed by status_change/state_changed/get_status.
		// Plugin sessions now drive that same authority via app.tray.set_state.
		setConfigSnapshot({
			asr_backend: "whisper",
			active_plugin: "anthropic_stt",
			active_plugin_name: "Claude STT",
		});
		renderCaption(<SidebarActiveModel />);

		const push = (status: "recording" | "transcribing" | "idle") => {
			act(() =>
				applyStatusWithReason(
					status,
					"",
					(recordingState) => useAppStore.setState({ recordingState }),
					(lastError) => useAppStore.setState({ lastError }),
				),
			);
		};
		push("recording");
		expect(dotColor()).toBe(STATUS_COLORS.recording);
		push("transcribing");
		expect(dotColor()).toBe(STATUS_COLORS.transcribing);
		push("idle");
		expect(dotColor()).toBe(STATUS_COLORS.idle);
	});

	it("colours the dot from the shared status palette on every state", () => {
		setConfigSnapshot({ asr_backend: "whisper", model_size: "large-v3" });
		const cases = [
			["idle", null, STATUS_COLORS.idle],
			["loading", null, STATUS_COLORS.loading],
			["transcribing", null, STATUS_COLORS.transcribing],
			["error", "Model failed", STATUS_COLORS.error],
			// An error state with nothing to explain falls back to idle, the
			// same rule Home's pill follows (C-HOME-1).
			["error", null, STATUS_COLORS.idle],
		] as const;

		for (const [state, lastError, expected] of cases) {
			useAppStore.setState({ recordingState: state, lastError });
			const { unmount } = renderCaption(<SidebarActiveModel />);
			expect(dotColor()).toBe(expected);
			unmount();
		}
	});

	it("uses the idle colour for an unrecognised state", () => {
		setConfigSnapshot({ asr_backend: "whisper", model_size: "large-v3" });
		useAppStore.setState({ recordingState: "bogus" as never });
		renderCaption(<SidebarActiveModel />);

		expect(dotColor()).toBe(DEFAULT_STATUS_COLOR);
	});

	it("renders the local active model as a truncated 12px caption", () => {
		setConfigSnapshot({ asr_backend: "whisper", model_size: "large-v3" });
		renderCaption(<SidebarActiveModel />);

		const label = screen.getByTestId("sidebar-active-model");
		// Same wording as the Models row for the same variant.
		expect(label.textContent).toContain("Whisper Large V3");
		// 12px is the existing text-xs step, never a literal size.
		const name = label.querySelector("span.truncate") as HTMLElement;
		expect(name.className).toContain("text-xs");
		expect(name.className).toContain("truncate");
		// No native title: the dot's tooltip (aria-label = sentence) is the
		// one hover surface, so hover never shows two stacked hints.
		expect(label.getAttribute("title")).toBeNull();
		expect(
			screen
				.getByTestId("sidebar-active-model-dot-button")
				.getAttribute("aria-label"),
		).toBe("Ready. Dictation is idle.");
	});

	it("names a non-whisper local backend by its catalogue entry, not model_size", () => {
		// `model_size` is untouched by non-whisper activations, so the label
		// must follow the backend, not the stale size.
		setConfigSnapshot({ asr_backend: "parakeet", model_size: "large-v3" });
		renderCaption(<SidebarActiveModel />);

		expect(screen.getByTestId("sidebar-active-model").textContent).toContain(
			"Parakeet Ultra",
		);
	});

	it("names the selected cloud model when the cloud backend is active", () => {
		setConfigSnapshot({
			asr_backend: "cloud",
			cloud_provider: "openai",
			cloud_model: "gpt-4o-transcribe",
		});
		renderCaption(<SidebarActiveModel />);

		expect(screen.getByTestId("sidebar-active-model").textContent).toContain(
			cloudModelLabel("openai", "gpt-4o-transcribe"),
		);
	});

	it("names the provider's default model when only the provider is set", () => {
		setConfigSnapshot({
			asr_backend: "cloud",
			cloud_provider: "groq",
			cloud_model: "",
		});
		renderCaption(<SidebarActiveModel />);

		expect(screen.getByTestId("sidebar-active-model").textContent).toContain(
			cloudModelLabel("groq", cloudDefaultModel("groq")),
		);
	});

	it("shows the no-model state when the cloud backend has no provider", () => {
		setConfigSnapshot({ asr_backend: "cloud", cloud_provider: "" });
		renderCaption(<SidebarActiveModel />);
		expect(screen.getByTestId("sidebar-active-model").textContent).toContain(
			"No model selected",
		);
	});

	it("shows the no-model state when no model is active", () => {
		setConfigSnapshot({ asr_backend: "whisper", model_size: "" });
		renderCaption(<SidebarActiveModel />);
		expect(screen.getByTestId("sidebar-active-model").textContent).toContain(
			"No model selected",
		);
	});

	it("stays hidden in the collapsed icon rail", () => {
		setConfigSnapshot({ asr_backend: "whisper", model_size: "large-v3" });
		const { container } = renderCaption(<SidebarActiveModel collapsed />);
		expect(container).toBeEmptyDOMElement();
	});

	it("follows a model switch through the shared config snapshot", () => {
		setConfigSnapshot({ asr_backend: "whisper", model_size: "large-v3-turbo" });
		renderCaption(<SidebarActiveModel />);
		expect(screen.getByTestId("sidebar-active-model").textContent).toContain(
			"Whisper Large V3 Turbo",
		);

		act(() => {
			useAppStore.getState().mergeConfig({ model_size: "large-v3" });
		});

		expect(screen.getByTestId("sidebar-active-model").textContent).toContain(
			"Whisper Large V3",
		);
	});

	it("follows a plugin switch merged from config_changed into the shared store", () => {
		setConfigSnapshot({
			active_plugin: "google_stt",
			active_plugin_name: "Google STT",
			model_size: "tiny",
		});
		renderCaption(<SidebarActiveModel />);
		expect(screen.getByTestId("sidebar-active-model").textContent).toContain(
			"Google STT",
		);

		// Backend pushes both the slug and the derived label with the switch
		// (config_changed), so no get_config refetch is needed here.
		act(() => {
			useAppStore.getState().mergeConfig({
				active_plugin: "anthropic_stt",
				active_plugin_name: "Claude STT",
			});
		});

		expect(screen.getByTestId("sidebar-active-model").textContent).toContain(
			"Claude STT",
		);
		expect(
			screen.getByTestId("sidebar-active-model").textContent,
		).not.toContain("Google STT");
	});

	// The caption is the sidebar half of the tray tooltip's "which model is
	// running". Nothing about the compute-device switch may gate it: a
	// CPU-only machine, a missing GPU probe, or a garbage `device` value are
	// all states where DeviceToggle hides, and the model name must survive
	// every one of them.
	it.each([
		[
			"CPU-only machine (gpu_available false)",
			{ device: "cpu", gpu_available: false },
		],
		["GPU probe absent (gpu_available undefined)", { device: "cuda" }],
		["unusable device value", { device: "", gpu_available: true }],
		["mid-toggle garbage", { device: "CUDA", gpu_available: "true" }],
	])(
		"stays visible when the device switch cannot render: %s",
		(_label, deviceCfg) => {
			setConfigSnapshot({
				asr_backend: "whisper",
				model_size: "large-v3",
				...deviceCfg,
			});
			renderCaption(<SidebarActiveModel />);

			expect(screen.getByTestId("sidebar-active-model").textContent).toContain(
				"Whisper Large V3",
			);
		},
	);

	// The dot button's aria-label IS the tooltip sentence: one text, two
	// surfaces (hover tooltip + accessible name), always describing the
	// effective state the dot colour shows.
	it.each([
		["idle", null, "Ready. Dictation is idle."],
		["recording", null, "Recording now."],
		["transcribing", null, "Transcribing your recording."],
		["loading", null, "Loading the speech model."],
		["cancelling", null, "Cancelling dictation."],
		["error", "Model failed", "The last dictation hit an error."],
		// Error with no message reads as idle — same rule as the colour.
		["error", null, "Ready. Dictation is idle."],
	] as const)(
		"dot tooltip sentence for state=%s error=%s",
		(state, lastError, sentence) => {
			setConfigSnapshot({ asr_backend: "whisper", model_size: "large-v3" });
			useAppStore.setState({ recordingState: state, lastError });
			renderCaption(<SidebarActiveModel />);

			const btn = screen.getByTestId("sidebar-active-model-dot-button");
			expect(btn.tagName).toBe("BUTTON");
			expect(btn.getAttribute("aria-label")).toBe(sentence);
		},
	);

	it("plugin loading never claims a model load: the idle sentence shows", () => {
		setConfigSnapshot({
			asr_backend: "parakeet",
			active_plugin: "anthropic_stt",
			active_plugin_name: "Claude STT",
		});
		useAppStore.setState({ recordingState: "loading" });
		renderCaption(<SidebarActiveModel />);

		expect(
			screen
				.getByTestId("sidebar-active-model-dot-button")
				.getAttribute("aria-label"),
		).toBe("Ready. Dictation is idle.");
	});

	it("no engine selected: the tooltip names the missing selection, not readiness", () => {
		setConfigSnapshot({ asr_backend: "whisper", model_size: "" });
		useAppStore.setState({ recordingState: "idle" });
		renderCaption(<SidebarActiveModel />);

		expect(
			screen
				.getByTestId("sidebar-active-model-dot-button")
				.getAttribute("aria-label"),
		).toBe("No speech model is selected. Open Models to choose one.");
	});

	it("tooltip sentence follows a live state change while mounted", () => {
		setConfigSnapshot({ asr_backend: "whisper", model_size: "large-v3" });
		useAppStore.setState({ recordingState: "idle" });
		renderCaption(<SidebarActiveModel />);
		const btn = screen.getByTestId("sidebar-active-model-dot-button");
		expect(btn.getAttribute("aria-label")).toBe("Ready. Dictation is idle.");

		act(() => {
			useAppStore.setState({ recordingState: "recording" });
		});
		expect(btn.getAttribute("aria-label")).toBe("Recording now.");
	});

	it("shows the tooltip sentence on keyboard focus", async () => {
		setConfigSnapshot({ asr_backend: "whisper", model_size: "large-v3" });
		useAppStore.setState({ recordingState: "transcribing" });
		renderCaption(<SidebarActiveModel />);
		const btn = screen.getByTestId("sidebar-active-model-dot-button");

		fireEvent.focus(btn);
		// Radix renders the sentence twice (visible node + sr-only copy).
		const tips = await screen.findAllByText("Transcribing your recording.");
		expect(tips.length).toBeGreaterThanOrEqual(1);
		expect(
			document.querySelector('[data-slot="tooltip-content"]'),
		).toBeTruthy();
	});

	it("dot tooltip opens on the top side, centered (never over the label)", async () => {
		setConfigSnapshot({ asr_backend: "whisper", model_size: "large-v3" });
		useAppStore.setState({ recordingState: "idle" });
		renderCaption(<SidebarActiveModel />);
		const btn = screen.getByTestId("sidebar-active-model-dot-button");

		fireEvent.focus(btn);
		await screen.findAllByText("Ready. Dictation is idle.");
		const content = document.querySelector(
			'[data-slot="tooltip-content"]',
		) as HTMLElement;
		expect(content.dataset.side).toBe("top");
		expect(content.dataset.align).toBe("center");
	});

	it("dot tooltip text updates live while open", async () => {
		setConfigSnapshot({ asr_backend: "whisper", model_size: "large-v3" });
		useAppStore.setState({ recordingState: "idle" });
		renderCaption(<SidebarActiveModel />);
		const btn = screen.getByTestId("sidebar-active-model-dot-button");

		fireEvent.focus(btn);
		await screen.findAllByText("Ready. Dictation is idle.");

		act(() => {
			useAppStore.setState({ recordingState: "recording" });
		});
		const tips = await screen.findAllByText("Recording now.");
		expect(tips.length).toBeGreaterThanOrEqual(1);
	});

	it("collapsed rail renders nothing (no clipped tooltip surface)", () => {
		setConfigSnapshot({ asr_backend: "whisper", model_size: "large-v3" });
		const { container } = renderCaption(<SidebarActiveModel collapsed />);
		expect(
			container.querySelector('[data-testid="sidebar-active-model"]'),
		).toBeNull();
	});
});
