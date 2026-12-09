/**
 * Tests for useConnection health-check wake grace (suspend/resume).
 *
 * Scenario: the machine sleeps with the app connected. Timers freeze,
 * the wall clock jumps by hours, and on wake the sidecar is still
 * respawning (the host stops it for suspend and restarts it on
 * resume). The first health probe after wake therefore fails — but
 * that is a wake in progress, not a dead backend. Before the fix the
 * probe burned its 2 quick retries in ~1s, flipped the store to
 * "disconnected" (the error screen), and the background reconnect
 * healed it seconds later: a visible error-screen flap on every wake.
 *
 * The fix detects the wake gap (one interval tick observing a wall
 * clock jump far past the tick period) and grants a bounded grace
 * window where failed probes keep retrying without flipping the
 * status. If the backend is still unreachable after the grace, the
 * normal strike counting resumes and "disconnected" still lands.
 *
 * Wall-clock control: `Date.now` is spied to a manual counter;
 * `advance()` moves both the counter and the fake timers together.
 * A suspend is simulated by jumping the counter WITHOUT advancing
 * timers (timers were frozen), then advancing one interval.
 */
import { act, cleanup, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

// Shared stable-mocks preamble (see helpers/stableMocks.tsx).
import {
	pythonMock,
	resetStableMocks,
	stableMocks,
} from "@/__tests__/helpers/stableMocks";

const { mockCall } = stableMocks;

vi.mock("@/hooks/usePython", () => pythonMock());

import { HEALTH_CHECK_INTERVAL_MS } from "@/hooks/connectionStatus";
import { useConnection } from "@/hooks/useConnection";
import { _resetNavigationForTest, useNavigation } from "@/hooks/useNavigation";
import { useAppStore } from "@/stores/appStore";

const lsStub: Record<string, string> = {};
const lsMock = {
	getItem: (k: string) => lsStub[k] ?? null,
	setItem: (k: string, v: string) => {
		lsStub[k] = v;
	},
	removeItem: (k: string) => {
		delete lsStub[k];
	},
	clear: () => {
		for (const k of Object.keys(lsStub)) delete lsStub[k];
	},
};
Object.defineProperty(window, "localStorage", {
	value: lsMock,
	configurable: true,
});

function Harness() {
	const { currentPage, navigate } = useNavigation();
	useConnection({
		call: (async (type: string, _data?: Record<string, unknown>) =>
			mockCall(type)) as unknown as <T = unknown>(
			type: string,
			data?: Record<string, unknown>,
		) => Promise<T>,
		currentPage,
		navigate,
	});
	return null;
}

function readStatus(): string {
	return useAppStore.getState().connectionStatus;
}

let nowMs = 0;
let backendDown = false;
let dateNowSpy: ReturnType<typeof vi.spyOn>;

async function advance(ms: number): Promise<void> {
	nowMs += ms;
	await act(async () => {
		await vi.advanceTimersByTimeAsync(ms);
	});
}

describe("useConnection, health-check wake grace", () => {
	beforeEach(() => {
		resetStableMocks();
		localStorage.clear();
		_resetNavigationForTest();
		vi.resetModules();
		useAppStore.getState().setConnectionStatus("connecting");
		useAppStore.getState().setLastError(null);

		vi.useFakeTimers({ shouldAdvanceTime: true });
		nowMs = 1_700_000_000_000;
		dateNowSpy = vi.spyOn(Date, "now").mockImplementation(() => nowMs);
		backendDown = false;
		mockCall.mockImplementation((type: string) => {
			if (backendDown && (type === "get_status" || type === "get_config")) {
				return Promise.reject(new Error("sidecar not connected"));
			}
			if (type === "get_config") return Promise.resolve({ model_size: "tiny" });
			if (type === "get_status")
				return Promise.resolve({ status: "idle", message: "" });
			if (type === "onboarding_is_first_run")
				return Promise.resolve({ is_first_run: false });
			return Promise.resolve({});
		});
	});

	afterEach(() => {
		cleanup();
		dateNowSpy.mockRestore();
		if (vi.isFakeTimers()) {
			vi.useRealTimers();
		}
	});

	it("does not flip to disconnected right after a wake gap", async () => {
		render(<Harness />);
		await act(async () => {});
		await advance(1_000);
		expect(readStatus()).toBe("connected");

		// One healthy health tick.
		await advance(HEALTH_CHECK_INTERVAL_MS);
		expect(readStatus()).toBe("connected");

		// Suspend: timers freeze, the wall clock jumps, and the backend
		// stops with the machine.
		backendDown = true;
		nowMs += 600_000;
		// First tick after wake: the probe fails (backend respawning).
		await advance(HEALTH_CHECK_INTERVAL_MS);
		// 30s of failing retries later we are still inside the wake
		// grace: the status must not have flapped to the error screen.
		await advance(30_000);
		expect(readStatus()).toBe("connected");
	});

	it("startup probe resets its budget when the machine slept between attempts", async () => {
		// Backend never came up; the mount probe is inside its retry
		// loop when the machine sleeps. Pre-fix, the wall-clock jump
		// burns the 60s startup grace instantly and the spent retry
		// budget flips straight to "disconnected" on the first
		// post-wake failure.
		backendDown = true;
		render(<Harness />);
		await act(async () => {});
		await advance(6_000);
		expect(readStatus()).not.toBe("disconnected");

		nowMs += 600_000; // slept during the retry pause
		await advance(2_000); // next attempt fires and fails
		// Six more attempts at 2s spacing: past the OLD 5-attempt
		// budget (pre-fix this already flipped to "disconnected"),
		// inside the reset grace budget.
		await advance(12_000);
		expect(readStatus()).not.toBe("disconnected");
	});

	it("still declares disconnected after the wake grace expires with the backend down", async () => {
		render(<Harness />);
		await act(async () => {});
		await advance(1_000);
		expect(readStatus()).toBe("connected");

		backendDown = true;
		nowMs += 600_000;
		await advance(HEALTH_CHECK_INTERVAL_MS);
		// Past the 60s wake grace (HEALTH_CHECK_WAKE_GRACE_MS) plus the
		// normal strike retries: a genuinely dead backend still lands
		// on "disconnected".
		await advance(90_000);
		expect(readStatus()).toBe("disconnected");
	});
});
