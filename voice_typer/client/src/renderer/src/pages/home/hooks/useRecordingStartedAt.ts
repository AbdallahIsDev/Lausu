import { useEffect, useState } from "react";
import { useLatestRef } from "@/hooks/useLatestRef";
import { usePython, usePythonEvent } from "@/hooks/usePython";
import { useAppStore } from "@/stores/appStore";

/**
 * The backend's authoritative recording start (epoch ms), or ``null``
 * when not recording / not yet known.
 *
 * Seeded two ways, both from the backend (never a page-local clock):
 * the ``status_change`` push payload when it carries
 * ``recording_started_at``, and a ``get_status`` read whenever the
 * store enters ``recording`` — the latter covers mounts that happen
 * mid-recording (renderer reload, first TitleBar mount), since the
 * store's connect-time catch-up flips to ``recording`` and this effect
 * re-fetches. The in-flight read is cancelled on leaving ``recording``
 * so a stale start can never land in the next episode.
 */
export function useRecordingStartedAt(): number | null {
	const recordingState = useAppStore((s) => s.recordingState);
	const { call } = usePython();
	const callRef = useLatestRef(call);
	const [startedAtMs, setStartedAtMs] = useState<number | null>(null);

	usePythonEvent("status_change", (data) => {
		const raw = data?.recording_started_at;
		if (typeof raw === "number" && Number.isFinite(raw) && raw > 0) {
			setStartedAtMs(raw * 1000);
		}
		return undefined;
	});

	useEffect(() => {
		if (recordingState !== "recording") {
			setStartedAtMs(null);
			return;
		}
		let cancelled = false;
		callRef
			.current<{ recording_started_at?: number | null }>("get_status")
			.then((s) => {
				if (cancelled) return;
				const raw = s?.recording_started_at;
				if (typeof raw === "number" && Number.isFinite(raw) && raw > 0) {
					setStartedAtMs(raw * 1000);
				}
			})
			.catch(() => {
				// No anchor this episode; the timer's mount fallback covers
				// display until the next status transition re-seeds.
			});
		return () => {
			cancelled = true;
		};
	}, [recordingState, callRef]);

	return startedAtMs;
}
