// usePackUpdateToast, failure-only surface for the runtime pack.
//
// The runtime-pack updater runs silently in the background
// (`check_offline_pack_update` on launch + on reconnect). The owner's rule
// for this surface is "silent on the happy path, loud on failure":
//
//   - downloading / verifying / ready / missing  -> NOTHING is shown. Live
//     progress lives in Settings > Advanced > Offline engine pack, which
//     reads the same `useOfflinePackDownload` state.
//   - download failed / corrupt                  -> one error toast with a
//     Retry action and a Details link to the pack card.
//   - outdated (stale pack refused at launch)    -> one warning toast: local
//     dictation is genuinely broken until a fresh pack lands, so it is not
//     "progress" and must not be silent.
//   - worker crashed                             -> one error toast.
//
// `offline_pack_ready` still clears any failure toast, so a successful retry
// never leaves a red toast on screen.

import { usePython, usePythonEvent } from "@/hooks/usePython";
import type { TranslateFn } from "@/i18n/translate-types";
import type { Page } from "@/types/ipc/enums";
import { useSnackbar } from "./useSnackbar";

/** Sonner id: all pack-failure states replace this one toast. */
export const PACK_UPDATE_TOAST_ID = "pack-update";

/**
 * Page that owns the pack card. `OfflinePackSection` renders under
 * Settings → Advanced (`Settings.tsx` case `"settingsAdvanced"`), so a
 * failure toast that navigated to Privacy stranded the user on a page with
 * no pack controls (round 12i). Typed against the route union so a typo or a
 * route rename fails typecheck instead of silently opening nothing.
 */
export const PACK_DETAILS_ROUTE = "settingsAdvanced" satisfies Page;

export function usePackUpdateToast(
	t: TranslateFn,
	onViewDetails: () => void,
): void {
	const { showSnack, clearSnack } = useSnackbar();
	const { call } = usePython();

	const detailsAction = {
		label: t("pack.viewDetails"),
		onClick: onViewDetails,
	};
	const retryAction = {
		label: t("pack.retry"),
		onClick: () => void call("check_offline_pack_update", {}),
	};

	const fail = (message: string, withRetry = false): void => {
		clearSnack(PACK_UPDATE_TOAST_ID);
		showSnack(
			message,
			"error",
			withRetry
				? {
						id: PACK_UPDATE_TOAST_ID,
						action: retryAction,
						cancel: detailsAction,
					}
				: { id: PACK_UPDATE_TOAST_ID, cancel: detailsAction },
		);
	};

	// The backend publishes a normalized machine reason (`offline`,
	// `manifest_unavailable`, `disk_full`, ...) with the failure event.
	// Map the known reasons to plain localized text instead of dropping
	// them and showing the same generic failure for every cause.
	const FAILURE_REASON_KEYS: Record<string, string> = {
		offline: "pack.failReasonOffline",
		manifest_unavailable: "pack.failReasonManifestUnavailable",
		disk_full: "pack.failReasonDiskFull",
		fetch_failed: "pack.failReasonFetch",
		locked: "pack.failReasonLocked",
		sha256_mismatch: "pack.failReasonHashMismatch",
		incompatible_version: "pack.failReasonIncompatible",
		rate_limited: "pack.failReasonRateLimited",
		install_failed: "pack.failReasonInstall",
		cancelled: "pack.failReasonCancelled",
		internal_error: "pack.failReasonInternal",
	};

	usePythonEvent(
		"offline_pack_download_failed",
		(data?: Record<string, unknown>): (() => void) | undefined => {
			const reason = typeof data?.reason === "string" ? data.reason : "";
			const key = FAILURE_REASON_KEYS[reason] ?? "pack.updateFailed";
			fail(t(key), true);
			return undefined;
		},
	);

	usePythonEvent("offline_pack_corrupt", (): (() => void) | undefined => {
		fail(t("pack.failReasonHashMismatch"), true);
		return undefined;
	});

	usePythonEvent("offline_pack_outdated", (): (() => void) | undefined => {
		clearSnack(PACK_UPDATE_TOAST_ID);
		showSnack(t("pack.updateTitle"), "warning", {
			id: PACK_UPDATE_TOAST_ID,
			description: t("pack.outdatedDescription"),
			cancel: detailsAction,
		});
		return undefined;
	});

	// Terminal success: clear a previous failure toast, announce nothing.
	// The happy path is deliberately silent (owner rule, round 12i).
	usePythonEvent("offline_pack_ready", (): (() => void) | undefined => {
		clearSnack(PACK_UPDATE_TOAST_ID);
		return undefined;
	});

	usePythonEvent("worker_crashed", (): (() => void) | undefined => {
		fail(t("pack.packStateWorkerCrashed"));
		return undefined;
	});
}
