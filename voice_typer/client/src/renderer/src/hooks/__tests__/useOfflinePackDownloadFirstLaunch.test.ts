import { act, renderHook } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const { usePythonEventMock } = vi.hoisted(() => ({
	usePythonEventMock: vi.fn(),
}));

vi.mock("@/hooks/usePython", () => ({
	usePythonEvent: usePythonEventMock,
}));

import { useOfflinePackDownload } from "@/hooks/useOfflinePackDownload";

function handler(name: string): (data?: Record<string, unknown>) => void {
	const call = usePythonEventMock.mock.calls.find((c) => c[0] === name);
	if (!call) throw new Error(`no subscription for ${name}`);
	return call[1] as (data?: Record<string, unknown>) => void;
}

beforeEach(() => usePythonEventMock.mockReset());

describe("useOfflinePackDownload first-launch telemetry", () => {
	it("captures live speed/ETA and clears both on ready", () => {
		const { result } = renderHook(() => useOfflinePackDownload());
		act(() => handler("offline_pack_download_started")());
		act(() =>
			handler("offline_pack_download_progress")({
				progress: 42,
				speed_bytes_per_sec: 12 * 1024 * 1024,
				eta_seconds: 78,
			}),
		);
		expect(result.current.speedBytesPerSec).toBe(12 * 1024 * 1024);
		expect(result.current.etaSeconds).toBe(78);
		act(() => handler("offline_pack_ready")());
		expect(result.current.speedBytesPerSec).toBeNull();
		expect(result.current.etaSeconds).toBeNull();
	});

	it("ignores negative or non-finite telemetry", () => {
		const { result } = renderHook(() => useOfflinePackDownload());
		act(() =>
			handler("offline_pack_download_progress")({
				speed_bytes_per_sec: -1,
				eta_seconds: Number.NaN,
			}),
		);
		expect(result.current.speedBytesPerSec).toBeNull();
		expect(result.current.etaSeconds).toBeNull();
	});

	it("records a normalized reason for failures and hash mismatches", () => {
		const { result } = renderHook(() => useOfflinePackDownload());
		act(() =>
			handler("offline_pack_download_failed")({
				reason: "disk_full",
				error: "raw path",
			}),
		);
		expect(result.current.failureReason).toBe("disk_full");
		act(() =>
			handler("offline_pack_download_failed")({ reason: "raw traceback" }),
		);
		expect(result.current.failureReason).toBeNull();

		act(() => handler("offline_pack_corrupt")());
		expect(result.current.failureReason).toBe("sha256_mismatch");
		act(() => handler("offline_pack_ready")());
		expect(result.current.failureReason).toBeNull();
	});
});
