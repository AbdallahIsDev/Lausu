// useLlmPolishFailedToast, surfaces backend ``llm_polish_failed``
// push events as one actionable in-app toast.
// The optional LLM-polish step post-processes a transcription with the
// configured LLM provider (grammar / punctuation). When that step
// raises (provider down, bad key, network error, consent revoked
// mid-flight) the dictation pipeline swallows the exception and still
// delivers the RAW transcription (`dictation_pipeline.py`), so without
// this toast the feature fails SILENTLY: the user just sees unpolished
// text with no hint that AI cleanup was skipped or why.
// Cooldown: the backend can emit one event per transcription while
// polish is broken. A 5-minute wall-clock cooldown (store-backed, HMR
// safe) keeps the reminder at most ~once per 5 minutes; the fixed
// sonner ``id`` replaces an in-flight toast instead of stacking.

import { usePythonEvent } from "@/hooks/usePython";
import type { TranslateFn } from "@/i18n/translate-types";
import { claimDegradationSlot } from "@/stores/degradationToastStore";
import { SNACKBAR_DEFAULT_DURATION_MS, useSnackbar } from "./useSnackbar";

const LLM_POLISH_TOAST_COOLDOWN_MS = 300_000;

export function useLlmPolishFailedToast(t: TranslateFn): void {
	const { showSnack } = useSnackbar();
	usePythonEvent("llm_polish_failed", (): (() => void) | undefined => {
		const now = Date.now();
		if (
			!claimDegradationSlot(
				(s) => s.llmPolishFailedAt,
				(s, ts) => s.setLlmPolishFailedAt(ts),
				LLM_POLISH_TOAST_COOLDOWN_MS,
				now,
			)
		) {
			return undefined;
		}

		showSnack(t("degradation.llmPolishFailed"), "warning", {
			id: "llm-polish-failed",
			description: t("degradation.llmPolishFailedHint"),
			duration: SNACKBAR_DEFAULT_DURATION_MS.error,
		});
		return undefined;
	});
}
