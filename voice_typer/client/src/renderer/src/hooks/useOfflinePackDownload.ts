// useOfflinePackDownload, offline-pack readiness hook.
// The slim-core sidecar downloads + verifies + launches the pack worker
// automatically on first launch (no consent gate: C-DATA-1 category 4).
// This hook owns the lifecycle state; the Settings card and the App-level
// toast read the SAME state, so neither can drift from the other.
// Progress payloads carry live bytes/sec + ETA; those are exposed for the
// toast, never drawn as a second progress bar (C-UI-12).
// ── Subscribed push events (§7.4 + PK-1, 12 pack/worker events) ─────
// The hook subscribes to the 12 pack/worker lifecycle push events.
// The other 2 events in §7.4 (`transcribe_offline` request and
// `transcribe_offline_result` push) are per-transcription events, not
// pack-lifecycle events, so they don't belong here.
//   1.  `offline_pack_download_started`  , download kicked off (after consent)
//   2.  `offline_pack_download_progress` , byte counter + percent (banner shows X%)
//   3.  `offline_pack_download_completed`, bytes landed; verify step begins
//   4.  `offline_pack_download_failed`   , network/disk/proxy failure
//   5.  `offline_pack_verified`          , checksum verified; worker can start
//   6.  `offline_pack_missing`           , existence check found nothing (§8.10)
//   7.  `offline_pack_corrupt`           , checksum mismatch (§8.2)
//   8.  `offline_pack_ready`             , worker started + prewarmed (terminal)
//   9.  `worker_started`         , worker process up (not yet prewarmed)
//   10. `worker_crashed`         , worker exited unexpectedly
//   11. `worker_unloaded`        , slim-core asked worker to unload (RAM)
//   12. `offline_pack_outdated`  , stale pack refused at launch (PK-1)
// NOTE on type-safety: the 12 event names ARE in the
// `PythonPushEvent` union in `types/ipc/push_events.ts` AND in the
// runtime `KNOWN_EVENT_TYPES` mirror that backs the dev-time typo
// warning (`lib/python-bridge/known-event-types.ts`, re-exported via
// `@/hooks/usePython`), so every `usePythonEvent` call below hits the
// FIRST overload (the typed one, no "unknown event" console.warn).
// The handlers keep their explicit
// `(data?: Record<string, unknown>)` params, every per-event `data`
// shape in the union is an object literal, and function-param
// contravariance makes a wider-accepting handler assignable to the
// narrowed overload. The runtime behaviour is the same either way —
// `usePythonEvent`'s dispatcher fans out by `event.type` regardless
// of union membership.
// ── Transport-agnostic ───────────────────────────────────────────────
// The hook only depends on `usePythonEvent`, which goes through the
// module-level dispatcher that subscribes to `window.python.onEvent`.
// The `window.python` namespace is installed by EITHER:
//   - the predecessor preload script (`src/preload/index.ts`), OR
//   - the Tauri bridge auto-installer (`lib/tauri-bridge/install.ts`)
// at module-load time. `usePythonEvent`'s `useBridgeReady` hook polls
// `window.python` presence and re-subscribes when the bridge comes
// online late (Tauri timing edge), so this hook works identically
// under both runtimes. We do NOT touch Tauri or predecessor APIs
// directly, see the contract documented at the top of
// `hooks/usePython.ts`.
// ── State machine ────────────────────────────────────────────────────
// `status` is the lifecycle stage of the pack+worker. `isReady` is
// `true` ONLY when `status === "ready"` (pack verified + worker
// started + prewarmed, the `offline_pack_ready` event). Every other state
// means offline transcription will either queue, fail, or degrade.
// Transitions (event → new status):
//   offline_pack_download_started  → "downloading" (progress 0)
//   offline_pack_download_progress → "downloading" + progress %
//   offline_pack_download_completed → "verifying" (progress cleared)
//   offline_pack_download_failed   → "failed"   (records `error`)
//   offline_pack_verified          → "worker-starting" (if not already "ready")
//   offline_pack_missing           → "missing"
//   offline_pack_corrupt           → "corrupt"  (records `error`)
//   offline_pack_ready             → "ready"    (clears `error` + `outdatedInfo`)
//   offline_pack_outdated            → "outdated" (stashes `outdatedInfo`)
//   worker_started         → "worker-starting" (if not already "ready")
//   worker_crashed         → "worker-crashed" (records `error`)
//   worker_unloaded        → "worker-unloaded" (only from "ready";
//                            otherwise leave the existing status —
//                            `worker_unloaded` only fires when the
//                            slim core actively asks a RUNNING worker
//                            to unload, which can only happen after
//                            `offline_pack_ready`.)
// `error` is cleared on every successful transition (`offline_pack_ready`).
// Failure events overwrite `error` with the message from the event
// payload (`data.error` / `data.reason`) if present, otherwise leave
// the existing error in place (a transient progress event shouldn't
// wipe a recorded failure message).

import { useCallback, useState } from "react";
import { usePythonEvent } from "@/hooks/usePython";

// ── Types ─────────────────────────────────────────────────────────────

export type OfflinePackStatus =
	| "idle" // initial, no events received yet
	| "downloading" // offline_pack_download_started / offline_pack_download_progress
	| "verifying" // offline_pack_download_completed → about to verify
	| "ready" // offline_pack_ready (worker started + prewarmed)
	| "failed" // offline_pack_download_failed
	| "missing" // offline_pack_missing (deleted by AV/cleaner, §8.10)
	| "corrupt" // offline_pack_corrupt (checksum mismatch, §8.2)
	| "outdated" // offline_pack_outdated (stale pack refused at launch, PK-1)
	| "worker-starting" // worker_started but offline_pack_ready hasn't fired
	| "worker-crashed" // worker_crashed
	| "worker-unloaded"; // worker_unloaded (slim-core low-RAM unload)

/** Stashed PK-1 stale-pack signal (`offline_pack_outdated` payload). */
export interface OfflinePackOutdatedInfo {
	version: string;
	min_proto_version: number;
}

export interface UseOfflinePackDownloadResult {
	/** Current lifecycle stage. See the state-machine comment above. */
	status: OfflinePackStatus;
	/** Latest error message from a failure / crash / corruption event.
	 *  Cleared on `offline_pack_ready`. `null` when no error has been recorded
	 *  (or when the latest event was a success). */
	error: string | null;
	/** `true` ONLY when `status === "ready"`. The Settings pack card
	 *  reads this for its status row; transient states surface via
	 *  the App-level pack toast (usePackUpdateToast). */
	isReady: boolean;
	/** Live download percent 0-100, non-null ONLY while
	 *  `status === "downloading"`. Consumers show
	 *  "downloading voice pack X%" from it; every other event clears it
	 *  so a stale percent never poses as live progress. */
	progress: number | null;
	/** Stale-pack versions from the latest `offline_pack_outdated` event.
	 *  Cleared on a fresh download / verify / ready (mirroring the
	 *  backend `clear_on_download_started` / `clear_on_verified` resets).
	 *  `null` until the first outdated event. */
	outdatedInfo: OfflinePackOutdatedInfo | null;
	/** Live transfer speed in bytes/sec; `null` until the backend reports it. */
	speedBytesPerSec: number | null;
	/** Estimated seconds left; `null` when the backend cannot estimate. */
	etaSeconds: number | null;
	/** Normalized machine reason of the last failure (`offline`,
	 *  `sha256_mismatch`, `disk_full`, `manifest_unavailable`,
	 *  `incompatible_version`, ...) or `null`. The renderer maps this to
	 *  localized copy; raw exception text never reaches the UI. */
	failureReason: string | null;
}

// ── Helpers ───────────────────────────────────────────────────────────

/** Extracts the first string value found at any of the given keys in
 *  the event payload. Different emitters use different field names
 *  (`error` vs `reason` vs `message`); this picks the first one present
 *  so failure surfaces don't drop the message based on a naming
 *  convention mismatch. */
function pickString(
	data: Record<string, unknown> | undefined,
	keys: string[],
): string | null {
	if (!data) return null;
	for (const key of keys) {
		const value = data[key];
		if (typeof value === "string" && value.length > 0) return value;
	}
	return null;
}

/** First finite number at any key, clamped 0-100 (payloads use
 *  `progress` live but older tests use `percent`). */
function pickNumber(
	data: Record<string, unknown> | undefined,
	keys: string[],
): number | null {
	if (!data) return null;
	for (const key of keys) {
		const value = data[key];
		if (typeof value === "number" && Number.isFinite(value)) {
			return Math.max(0, Math.min(100, Math.round(value)));
		}
	}
	return null;
}

/** First finite, non-negative number at any key (speed/ETA are not %). */
function pickFiniteNumber(
	data: Record<string, unknown> | undefined,
	keys: string[],
): number | null {
	if (!data) return null;
	for (const key of keys) {
		const value = data[key];
		if (typeof value === "number" && Number.isFinite(value) && value >= 0) {
			return value;
		}
	}
	return null;
}

const FAILURE_REASONS: ReadonlySet<string> = new Set([
	"offline",
	"fetch_failed",
	"manifest_unavailable",
	"rate_limited",
	"disk_full",
	"locked",
	"sha256_mismatch",
	"incompatible_version",
	"install_failed",
	"io_error",
	"internal_error",
]);

// ── Hook ──────────────────────────────────────────────────────────────

export function useOfflinePackDownload(): UseOfflinePackDownloadResult {
	const [status, setStatus] = useState<OfflinePackStatus>("idle");
	const [error, setError] = useState<string | null>(null);
	const [progress, setProgress] = useState<number | null>(null);
	const [outdatedInfo, setOutdatedInfo] =
		useState<OfflinePackOutdatedInfo | null>(null);
	const [speedBytesPerSec, setSpeedBytesPerSec] = useState<number | null>(null);
	const [etaSeconds, setEtaSeconds] = useState<number | null>(null);
	const [failureReason, setFailureReason] = useState<string | null>(null);

	// ── offline_pack_download_started → "downloading" ─────────────────────────
	usePythonEvent(
		"offline_pack_download_started",
		useCallback((): (() => void) | undefined => {
			setStatus("downloading");
			setError(null);
			setProgress(0);
			setOutdatedInfo(null);
			setSpeedBytesPerSec(null);
			setEtaSeconds(null);
			setFailureReason(null);
			return undefined;
		}, []),
	);

	// ── offline_pack_download_progress → "downloading" + percent ────────
	// Point-of-use honest progress (slice C): the banner shows
	// "downloading voice pack X%" from this while downloading.
	usePythonEvent(
		"offline_pack_download_progress",
		useCallback((data?: Record<string, unknown>): (() => void) | undefined => {
			setStatus((prev) => (prev === "downloading" ? prev : "downloading"));
			const pct = pickNumber(data, [
				"progress",
				"percent",
				"download_progress",
			]);
			if (pct !== null) setProgress(pct);
			const speed = pickFiniteNumber(data, ["speed_bytes_per_sec", "speed"]);
			if (speed !== null) setSpeedBytesPerSec(speed);
			const eta = pickFiniteNumber(data, ["eta_seconds", "eta"]);
			if (eta !== null) setEtaSeconds(eta);
			return undefined;
		}, []),
	);

	// ── offline_pack_download_completed → "verifying" ────────────────────────
	usePythonEvent(
		"offline_pack_download_completed",
		useCallback((): (() => void) | undefined => {
			setStatus("verifying");
			setProgress(null);
			return undefined;
		}, []),
	);

	// ── offline_pack_download_failed → "failed" (record error) ───────────────
	usePythonEvent(
		"offline_pack_download_failed",
		useCallback((data?: Record<string, unknown>): (() => void) | undefined => {
			setStatus("failed");
			setProgress(null);
			const msg = pickString(data, ["error", "message", "reason"]);
			if (msg !== null) setError(msg);
			const reason = pickString(data, ["reason"]) ?? msg;
			setFailureReason(
				reason !== null && FAILURE_REASONS.has(reason) ? reason : null,
			);
			return undefined;
		}, []),
	);

	// ── offline_pack_verified → "worker-starting" (pack OK, worker not yet up)
	// `offline_pack_ready` is the terminal event; `offline_pack_verified` is an
	// intermediate "checksum OK, worker about to start" signal. We
	// transition to "worker-starting" unless we're already at "ready"
	// (a late `offline_pack_verified` after `offline_pack_ready` shouldn't downgrade).
	usePythonEvent(
		"offline_pack_verified",
		useCallback((): (() => void) | undefined => {
			setStatus((prev) => (prev === "ready" ? prev : "worker-starting"));
			setProgress(null);
			setOutdatedInfo(null);
			setFailureReason(null);
			return undefined;
		}, []),
	);

	// ── offline_pack_missing → "missing" (§8.10, deleted by cleaner/AV) ─────
	// The slim-core launch-time existence check found no pack dir.
	// A silent re-download is queued; we surface the status so the
	// "Preparing…" banner can show the right copy if the user attempts
	// offline transcription in the meantime.
	usePythonEvent(
		"offline_pack_missing",
		useCallback((): (() => void) | undefined => {
			setStatus("missing");
			setProgress(null);
			return undefined;
		}, []),
	);

	// ── offline_pack_corrupt → "corrupt" (§8.2, checksum mismatch) ──────────
	usePythonEvent(
		"offline_pack_corrupt",
		useCallback((data?: Record<string, unknown>): (() => void) | undefined => {
			setStatus("corrupt");
			setProgress(null);
			const msg = pickString(data, ["reason", "error", "message"]);
			if (msg !== null) setError(msg);
			setFailureReason("sha256_mismatch");
			return undefined;
		}, []),
	);

	// ── offline_pack_ready → "ready" (terminal, clears error) ───────────────
	usePythonEvent(
		"offline_pack_ready",
		useCallback((): (() => void) | undefined => {
			setStatus("ready");
			setError(null);
			setProgress(null);
			setOutdatedInfo(null);
			setSpeedBytesPerSec(null);
			setEtaSeconds(null);
			setFailureReason(null);
			return undefined;
		}, []),
	);

	// ── offline_pack_outdated → "outdated" (PK-1 stale-pack signal) ────
	// The installed pack's protocol is older than the host/sidecar
	// supports, so it was refused at launch. The payload versions are
	// stashed for the Settings surface; only a well-formed payload
	// updates them (a malformed frame still moves the status, the
	// signal itself is what matters).
	usePythonEvent(
		"offline_pack_outdated",
		useCallback((data?: Record<string, unknown>): (() => void) | undefined => {
			setStatus("outdated");
			setProgress(null);
			const version = pickString(data, ["version"]);
			const proto = data?.min_proto_version;
			if (
				version !== null &&
				typeof proto === "number" &&
				Number.isInteger(proto) &&
				proto >= 0
			) {
				setOutdatedInfo({ version, min_proto_version: proto });
			}
			return undefined;
		}, []),
	);

	// ── worker_started → "worker-starting" (worker up, not prewarmed)
	usePythonEvent(
		"worker_started",
		useCallback((): (() => void) | undefined => {
			setStatus((prev) => (prev === "ready" ? prev : "worker-starting"));
			setProgress(null);
			return undefined;
		}, []),
	);

	// ── worker_crashed → "worker-crashed" (record reason) ────────────
	usePythonEvent(
		"worker_crashed",
		useCallback((data?: Record<string, unknown>): (() => void) | undefined => {
			setStatus("worker-crashed");
			setProgress(null);
			const msg = pickString(data, ["reason", "error", "message"]);
			if (msg !== null) setError(msg);
			return undefined;
		}, []),
	);

	// ── worker_unloaded → "worker-unloaded" (only from "ready") ──────
	// §7.3 says the slim core can unload the worker under RAM pressure
	// and restart it on next transcription. `worker_unloaded` only
	// fires when the worker was actually running (i.e. after
	// `offline_pack_ready`), so we only transition from "ready" →
	// "worker-unloaded". From any other state the event is unexpected
	// and we leave the existing status alone (defensive, avoids
	// wiping a "failed" / "missing" / "corrupt" status on a stray
	// late-arriving `worker_unloaded`).
	usePythonEvent(
		"worker_unloaded",
		useCallback((): (() => void) | undefined => {
			// Progress is already null in "ready" (the only state this
			// transitions from), so only the status moves.
			setStatus((prev) => (prev === "ready" ? "worker-unloaded" : prev));
			return undefined;
		}, []),
	);

	const isReady = status === "ready";

	return {
		status,
		error,
		isReady,
		progress,
		outdatedInfo,
		speedBytesPerSec,
		etaSeconds,
		failureReason,
	};
}
