// Shared full-record fetch for the transcript modal.
//
// History and Home both open the SAME ActivityList modal, so they must load
// the same payload: the row's `text` AND its pre-translation
// `original_text`. Home used to pass no fetcher at all, which made its modal
// fall back to the truncated list text and hid the Final/Original/Compare
// control. Keeping the fetch in one hook is what makes the two entry points
// behave identically.

import { useCallback } from "react";
import type { usePython } from "@/hooks/usePython";
import type { TranscriptionTextData } from "@/types/ipc";

import { peekHistoryText, writeHistoryText } from "./useHistoryCache";

export interface FetchFullRecordOptions {
	/** Skip the cached entry (heal-refresh path) and re-read the row. */
	forceRefresh?: boolean;
}

export interface UseHistoryTextFetcherReturn {
	/** Lazy full-text fetch for an expandable row (null on failure). */
	handleFetchFullText: (id: number) => Promise<string | null>;
	/** Same IPC call, keeping the optional pre-translation original text. */
	handleFetchFullRecord: (
		id: number,
		options?: FetchFullRecordOptions,
	) => Promise<TranscriptionTextData | null>;
}

export function useHistoryTextFetcher(
	call: ReturnType<typeof usePython>["call"],
): UseHistoryTextFetcherReturn {
	// Cache-first: the hover prefetch already stores BOTH versions (see
	// `prefetchHistoryTexts`), so opening a row normally resolves without any
	// IPC round-trip. A miss falls back to the single-row call and writes
	// through.
	const handleFetchFullRecord = useCallback(
		async (
			id: number,
			options?: FetchFullRecordOptions,
		): Promise<TranscriptionTextData | null> => {
			const cached = options?.forceRefresh ? null : peekHistoryText(id);
			if (cached) {
				return {
					id,
					text: cached.text,
					original_text: cached.original_text,
				} satisfies TranscriptionTextData;
			}
			try {
				const full = await call<TranscriptionTextData>(
					"get_transcription_text",
					{
						id,
					},
				);
				if (full) {
					writeHistoryText(id, {
						text: typeof full.text === "string" ? full.text : "",
						original_text:
							typeof full.original_text === "string"
								? full.original_text
								: undefined,
					});
				}
				return full;
			} catch {
				return null;
			}
		},
		[call],
	);

	const handleFetchFullText = useCallback(
		async (id: number): Promise<string | null> =>
			(await handleFetchFullRecord(id))?.text ?? null,
		[handleFetchFullRecord],
	);

	return { handleFetchFullText, handleFetchFullRecord };
}
