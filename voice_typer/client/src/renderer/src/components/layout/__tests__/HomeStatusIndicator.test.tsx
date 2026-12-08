import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
	pythonMock,
	resetStableMocks,
	stableMocks,
} from "@/__tests__/helpers/stableMocks";

const { mockCall } = stableMocks;

vi.mock("@/hooks/usePython", () =>
	pythonMock({ captureEvents: stableMocks.pythonEventHandlers }),
);

import { HomeStatusIndicator } from "@/components/layout/HomeStatusIndicator";
import { useAppStore } from "@/stores/appStore";

function setStore(
	recordingState: "idle" | "recording",
	config: Record<string, unknown> | null = { model_size: "tiny" },
) {
	useAppStore.setState({
		recordingState,
		lastError: null,
		config: config as never,
	});
}

describe("HomeStatusIndicator (title-bar center, Home page)", () => {
	beforeEach(() => {
		resetStableMocks();
		mockCall.mockImplementation(() => new Promise(() => {}));
		setStore("idle");
	});

	afterEach(() => {
		cleanup();
		setStore("idle", null);
	});

	it("seeds the timer from get_status on mount mid-recording (reload survival)", async () => {
		const startedSec = (Date.now() - 125_400) / 1000;
		mockCall.mockImplementation((cmd: string) =>
			cmd === "get_status"
				? Promise.resolve({ recording_started_at: startedSec })
				: new Promise(() => {}),
		);
		setStore("recording");

		render(<HomeStatusIndicator currentPage="home" />);

		expect(await screen.findByText("02:05")).toBeTruthy();
		expect(screen.getByText("RECORDING")).toBeTruthy();
		expect(mockCall).toHaveBeenCalledWith("get_status");
	});

	it("remount with the same backend anchor shows the same elapsed, not 00:00", async () => {
		const startedSec = (Date.now() - 125_400) / 1000;
		mockCall.mockImplementation((cmd: string) =>
			cmd === "get_status"
				? Promise.resolve({ recording_started_at: startedSec })
				: new Promise(() => {}),
		);
		setStore("recording");

		const first = render(<HomeStatusIndicator currentPage="home" />);
		expect(await screen.findByText("02:05")).toBeTruthy();

		first.unmount();
		render(<HomeStatusIndicator currentPage="home" />);
		expect(await screen.findByText("02:05")).toBeTruthy();
		expect(screen.queryByText("00:00")).toBeNull();
	});

	it("renders nothing on other pages (their center controls keep the slot)", async () => {
		mockCall.mockImplementation((cmd: string) =>
			cmd === "get_status"
				? Promise.resolve({
						recording_started_at: (Date.now() - 125_400) / 1000,
					})
				: new Promise(() => {}),
		);
		setStore("recording");

		render(<HomeStatusIndicator currentPage="history" />);

		expect(screen.queryByTestId("home-title-status")).toBeNull();
		expect(screen.queryByLabelText(/Recording duration:/i)).toBeNull();
	});

	it("shows the READY pill without a timer while idle", () => {
		setStore("idle");
		render(<HomeStatusIndicator currentPage="home" />);
		expect(screen.getByText("READY")).toBeTruthy();
		expect(screen.queryByLabelText(/Recording duration:/i)).toBeNull();
	});

	it("accepts the anchor from a status_change push payload", async () => {
		setStore("recording");
		render(<HomeStatusIndicator currentPage="home" />);

		const handler = stableMocks.pythonEventHandlers.status_change;
		expect(handler).toBeTypeOf("function");
		await act(async () => {
			handler?.({
				status: "recording",
				message: "",
				recording_started_at: (Date.now() - 65_400) / 1000,
			});
		});

		expect(screen.getByText("01:05")).toBeTruthy();
	});

	it("clears the timer when recording stops", async () => {
		const startedSec = (Date.now() - 65_400) / 1000;
		mockCall.mockImplementation((cmd: string) =>
			cmd === "get_status"
				? Promise.resolve({ recording_started_at: startedSec })
				: new Promise(() => {}),
		);
		setStore("recording");
		render(<HomeStatusIndicator currentPage="home" />);
		expect(await screen.findByText("01:05")).toBeTruthy();

		await act(async () => {
			useAppStore.setState({ recordingState: "idle" });
		});
		expect(screen.queryByLabelText(/Recording duration:/i)).toBeNull();
		expect(screen.getByText("READY")).toBeTruthy();
	});
});
