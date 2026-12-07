import { Cancel01Icon, Delete01Icon } from "@hugeicons/core-free-icons";
import { HugeiconsIcon } from "@hugeicons/react";
import type { ReactNode } from "react";
import { memo } from "react";
import {
	ACTION_BUTTON_ALIGN,
	ACTION_BUTTON_WIDTH,
	ACTION_ICON_CLASS,
	ActiveActionButton,
	DownloadActionButton,
	SelectActionButton,
} from "@/components/models/ModelActionButtons";
import { Button } from "@/components/ui/button";
import { t } from "@/i18n/i18n";
import { formatModelSize, type ModelInfo } from "@/lib/utils/models";

// ── Fixed width for model-size download buttons ───────────────────────
// (2026-08-21): every "Download <size>" button uses ONE shared width so
// the buttons line up identically across models regardless of the size
// shown ("75 MB", "3 GB", "809 MB", all fit). Apply this token to the Download button in Branch 2.
// Buttons that display a size also apply `justify-start` so the icon +
// text begin at the same left position in every row (the Button base
// centers its content by default). (2026-08-28): width widened to 96px
// (w-24), gap bumped to gap-2, and the text size dropped to text-xs.
export const DOWNLOAD_SIZE_BUTTON_WIDTH = ACTION_BUTTON_WIDTH;
// Content is left-aligned (icon + size text share one start position
// across all model rows) instead of centered inside the fixed width.
export const DOWNLOAD_CONTENT_ALIGNMENT = ACTION_BUTTON_ALIGN;
// Compact download icon that visually matches the 11px size text
// height (16px `h-4` dominated the button; 12px reads proportional).
export const DOWNLOAD_ICON_CLASS = ACTION_ICON_CLASS;

export interface ModelCardActionsProps {
	model: ModelInfo;
	/** True while THIS model is being selected (Select button shows spinner). */
	isSelectingThis: boolean;
	/** True while THIS model is being downloaded (Download button shows "Downloading…"). */
	isDownloadingThis: boolean;
	/** 1-based FIFO position while THIS model is waiting in the pending
	 * download queue (the backend queues, not refuses, a second
	 * concurrent download request). Null/undefined when the model is
	 * not queued. Drives the Download button's "Queued" state: label
	 * swap + position tooltip instead of the "one at a time" hint
	 * (that hint would be misleading, the request IS accepted, it is
	 * just waiting its turn). */
	queuePosition?: number | null;
	/** Removes THIS model from the pending download queue (the Cancel
	 * affordance rendered beside the "Queued" button). Optional so
	 * direct mounts / tests can omit it, when absent, the queued
	 * state still renders (label + position) but without the cancel
	 * control (the queue eventually drains on its own). */
	onCancelQueued?: (modelName: string) => void;
	/** Per-model action handlers. The page-level callbacks are passed by
	 * reference (the parent does NOT wrap them in per-row closures) so
	 * React.memo's shallow prop comparison holds across download-progress
	 * ticks, the same handler shape as TemplateListRow /
	 * ActivityListRow. */
	onSelect: (model: ModelInfo) => void;
	onDownload: (model: ModelInfo) => void;
	onDelete: (model: ModelInfo) => void;
}

function oneAtATimeTitle(): string {
	return t("models.download.oneAtATime");
}

function DisabledHintTooltip({
	hint,
	children,
}: {
	hint?: string;
	children: ReactNode;
}) {
	if (!hint) return <>{children}</>;
	return (
		<span className="inline-flex" title={hint}>
			{children}
		</span>
	);
}

function selectAriaLabel(model: ModelInfo, isSelectingThis: boolean): string {
	if (isSelectingThis) {
		// Use the existing "Selecting…" translation; the model name is
		// already announced via the card's heading so we don't need to
		// repeat it here.
		return t("models.selecting");
	}
	return t("models.card.selectAria", { name: model.name });
}

export const ModelCardActions = memo(function ModelCardActions({
	model,
	isSelectingThis,
	isDownloadingThis,
	// Download-queue state (see interface docstring): while queued,
	// the button shows its own "Queued" label + position tooltip, and
	// the Cancel affordance beside it removes the model from the
	// queue.
	queuePosition,
	onCancelQueued,
	onSelect,
	onDownload,
	onDelete,
}: ModelCardActionsProps) {
	// ── Branch 1: Active model, available ───────────────────────────
	// Renders only when the active model is actually usable (downloaded).
	// The Delete icon is PRESENT: deleting the active model is allowed —
	// the backend removes the files and reassigns the selection (first
	// other downloaded model, or the "no model selected" state when none
	// with a single downloaded model.
	if (model.isActive && model.downloaded) {
		return (
			<div className="flex items-center gap-2 shrink-0">
				<DeleteButton model={model} onDelete={onDelete} />
				<ActiveActionButton
					ariaLabel={t("models.card.activeAria", { name: model.name })}
				/>
			</div>
		);
	}

	// ── Branch 2: not downloaded → Download ────────────────────────
	// The button exposes `aria-busy` while the download is in-flight
	// and swaps its `aria-label` to "Downloading…" so SR users hear the
	// stale per-model aria-label was announced throughout the entire
	// download).
	// NO Delete icon here: the model isn't installed, so there is
	// nothing to remove. (Even when this model is the configured active
	// model, e.g. the default `tiny` before the user downloads
	// anything, a trash affordance next to "Download" falsely implies
	// an installed model that can be removed.)
	if (!model.downloaded) {
		// Queued state: the backend accepted this request into the
		// pending FIFO queue (a gateable download is already in
		// flight). The button shows "Queued", not the "one at a
		// time" hint, which would contradict the accepted state.
		const isQueued = queuePosition != null && queuePosition > 0;
		// One tooltip/aria string for the queued state, computed
		// verbatim duplicate).
		const queuedLabel = isQueued
			? t("models.download.queuedPosition", { position: String(queuePosition) })
			: undefined;
		// The Download button stays ENABLED while another model's
		// transfer is in flight, the backend QUEUES the request
		// (that is the queue's primary flow: click N models, each
		// queues). Disabled only while THIS model is transferring
		// (its own "Downloading…" spinner state), while it sits in
		// the queue (the "Queued" chip is a status, not an action;
		// the Cancel affordance beside it is the action).
		const downloadDisabled = isDownloadingThis || isQueued;
		const downloadHint =
			downloadDisabled && !isDownloadingThis && !isQueued
				? oneAtATimeTitle()
				: undefined;
		// Accessible name + tooltip for the queued-model Cancel
		// affordance (one string, shared by aria-label and title).
		const cancelQueuedLabel = t("models.download.cancelQueuedAria", {
			name: model.name,
		});
		return (
			<div className="flex items-center gap-2 shrink-0">
				<DisabledHintTooltip hint={downloadHint}>
					<DownloadActionButton
						sizeLabel={formatModelSize(model.size)}
						busy={isDownloadingThis}
						queued={isQueued}
						queuedLabel={queuedLabel}
						disabled={downloadDisabled}
						ariaLabel={
							isDownloadingThis
								? t("models.downloading")
								: isQueued
									? (queuedLabel ?? t("models.download.queued"))
									: t("models.card.downloadAria", { name: model.name })
						}
						title={isQueued ? queuedLabel : downloadHint}
						onClick={() => onDownload(model)}
					/>
				</DisabledHintTooltip>
				{isQueued && onCancelQueued && (
					// Cancel affordance for the QUEUED state: removes this
					// model from the pending download queue (the backend's
					// cancel-anywhere dequeue, the ACTIVE transfer is
					// untouched). Visual language mirrors DeleteButton
					// (ghost icon button, muted → destructive hover).
					<Button
						variant="ghost"
						size="icon-xs"
						onClick={() => onCancelQueued?.(model.name)}
						className="h-7.5 w-7.5 shrink-0 text-muted-foreground hover:text-destructive"
						aria-label={cancelQueuedLabel}
						title={cancelQueuedLabel}
					>
						<HugeiconsIcon
							icon={Cancel01Icon}
							strokeWidth={2}
							className="h-3 w-3"
						/>
					</Button>
				)}
			</div>
		);
	}

	// ── Branch 3: downloaded → Select + Delete ─────────────────────
	// Select at rest is text-only, centered (the tick only appears on
	// the ACTIVE model, Branch 1, once the selection has landed).
	// Destructive control sits LEFT of the primary action, same
	// position as Branch 1's Delete-before-Active layout, so the
	// trash icon doesn't jump between card states.
	return (
		<div className="flex items-center gap-2 shrink-0">
			<DeleteButton model={model} onDelete={onDelete} />
			<SelectActionButton
				busy={isSelectingThis}
				ariaLabel={selectAriaLabel(model, isSelectingThis)}
				onClick={() => onSelect(model)}
			/>
		</div>
	);
});

// ── Sub-component: Delete icon button ─────────────────────────────────
// Extracted because it appears in Branch 1 (Active) and Branch 3
// (Downloaded), a verbatim duplicate in the original 60-line ternary.

interface DeleteButtonProps {
	model: ModelInfo;
	onDelete: (model: ModelInfo) => void;
}

function DeleteButton({ model, onDelete }: DeleteButtonProps) {
	return (
		<Button
			variant="ghost"
			size="icon-xs"
			onClick={() => onDelete(model)}
			// Square sized to the adjacent action buttons' height (sm =
			// py-1.5 + text-xs line = 30px), icon at their size/stroke.
			className="h-7.5 w-7.5 shrink-0 text-muted-foreground hover:text-destructive"
			aria-label={t("models.card.deleteAria", { name: model.name })}
			title={t("models.card.deleteAria", { name: model.name })}
		>
			<HugeiconsIcon icon={Delete01Icon} strokeWidth={2} className="h-3 w-3" />
		</Button>
	);
}
