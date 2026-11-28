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

describe("usePackUpdateToast first-launch copy", () => {
	it("shows speed and ETA when the backend reports them", () => {
		renderHook(() => usePackUpdateToast(mockT, vi.fn()));
		fire("offline_pack_download_progress", {
			progress: 60,
			speed_bytes_per_sec: 12 * 1024 * 1024,
			eta_seconds: 65,
		});
		const opts = (toast.info as ReturnType<typeof vi.fn>).mock.calls[0]?.[1];
		expect(opts?.description).toContain("pack.downloadingDetailed");
		expect(opts?.description).toContain("12.0 MB/s");
		expect(opts?.description).toContain("1m 05s");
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

	it("names what is needed instead of claiming preparation when no transfer exists", () => {
		renderHook(() => usePackUpdateToast(mockT, vi.fn()));
		fire("offline_pack_missing");
		const opts = (toast.info as ReturnType<typeof vi.fn>).mock.calls[0]?.[1];
		expect(opts?.description).toBe("pack.neededDescription");
	});
});
