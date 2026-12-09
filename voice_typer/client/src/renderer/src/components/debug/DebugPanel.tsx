// DEV-only Home assistant preview switcher. Mounted from App.tsx under
// `import.meta.env.DEV` exactly; visibility toggled from Settings ->
// General (dev row). State is in-memory only (home-explorations/store):
// restart = defaults. Mirrors the deleted DebugPanel pattern (git history).
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import {
	resetHistoryExplorations,
	resetHomeExplorations,
	setHomeExplorations,
	useHomeExplorations,
} from "@/pages/home-explorations/store";

type Choice = { value: string; label: string; testId: string };

function ChoiceRow({
	label,
	choices,
	current,
	onSelect,
}: {
	label: string;
	choices: Choice[];
	current: string;
	onSelect: (value: string) => void;
}) {
	return (
		<div className="px-3 py-2">
			<div className="mb-1 text-[11px] font-medium text-muted-foreground">
				{label}
			</div>
			<fieldset aria-label={label} className="m-0 min-w-0 border-0 p-0">
				<div className="flex flex-wrap gap-1">
					{choices.map((choice) => (
						<Button
							key={choice.value}
							size="sm"
							variant={current === choice.value ? "secondary" : "ghost"}
							aria-pressed={current === choice.value}
							data-testid={choice.testId}
							onClick={() => onSelect(choice.value)}
							className="h-7 px-2 text-[11px]"
						>
							{choice.label}
						</Button>
					))}
				</div>
			</fieldset>
		</div>
	);
}

export function DebugPanel() {
	const [open, setOpen] = useState(true);
	const prefs = useHomeExplorations();
	if (!prefs.panelVisible) return null;

	return (
		<section
			data-testid="debug-panel"
			aria-label="Home explorations (dev)"
			className="fixed end-4 bottom-4 z-40 w-60 rounded-lg border border-border/8 bg-surface text-foreground shadow-lg"
		>
			<div className="flex items-center justify-between gap-2 px-3 py-2">
				<span className="text-xs font-medium">Home explorations</span>
				<Button
					size="sm"
					variant="ghost"
					aria-label={open ? "Close panel" : "Open panel"}
					aria-expanded={open}
					data-testid="debug-toggle"
					onClick={() => setOpen((v) => !v)}
					className="h-7 w-7 p-0"
				>
					{open ? "−" : "+"}
				</Button>
			</div>
			{open && (
				<div className="divide-y divide-border/8 border-t border-border/8">
					<div className="flex items-center justify-between gap-2 px-3 py-2">
						<span className="text-[11px] font-medium text-muted-foreground">
							Show assistant column (preview)
						</span>
						<Switch
							checked={prefs.showAssistant}
							onCheckedChange={(checked) =>
								setHomeExplorations({ showAssistant: checked })
							}
							aria-label="Show assistant column (preview)"
							data-testid="debug-show-assistant"
						/>
					</div>
					<ChoiceRow
						label="Assistant preview state"
						current={prefs.assistantPreview}
						onSelect={(v) =>
							setHomeExplorations({
								assistantPreview: v as typeof prefs.assistantPreview,
							})
						}
						choices={[
							{ value: "idle", label: "Idle", testId: "debug-preview-idle" },
							{
								value: "listening",
								label: "Listening",
								testId: "debug-preview-listening",
							},
							{
								value: "processing",
								label: "Processing",
								testId: "debug-preview-processing",
							},
							{
								value: "speaking",
								label: "Speaking",
								testId: "debug-preview-speaking",
							},
						]}
					/>
					<ChoiceRow
						label="Platform"
						current={prefs.platform}
						onSelect={(v) =>
							setHomeExplorations({ platform: v as typeof prefs.platform })
						}
						choices={[
							{
								value: "actual",
								label: "Actual",
								testId: "debug-platform-actual",
							},
							{
								value: "macos",
								label: "Simulate macOS",
								testId: "debug-platform-macos",
							},
						]}
					/>
					<ChoiceRow
						label="Simulated traffic lights"
						current={prefs.trafficLights}
						onSelect={(v) =>
							setHomeExplorations({
								trafficLights: v as typeof prefs.trafficLights,
							})
						}
						choices={[
							{
								value: "native",
								label: "Native style",
								testId: "debug-traffic-lights-native",
							},
							{
								value: "muted",
								label: "Muted until hover",
								testId: "debug-traffic-lights-muted",
							},
						]}
					/>
					<div className="px-3 pt-2 pb-1">
						<span className="text-[11px] font-medium text-muted-foreground">
							History explorations
						</span>
					</div>
					<ChoiceRow
						label="Header layout"
						current={prefs.historyLayout}
						onSelect={(v) =>
							setHomeExplorations({
								historyLayout: v as typeof prefs.historyLayout,
							})
						}
						choices={[
							{
								value: "default",
								label: "Default",
								testId: "debug-history-layout-default",
							},
							{ value: "h1", label: "H1", testId: "debug-history-layout-h1" },
							{ value: "h2", label: "H2", testId: "debug-history-layout-h2" },
							{ value: "h3", label: "H3", testId: "debug-history-layout-h3" },
							{ value: "h4", label: "H4", testId: "debug-history-layout-h4" },
							{ value: "h5", label: "H5", testId: "debug-history-layout-h5" },
						]}
					/>
					<ChoiceRow
						label="Subtitle unit"
						current={prefs.subtitleUnit}
						onSelect={(v) =>
							setHomeExplorations({
								subtitleUnit: v as typeof prefs.subtitleUnit,
							})
						}
						choices={[
							{
								value: "chars",
								label: "Characters",
								testId: "debug-history-subtitle-chars",
							},
							{
								value: "words",
								label: "Words",
								testId: "debug-history-subtitle-words",
							},
						]}
					/>
					<div className="px-3 py-2">
						<Button
							size="sm"
							variant="outline"
							data-testid="debug-history-reset"
							onClick={() => resetHistoryExplorations()}
							className="h-7 w-full text-[11px]"
						>
							Reset history explorations
						</Button>
					</div>
					<div className="px-3 py-2">
						<Button
							size="sm"
							variant="outline"
							data-testid="debug-reset-all"
							onClick={() => {
								resetHomeExplorations();
								setHomeExplorations({ panelVisible: true });
							}}
							className="h-7 w-full text-[11px]"
						>
							Reset all
						</Button>
					</div>
				</div>
			)}
		</section>
	);
}
