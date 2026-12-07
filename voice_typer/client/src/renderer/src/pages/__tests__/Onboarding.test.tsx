import {
	act,
	cleanup,
	fireEvent,
	render,
	screen,
	waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
	hugeiconsCoreMock,
	hugeiconsReactMock,
	pythonMock,
	snackbarMock,
	stableMocks,
} from "@/__tests__/helpers/stableMocks";

const { mockCall, showSnack: mockShowSnack } = stableMocks;

vi.mock("@/hooks/usePython", () => pythonMock({ noopEvent: true }));
vi.mock("@/hooks/useSnackbar", () => snackbarMock());
vi.mock("@hugeicons/react", () => hugeiconsReactMock());
vi.mock("@hugeicons/core-free-icons", () => hugeiconsCoreMock());

/** Render helper: the wizard's steps mount Radix Tooltips (InfoTooltip);
 * the real App shell wraps every page in a TooltipProvider (App.tsx),
 * so test mounts must too. */
function renderWithProviders(ui: React.ReactElement) {
	return render(<TooltipProvider delayDuration={200}>{ui}</TooltipProvider>);
}

import { TooltipProvider } from "@/components/ui/tooltip";
import OnboardingPage from "@/pages/Onboarding";

/** The server's 4-step layout (voice_typer/server/onboarding.py). */
const STEP_NAMES = ["Welcome", "Consent", "Hotkey", "Model"] as const;

/** Localized step headings (en.json), used as step-render gates. */
const STEP_HEADINGS: string[] = [
	"Welcome to Lausu",
	"Privacy & Consent",
	"Choose Your Hotkey",
	"Choose Your Model",
];

function mockWizard(
	options: {
		startStep?: number;
		cfg?: Record<string, unknown>;
		models?: Array<Record<string, unknown>>;
	} = {},
) {
	let current = options.startStep ?? 0;
	const cfg = {
		hotkey: "<f4>",
		model_size: "large-v3-turbo",
		microphone: null,
		...options.cfg,
	};
	mockCall.mockImplementation((type: string) => {
		switch (type) {
			case "onboarding_start":
			case "onboarding_next_step":
			case "onboarding_prev_step":
				return Promise.resolve({
					step: current,
					total_steps: STEP_NAMES.length,
					step_name: STEP_NAMES[current],
				});
			case "get_config":
				return Promise.resolve(cfg);
			case "onboarding_get_hotkey_presets":
				return Promise.resolve({ presets: ["<caps_lock>", "<f2>", "<f4>"] });
			case "onboarding_get_model_options":
				return Promise.resolve({
					models:
						options.models ??
						([
							{
								name: "tiny",
								size: "~75MB",
								speed: "Fastest",
								description: "Multilingual, best for quick notes",
								vram_gb: 0.5,
								languages: null,
							},
							{
								name: "large-v3",
								size: "~3GB",
								speed: "Slow",
								description: "Multilingual, highest accuracy",
								vram_gb: 4.0,
								languages: null,
							},
							{
								name: "large-v3-turbo",
								size: "~809MB",
								speed: "Fast",
								description: "Multilingual, near-large-v3 accuracy",
								vram_gb: 2.0,
								languages: null,
							},
							{
								name: "parakeet",
								size: "~1.2GB",
								speed: "Fast",
								description: "NVIDIA Parakeet",
								vram_gb: 2.0,
								languages: null,
							},
						] as Array<Record<string, unknown>>),
				});
			case "get_model_catalog":
				return Promise.resolve({ models: [] });
			case "onboarding_set_model":
			case "onboarding_set_backend":
			case "onboarding_set_hotkey":
			case "onboarding_apply":
			case "set_config":
				return Promise.resolve({});
			default:
				return Promise.resolve({});
		}
	});
	return {
		advance: () => {
			current = Math.min(current + 1, STEP_NAMES.length - 1);
		},
	};
}

/** Click Continue and wait for the given step heading to render. */
async function advanceToHeading(expectedHeading: string) {
	fireEvent.click(screen.getByRole("button", { name: "Continue" }));
	await waitFor(() => {
		expect(screen.getAllByText(expectedHeading).length).toBeGreaterThan(0);
	});
}

beforeEach(() => {
	mockCall.mockReset();
	mockShowSnack.mockReset();
});

afterEach(() => cleanup());

describe("Onboarding 4-step flow (server lockstep)", () => {
	it("renders each step's heading with matching progress text", async () => {
		const wizard = mockWizard({ startStep: 0 });

		renderWithProviders(<OnboardingPage onComplete={() => {}} />);

		let i = 0;
		for (const heading of STEP_HEADINGS) {
			// eslint-disable-next-line no-await-in-loop
			await waitFor(() => {
				expect(screen.getAllByText(heading).length).toBeGreaterThan(0);
			});
			// eslint-disable-next-line no-await-in-loop
			expect(screen.getByText(`Step ${i + 1} of 4`)).toBeTruthy();
			const next = STEP_HEADINGS[i + 1];
			if (next) {
				// eslint-disable-next-line no-await-in-loop
				wizard.advance();
				// eslint-disable-next-line no-await-in-loop
				await advanceToHeading(next);
			}
			i += 1;
		}
	});

	it("seeds selections from the saved config on every start (F2)", async () => {
		// get_config is probed on EVERY start (fresh + resume); a saved
		// F4 hotkey must be preselected instead of the renderer default.
		mockWizard({ startStep: 3, cfg: { hotkey: "<f4>" } });

		renderWithProviders(<OnboardingPage onComplete={() => {}} />);

		await waitFor(() => {
			const calls = mockCall.mock.calls.filter(
				(c: unknown[]) => c[0] === "get_config",
			);
			expect(calls.length).toBeGreaterThanOrEqual(1);
		});
	});
});

describe("Onboarding loading sample visibility", () => {
	it("keeps the measured sample inert and hidden from assistive technology", async () => {
		let resolveHotkeyPresets:
			| ((value: { presets: string[] }) => void)
			| undefined;
		mockCall.mockImplementation((type: string) => {
			if (type === "onboarding_start") {
				return Promise.resolve({ step: 3, total_steps: 4, step_name: "Model" });
			}
			if (type === "onboarding_get_hotkey_presets") {
				return new Promise<{ presets: string[] }>((resolve) => {
					resolveHotkeyPresets = resolve;
				});
			}
			if (type === "get_config") return Promise.resolve({});
			if (type === "onboarding_get_model_options") {
				return Promise.resolve({ models: [] });
			}
			if (type === "get_model_catalog") {
				return Promise.resolve({ models: [] });
			}
			return Promise.resolve({});
		});

		renderWithProviders(<OnboardingPage onComplete={() => {}} />);

		await waitFor(() => {
			expect(document.querySelector('[aria-busy="true"]')).not.toBeNull();
		});
		const loadingRoot = document.querySelector('[aria-busy="true"]');
		expect(
			loadingRoot?.querySelector('[aria-hidden="true"][inert]'),
		).not.toBeNull();
		expect(screen.queryByRole("button", { name: /tiny/i })).toBeNull();

		// Release the intentionally pending request inside the test act cycle
		// and wait for initialization to finish before cleanup unmounts the page.
		await act(async () => {
			resolveHotkeyPresets?.({ presets: ["<f4>"] });
		});
		await screen.findByRole("heading", {
			level: 2,
			name: "Choose Your Model",
		});
	});
});

describe("Model step gating + selection", () => {
	it("Get started is DISABLED when no model is selected (no default model)", async () => {
		mockWizard({ startStep: 3, cfg: { model_size: "" } });

		renderWithProviders(<OnboardingPage onComplete={() => {}} />);

		await waitFor(() => {
			expect(screen.getAllByText("Choose Your Model").length).toBeGreaterThan(
				0,
			);
		});
		const continueBtn = await screen.findByRole("button", {
			name: "Get started",
		});
		expect(continueBtn.hasAttribute("disabled")).toBe(true);
	});

	it("Get started is ENABLED when a model is selected", async () => {
		mockWizard({ startStep: 3, cfg: { model_size: "large-v3-turbo" } });

		renderWithProviders(<OnboardingPage onComplete={() => {}} />);

		await waitFor(() => {
			expect(screen.getAllByText("Choose Your Model").length).toBeGreaterThan(
				0,
			);
		});
		const continueBtn = await screen.findByRole("button", {
			name: "Get started",
		});
		expect(continueBtn.hasAttribute("disabled")).toBe(false);
	});

	it("resumes the saved cloud provider/model without exposing or overwriting its API key", async () => {
		mockWizard({
			startStep: 3,
			cfg: {
				asr_backend: "cloud",
				cloud_provider: "groq",
				cloud_model: "whisper-large-v3-turbo",
				groq_api_key: "<redacted>",
				cloud_groq_consent: true,
			},
		});

		renderWithProviders(<OnboardingPage onComplete={() => {}} />);

		await screen.findByText("Step 4 of 4");
		const cloudTab = screen.getByRole("tab", { name: "Cloud API" });
		expect(cloudTab.getAttribute("aria-selected")).toBe("true");
		const provider = screen.getByTestId(
			"onboarding-cloud-provider",
		) as HTMLSelectElement;
		expect(provider.value).toBe("groq");
		const apiKey = screen.getByTestId(
			"onboarding-cloud-api-key",
		) as HTMLInputElement;
		expect(apiKey.value).toBe("");

		fireEvent.click(screen.getByRole("button", { name: "Get started" }));
		await waitFor(() => {
			const activation = mockCall.mock.calls.find(
				(c: unknown[]) =>
					c[0] === "set_config" &&
					(c[1] as { asr_backend?: string } | undefined)?.asr_backend ===
						"cloud",
			);
			expect(activation?.[1]).toMatchObject({
				asr_backend: "cloud",
				cloud_provider: "groq",
				cloud_model: "whisper-large-v3-turbo",
			});
			expect(activation?.[1]).not.toHaveProperty("groq_api_key");
		});
	});

	it("selecting an accordion row fires onboarding_set_model + onboarding_set_backend on Get started", async () => {
		mockWizard({ startStep: 3, cfg: { model_size: "" } });

		renderWithProviders(<OnboardingPage onComplete={() => {}} />);

		await waitFor(() => {
			expect(screen.getAllByText("Choose Your Model").length).toBeGreaterThan(
				0,
			);
		});

		// Pick large-v3-turbo via its accordion row.
		fireEvent.click(
			screen.getByTestId("onboarding-model-select-large-v3-turbo"),
		);
		fireEvent.click(screen.getByRole("button", { name: "Get started" }));

		await waitFor(() => {
			const setModel = mockCall.mock.calls.find(
				(c: unknown[]) => c[0] === "onboarding_set_model",
			);
			expect(setModel?.[1]).toEqual({ model: "large-v3-turbo" });
		});
		const backendCall = mockCall.mock.calls.find(
			(c: unknown[]) => c[0] === "onboarding_set_backend",
		);
		expect(backendCall?.[1]).toEqual({ backend: "local" });
	});
});

describe("Final step (Model) apply flow", () => {
	it("Get started persists the hotkey BEFORE onboarding_apply", async () => {
		const wizard = mockWizard({ startStep: 2 });

		renderWithProviders(<OnboardingPage onComplete={() => {}} />);

		await waitFor(() => {
			expect(screen.getAllByText("Choose Your Hotkey").length).toBeGreaterThan(
				0,
			);
		});

		// Hotkey step first: Continue persists the hotkey selection, then
		// the final Model step's Get started applies.
		wizard.advance();
		fireEvent.click(screen.getByRole("button", { name: "Continue" }));
		await waitFor(() => {
			expect(screen.getAllByText("Choose Your Model").length).toBeGreaterThan(
				0,
			);
		});

		fireEvent.click(screen.getByRole("button", { name: "Get started" }));

		await waitFor(() => {
			const applyIdx = mockCall.mock.calls.findIndex(
				(c: unknown[]) => c[0] === "onboarding_apply",
			);
			expect(applyIdx).toBeGreaterThanOrEqual(0);
			const hotkeyIdx = mockCall.mock.calls.findIndex(
				(c: unknown[]) => c[0] === "onboarding_set_hotkey",
			);
			expect(hotkeyIdx).toBeGreaterThanOrEqual(0);
			expect(hotkeyIdx).toBeLessThan(applyIdx);
		});
		// Success toast fired (apply resolved).
		await waitFor(() => {
			expect(mockShowSnack).toHaveBeenCalledWith(
				expect.stringContaining("Setup complete"),
				"success",
			);
		});
	});

	it("apply failure surfaces the error snack + inline alert and does NOT complete", async () => {
		let applyShouldFail = true;
		mockWizard({ startStep: 3 });
		{
			const base = mockCall.getMockImplementation();
			if (!base) throw new Error("wizard mock not installed");
			mockCall.mockImplementation((type: string) => {
				if (type === "onboarding_apply") {
					return applyShouldFail
						? Promise.reject(new Error("disk full"))
						: Promise.resolve({});
				}
				return base(type);
			});
		}

		const onComplete = vi.fn();
		renderWithProviders(<OnboardingPage onComplete={onComplete} />);

		await waitFor(() => {
			expect(screen.getAllByText("Choose Your Model").length).toBeGreaterThan(
				0,
			);
		});

		fireEvent.click(screen.getByRole("button", { name: "Get started" }));

		await waitFor(() => {
			expect(mockShowSnack).toHaveBeenCalledWith(
				"Failed to save selection",
				"error",
			);
		});
		expect(onComplete).not.toHaveBeenCalled();
		expect(screen.getByRole("alert")).toBeTruthy();
		expect(screen.getByText("Couldn't finish setup")).toBeTruthy();
		const inlineAlert = screen.getByTestId("onboarding-apply-error");
		expect(inlineAlert.className).not.toContain("destructive");
		expect(inlineAlert.className).toContain("border-border/8");

		// Retry succeeds once the backend recovers.
		applyShouldFail = false;
		fireEvent.click(screen.getByRole("button", { name: "Get started" }));
		await waitFor(() => {
			expect(mockShowSnack).toHaveBeenCalledWith(
				expect.stringContaining("Setup complete"),
				"success",
			);
		});
		expect(onComplete).toHaveBeenCalledTimes(1);
		// The inline alert resets at the start of every apply attempt.
		expect(screen.queryByRole("alert")).toBeNull();
	});
});

describe("Onboarding init failure", () => {
	beforeEach(() => {
		mockCall.mockReset();
	});

	it("shows the themed failure screen instead of the red card", async () => {
		mockCall.mockImplementation((type: string) => {
			if (type === "onboarding_start") {
				return Promise.reject(new Error("backend exploded"));
			}
			return Promise.resolve({});
		});

		const { container } = renderWithProviders(<OnboardingPage />);
		await waitFor(() => {
			expect(screen.getByText("Something went wrong")).toBeTruthy();
		});
		expect(container.querySelector(".border-destructive\\/40")).toBeNull();
		expect(container.querySelector(".bg-destructive\\/5")).toBeNull();
		expect(
			screen.getByText(
				"The app encountered an unexpected error. Your data is safe.",
			),
		).toBeTruthy();
		// Raw backend text is never rendered on the failure screen.
		expect(screen.queryByText("backend exploded")).toBeNull();
		expect(screen.getByRole("button", { name: "Copy error" })).toBeTruthy();
	});
});
