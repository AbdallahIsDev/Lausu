// Home hero exploration variants V1..V5 (DEV panel driven, render-only).
// Dictation always renders the real MicToggleButton (wrapper-scaled),
// so the toggle handler + busy/disabled semantics are the orb's own.
// Assistant is preview-only: clicking cycles Idle<->Listening, no audio.
import type { ReactNode } from "react";
import { MicToggleButton } from "@/pages/home/components/MicToggleButton";
import { AssistantOrb } from "./AssistantOrb";
import { ClickableKeycaps } from "./ClickableKeycap";
import {
	ASSISTANT_HOTKEY_LABEL,
	cycleAssistantPreview,
	useHomeExplorations,
} from "./store";

/**
 * Measured orb footprint: working copy MicToggleButton is h-20 w-20
 * (80px); committed HEAD (690d54a32) is h-21 w-21 (84px) — the 80px
 * dirty edit is externally owned. If 84px lands, set this to 84 and
 * V4 dictation drops to 72px per spec (>80px rule).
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

export interface HeroHint {
	variant: "error" | "status";
	text: string;
}

export interface HeroVariantProps {
	dictation: DictationBundle;
	/** Formatted dictation hotkey (Home's formatHotkey output). */
	hotkey: string;
	hint: HeroHint | null;
	noModelSelected: boolean;
	onOpenModels: () => void;
	pressText: string;
	orClickText: string;
}

/** Wrapper-scaled MicToggleButton: fixed px footprint, button scaled inside. */
export function ScaledMicToggle({
	dictation,
	size,
}: {
	dictation: DictationBundle;
	size: number;
}) {
	const scale = size / DICTATION_ORB_PX;
	return (
		<div
			style={{ width: size, height: size, flexShrink: 0 }}
			data-testid="scaled-mic-toggle"
			data-size={size}
		>
			<div
				style={{
					width: DICTATION_ORB_PX,
					height: DICTATION_ORB_PX,
					transform: scale === 1 ? undefined : `scale(${scale})`,
					transformOrigin: "top left",
				}}
			>
				<MicToggleButton
					isRecording={dictation.isRecording}
					disabled={dictation.disabled}
					onClick={dictation.onClick}
					label={dictation.label}
					disabledReason={dictation.disabledReason}
					error={dictation.error}
				/>
			</div>
		</div>
	);
}

function DynamicHintLine({
	props,
	compact = false,
}: {
	props: HeroVariantProps;
	compact?: boolean;
}) {
	const { hint, noModelSelected, onOpenModels } = props;
	if (!hint) return null;
	if (noModelSelected && hint.variant === "error") {
		return (
			<button
				type="button"
				onClick={onOpenModels}
				className="inline-flex cursor-pointer items-center gap-1 text-destructive underline decoration-destructive/50 underline-offset-4 transition-colors hover:decoration-destructive"
			>
				{hint.text}
			</button>
		);
	}
	return <span className={compact ? undefined : undefined}>{hint.text}</span>;
}

export function DictationHintLine({ props }: { props: HeroVariantProps }) {
	const base = "flex items-center gap-2 text-xs-plus text-muted-foreground";
	if (props.hint) {
		return (
			<output
				aria-live="polite"
				role={props.hint.variant === "error" ? "alert" : undefined}
				className={`${base} ${props.hint.variant === "error" ? "text-destructive" : ""}`}
			>
				<DynamicHintLine props={props} />
			</output>
		);
	}
	return (
		<output aria-live="polite" className={base}>
			<span>{props.pressText}</span>
			<ClickableKeycaps
				keys={props.hotkey}
				onActivate={props.dictation.onClick}
				disabled={props.dictation.disabled}
				ariaLabel={props.dictation.label}
			/>
			<span>{props.orClickText}</span>
		</output>
	);
}

function AssistantColumn({
	size,
	caption,
	small = false,
}: {
	size: number;
	caption?: string;
	small?: boolean;
}) {
	const { assistantVisual, assistantPreview } = useHomeExplorations();
	return (
		<div className="flex flex-col items-center gap-2">
			<AssistantOrb
				size={size}
				visual={assistantVisual}
				state={assistantPreview}
				onActivate={cycleAssistantPreview}
			/>
			{caption && (
				<span className="text-xs-plus text-muted-foreground">{caption}</span>
			)}
			<ClickableKeycaps
				keys={ASSISTANT_HOTKEY_LABEL}
				onActivate={cycleAssistantPreview}
				ariaLabel="Talk to assistant (preview)"
				small={small}
			/>
		</div>
	);
}

export function HeroV1({ props }: { props: HeroVariantProps }) {
	return (
		<div
			data-testid="home-exploration-v1"
			className="flex w-full items-center justify-start gap-4"
		>
			<ScaledMicToggle dictation={props.dictation} size={64} />
			<DictationHintLine props={props} />
		</div>
	);
}

export function HeroV2({ props }: { props: HeroVariantProps }) {
	return (
		<div
			data-testid="home-exploration-v2"
			className="flex items-center justify-center gap-[48px]"
		>
			<div className="flex flex-col items-center gap-2">
				<ScaledMicToggle dictation={props.dictation} size={DICTATION_ORB_PX} />
				<span className="text-xs-plus text-muted-foreground">Dictate</span>
				<DictationHintLine props={props} />
			</div>
			<AssistantColumn size={DICTATION_ORB_PX} caption="Talk to assistant" />
		</div>
	);
}

export function HeroV3({ props }: { props: HeroVariantProps }) {
	return (
		<div
			data-testid="home-exploration-v3"
			className="flex items-center justify-center gap-[40px]"
		>
			<div className="flex flex-col items-center gap-2">
				<ScaledMicToggle dictation={props.dictation} size={DICTATION_ORB_PX} />
				<DictationHintLine props={props} />
			</div>
			<AssistantColumn size={56} caption="Assistant" small />
		</div>
	);
}

export function HeroV4({ props }: { props: HeroVariantProps }) {
	const { assistantVisual } = useHomeExplorations();
	return (
		<div
			data-testid="home-exploration-v4"
			className="flex w-full items-center justify-center gap-3"
		>
			<ScaledMicToggle dictation={props.dictation} size={DICTATION_ORB_PX} />
			<div className="flex flex-wrap items-center justify-center gap-2 text-xs-plus text-muted-foreground">
				<span>{props.pressText}</span>
				<ClickableKeycaps
					keys={props.hotkey}
					onActivate={props.dictation.onClick}
					disabled={props.dictation.disabled}
					ariaLabel={props.dictation.label}
				/>
				<span>to dictate ·</span>
				<AssistantOrb size={20} visual={assistantVisual} state="idle" frozen />
				<ClickableKeycaps
					keys={ASSISTANT_HOTKEY_LABEL}
					onActivate={cycleAssistantPreview}
					ariaLabel="Talk to assistant (preview)"
				/>
				<span>to talk</span>
			</div>
		</div>
	);
}

export function HeroV5Left({ props }: { props: HeroVariantProps }) {
	return (
		<div
			data-testid="home-exploration-v5-hero"
			className="flex w-full max-w-[320px] flex-col items-start gap-2"
		>
			<div className="flex items-center gap-[40px]">
				<ScaledMicToggle dictation={props.dictation} size={DICTATION_ORB_PX} />
				<AssistantColumn size={56} caption="Assistant" small />
			</div>
			<DictationHintLine props={props} />
		</div>
	);
}

export function HeroVariants(props: HeroVariantProps & { variant: string }) {
	const node: ReactNode =
		props.variant === "v1" ? (
			<HeroV1 props={props} />
		) : props.variant === "v2" ? (
			<HeroV2 props={props} />
		) : props.variant === "v3" ? (
			<HeroV3 props={props} />
		) : props.variant === "v4" ? (
			<HeroV4 props={props} />
		) : (
			<HeroV5Left props={props} />
		);
	return <>{node}</>;
}
