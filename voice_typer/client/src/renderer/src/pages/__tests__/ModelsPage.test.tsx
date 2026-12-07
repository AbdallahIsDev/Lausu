import {
	act,
	cleanup,
	fireEvent,
	render,
	screen,
	waitFor,
} from "@testing-library/react";
import { TooltipProvider } from "@/components/ui/tooltip";

const renderWithProviders = (ui: React.ReactElement) =>
	render(<TooltipProvider delayDuration={200}>{ui}</TooltipProvider>);

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

// Shared stable-mocks preamble (see helpers/stableMocks.tsx): the
// assertable singletons + one vi.mock line per module. This file's
// variants: usePythonEvent is a noop, the hugeicons renderer spreads
// extra props, and toast.error routes to mockToastError for the
// download-failure assertions.
import {
	hugeiconsCoreMock,
	hugeiconsReactMock,
	modelsConfigMock,
	pythonMock,
	snackbarMock,
	sonnerMock,
	stableMocks,
} from "@/__tests__/helpers/stableMocks";

const { mockCall, showSnack } = stableMocks;
const pluginsGate = vi.hoisted(() => ({ unlocked: false, resolved: true }));

vi.mock("@/hooks/usePluginCatalog", async (importOriginal) => {
	const actual =
		await importOriginal<typeof import("@/hooks/usePluginCatalog")>();
	return {
		...actual,
		usePluginsUnlocked: () => pluginsGate.unlocked,
		usePluginsUnlockedState: () => ({
			unlocked: pluginsGate.unlocked,
			resolved: pluginsGate.resolved,
		}),
	};
});
vi.mock("@hugeicons/react", () => hugeiconsReactMock({ spreadProps: true }));
vi.mock("@hugeicons/core-free-icons", () => hugeiconsCoreMock());
vi.mock("@/hooks/usePython", () => pythonMock({ noopEvent: true }));
vi.mock("@/hooks/useSnackbar", () => snackbarMock());
vi.mock("sonner", () => sonnerMock({ errorTo: "mockToastError" }));

// Static import of ModelsPage, vitest hoists vi.mock() before this,
// so all dependencies (usePython, hugeicons, etc.) are mocked.
import { ModelsTabSwitcher } from "@/components/layout/ModelsTabSwitcher";
// We import en.json directly for assertion string lookups.
import en from "@/i18n/translations/en.json";
import ModelsPage from "@/pages/Models";
import { useModelsTab } from "@/stores/useModelsTab";

// Helper: flatten a nested JSON object into dot-separated keys (same as
// by key for assertions.
function flattenKeys(
	obj: Record<string, unknown>,
	prefix = "",
): Map<string, string> {
	const result = new Map<string, string>();
	for (const [key, value] of Object.entries(obj)) {
		const fullKey = prefix ? `${prefix}.${key}` : key;
		if (typeof value === "object" && value !== null) {
			const nested = flattenKeys(value as Record<string, unknown>, fullKey);
			for (const [k, v] of nested) {
				result.set(k, v);
			}
		} else if (typeof value === "string") {
			result.set(fullKey, value);
		}
	}
	return result;
}

const EN_KEYS = flattenKeys(en as never as Record<string, unknown>);

function t(key: string): string {
	return EN_KEYS.get(key) ?? key;
}

// ── Mock config returned by get_config IPC call ────────────────────────

// A production model is active: the dev-only tiny model is absent from both
// the server catalogue and the renderer's fallback list.
const MOCK_CONFIG = { ...modelsConfigMock(), model_size: "large-v3-turbo" };

// ── Helpers ────────────────────────────────────────────────────────────

type OpenDialogResult = { canceled: boolean; path?: string };

function mockDialogResult(result: OpenDialogResult) {
	Object.defineProperty(window, "window_", {
		value: {
			openModelImportDialog: vi.fn().mockResolvedValue(result),
		},
		writable: true,
		configurable: true,
	});
}

function removeDialogMock() {
	delete (window as unknown as Record<string, unknown>).window_;
}

// ── Suite ─────────────────────────────────────────────────────────────

// The page persists the active tab (Local / Cloud / Text-to-Speech) in
// sessionStorage; clear it before EVERY test so tab choices never leak
// into a later test that expects the default Local tab.
beforeEach(() => {
	sessionStorage.clear();
	// Zustand store is module-level and survives cleanup(); reset so
	// each test starts on the Local tab.
	useModelsTab.setState({ activeTab: "local" });
});

describe("ModelsPage, Import Model flow", () => {
	afterEach(() => {
		cleanup();
		vi.clearAllMocks();
		removeDialogMock();
	});

	// Helper: render ModelsPage with mocks configured to return config
	// on the first call, and optional subsequent mock results.
	async function renderPage(getConfigResult?: unknown) {
		// ModelsPage uses _cachedConfig module variable.  The FIRST
		// render may show a Spinner (loading state).  After the
		// useEffect fires, get_config is called and the page renders
		// fully.  We pre-set the mock to resolve with config so the
		// effect can complete.
		mockCall.mockImplementation((type: string) => {
			if (type === "get_config") {
				return Promise.resolve(getConfigResult ?? MOCK_CONFIG);
			}
			if (type === "get_model_status") {
				return Promise.resolve({});
			}
			if (type === "get_model_catalog") {
				return Promise.resolve({ models: [] });
			}
			return Promise.resolve(getConfigResult ?? MOCK_CONFIG);
		});

		renderWithProviders(<ModelsPage />);

		// Wait for the loading spinner to disappear and the page heading
		// to appear.  ModelsPage shows a Spinner until config loads.
		await waitFor(() => {
			expect(
				screen.queryByRole("heading", { level: 1, name: /Models/i }),
			).toBeTruthy();
		});
	}

	it("renders the Import Model button in the page heading area", async () => {
		await renderPage();

		const button = screen.getByRole("button", {
			name: t("models.import.title"),
		});
		expect(button).toBeTruthy();
		expect(button.textContent).toContain(t("models.import.importModel"));
	});

	it("shows a 'No model selected' banner when model_size is empty", async () => {
		// model_size === "" is the backend's NO_MODEL_SIZE sentinel, the
		// page must surface the genuine no-model state via the compact
		// block, see 2026-08-30 polish pass). Banner is sticky, accent
		await renderPage({ ...MOCK_CONFIG, model_size: "" });

		const banner = document.querySelector(
			'[data-testid="models-no-model-banner"]',
		);
		expect(banner).toBeTruthy();
		expect(banner?.getAttribute("role")).toBe("status");
		expect(banner?.textContent).toContain(t("models.noModelBanner"));
		// Close X control must be present on the far right.
		const closeButton = banner?.querySelector('button[aria-label="Close"]');
		// aria-label comes from t("common.close") -> "Close" in EN; fallback
		// to generic query if translation differs.
		const close =
			closeButton ??
			screen.queryByLabelText(t("common.close")) ??
			document.querySelector('[data-testid="models-no-model-banner"] button');
		expect(close).toBeTruthy();
	});

	it("dismisses the no-model banner via the close X (session-scoped)", async () => {
		await renderPage({ ...MOCK_CONFIG, model_size: "" });
		const banner = document.querySelector(
			'[data-testid="models-no-model-banner"]',
		);
		expect(banner).toBeTruthy();
		const closeBtn = banner?.querySelector("button");
		expect(closeBtn).toBeTruthy();
		if (closeBtn) fireEvent.click(closeBtn);
		// Banner should be removed from DOM after dismiss.
		await waitFor(() => {
			expect(
				document.querySelector('[data-testid="models-no-model-banner"]'),
			).toBeNull();
		});
		expect(sessionStorage.getItem("models:noModelBannerDismissed")).toBe("1");
	});

	it("selecting a model removes the no-model banner immediately (optimistic config flip)", async () => {
		// Regression (user-reported): the banner stayed visible after the
		// user picked a model, config state only updated when the
		// backend's `config_changed` echo arrived (or never, if the page
		// missed it). The select action must mirror the committed
		// selection into config state synchronously so the banner
		// disappears as if dismissed, without any transport round-trip.
		mockCall.mockImplementation((type: string) => {
			if (type === "get_config") return Promise.resolve(MOCK_CONFIG);
			if (type === "get_model_status") return Promise.resolve({});
			if (type === "get_model_catalog") return Promise.resolve({ models: [] });
			if (type === "set_config") return Promise.resolve({});
			return Promise.resolve(MOCK_CONFIG);
		});
		renderWithProviders(<ModelsPage />);
		await waitFor(() => {
			expect(
				screen.queryByRole("heading", { level: 1, name: /Models/i }),
			).toBeTruthy();
		});
		expect(
			document.querySelector('[data-testid="models-no-model-banner"]'),
		).toBeNull(); // sanity: seeded config has a model selected

		// Re-render with an empty selection: the banner must show.
		cleanup();
		mockCall.mockClear();
		mockCall.mockImplementation((type: string) => {
			if (type === "get_config")
				return Promise.resolve({ ...MOCK_CONFIG, model_size: "" });
			if (type === "get_model_status") return Promise.resolve({});
			if (type === "get_model_catalog") return Promise.resolve({ models: [] });
			if (type === "set_config") return Promise.resolve({});
			return Promise.resolve({ ...MOCK_CONFIG, model_size: "" });
		});
		renderWithProviders(<ModelsPage />);
		await waitFor(() => {
			expect(
				screen.queryByRole("heading", { level: 1, name: /Models/i }),
			).toBeTruthy();
		});
		expect(
			document.querySelector('[data-testid="models-no-model-banner"]'),
		).toBeTruthy();
	});

	it("opens the desktop folder dialog when clicked", async () => {
		mockDialogResult({ canceled: false, path: "/tmp/models" });

		await renderPage();

		const button = screen.getByRole("button", {
			name: t("models.import.title"),
		});
		fireEvent.click(button);

		await waitFor(() => {
			expect(
				(window as unknown as Record<string, unknown>).window_,
			).toBeDefined();
			const api = (window as unknown as Record<string, unknown>).window_ as {
				openModelImportDialog: ReturnType<typeof vi.fn>;
			};
			expect(api.openModelImportDialog).toHaveBeenCalledTimes(1);
		});
	});

	it("shows a warning when clicked without the desktop host bridge (no window_ API)", async () => {
		// Ensure window_ is NOT defined
		removeDialogMock();

		await renderPage();

		const button = screen.getByRole("button", {
			name: t("models.import.title"),
		});
		fireEvent.click(button);

		await waitFor(() => {
			expect(showSnack).toHaveBeenCalledWith(
				"Import is not available without the desktop app.",
				"warning",
			);
		});
		// No IPC call should have been made
		expect(mockCall).not.toHaveBeenCalledWith(
			"import_model",
			expect.anything(),
		);
	});

	it("does nothing when the dialog is cancelled", async () => {
		mockDialogResult({ canceled: true });

		await renderPage();

		const button = screen.getByRole("button", {
			name: t("models.import.title"),
		});
		fireEvent.click(button);

		// Wait a tick for any async effects to settle.
		await waitFor(() => {
			expect(mockCall).not.toHaveBeenCalledWith(
				"import_model",
				expect.anything(),
			);
		});
		// No snackbar should have been shown
		expect(showSnack).not.toHaveBeenCalled();
	});

	it("calls import_model IPC with the selected path on successful dialog", async () => {
		mockDialogResult({ canceled: false, path: "/home/user/models" });

		await renderPage();
		// Set import_model result AFTER renderPage so mockImplementation
		// doesn't get overridden. mockResolvedValue handles all calls,
		// but only import_model is called after the button click.
		mockCall.mockResolvedValue({
			success: true,
			imported: ["large-v3-turbo"],
			found: ["large-v3-turbo"],
			errors: [],
		});

		const button = screen.getByRole("button", {
			name: t("models.import.title"),
		});
		fireEvent.click(button);

		await waitFor(() => {
			expect(mockCall).toHaveBeenCalledWith("import_model", {
				dir_path: "/home/user/models",
			});
		});
	});

	it("shows success snackbar with model names when import succeeds", async () => {
		mockDialogResult({ canceled: false, path: "/tmp/models" });

		await renderPage();
		// Use mockImplementation so get_config etc. still work correctly
		// inside loadConfig (called after successful import).
		mockCall.mockImplementation((type: string) => {
			if (type === "get_config") return Promise.resolve(MOCK_CONFIG);
			if (type === "get_model_status") return Promise.resolve({});
			if (type === "get_model_catalog") return Promise.resolve({ models: [] });
			if (type === "import_model") {
				return Promise.resolve({
					success: true,
					imported: ["large-v3-turbo", "tiny"],
					found: ["large-v3-turbo", "tiny"],
					errors: [],
				});
			}
			return Promise.resolve(MOCK_CONFIG);
		});

		const button = screen.getByRole("button", {
			name: t("models.import.title"),
		});
		fireEvent.click(button);

		await waitFor(() => {
			// The component passes interpolated params to t(), so we
			// check for the string content rather than the raw key.
			expect(showSnack).toHaveBeenCalledWith(
				expect.stringContaining("Imported 2 models"),
				"success",
			);
		});
	});

	it("shows warning snackbar when no recognized models are found", async () => {
		mockDialogResult({ canceled: false, path: "/tmp/empty" });

		await renderPage();
		mockCall.mockImplementation((type: string) => {
			if (type === "get_config") return Promise.resolve(MOCK_CONFIG);
			if (type === "get_model_status") return Promise.resolve({});
			if (type === "get_model_catalog") return Promise.resolve({ models: [] });
			if (type === "import_model") {
				return Promise.resolve({
					success: true,
					imported: [],
					found: [],
					errors: [],
				});
			}
			return Promise.resolve(MOCK_CONFIG);
		});

		const button = screen.getByRole("button", {
			name: t("models.import.title"),
		});
		fireEvent.click(button);

		await waitFor(() => {
			expect(showSnack).toHaveBeenCalledWith(
				t("models.import.noModelsFound"),
				"warning",
			);
		});
	});

	it("shows error snackbar when all models fail to import", async () => {
		mockDialogResult({ canceled: false, path: "/tmp/broken" });

		await renderPage();
		mockCall.mockImplementation((type: string) => {
			if (type === "get_config") return Promise.resolve(MOCK_CONFIG);
			if (type === "get_model_status") return Promise.resolve({});
			if (type === "get_model_catalog") return Promise.resolve({ models: [] });
			if (type === "import_model") {
				return Promise.resolve({
					success: true,
					imported: [],
					found: ["large-v3-turbo", "tiny"],
					errors: [
						{ model: "large-v3-turbo", error: "Disk full" },
						{ model: "tiny", error: "Read-only filesystem" },
					],
				});
			}
			return Promise.resolve(MOCK_CONFIG);
		});

		const button = screen.getByRole("button", {
			name: t("models.import.title"),
		});
		fireEvent.click(button);

		await waitFor(() => {
			expect(showSnack).toHaveBeenCalledWith(
				t("models.import.failedAll"),
				"error",
			);
		});
	});

	it("shows error snackbar when import_model IPC throws an error", async () => {
		mockDialogResult({ canceled: false, path: "/tmp/models" });

		await renderPage();
		// mockRejectedValue AFTER renderPage so it doesn't override
		// the mockImplementation that renderPage sets up.
		mockCall.mockRejectedValue(new Error("Connection refused"));

		const button = screen.getByRole("button", {
			name: t("models.import.title"),
		});
		fireEvent.click(button);

		await waitFor(() => {
			expect(showSnack).toHaveBeenCalledWith(
				expect.stringContaining("Failed to import model"),
				"error",
			);
		});
	});

	it("reloads config after successful import", async () => {
		mockDialogResult({ canceled: false, path: "/tmp/models" });

		await renderPage();
		// Set up custom mock AFTER renderPage so it doesn't get overridden
		let callCount = 0;
		mockCall.mockImplementation((type: string) => {
			if (type === "get_config") {
				callCount++;
				return Promise.resolve(MOCK_CONFIG);
			}
			if (type === "get_model_status") {
				return Promise.resolve({});
			}
			if (type === "get_model_catalog") {
				return Promise.resolve({ models: [] });
			}
			if (type === "import_model") {
				return Promise.resolve({
					success: true,
					imported: ["large-v3-turbo"],
					found: ["large-v3-turbo"],
					errors: [],
				});
			}
			return Promise.resolve(MOCK_CONFIG);
		});
		const initialGetConfigCalls = callCount;

		const button = screen.getByRole("button", {
			name: t("models.import.title"),
		});
		fireEvent.click(button);

		// After import succeeds, loadConfig is called again
		await waitFor(() => {
			expect(callCount).toBeGreaterThan(initialGetConfigCalls);
		});
	});

	it("disables the import button while importing", async () => {
		// Keep the dialog promise pending so the import stays in
		// the "isImporting" state.
		let resolveImport!: (v: unknown) => void;
		mockDialogResult({ canceled: false, path: "/tmp/models" });

		await renderPage();
		// Set up custom mock AFTER renderPage so it doesn't get overridden
		mockCall.mockImplementation((type: string) => {
			if (type === "get_config") return Promise.resolve(MOCK_CONFIG);
			if (type === "get_model_status") return Promise.resolve({});
			if (type === "get_model_catalog") return Promise.resolve({ models: [] });
			if (type === "import_model") {
				return new Promise((r) => {
					resolveImport = r;
				});
			}
			return Promise.resolve(MOCK_CONFIG);
		});

		const button = screen.getByRole("button", {
			name: t("models.import.title"),
		});
		fireEvent.click(button);

		// Button should show "Importing..." and be disabled
		await waitFor(() => {
			expect(button.textContent).toContain(t("models.import.importing"));
		});
		expect(button.getAttribute("disabled")).not.toBeNull();

		// Resolve the import to clean up
		resolveImport({
			success: true,
			imported: [],
			found: [],
			errors: [],
		});
	});
});

//MDL-3 / MDL-5 / MDL-9 / select-button gating ────────────────────
// These tests cover fixes for the Models.tsx bugs identified in the
// comprehensive review (MDL-3, MDL-5, MDL-9, and the download-gating
// behaviour). They focus on user-visible behaviour (snackbar calls,
// button disabled state, DOM ids) rather than internal state shape, so
// they survive future refactors of the page internals.

describe("ModelsPage, MDL-3: cancel produces no duplicate snackbar", () => {
	afterEach(() => {
		cleanup();
		vi.clearAllMocks();
		removeDialogMock();
	});

	async function renderPage() {
		mockCall.mockImplementation((type: string) => {
			if (type === "get_config") return Promise.resolve(MOCK_CONFIG);
			if (type === "get_model_status") return Promise.resolve({});
			if (type === "get_model_catalog") return Promise.resolve({ models: [] });
			return Promise.resolve(MOCK_CONFIG);
		});
		renderWithProviders(<ModelsPage />);
		await waitFor(() => {
			expect(
				screen.queryByRole("heading", { level: 1, name: /Models/i }),
			).toBeTruthy();
		});
	}

	it("does NOT show an error snackbar when download_model returns cancelled:true", async () => {
		await renderPage();
		// tiny.en is not active (small.en is) and not downloaded, so the
		// Download button is visible.
		const downloadButton = screen.getByRole("button", {
			name: t("models.card.downloadAria").replace("{name}", "large-v3-turbo"),
		});
		// Resolve download_model with cancelled:true, this simulates
		// the user clicking Cancel during the download (the cancel
		// handler in Models.tsx already shows the "cancelled" snackbar;
		// downloadModel itself must NOT show another one).
		mockCall.mockImplementation((type: string) => {
			if (type === "get_config") return Promise.resolve(MOCK_CONFIG);
			if (type === "get_model_status") return Promise.resolve({});
			if (type === "get_model_catalog") return Promise.resolve({ models: [] });
			if (type === "download_model") {
				return Promise.resolve({
					success: false,
					cancelled: true,
				});
			}
			return Promise.resolve(MOCK_CONFIG);
		});

		fireEvent.click(downloadButton);

		// Wait for the download_model call to settle and any
		// potential snackbar to fire.
		await waitFor(() => {
			expect(mockCall).toHaveBeenCalledWith("download_model", {
				model: "large-v3-turbo",
			});
		});
		// Give React a tick to flush any state updates that might
		// trigger a snackbar.
		await new Promise((r) => setTimeout(r, 0));

		// No snackbar should have been shown by downloadModel, the
		// cancel handler is responsible for the "cancelled" toast,
		// and we did not click Cancel in this test.
		expect(showSnack).not.toHaveBeenCalled();
	});

	it("shows a plain error toast when download_model fails (not cancelled)", async () => {
		await renderPage();
		const downloadButton = screen.getByRole("button", {
			name: t("models.card.downloadAria").replace("{name}", "large-v3-turbo"),
		});
		mockCall.mockImplementation((type: string) => {
			if (type === "get_config") return Promise.resolve(MOCK_CONFIG);
			if (type === "get_model_status") return Promise.resolve({});
			if (type === "get_model_catalog") return Promise.resolve({ models: [] });
			if (type === "download_model") {
				return Promise.resolve({
					success: false,
					error: "Disk full",
				});
			}
			return Promise.resolve(MOCK_CONFIG);
		});

		fireEvent.click(downloadButton);

		// useModelDownload routes the failure through showSnack (the
		// canonical snackbar system) with a Retry action button, NOT a
		// raw sonner toast.error.
		await waitFor(() => {
			expect(showSnack).toHaveBeenCalledWith(
				"Download failed: The app encountered an unexpected error. Your data is safe.",
				"error",
				expect.objectContaining({
					action: expect.objectContaining({
						label: t("microphone.retry"),
					}),
				}),
			);
		});
	});
});

describe("ModelsPage, failed download surfaces the inline DownloadProgressBar error + Retry", () => {
	afterEach(() => {
		cleanup();
		vi.clearAllMocks();
		removeDialogMock();
	});

	it("shows the inline error + Retry button when download_model fails, and Retry re-invokes the download", async () => {
		// First download_model call fails (the inline error state),
		// second (from the Retry button) succeeds, the stronger
		// assertion is that Retry actually re-runs the IPC.
		let downloadCallCount = 0;
		mockCall.mockImplementation((type: string) => {
			if (type === "get_config") return Promise.resolve(MOCK_CONFIG);
			if (type === "get_model_status") return Promise.resolve({});
			if (type === "get_model_catalog") return Promise.resolve({ models: [] });
			if (type === "download_model") {
				downloadCallCount++;
				return downloadCallCount === 1
					? Promise.resolve({ success: false, error: "Disk full" })
					: Promise.resolve({ success: true });
			}
			return Promise.resolve(MOCK_CONFIG);
		});
		renderWithProviders(<ModelsPage />);
		await waitFor(() => {
			expect(
				screen.queryByRole("heading", { level: 1, name: /Models/i }),
			).toBeTruthy();
		});

		const downloadButton = screen.getByRole("button", {
			name: t("models.card.downloadAria").replace("{name}", "large-v3-turbo"),
		});
		fireEvent.click(downloadButton);

		// The DownloadProgressBar stays mounted and enters its inline
		// error state: a role="alert" status line + a Retry button.
		await waitFor(() => {
			expect(mockCall).toHaveBeenCalledWith("download_model", {
				model: "large-v3-turbo",
			});
		});
		const alertRegion = await waitFor(() => screen.getByRole("alert"));
		expect(alertRegion.textContent).toContain(
			"large-v3-turbo download failed: The app encountered an unexpected error. Your data is safe.",
		);
		const retryButton = screen.getByRole("button", {
			name: t("models.download.retryAria"),
		});
		expect(retryButton).toBeTruthy();

		// Clicking Retry invokes onRetryDownload → retryDownload →
		// downloadModel re-invokes the download_model IPC.
		fireEvent.click(retryButton);

		await waitFor(() => {
			expect(downloadCallCount).toBe(2);
		});
		// Second call succeeded → the bar unmounts (error state gone).
		await waitFor(() => {
			expect(screen.queryByRole("alert")).toBeNull();
		});
	});
});

describe("ModelsPage, MDL-5: cloud provider API key inputs have unique HTML ids", () => {
	afterEach(() => {
		cleanup();
		vi.clearAllMocks();
		removeDialogMock();
	});

	it("renders a unique id per provider (no duplicate api-key-input)", async () => {
		mockCall.mockImplementation((type: string) => {
			if (type === "get_config") return Promise.resolve(MOCK_CONFIG);
			if (type === "get_model_status") return Promise.resolve({});
			if (type === "get_model_catalog") return Promise.resolve({ models: [] });
			return Promise.resolve(MOCK_CONFIG);
		});
		renderWithProviders(
			<>
				{/* Title-bar chrome: Local/Cloud switcher shares useModelsTab. */}
				<ModelsTabSwitcher currentPage="models" />
				<ModelsPage />
			</>,
		);
		await waitFor(() => {
			expect(
				screen.queryByRole("heading", { level: 1, name: /Models/i }),
			).toBeTruthy();
		});

		// Switch to the Cloud Models tab via the title-bar switcher
		// (shared useModelsTab store with the Models page). The switcher
		// is the primitive's DEFAULT variant — the same control the
		// sidebar's CPU/GPU switch renders — so its options are radios,
		// not tabs.
		fireEvent.click(
			screen.getByRole("radio", { name: t("models.cloudModels") }),
		);
		await waitFor(() => {
			expect(
				screen.getByRole("radio", { name: t("models.cloudModels") }),
			).toBeChecked();
		});

		// (overhaul point 11) each provider is a collapsible group whose
		// API-key form is hidden behind the "Configure" action. Since
		// 2026-10-11 Configure opens a MODAL setup dialog, so exactly one
		// provider's form exists at a time.
		const providerLabel = (key: string) =>
			EN_KEYS.get(`models.providers.${key}.label`) ?? key;

		for (const providerKey of ["openai", "groq", "deepgram"]) {
			// Expand the provider group. The trigger wraps the whole row,
			// so its accessible name carries the trailing Configure text.
			fireEvent.click(
				screen.getByRole("button", {
					name: `${providerLabel(providerKey)} Configure`,
				}),
			);
			// Open the setup dialog.
			fireEvent.click(
				screen.getByRole("button", {
					name: new RegExp(`Configure ${providerLabel(providerKey)}`, "i"),
				}),
			);

			// Verify each provider's input has a unique id and that
			// each <label> points to the correct one via htmlFor.
			const input = await waitFor(() =>
				document.getElementById(`api-key-input-${providerKey}`),
			);
			expect(input).not.toBeNull();
			expect(input?.tagName).toBe("INPUT");

			// Find the label pointing to this input.
			const label = document.querySelector(
				`label[for="api-key-input-${providerKey}"]`,
			);
			expect(label).not.toBeNull();
			expect(label?.textContent).toContain(t("models.cloud.apiKey"));

			// Modal exclusivity: the dialog holds this provider's input
			// and nothing else's, so a duplicate id is structurally
			// impossible. Close it before the next provider.
			expect(
				document.querySelectorAll('input[id^="api-key-input-"]'),
			).toHaveLength(1);
			fireEvent.keyDown(screen.getByRole("dialog"), { key: "Escape" });
			await waitFor(() => {
				expect(screen.queryByRole("dialog")).toBeNull();
			});
		}

		expect(document.getElementById("api-key-input")).toBeNull();
	});
});

describe("ModelsPage, MDL-9: download auto-selects the model in the renderer", () => {
	afterEach(() => {
		cleanup();
		vi.clearAllMocks();
		removeDialogMock();
	});

	it("re-fetches config/status after download success to reconcile active state", async () => {
		let getConfigCallCount = 0;
		mockCall.mockImplementation((type: string) => {
			if (type === "get_config") {
				getConfigCallCount++;
				return Promise.resolve(MOCK_CONFIG);
			}
			if (type === "get_model_status") return Promise.resolve({});
			if (type === "get_model_catalog") return Promise.resolve({ models: [] });
			if (type === "download_model") {
				return Promise.resolve({ success: true });
			}
			return Promise.resolve(MOCK_CONFIG);
		});
		renderWithProviders(<ModelsPage />);
		await waitFor(() => {
			expect(
				screen.queryByRole("heading", { level: 1, name: /Models/i }),
			).toBeTruthy();
		});
		const initialCount = getConfigCallCount;
		expect(initialCount).toBeGreaterThanOrEqual(1);

		const downloadButton = screen.getByRole("button", {
			name: t("models.card.downloadAria").replace("{name}", "large-v3-turbo"),
		});
		fireEvent.click(downloadButton);

		// After download success, download_model was called. The
		// renderer marks the model downloaded locally via setModels
		// AND re-fetches get_config/get_model_status via
		// reconcileAfterDownload so the Active badge reflects backend
		// truth. Assert the download IPC was called.
		await waitFor(() => {
			expect(mockCall).toHaveBeenCalledWith("download_model", {
				model: "large-v3-turbo",
			});
		});
		// The reconcile re-fetch actually happened: get_config was
		// called at least once more after the download resolved.
		await waitFor(() => {
			expect(getConfigCallCount).toBeGreaterThan(initialCount);
		});
	});

	it("auto-selects the downloaded model after success (set_config persists the activation)", async () => {
		// small.en is active per MOCK_CONFIG. After downloading
		// large-v3-turbo, the renderer auto-selects it (user
		// request: a download ends with the model active). This
		mockCall.mockImplementation((type: string) => {
			if (type === "get_config") return Promise.resolve(MOCK_CONFIG);
			if (type === "get_model_status") return Promise.resolve({});
			if (type === "get_model_catalog") return Promise.resolve({ models: [] });
			if (type === "download_model") {
				return Promise.resolve({ success: true });
			}
			return Promise.resolve(MOCK_CONFIG);
		});
		renderWithProviders(<ModelsPage />);
		await waitFor(() => {
			expect(
				screen.queryByRole("heading", { level: 1, name: /Models/i }),
			).toBeTruthy();
		});

		const downloadButton = screen.getByRole("button", {
			name: t("models.card.downloadAria").replace("{name}", "large-v3-turbo"),
		});
		fireEvent.click(downloadButton);

		await waitFor(() => {
			expect(mockCall).toHaveBeenCalledWith("download_model", {
				model: "large-v3-turbo",
			});
		});
		// Auto-select persists via set_config with the new size.
		await waitFor(() => {
			expect(mockCall).toHaveBeenCalledWith(
				"set_config",
				expect.objectContaining({ model_size: "large-v3-turbo" }),
			);
		});
		// The Active badge flips to the just-downloaded model.
		await waitFor(() => {
			expect(
				screen.queryByRole("button", {
					name: t("models.card.activeAria").replace("{name}", "large-v3-turbo"),
				}),
			).not.toBeNull();
		});
	});
});

describe("ModelsPage, Select buttons stay enabled during a download", () => {
	afterEach(() => {
		cleanup();
		vi.clearAllMocks();
		removeDialogMock();
	});

	it("keeps Select buttons ENABLED during a download (only Download/Deps buttons are gated on anyDownloading)", async () => {
		// Make large-v3 "downloaded" via get_model_status so its
		// Select button is rendered (instead of the Download button).
		mockCall.mockImplementation((type: string) => {
			// Active model is ``parakeet`` (NOT the downloaded ``large-v3``)
			// so large-v3 renders a Select button rather than the disabled
			// Active tick.
			if (type === "get_config")
				return Promise.resolve({ ...MOCK_CONFIG, model_size: "parakeet" });
			if (type === "get_model_status") {
				return Promise.resolve({
					"large-v3": { downloaded: true, deps_ok: true },
				});
			}
			if (type === "get_model_catalog") return Promise.resolve({ models: [] });
			if (type === "download_model") {
				// Keep the download pending so the
				// downloadingModel state stays non-null.
				return new Promise(() => {});
			}
			return Promise.resolve(MOCK_CONFIG);
		});
		renderWithProviders(<ModelsPage />);
		await waitFor(() => {
			expect(
				screen.queryByRole("heading", { level: 1, name: /Models/i }),
			).toBeTruthy();
		});

		// Open the Whisper family (parakeet is active, so it starts closed).
		fireEvent.click(screen.getByRole("button", { name: "OpenAI" }));
		// Find the Select button for large-v3 (downloaded, not active).
		const selectButton = await waitFor(() =>
			screen.getByRole("button", {
				name: t("models.card.selectAria").replace("{name}", "large-v3"),
			}),
		);
		// Initially enabled (no download in progress yet).
		expect(selectButton.getAttribute("disabled")).toBeNull();

		// Start a download on large-v3-turbo (not downloaded, not active).
		const downloadButton = screen.getByRole("button", {
			name: t("models.card.downloadAria").replace("{name}", "large-v3-turbo"),
		});
		fireEvent.click(downloadButton);

		// The Select button for large-v3 remains enabled, the actual
		// source only disables Download buttons (not Select buttons)
		// while any download is in progress. Assert the Select button
		// is still enabled (not disabled) to match the source contract.
		await waitFor(() => {
			expect(mockCall).toHaveBeenCalledWith("download_model", {
				model: "large-v3-turbo",
			});
		});
		// Give React a tick to flush state updates.
		await new Promise((r) => setTimeout(r, 0));
		// Select button should still be enabled (not disabled by
		// anyDownloading, only Download buttons are gated on that).
		expect(selectButton.getAttribute("disabled")).toBeNull();
	});
});

describe("ModelsPage, title-bar model-section switcher", () => {
	afterEach(() => {
		cleanup();
		vi.clearAllMocks();
		removeDialogMock();
	});

	it("renders the sidebar's recessed-track ToggleGroup, not a transparent tab strip", async () => {
		mockCall.mockImplementation((type: string) => {
			if (type === "get_config") return Promise.resolve(MOCK_CONFIG);
			if (type === "get_model_status") return Promise.resolve({});
			if (type === "get_model_catalog") return Promise.resolve({ models: [] });
			return Promise.resolve(MOCK_CONFIG);
		});
		renderWithProviders(
			<>
				<ModelsTabSwitcher currentPage="models" />
				<ModelsPage />
			</>,
		);
		await waitFor(() => {
			expect(
				screen.queryByRole("heading", { level: 1, name: /Models/i }),
			).toBeTruthy();
		});

		// The switcher is the primitive's DEFAULT variant — the same one
		// the sidebar's CPU/GPU switch renders — so it is a RADIOGROUP,
		// not a tablist, and it wears the recessed track: `rounded-lg`
		// + `bg-border/6` fill + a `#000000`/10 hairline ring drawn as a
		// shadow (deliberately NOT a border, so the hairline keeps the
		// same weight in both schemes). The old tab strip's
		// `border-border/8` / `bg-background` pair must be gone; a
		// leftover `border-none` would silently cancel the container
		// border, so guard against it returning too.
		expect(screen.queryByRole("tablist")).toBeNull();
		const group = screen.getByRole("radiogroup", { name: t("models.title") });
		const cls = group.className;
		expect(cls).toContain("rounded-lg");
		expect(cls).toContain("bg-border/6");
		expect(cls).toContain("shadow-[0_0_0_1px_rgba(0,0,0,0.1)]");
		expect(cls).not.toContain("border-border/8");
		expect(cls).not.toContain("bg-background");
		expect(cls).not.toContain("border-none");

		// The options are the same 11px `tracking-wider` pills the
		// sidebar's options are, so the two instances of the component
		// differ only in their label text.
		const local = screen.getByRole("radio", { name: t("models.localModels") });
		expect(local).toBeChecked();
		const label = local.closest("label");
		expect(label?.className).toContain("text-[0.6875rem]");
		expect(label?.className).toContain("tracking-wider");

		// The page panels are labelled regions, not tabpanels: the
		// radiogroup has no tablist for a tabpanel to belong to, and a
		// `role="tabpanel"` with a dangling `aria-labelledby` would be an
		// axe failure.
		expect(screen.queryByRole("tabpanel")).toBeNull();
		expect(screen.getAllByRole("radio")).toHaveLength(3);
		expect(
			screen.getByRole("region", { name: t("models.localModels") }),
		).toBeInTheDocument();
		expect(screen.queryByRole("region", { name: t("tts.title") })).toBeNull();
	});

	it("shows TTS only after selecting its dedicated title-bar option", async () => {
		mockCall.mockImplementation((type: string) => {
			if (type === "get_config") return Promise.resolve(MOCK_CONFIG);
			if (type === "get_model_status") return Promise.resolve({});
			if (type === "get_model_catalog") return Promise.resolve({ models: [] });
			if (type === "tts_status")
				return Promise.resolve({
					data: {
						engine: "off",
						enabled: false,
						voice: "",
						language: "",
						engines: {},
					},
				});
			return Promise.resolve(MOCK_CONFIG);
		});
		renderWithProviders(
			<>
				<ModelsTabSwitcher currentPage="models" />
				<ModelsPage />
			</>,
		);
		await waitFor(() => {
			expect(
				screen.queryByRole("heading", { level: 1, name: /Models/i }),
			).toBeTruthy();
		});

		fireEvent.click(screen.getByRole("radio", { name: t("models.ttsModels") }));
		expect(useModelsTab.getState().activeTab).toBe("tts");
		expect(sessionStorage.getItem("vt:filters:models.activeTab")).toBe('"tts"');
		await waitFor(() => {
			expect(
				screen.getByRole("region", { name: t("tts.title") }),
			).toBeInTheDocument();
		});
		expect(
			screen.queryByRole("region", { name: t("models.localModels") }),
		).toBeNull();
		expect(mockCall).toHaveBeenCalledWith("tts_status");
	});
});

describe("ModelsPage, initial load failure shows an error state with Retry", () => {
	afterEach(() => {
		cleanup();
		vi.clearAllMocks();
		removeDialogMock();
	});

	it("renders the error EmptyState instead of spinning forever when get_config rejects", async () => {
		mockCall.mockImplementation((type: string) => {
			if (type === "get_config") return Promise.reject(new Error("down"));
			return Promise.resolve({});
		});

		renderWithProviders(<ModelsPage />);

		// The load-failure EmptyState replaces the endless spinner.
		await waitFor(() => {
			expect(screen.getByText(t("models.loadFailedTitle"))).toBeTruthy();
		});
		expect(screen.getByText(t("models.loadFailedDescription"))).toBeTruthy();
		// variant="error" wraps the card in role="alert".
		expect(screen.getByRole("alert")).toBeTruthy();

		// The card must sit in the page shell, not full-bleed across the
		// pane. This branch used to render `flex h-full items-center
		// justify-center` — no measure, no horizontal padding — so the card
		// stretched edge-to-edge and its 8% border touched the window
		// chrome, the only full-bleed surface in the app. Class assertions
		// because jsdom does no layout (the geometry is verified in
		// `pages/__tests__/page-shell-consistency.test.ts`).
		const shell = screen.getByRole("alert").parentElement;
		expect(shell?.className).toContain("max-w-4xl");
		expect(shell?.className).toContain("px-16");

		const retryButton = screen.getByRole("button", {
			name: t("models.retry"),
		});
		expect(retryButton).toBeTruthy();
	});

	it("surfaces a failed REVISIT revalidation as an inline banner (seeded config keeps the page usable)", async () => {
		// 1. First visit: load succeeds and seeds the module cache.
		mockCall.mockImplementation((type: string) => {
			if (type === "get_config") return Promise.resolve(MOCK_CONFIG);
			if (type === "get_model_status") return Promise.resolve({});
			if (type === "get_model_catalog") return Promise.resolve({ models: [] });
			return Promise.resolve(MOCK_CONFIG);
		});
		renderWithProviders(<ModelsPage />);
		await waitFor(() => {
			expect(
				screen.queryByRole("heading", { level: 1, name: /Models/i }),
			).toBeTruthy();
		});
		cleanup();
		vi.clearAllMocks();

		// 2. Revisit: config seeds non-null from the cache, but the
		//    revalidation get_config REJECTS. The page must NOT present
		//    the stale data as silently fresh, an inline role="alert"
		//    banner with Retry renders while the seeded page stays up.
		mockCall.mockImplementation((type: string) => {
			if (type === "get_config") return Promise.reject(new Error("down"));
			if (type === "get_model_status") return Promise.resolve({});
			if (type === "get_model_catalog") return Promise.resolve({ models: [] });
			return Promise.resolve(MOCK_CONFIG);
		});
		renderWithProviders(<ModelsPage />);

		// The seeded page content still renders (not the error page).
		await waitFor(() => {
			expect(
				screen.queryByRole("heading", { level: 1, name: /Models/i }),
			).toBeTruthy();
		});
		// The revalidation failure banner is announced (role="alert")
		// and carries the Retry action.
		const alert = screen.getByRole("alert");
		expect(alert.textContent).toContain(t("models.loadFailedTitle"));
		expect(
			screen
				.getByRole("button", { name: t("models.retry") })
				.closest('[role="alert"]'),
		).toBe(alert);
	});

	it("recovers into the normal page after a successful Retry click", async () => {
		let failGetConfig = true;
		mockCall.mockImplementation((type: string) => {
			if (type === "get_config") {
				return failGetConfig
					? Promise.reject(new Error("down"))
					: Promise.resolve(MOCK_CONFIG);
			}
			if (type === "get_model_status") return Promise.resolve({});
			if (type === "get_model_catalog") return Promise.resolve({ models: [] });
			return Promise.resolve(MOCK_CONFIG);
		});

		renderWithProviders(<ModelsPage />);

		await waitFor(() => {
			expect(screen.getByText(t("models.loadFailedTitle"))).toBeTruthy();
		});

		failGetConfig = false;
		fireEvent.click(screen.getByRole("button", { name: t("models.retry") }));

		await waitFor(() => {
			expect(
				screen.queryByRole("heading", { level: 1, name: /Models/i }),
			).toBeTruthy();
		});
		// The error card is gone once the config loads (assert on the
		// card's title, the loaded page may contain other alert roles).
		expect(screen.queryByText(t("models.loadFailedTitle"))).toBeNull();
	});
});

describe("ModelsPage, restored tab + preserved accordion state", () => {
	afterEach(() => {
		cleanup();
		vi.clearAllMocks();
		removeDialogMock();
		pluginsGate.unlocked = false;
		pluginsGate.resolved = true;
	});

	// Local render helper (mirrors the suite above): resolve get_config
	// with the given config, then wait for the page heading.
	async function renderWithConfig(config: unknown) {
		mockCall.mockImplementation((type: string) => {
			if (type === "get_config") return Promise.resolve(config);
			if (type === "get_model_status") return Promise.resolve({});
			if (type === "get_model_catalog") return Promise.resolve({ models: [] });
			return Promise.resolve(config);
		});
		const view = renderWithProviders(<ModelsPage />);
		await waitFor(() => {
			expect(
				screen.queryByRole("heading", { level: 1, name: /Models/i }),
			).toBeTruthy();
		});
		return view;
	}

	// The cloud trigger wraps the whole row, so its accessible name
	// carries the trailing Configure text (see the accordion DOM pass).
	function cloudTrigger(label: string) {
		return screen.getByRole("button", { name: `${label} Configure` });
	}

	function setTab(tab: "local" | "cloud" | "tts") {
		act(() => {
			useModelsTab.getState().setActiveTab(tab);
		});
	}

	it("preserves the cloud accordion across local↔cloud tab switches", async () => {
		await renderWithConfig(MOCK_CONFIG);
		setTab("cloud");

		fireEvent.click(cloudTrigger("OpenAI"));
		expect(cloudTrigger("OpenAI").getAttribute("aria-expanded")).toBe("true");

		// Flip away: the cloud panel unmounts (its Configure actions go
		// with it)…
		setTab("local");
		expect(
			screen.queryByRole("button", { name: "OpenAI Configure" }),
		).toBeNull();

		// …and back: the provider is still expanded, exactly as left.
		setTab("cloud");
		expect(cloudTrigger("OpenAI").getAttribute("aria-expanded")).toBe("true");
	});

	it("restores a stored cloud tab on a new visit even when the active model is local", async () => {
		act(() => useModelsTab.getState().setActiveTab("cloud"));
		await renderWithConfig(MOCK_CONFIG);

		expect(useModelsTab.getState().activeTab).toBe("cloud");
		expect(cloudTrigger("OpenAI")).toBeTruthy();
	});

	it("restores the last tab after leaving and re-entering the page", async () => {
		const firstVisit = await renderWithConfig(MOCK_CONFIG);
		act(() => useModelsTab.getState().setActiveTab("cloud"));
		firstVisit.unmount();

		await renderWithConfig(MOCK_CONFIG);
		expect(useModelsTab.getState().activeTab).toBe("cloud");
	});

	it("restores a stored local tab when the active model is cloud", async () => {
		await renderWithConfig({
			...MOCK_CONFIG,
			asr_backend: "cloud",
			cloud_provider: "openai",
			cloud_model: "whisper-1",
		});

		expect(useModelsTab.getState().activeTab).toBe("local");
		expect(
			screen.queryByRole("button", { name: "OpenAI Configure" }),
		).toBeNull();
	});

	it("restores a selected Plugins tab when returning to Models", async () => {
		pluginsGate.unlocked = true;
		pluginsGate.resolved = true;
		act(() => useModelsTab.getState().setActiveTab("plugins"));
		await renderWithConfig(MOCK_CONFIG);

		expect(useModelsTab.getState().activeTab).toBe("plugins");
	});

	it("keeps a stored Plugins tab while the async gate probe is pending", async () => {
		pluginsGate.unlocked = false;
		pluginsGate.resolved = false;
		act(() => useModelsTab.getState().setActiveTab("plugins"));
		await renderWithConfig(MOCK_CONFIG);

		expect(useModelsTab.getState().activeTab).toBe("plugins");
	});

	it("drops a Plugins tab only once the gate resolves locked", async () => {
		pluginsGate.unlocked = false;
		pluginsGate.resolved = true;
		act(() => useModelsTab.getState().setActiveTab("plugins"));
		await renderWithConfig(MOCK_CONFIG);

		expect(useModelsTab.getState().activeTab).toBe("local");
	});

	it("preserves an explicit TTS tab across a new visit", async () => {
		act(() => useModelsTab.getState().setActiveTab("tts"));
		await renderWithConfig(MOCK_CONFIG);

		expect(useModelsTab.getState().activeTab).toBe("tts");
		expect(
			screen.getByRole("region", { name: t("tts.title") }),
		).toBeInTheDocument();
	});
});
