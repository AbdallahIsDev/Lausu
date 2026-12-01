import { renderHook } from "@testing-library/react";
import { toast } from "sonner";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { usePackUpdateToast } from "@/hooks/usePackUpdateToast";

const registered = new Map<string, (data?: unknown) => unknown>();
const { callMock } = vi.hoisted(() => ({ callMock: vi.fn() }));
const mockT = vi.fn((key: string, vars?: Record<string, string>) =>
	vars ? `${key}:${JSON.stringify(vars)}` : key,
);

vi.mock("@/hooks/usePython", () => ({
	usePython: () => ({ call: callMock }),
	usePythonEvent: (type: string, handler: (data?: unknown) => unknown) => {
		registered.set(type, handler);
	},
}));
vi.mock("sonner", () => ({
	toast: {
		error: vi.fn(),
		warning: vi.fn(),
		info: vi.fn(),
		success: vi.fn(),
		dismiss: vi.fn(),
	},
}));

function fire(type: string, data?: unknown) {
	registered.get(type)?.(data);
}

beforeEach(() => {
	registered.clear();
	vi.clearAllMocks();
});

describe("usePackUpdateToast first-launch behaviour", () => {
	it("is completely silent while the first-launch pack downloads", () => {
		// Round 12i: the first-launch download is the NORMAL path. It used to
		// raise a sticky "Voice update" toast with percent, speed and ETA.
		renderHook(() => usePackUpdateToast(mockT, vi.fn()));
		fire("offline_pack_download_started");
		fire("offline_pack_download_progress", {
			progress: 60,
			speed_bytes_per_sec: 12 * 1024 * 1024,
			eta_seconds: 65,
		});
		fire("offline_pack_download_completed");
		fire("offline_pack_ready");

		expect(toast.info).not.toHaveBeenCalled();
		expect(toast.success).not.toHaveBeenCalled();
		expect(toast.warning).not.toHaveBeenCalled();
		expect(toast.error).not.toHaveBeenCalled();
	});

	it("stays silent when the pack is simply missing (no failure yet)", () => {
		renderHook(() => usePackUpdateToast(mockT, vi.fn()));
		fire("offline_pack_missing");
		expect(toast.info).not.toHaveBeenCalled();
	});

	it("maps hash mismatch and incompatibility to plain reason copy with Retry", () => {
		renderHook(() => usePackUpdateToast(mockT, vi.fn()));
		fire("offline_pack_download_failed", { reason: "sha256_mismatch" });
		expect(toast.error).toHaveBeenCalledWith(
			"pack.failReasonHashMismatch",
			expect.objectContaining({
				action: expect.objectContaining({ label: "pack.retry" }),
			}),
		);
		const opts = (toast.error as ReturnType<typeof vi.fn>).mock.calls[0]?.[1];
		const action = (opts as { action?: { onClick: () => void } } | undefined)
			?.action;
		expect(action).toBeDefined();
		action?.onClick();
		expect(callMock).toHaveBeenCalledWith("check_offline_pack_update", {});

		fire("offline_pack_download_failed", { reason: "incompatible_version" });
		expect(toast.error).toHaveBeenCalledWith(
			"pack.failReasonIncompatible",
			expect.anything(),
		);
	});

	it("shows a visible, actionable failure when the manifest cannot be fetched", () => {
		// The exact first-launch failure this round fixes: no manifest means
		// no local dictation, and the user must be told once, with Retry.
		renderHook(() => usePackUpdateToast(mockT, vi.fn()));
		fire("offline_pack_download_failed", { reason: "manifest_unavailable" });
		expect(toast.error).toHaveBeenCalledTimes(1);
		expect(toast.error).toHaveBeenCalledWith(
			"pack.failReasonManifestUnavailable",
			expect.anything(),
		);
	});
});
