import { renderHook } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
	pythonMock,
	resetStableMocks,
	sonnerMock,
	stableMocks,
} from "@/__tests__/helpers/stableMocks";
import {
	PACK_DETAILS_ROUTE,
	PACK_UPDATE_TOAST_ID,
	usePackUpdateToast,
} from "@/hooks/usePackUpdateToast";

const { mockCall, pythonEventHandlers } = stableMocks;
const mockT = vi.fn((key: string) => key);
const onViewDetails = vi.fn();

vi.mock("@/hooks/usePython", () =>
	pythonMock({ captureEvents: stableMocks.pythonEventHandlers }),
);
vi.mock("sonner", () => sonnerMock());

function fire(type: string, data?: unknown) {
	const handler = pythonEventHandlers[type];
	expect(handler, `no handler registered for ${type}`).toBeTruthy();
	handler?.(data);
}

beforeEach(() => {
	resetStableMocks();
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
			expect(pythonEventHandlers[type], `unexpected handler for ${type}`).toBe(
				undefined,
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
			expect(
				pythonEventHandlers[type],
				`missing handler for ${type}`,
			).toBeTruthy();
		}
	});

	it("shows nothing at all on the success path", () => {
		renderHook(() => usePackUpdateToast(mockT, onViewDetails));
		fire("offline_pack_ready");
		expect(stableMocks.toastInfo).not.toHaveBeenCalled();
		expect(stableMocks.toastSuccess).not.toHaveBeenCalled();
		expect(stableMocks.toastWarning).not.toHaveBeenCalled();
		expect(stableMocks.toastError).not.toHaveBeenCalled();
	});

	it("shows one error toast with Retry and Details when the download fails", () => {
		renderHook(() => usePackUpdateToast(mockT, onViewDetails));
		fire("offline_pack_download_failed", { reason: "manifest_unavailable" });

		expect(stableMocks.toastError).toHaveBeenCalledTimes(1);
		expect(stableMocks.toastError).toHaveBeenCalledWith(
			"pack.failReasonManifestUnavailable",
			expect.objectContaining({ id: PACK_UPDATE_TOAST_ID }),
		);
		const opts = (stableMocks.toastError as ReturnType<typeof vi.fn>).mock
			.calls[0]?.[1] as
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
		expect(stableMocks.toastError).toHaveBeenCalledWith(
			"pack.failReasonCancelled",
			expect.anything(),
		);
	});

	it("clears a previous failure toast and announces nothing on success", () => {
		renderHook(() => usePackUpdateToast(mockT, onViewDetails));
		fire("offline_pack_download_failed", { reason: "offline" });
		fire("offline_pack_ready");

		expect(stableMocks.toastDismiss).toHaveBeenCalledWith(PACK_UPDATE_TOAST_ID);
		expect(stableMocks.toastSuccess).not.toHaveBeenCalled();
	});

	it("shows a warning with Details when the installed pack is outdated", () => {
		renderHook(() => usePackUpdateToast(mockT, onViewDetails));
		fire("offline_pack_outdated", { version: "1.0.0", min_proto_version: 2 });

		expect(stableMocks.toastWarning).toHaveBeenCalledTimes(1);
		const opts = (stableMocks.toastWarning as ReturnType<typeof vi.fn>).mock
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

		expect(stableMocks.toastError).toHaveBeenCalledWith(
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
