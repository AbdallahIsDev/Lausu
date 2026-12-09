// History per-row record actions hook.
// per-row event flows, delete-with-undo, favorite toggle, and the
// lazy full-text fetch for expandable rows, are cohesive IPC-backed
// event logic that belongs in a named, testable hook instead of the
// page root. The list rendering (ActivityList wiring) stays in the
// page; this hook owns the handlers it wires up.
// All state mutations go through the passed-in callbacks (`setRecords`
// / `load` from useHistoryCache), so the hook stays a pure handler
// factory, the page keeps owning the data.

import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import type { usePython } from "@/hooks/usePython";
import { usePythonEvent } from "@/hooks/usePython";
import { showUndoableToast } from "@/hooks/useSnackbar";
import { t } from "@/i18n/i18n";
import type { HistoryRecord, TranscriptionTextData } from "@/types/ipc";

import { forgetHistoryText } from "./useHistoryCache";
import {
	type FetchFullRecordOptions,
	useHistoryTextFetcher,
} from "./useHistoryTextFetcher";

// Rows with a queued translation retry, module-level so the pending
// state survives page unmount/remount within this renderer session
// (navigate away and back). The backend's own pending dict is not
// exposed over IPC, so a renderer reload loses this set — the backend
// single-flight still prevents a double start either way.
const pendingTranslationIds = new Set<number>();
const pendingTranslationListeners = new Set<() => void>();

function setPendingTranslation(id: number, pending: boolean): void {
	const changed = pending
		? !pendingTranslationIds.has(id)
		: pendingTranslationIds.delete(id);
	if (!changed) return;
	if (pending) pendingTranslationIds.add(id);
	for (const listener of pendingTranslationListeners) listener();
}

function clearAllPendingTranslations(): void {
	if (pendingTranslationIds.size === 0) return;
	pendingTranslationIds.clear();
	for (const listener of pendingTranslationListeners) listener();
}

/** Test hook: module state must not leak between cases. */
export function __resetPendingTranslationIdsForTests(): void {
	clearAllPendingTranslations();
}

export interface UseHistoryRecordActionsOptions {
	/** The Python bridge call (from usePython). */
	call: ReturnType<typeof usePython>["call"];
	/** The currently loaded records (delete needs the pre-delete row). */
	records: HistoryRecord[];
	/** The cache hook's load (re-fetches after an undo restore). */
	load: (query?: string, favoritesOnly?: boolean) => Promise<unknown>;
	/** The cache hook's records-state setter. */
	setRecords: React.Dispatch<React.SetStateAction<HistoryRecord[]>>;
}

export interface UseHistoryRecordActionsReturn {
	/** Delete a row, offering an undo toast that restores it. */
	handleDelete: (id: number) => Promise<void>;
	/** Toggle a row's favorite flag in the backend + local cache. */
	handleToggleFavorite: (id: number) => Promise<void>;
	/** Queue one bounded translation retry for a row (never re-pastes). */
	handleRetryTranslation: (id: number) => Promise<void>;
	/** Rows with a queued retry (drives their spinner/disabled state). */
	retryingTranslationIds: ReadonlySet<number>;
	/** Lazy full-text fetch for an expandable row (null on failure). */
	handleFetchFullText: (id: number) => Promise<string | null>;
	/** Same IPC call, keeping the optional pre-translation original text. */
	handleFetchFullRecord: (
		id: number,
		options?: FetchFullRecordOptions,
	) => Promise<TranscriptionTextData | null>;
}

export function useHistoryRecordActions({
	call,
	records,
	load,
	setRecords,
}: UseHistoryRecordActionsOptions): UseHistoryRecordActionsReturn {
	const handleDelete = useCallback(
		async (id: number) => {
			// Capture the record before delete for Undo. The list projection
			// omits original_text on purpose, so fetch the full row for a
			// translated entry — otherwise Undo would silently lose it.
			const listed = records.find((r) => r.id === id);
			let deleted: HistoryRecord | undefined = listed;
			try {
				const full = await call<TranscriptionTextData | null>(
					"get_transcription_text",
					{
						id,
					},
				);
				if (listed && full)
					deleted = { ...listed, original_text: full.original_text };
			} catch {
				// Best effort: undo still restores the final text.
			}
			try {
				await call("delete_history", { id });
				// The row is gone: drop its cached full text so a stale
				// modal entry can never outlive the record. Undo restores
				// under a NEW id, which refetches on open.
				forgetHistoryText(id);
				setPendingTranslation(id, false);
				setRecords((prev) => prev.filter((r) => r.id !== id));
				if (deleted) {
					showUndoableToast(
						t("history.entryDeleted"),
						async () => {
							try {
								await call("restore_history", {
									record: deleted,
								});
								load();
								toast.success(t("history.entryRestored"));
							} catch {
								toast.error(t("history.restoreFailed"));
							}
						},
						{
							undoLabel: t("history.undo"),
							type: "warning",
							timeoutMs: 6000,
						},
					);
				}
			} catch {
				toast.error(t("history.deleteFailed"));
			}
		},
		[call, records, load, setRecords],
	);

	const handleToggleFavorite = useCallback(
		async (id: number) => {
			try {
				const res = await call<{ favorite: number }>("toggle_favorite", {
					id,
				});
				setRecords((prev) =>
					prev.map((r) => (r.id === id ? { ...r, favorite: res.favorite } : r)),
				);
			} catch {
				toast.error(t("history.favoriteFailed"));
			}
		},
		[call, setRecords],
	);

	const [retryingTranslationIds, setRetryingTranslationIds] = useState<
		ReadonlySet<number>
	>(() => new Set(pendingTranslationIds));

	useEffect(() => {
		const sync = (): void =>
			setRetryingTranslationIds(new Set(pendingTranslationIds));
		pendingTranslationListeners.add(sync);
		return () => {
			pendingTranslationListeners.delete(sync);
		};
	}, []);

	// The heal event carries only `{reason}` (no row id), so its landing
	// is reconciled on the NEXT records change: by then the debounced
	// event refresh has committed, and a still-failed row has finished
	// (failed heal publishes no event of its own, so this is also the
	// path that restores its button instead of spinning forever).
	const healLandedRef = useRef(false);
	usePythonEvent("history_changed", (data) => {
		if (data?.reason === "translation_self_heal") {
			healLandedRef.current = true;
		}
	});
	useEffect(() => {
		if (pendingTranslationIds.size === 0) return;
		if (healLandedRef.current) {
			healLandedRef.current = false;
			clearAllPendingTranslations();
			return;
		}
		for (const id of pendingTranslationIds) {
			const row = records.find((r) => r.id === id);
			if (
				row &&
				(row.translation_status === "translated" ||
					row.translation_status === "not-applicable")
			) {
				setPendingTranslation(id, false);
			}
		}
	}, [records]);

	// The backend runs the retry on its own thread and publishes
	// history_changed when the row lands, so awaiting the queue IPC
	// must NOT clear the pending state — the row refreshes through
	// that event (records effect above), never optimistically. Only a
	// queue-IPC failure clears it here, with the failure toast.
	const handleRetryTranslation = useCallback(
		async (id: number) => {
			if (pendingTranslationIds.has(id)) return;
			setPendingTranslation(id, true);
			try {
				await call("retry_translation", { id });
			} catch {
				setPendingTranslation(id, false);
				toast.error(t("history.translateFailed"));
			}
		},
		[call],
	);

	// Shared with the Home page so both entry points load the same payload.
	const { handleFetchFullText, handleFetchFullRecord } =
		useHistoryTextFetcher(call);

	return {
		handleDelete,
		handleToggleFavorite,
		handleRetryTranslation,
		retryingTranslationIds,
		handleFetchFullText,
		handleFetchFullRecord,
	};
}
