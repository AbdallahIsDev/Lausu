import type { Ref } from "react";
import {
	Select,
	SelectContent,
	SelectItem,
	SelectTrigger,
	SelectValue,
} from "@/components/ui/select";
import { t, useT } from "@/i18n/i18n";
import {
	LANGUAGE_OPTIONS,
	TRANSLATION_TARGET_CODES,
} from "@/lib/utils/languages";
import { HEADING_CLASS } from "../lib/constants";

export interface WelcomeStepProps {
	headingRef: Ref<HTMLHeadingElement>;
	/** Transcription-language select value ("auto" or a language code). */
	transcriptionLanguage: string;
	onTranscriptionChange: (v: string) => void;
	/** Output-language select value ("same" or a target language code). */
	outputLanguage: string;
	onOutputChange: (v: string) => void;
}

export function WelcomeStep({
	headingRef,
	transcriptionLanguage,
	onTranscriptionChange,
	outputLanguage,
	onOutputChange,
}: WelcomeStepProps) {
	useT();

	return (
		<>
			<h2 ref={headingRef} tabIndex={-1} className={HEADING_CLASS}>
				{t("onboarding.welcomeTitle")}
			</h2>
			<p className="text-sm text-muted-foreground">
				{t("onboarding.welcomeDescription")}
			</p>
			<div
				className="flex flex-col gap-2"
				data-testid="onboarding-transcription-picker"
			>
				<label
					className="text-xs font-medium text-muted-foreground"
					htmlFor="onboarding-transcription-select"
				>
					{t("settings.transcriptionLanguage")}
				</label>
				<Select
					value={transcriptionLanguage}
					onValueChange={onTranscriptionChange}
				>
					<SelectTrigger
						id="onboarding-transcription-select"
						className="w-full"
						aria-label={t("settings.transcriptionLanguage")}
					>
						<SelectValue placeholder={t("settings.transcriptionLanguage")} />
					</SelectTrigger>
					<SelectContent>
						{LANGUAGE_OPTIONS.map((lang) => (
							<SelectItem key={lang.value} value={lang.value}>
								<span>{t(lang.labelKey)}</span>
							</SelectItem>
						))}
					</SelectContent>
				</Select>
			</div>
			<div
				className="flex flex-col gap-2"
				data-testid="onboarding-output-picker"
			>
				<label
					className="text-xs font-medium text-muted-foreground"
					htmlFor="onboarding-output-select"
				>
					{t("settings.translationTarget")}
				</label>
				<Select value={outputLanguage} onValueChange={onOutputChange}>
					<SelectTrigger
						id="onboarding-output-select"
						className="w-full"
						aria-label={t("settings.translationTarget")}
					>
						<SelectValue placeholder={t("settings.translationTarget")} />
					</SelectTrigger>
					<SelectContent>
						<SelectItem value="same">
							<span>{t("settings.translationSameAsSpoken")}</span>
						</SelectItem>
						{LANGUAGE_OPTIONS.filter((lang) =>
							TRANSLATION_TARGET_CODES.has(lang.value),
						).map((lang) => (
							<SelectItem key={lang.value} value={lang.value}>
								<span>{t(lang.labelKey)}</span>
							</SelectItem>
						))}
					</SelectContent>
				</Select>
			</div>
		</>
	);
}

export default WelcomeStep;
