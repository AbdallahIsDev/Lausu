import { renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { MicrophoneDevice } from "@/types/config";

const { callMock, usePythonEventMock } = vi.hoisted(() => ({
	callMock: vi.fn(),
	usePythonEventMock: vi.fn(),
}));

vi.mock("@/hooks/usePython", () => ({
	usePython: () => ({ call: callMock }),
	usePythonEvent: usePythonEventMock,
}));

import {
	capturingDeviceName,
	capturingDiffersFromConfig,
	useCapturingMicrophone,
} from "../useCapturingMicrophone";

const MICS = [
	{ index: 0, id: "mic-a", name: "Blue Yeti X", host_api: "MME" },
	{
		index: 1,
		id: "mic-b",
		name: "Rode NT-USB",
		host_api: "MME",
		default: true,
	},
] as MicrophoneDevice[];

beforeEach(() => {
	callMock.mockReset();
	usePythonEventMock.mockReset();
});

describe("capturingDiffersFromConfig", () => {
	it("is false when idle (no capturing identity)", () => {
		expect(capturingDiffersFromConfig("mic-b", MICS, null)).toBe(false);
	});

	it("is false when the selection IS the capturing device", () => {
		expect(
			capturingDiffersFromConfig("mic-a", MICS, {
				id: "mic-a",
				label: "Blue Yeti X",
			}),
		).toBe(false);
	});

	it("is true when the selection changed mid-recording", () => {
		expect(
			capturingDiffersFromConfig("mic-b", MICS, {
				id: "mic-a",
				label: "Blue Yeti X",
			}),
		).toBe(true);
	});

	it("treats System Default as matching the default device", () => {
		expect(
			capturingDiffersFromConfig(null, MICS, {
				id: "mic-b",
				label: "Rode NT-USB",
			}),
		).toBe(false);
	});

	it("treats System Default as differing from a non-default device", () => {
		expect(
			capturingDiffersFromConfig(null, MICS, {
				id: "mic-a",
				label: "Blue Yeti X",
			}),
		).toBe(true);
	});

	it("falls back to label matching when the id is unknown", () => {
		expect(
			capturingDiffersFromConfig("mic-a", MICS, {
				id: null,
				label: "Blue Yeti X",
			}),
		).toBe(false);
		expect(
			capturingDiffersFromConfig("mic-b", MICS, {
				id: null,
				label: "Blue Yeti X",
			}),
		).toBe(true);
	});
});

describe("capturingDeviceName", () => {
	it("prefers the backend label", () => {
		expect(
			capturingDeviceName({ id: "mic-a", label: "Blue Yeti X" }, MICS),
		).toBe("Blue Yeti X");
	});

	it("resolves the name from the list when the label is missing", () => {
		expect(capturingDeviceName({ id: "mic-a", label: null }, MICS)).toBe(
			"Blue Yeti X",
		);
	});

	it("is null when idle", () => {
		expect(capturingDeviceName(null, MICS)).toBeNull();
	});
});

describe("useCapturingMicrophone", () => {
	it("reports the capturing device from get_status", async () => {
		callMock.mockResolvedValue({
			capturing_microphone_id: "mic-a",
			capturing_microphone_label: "Blue Yeti X",
		});
		const { result } = renderHook(() => useCapturingMicrophone());
		await waitFor(() =>
			expect(result.current).toEqual({ id: "mic-a", label: "Blue Yeti X" }),
		);
	});

	it("reports null when the backend says idle", async () => {
		callMock.mockResolvedValue({
			capturing_microphone_id: null,
			capturing_microphone_label: null,
		});
		const { result } = renderHook(() => useCapturingMicrophone());
		await waitFor(() => expect(callMock).toHaveBeenCalledWith("get_status"));
		expect(result.current).toBeNull();
	});
});
