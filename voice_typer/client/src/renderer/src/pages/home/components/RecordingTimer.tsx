import { memo, useEffect, useState } from "react";
import { t } from "@/i18n/i18n";
import { formatMmSs } from "@/lib/format";

export interface RecordingTimerProps {
	/** Whether a recording is in progress. When false the timer renders nothing. */
	isRecording: boolean;
	/**
	 * Authoritative backend recording start (epoch ms). Elapsed derives
	 * from it, so a remount mid-recording (navigate back, renderer reload)
	 * shows the true elapsed instead of restarting at 00:00. ``null``/omit
	 * falls back to counting from when this mount saw the recording start.
	 */
	startedAtMs?: number | null;
}

export function RecordingTimer({
	isRecording,
	startedAtMs,
}: RecordingTimerProps) {
	const [nowMs, setNowMs] = useState(() => Date.now());
	// Fallback anchor for the no-backend-timestamp path: when this mount
	// first observed the recording. Cleared when recording stops so the
	// next episode re-anchors.
	const [episodeAnchorMs, setEpisodeAnchorMs] = useState<number | null>(null);
	const hasBackendStart = startedAtMs != null;
	useEffect(() => {
		if (!isRecording) {
			setEpisodeAnchorMs(null);
			return;
		}
		if (!hasBackendStart) {
			setEpisodeAnchorMs((prev) => prev ?? Date.now());
		}
		setNowMs(Date.now());
		const id = window.setInterval(() => {
			setNowMs(Date.now());
		}, 1000);
		return () => window.clearInterval(id);
	}, [isRecording, hasBackendStart]);

	if (!isRecording) return null;

	const anchorMs = startedAtMs ?? episodeAnchorMs;
	const elapsedSec =
		anchorMs == null ? 0 : Math.max(0, Math.floor((nowMs - anchorMs) / 1000));
	const duration = formatMmSs(elapsedSec);
	return (
		<span
			className="font-mono text-sm tabular-nums text-muted-foreground"
			role="timer"
			aria-live="off"
			aria-label={t("home.timerAria", { duration })}
		>
			{duration}
		</span>
	);
}

export default memo(RecordingTimer);
