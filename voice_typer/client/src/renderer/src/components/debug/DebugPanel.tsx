// DEV-only Home exploration switcher. Mounted from App.tsx under
// `import.meta.env.DEV` exactly; visibility toggled from Settings ->
// General (dev row). State is in-memory only (home-explorations/store):
// restart = Default. Mirrors the deleted DebugPanel pattern (git history).
import { useState } from "react";
import { Button } from "@/components/ui/button";
import {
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
					<ChoiceRow
						label="Hero"
						current={prefs.hero}
						onSelect={(v) =>
							setHomeExplorations({
								hero: v as typeof prefs.hero,
							})
						}
						choices={[
							{
								value: "default",
								label: "Default",
								testId: "debug-hero-default",
							},
							{ value: "v1", label: "V1", testId: "debug-hero-v1" },
							{ value: "v2", label: "V2", testId: "debug-hero-v2" },
							{ value: "v3", label: "V3", testId: "debug-hero-v3" },
							{ value: "v4", label: "V4", testId: "debug-hero-v4" },
							{ value: "v5", label: "V5", testId: "debug-hero-v5" },
						]}
					/>
					<ChoiceRow
						label="Cards"
						current={prefs.cards}
						onSelect={(v) =>
							setHomeExplorations({ cards: v as typeof prefs.cards })
						}
						choices={[
							{
								value: "default",
								label: "Default",
								testId: "debug-cards-default",
							},
							{
								value: "joined",
								label: "Joined",
								testId: "debug-cards-joined",
							},
						]}
					/>
					<ChoiceRow
						label="Assistant visual"
						current={prefs.assistantVisual}
						onSelect={(v) =>
							setHomeExplorations({
								assistantVisual: v as typeof prefs.assistantVisual,
							})
						}
						choices={[
							{
								value: "ring-color",
								label: "Ring color",
								testId: "debug-assistant-ring-color",
							},
							{
								value: "ring-mono",
								label: "Ring mono",
								testId: "debug-assistant-ring-mono",
							},
							{
								value: "mascot-clover",
								label: "Clover",
								testId: "debug-assistant-mascot-clover",
							},
							{
								value: "mascot-flower",
								label: "Flower",
								testId: "debug-assistant-mascot-flower",
							},
							{
								value: "mascot-ghost",
								label: "Ghost",
								testId: "debug-assistant-mascot-ghost",
							},
							{
								value: "mascot-square",
								label: "Square",
								testId: "debug-assistant-mascot-square",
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
						label="Assistant preview"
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
