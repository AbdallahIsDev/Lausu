import { memo } from "react";
import { t } from "@/i18n/i18n";
import { isNoModelSelected } from "@/lib/utils/models";
import { RecordingStatusPill } from "@/pages/home/components/RecordingStatusPill";
import { RecordingTimer } from "@/pages/home/components/RecordingTimer";
import { useRecordingStartedAt } from "@/pages/home/hooks/useRecordingStartedAt";
import {
	DEFAULT_STATUS_COLOR,
	STATUS_COLORS,
} from "@/pages/home/lib/constants";
import { homeStatusKey, statusLabelFor } from "@/pages/home/lib/status";
import { useAppStore } from "@/stores/appStore";
import type { LausuConfig } from "@/types/config";
import type { Page } from "@/types/ipc";

/**
 * Home's status pill + recording timer, rendered in the title-bar
 * center slot while the Home page is active (the block that used to
 * sit above the big record button). Other pages keep their own center
 * controls (search, Models tabs, Analytics range) — each center
 * component gates itself by route and renders nothing elsewhere.
 *
 * Pill derivation is the shared {@link homeStatusKey} over the same
 * store pair the Home dynamic line reads, so pill and line still
 * cannot disagree; the timer derives elapsed from the backend's
 * recording start (`useRecordingStartedAt`), so it survives
 * navigation and renderer reloads.
 */
export const HomeStatusIndicator = memo(function HomeStatusIndicator({
	currentPage,
}: {
	currentPage: Page;
}) {
	const recordingState = useAppStore((s) => s.recordingState);
	const lastError = useAppStore((s) => s.lastError);
	const config = useAppStore((s) => s.config);
	const startedAtMs = useRecordingStartedAt();

	if (currentPage !== "home") return null;

	// Only a FULL config snapshot may answer "no model" — a partial
	// mergeConfig object without model fields would flip the pill to
	// ERROR during boot while Home's line (null cfg) shows the normal
	// hint. Same completeness test Home seeds its cfg with.
	const fullConfig =
		config && config.model_size !== undefined ? (config as LausuConfig) : null;
	const key = homeStatusKey(
		recordingState,
		!!lastError,
		isNoModelSelected(fullConfig),
	);
	const statusColor = STATUS_COLORS[key] ?? DEFAULT_STATUS_COLOR;
	const statusLabel = statusLabelFor(key) ?? t("home.ready");

	return (
		<div className="flex items-center gap-3" data-testid="home-title-status">
			<RecordingStatusPill
				statusColor={statusColor}
				statusLabel={statusLabel}
				isRecording={recordingState === "recording"}
			/>
			<RecordingTimer
				isRecording={recordingState === "recording"}
				startedAtMs={startedAtMs}
			/>
		</div>
	);
});
