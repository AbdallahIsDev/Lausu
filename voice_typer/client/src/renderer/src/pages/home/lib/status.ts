// `statusLabelFor` resolves at render time so the pill honours the
// current locale on every render (not just at module-import time). The
// `RecordingState` union from `@/types/ipc` is the source of truth for
// the input string, the helpers gracefully fall back to the "ready"
// label for any unrecognised state (defensive against future backend
// additions).

import { t } from "@/i18n/i18n";
import { statusKeyFor } from "@/lib/dictationStatus";
import type { RecordingState } from "@/types/ipc";

// The state→key rule moved to the shared status module when the sidebar
// caption started rendering the same dot; re-exported so this module stays
// the Home page's single status entry point.
export { statusKeyFor };

/**
 * The Home status pill's key. ONE derivation shared by the Home dynamic
 * line (it decides the line's error variant) and the title-bar pill:
 * a no-model error or a recording error carrying a message shows
 * ``error``; everything else defers to {@link statusKeyFor}. Both
 * surfaces read the same store pair (``recordingState`` + ``lastError``,
 * written atomically by ``applyStatusWithReason``) plus the same
 * no-model verdict, so the pill can never disagree with the line.
 */
export function homeStatusKey(
	state: RecordingState,
	hasErrorMessage: boolean,
	noModelSelected: boolean,
): string {
	if (noModelSelected) return "error";
	return statusKeyFor(state, hasErrorMessage);
}

export function statusLabelFor(key: string): string {
	switch (key) {
		case "recording":
			return t("home.recording");
		case "transcribing":
			return t("home.transcribing");
		case "loading":
			return t("home.loading");
		case "cancelling":
			return t("home.cancelling");
		case "error":
			return t("home.error");
		default:
			return t("home.ready");
	}
}
