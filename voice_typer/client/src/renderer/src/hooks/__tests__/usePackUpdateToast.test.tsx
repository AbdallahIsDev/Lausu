import { renderHook } from "@testing-library/react";
import { toast } from "sonner";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
	PACK_DETAILS_ROUTE,
	PACK_UPDATE_TOAST_ID,
	usePackUpdateToast,
} from "@/hooks/usePackUpdateToast";

// Capture the handlers usePythonEvent registers so we can fire them.
const registered = new Map<string, (data?: unknown) => unknown>();
const mockT = vi.fn((key: string) => key);
const onViewDetails = vi.fn();
const { mockCall } = vi.hoisted(() => ({ mockCall: vi.fn() }));

vi.mock("@/hooks/usePython", () => ({
	usePython: () => ({ call: mockCall }),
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
	const handler = registered.get(type);
	expect(handler, `no handler registered for ${type}`).toBeTruthy();
	handler?.(data);
}

beforeEach(() => {
	registered.clear();
	vi.clearAllMocks();
});

describe("usePackUpdateToast", () => {
	it("never registers a surface for the happy-path download lifecycle", () => {
		// Owner rule (round 12i): success is silent. Progress lives in
		// Settings > Advanced > Offline engine pack, not in a toast.
		renderHook(() => usePackUpdateToast(mockT, onViewDetails));
		for (const type of [
			"offline_pack_download_started",
			"offline_pack_download_progress",
			"offline_pack_download_completed",
			"offline_pack_missing",
			"offline_pack_verified",
			"worker_started",
			"worker_unloaded",
		]) {
			expect(registered.has(type), `unexpected handler for ${type}`).toBe(
				false,
			);
		}
	});

	it("registers only the failure and terminal surfaces", () => {
		renderHook(() => usePackUpdateToast(mockT, onViewDetails));
		for (const type of [
			"offline_pack_download_failed",
			"offline_pack_corrupt",
			"offline_pack_outdated",
			"offline_pack_ready",
			"worker_crashed",
		]) {
			expect(registered.has(type), `missing handler for ${type}`).toBe(true);
		}
	});

	it("shows nothing at all on the success path", () => {
		renderHook(() => usePackUpdateToast(mockT, onViewDetails));
		fire("offline_pack_ready");
		expect(toast.info).not.toHaveBeenCalled();
		expect(toast.success).not.toHaveBeenCalled();
		expect(toast.warning).not.toHaveBeenCalled();
		expect(toast.error).not.toHaveBeenCalled();
	});

	it("shows one error toast with Retry and Details when the download fails", () => {
		renderHook(() => usePackUpdateToast(mockT, onViewDetails));
		fire("offline_pack_download_failed", { reason: "manifest_unavailable" });

		expect(toast.error).toHaveBeenCalledTimes(1);
		expect(toast.error).toHaveBeenCalledWith(
			"pack.failReasonManifestUnavailable",
			expect.objectContaining({ id: PACK_UPDATE_TOAST_ID }),
		);
		const opts = (toast.error as ReturnType<typeof vi.fn>).mock.calls[0]?.[1] as
			| {
					action?: { label: string; onClick: () => void };
					cancel?: { label: string; onClick: () => void };
			  }
			| undefined;
		expect(opts?.action?.label).toBe("pack.retry");
		expect(opts?.cancel?.label).toBe("pack.viewDetails");
		opts?.action?.onClick();
		expect(mockCall).toHaveBeenCalledWith("check_offline_pack_update", {});
	});

	it("maps a cancellation to its specific localized failure copy", () => {
		renderHook(() => usePackUpdateToast(mockT, onViewDetails));
		fire("offline_pack_download_failed", { reason: "cancelled" });
		expect(toast.error).toHaveBeenCalledWith(
			"pack.failReasonCancelled",
			expect.anything(),
		);
	});

	it("clears a previous failure toast and announces nothing on success", () => {
		renderHook(() => usePackUpdateToast(mockT, onViewDetails));
		fire("offline_pack_download_failed", { reason: "offline" });
		fire("offline_pack_ready");

		expect(toast.dismiss).toHaveBeenCalledWith(PACK_UPDATE_TOAST_ID);
		expect(toast.success).not.toHaveBeenCalled();
	});

	it("shows a warning with Details when the installed pack is outdated", () => {
		renderHook(() => usePackUpdateToast(mockT, onViewDetails));
		fire("offline_pack_outdated", { version: "1.0.0", min_proto_version: 2 });

		expect(toast.warning).toHaveBeenCalledTimes(1);
		const opts = (toast.warning as ReturnType<typeof vi.fn>).mock
			.calls[0]?.[1] as
			| { cancel?: { label: string; onClick: () => void } }
			| undefined;
		expect(opts?.cancel?.label).toBe("pack.viewDetails");
		opts?.cancel?.onClick();
		expect(onViewDetails).toHaveBeenCalledTimes(1);
	});

	it("shows an error when the worker crashes", () => {
		renderHook(() => usePackUpdateToast(mockT, onViewDetails));
		fire("worker_crashed");

		expect(toast.error).toHaveBeenCalledWith(
			"pack.packStateWorkerCrashed",
			expect.objectContaining({ id: PACK_UPDATE_TOAST_ID }),
		);
	});

	it("points Details at the page that actually owns the pack card", () => {
		// The pack card renders under Settings > Advanced (Settings.tsx case
		// "settingsAdvanced"). "settingsPrivacy" opened a page with no pack
		// controls at all.
		expect(PACK_DETAILS_ROUTE).toBe("settingsAdvanced");
	});
});
