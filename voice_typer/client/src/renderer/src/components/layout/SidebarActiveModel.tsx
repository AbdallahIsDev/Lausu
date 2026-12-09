// Active speech-engine caption: a state DOT plus the engine name (plugin when a
// plugin owns dictation). Reads only engine-identity fields + recording state —
// never `device`/`gpu_available`, so a missing or broken DeviceToggle cannot
// blank or hide it (C-UI-10). The dot carries a tooltip naming the live state
// in a full sentence (sidebarStatus.*); the sentence follows the same
// statusKeyFor rule as the colour, so tooltip and dot can never disagree.

import {
	Tooltip,
	TooltipContent,
	TooltipTrigger,
} from "@/components/ui/tooltip";
import { useT } from "@/i18n/i18n";
import type { TranslationKey } from "@/i18n/translation-keys";
import { statusColorFor, statusKeyFor } from "@/lib/dictationStatus";
import { activeEngine } from "@/lib/utils/activeEngine";
import { formatActiveModel } from "@/lib/utils/configDisplay";
import { useAppStore } from "@/stores/appStore";

export function SidebarActiveModel({
	collapsed = false,
}: {
	collapsed?: boolean;
}) {
	const t = useT();
	// Selectors return primitives, so unrelated config writes never
	// re-render this caption.
	const pluginName = useAppStore((s) => s.config?.active_plugin_name ?? "");
	const modelLabel = useAppStore((s) => formatActiveModel(s.config));
	const engineKind = useAppStore((s) => activeEngine(s.config).kind);
	const state = useAppStore((s) => s.recordingState);
	const lastError = useAppStore((s) => s.lastError);

	const engine =
		engineKind === "plugin"
			? pluginName
			: engineKind === "local"
				? modelLabel
				: t("models.noModelSelected");
	if (collapsed) return null;
	// LOADING only describes a LOCAL model load. A plugin (or no engine at all)
	// cannot be loading a local model — a stale startup push must not paint a
	// yellow dot over the plugin caption (server state is the authority).
	const dotState =
		engineKind === "local" ? state : state === "loading" ? "idle" : state;
	const color = statusColorFor(dotState, !!lastError);
	// The dot is decorative; the state word stays reachable for assistive
	// tech instead of living in the visible row.
	const stateLabel = t(`trayState.${dotState}`);
	// Same effective state the colour used (an error with no message reads
	// as idle), so the sentence always explains the dot actually shown.
	// With no engine selected the idle sentence would be a lie about a
	// model that does not exist, so it names the missing selection instead.
	// statusKeyFor returns the state verbatim (or idle/error), always a
	// RecordingState — the cast only narrows its `string` return for t().
	const effectiveState = statusKeyFor(dotState, !!lastError) as typeof dotState;
	const statusKeys: Record<typeof dotState, TranslationKey> = {
		idle: "sidebarStatus.idle",
		recording: "sidebarStatus.recording",
		transcribing: "sidebarStatus.transcribing",
		loading: "sidebarStatus.loading",
		cancelling: "sidebarStatus.cancelling",
		error: "sidebarStatus.error",
	};
	const tooltipText =
		engineKind === "none" && effectiveState === "idle"
			? t("sidebarStatus.noEngine")
			: t(statusKeys[effectiveState]);

	return (
		<div
			className="flex items-center gap-2 px-2 py-1"
			data-testid="sidebar-active-model"
		>
			{/* Real button at the dot's exact box: hover/focus opens the
			    sentence, focus keeps keyboard users at parity, clicks do
			    nothing (the neighbours own the row's actions). */}
			<Tooltip delayDuration={300}>
				<TooltipTrigger asChild>
					<button
						type="button"
						aria-label={tooltipText}
						data-testid="sidebar-active-model-dot-button"
						className="flex h-2 w-2 shrink-0 cursor-default items-center justify-center rounded-full p-0 focus-visible:ring-1 focus-visible:ring-ring"
					>
						<span
							aria-hidden
							data-testid="sidebar-active-model-dot"
							className="h-2 w-2 shrink-0 rounded-full transition-colors duration-300"
							style={{ backgroundColor: color }}
						/>
					</button>
				</TooltipTrigger>
				{/* Top, not right: the dot sits beside the model label, so a
				    rightward tooltip would cover the label it describes. */}
				<TooltipContent side="top" align="center" sideOffset={4}>
					{tooltipText}
				</TooltipContent>
			</Tooltip>
			<span className="min-w-0 truncate text-xs text-muted-foreground">
				{engine}
			</span>
			<span className="sr-only">{stateLabel}</span>
		</div>
	);
}
