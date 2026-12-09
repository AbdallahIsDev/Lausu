// Twin-orb hero (V2 promoted to default): dictation orb + live hint on
// the left, optional assistant orb + preview hint on the right.
import { useT } from "@/i18n/hooks";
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

// Measured gap-2 (8px) between an orb and its hint line.
export const ORB_TEXT_GAP = 8;
// Spec: gap between hero columns is 3x the orb-text gap (24px).
export const HERO_COLUMN_GAP = 3 * ORB_TEXT_GAP;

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
	const t = useT();
	const explorations = useHomeExplorations();
	const showAssistant = ASSISTANT_UI_ENABLED || explorations.showAssistant;
	const hintBase =
		"flex flex-wrap items-center justify-center gap-2 text-xs-plus animate-fade-in";

	return (
		<div
			data-testid="home-twin-orb-hero"
			className="flex w-full items-start justify-center"
			style={{ gap: HERO_COLUMN_GAP }}
			data-show-assistant={showAssistant || undefined}
		>
			<div
				data-testid="home-dictation-column"
				className="flex min-w-0 flex-col items-center text-center"
				style={{ gap: ORB_TEXT_GAP }}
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
						<span className="whitespace-nowrap">{pressText}</span>
						<ClickableKeycaps
							keys={hotkey}
							onActivate={dictation.onClick}
							disabled={dictation.disabled}
							ariaLabel={dictation.label}
						/>
						<span className="whitespace-nowrap">{t("home.toDictate")}</span>
					</output>
				)}
			</div>
			{showAssistant && (
				<div
					data-testid="home-assistant-column"
					className="flex min-w-0 flex-col items-center text-center"
					style={{ gap: ORB_TEXT_GAP }}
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
						<span className="whitespace-nowrap">{pressText}</span>
						<ClickableKeycaps
							keys={ASSISTANT_HOTKEY_LABEL}
							onActivate={cycleAssistantPreview}
							ariaLabel="Talk to assistant (preview)"
						/>
						<span className="whitespace-nowrap">{t("home.forAssist")}</span>
					</div>
				</div>
			)}
		</div>
	);
}
