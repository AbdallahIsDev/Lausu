// Twin-orb hero (V2 promoted to default): dictation orb + live hint on
// the left, optional assistant orb + preview hint on the right.
import { MicToggleButton } from "@/pages/home/components/MicToggleButton";
import {
	ASSISTANT_HOTKEY_LABEL,
	ASSISTANT_UI_ENABLED,
	cycleAssistantPreview,
	useHomeExplorations,
} from "@/pages/home-explorations/store";
import { AssistantOrb } from "./AssistantOrb";
import { ClickableKeycaps } from "./ClickableKeycap";

/**
 * Measured orb footprint: working-copy MicToggleButton is h-20 w-20
 * (80px); committed HEAD is h-21 w-21 (84px). Dictation renders the
 * real button at natural size so it follows whichever lands; keep this
 * in step with that size class for the assistant orb.
 */
export const DICTATION_ORB_PX = 80;

export interface DictationBundle {
	isRecording: boolean;
	disabled: boolean;
	onClick: () => void;
	label: string;
	disabledReason?: string;
	error?: boolean;
}

export interface TwinOrbHint {
	variant: "error" | "status";
	text: string;
}

export interface TwinOrbHeroProps {
	dictation: DictationBundle;
	/** Formatted dictation hotkey (Home's formatHotkey output). */
	hotkey: string;
	hint: TwinOrbHint | null;
	noModelSelected: boolean;
	onOpenModels: () => void;
	pressText: string;
}

export function TwinOrbHero({
	dictation,
	hotkey,
	hint,
	noModelSelected,
	onOpenModels,
	pressText,
}: TwinOrbHeroProps) {
	const explorations = useHomeExplorations();
	const showAssistant = ASSISTANT_UI_ENABLED || explorations.showAssistant;
	const hintBase =
		"flex items-center justify-center gap-2 text-xs-plus animate-fade-in";

	return (
		<div
			data-testid="home-twin-orb-hero"
			className="flex w-full items-start justify-center gap-[48px]"
			data-show-assistant={showAssistant || undefined}
		>
			<div
				data-testid="home-dictation-column"
				className="flex min-w-0 flex-1 flex-col items-center gap-2 text-center"
			>
				<MicToggleButton
					isRecording={dictation.isRecording}
					disabled={dictation.disabled}
					onClick={dictation.onClick}
					label={dictation.label}
					disabledReason={dictation.disabledReason}
					error={dictation.error}
				/>
				{hint ? (
					<output
						aria-live="polite"
						role={hint.variant === "error" ? "alert" : undefined}
						className={`${hintBase} ${
							hint.variant === "error"
								? "text-destructive"
								: "text-muted-foreground"
						}`}
					>
						{noModelSelected && hint.variant === "error" ? (
							<button
								type="button"
								onClick={onOpenModels}
								className="inline-flex cursor-pointer items-center gap-1 text-destructive underline decoration-destructive/50 underline-offset-4 transition-colors hover:decoration-destructive"
							>
								{hint.text}
							</button>
						) : (
							hint.text
						)}
					</output>
				) : (
					<output
						aria-live="polite"
						className={`${hintBase} text-muted-foreground`}
					>
						<span>{pressText}</span>
						<ClickableKeycaps
							keys={hotkey}
							onActivate={dictation.onClick}
							disabled={dictation.disabled}
							ariaLabel={dictation.label}
						/>
					</output>
				)}
			</div>
			{showAssistant && (
				<div
					data-testid="home-assistant-column"
					className="flex min-w-0 flex-1 flex-col items-center gap-2 text-center"
				>
					<AssistantOrb
						state={explorations.assistantPreview}
						size={DICTATION_ORB_PX}
						onClick={cycleAssistantPreview}
					/>
					<div
						className={`${hintBase} text-muted-foreground`}
						data-testid="home-assistant-hint"
					>
						<span>{pressText}</span>
						<ClickableKeycaps
							keys={ASSISTANT_HOTKEY_LABEL}
							onActivate={cycleAssistantPreview}
							ariaLabel="Talk to assistant (preview)"
						/>
						<span>to talk to assistant</span>
					</div>
				</div>
			)}
		</div>
	);
}
