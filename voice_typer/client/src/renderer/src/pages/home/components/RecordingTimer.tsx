import { memo, useEffect, useState } from "react";
import { t } from "@/i18n/i18n";
import { formatMmSs } from "@/lib/format";

export interface RecordingTimerProps {
	/** Whether a recording is in progress. When false the timer renders nothing. */
	isRecording: boolean;
}

export function RecordingTimer({ isRecording }: RecordingTimerProps) {
	// Elapsed seconds while recording, reset to 0 when a new recording
	// starts (and when recording stops, so the next start begins at zero).
	const [elapsedSec, setElapsedSec] = useState(0);
	useEffect(() => {
		if (!isRecording) {
			setElapsedSec(0);
			return;
		}
		setElapsedSec(0);
		const id = window.setInterval(() => {
			setElapsedSec((s) => s + 1);
		}, 1000);
		return () => window.clearInterval(id);
	}, [isRecording]);

	if (!isRecording) return null;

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
