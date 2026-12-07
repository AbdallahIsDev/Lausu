// Surfaces plugin dictation failures as ONE in-app snackbar. The same
// failure is also sent to the OS by the backend's tray notification.
import { usePythonEvent } from "@/hooks/usePython";
import type { TranslateFn } from "@/i18n/translate-types";
import { SNACKBAR_DEFAULT_DURATION_MS, useSnackbar } from "./useSnackbar";

export function usePluginFailureToast(t: TranslateFn): void {
	const { showSnack } = useSnackbar();
	usePythonEvent("plugin_failure", (data) => {
		const message = (data as { message?: unknown } | undefined)?.message;
		if (typeof message === "string" && message) {
			// Backend detail stays in the log; the toast is plain words.
			console.warn("[renderer:usePluginFailureToast] plugin failure:", message);
		}
		showSnack(t("degradation.pluginFailed"), "warning", {
			description: t("degradation.pluginFailedHint"),
			duration: SNACKBAR_DEFAULT_DURATION_MS.error,
		});
	});
}
