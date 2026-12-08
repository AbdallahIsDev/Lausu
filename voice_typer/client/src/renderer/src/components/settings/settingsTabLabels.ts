// One label universe for Settings search: the hub filters rows by these
// strings, the section pages use the SAME set for the empty-banner
// sentinel, auto-switch and cross-section results (useSettingsSearch).
// Text removed from the hub rows (descriptions, current values, old page
// names) remains here as a search keyword so queries still find things.

import { APP_NAME } from "@/branding";
import { t } from "@/i18n/i18n";
import type { SettingsHubPage } from "./settingsSections";

export function getSectionLabels(): Record<SettingsHubPage, string[]> {
	return {
		settingsGeneral: [
			t("settings.generalOverlayTitle"),
			t("settings.generalOverlayDescription"),
			// General + Overlay controls, preserved as keywords.
			t("settings.general"),
			t("settings.launchAtLogin"),
			t("settings.fastStartup"),
			t("settings.appLanguage"),
			t("settings.notifications"),
			t("settings.bubbleSettings"),
			t("settings.bubbleSettingsDescription"),
			t("settings.bubbleBehaviorLabel"),
			t("settings.bubblePositionLabel"),
			t("settings.showOnAppStartup"),
			t("settings.dragToMove"),
			t("settings.bubbleMicButton"),
			t("settings.bubbleShowRecordingTimer"),
			t("settings.screenshotBeta"),
		],
		settingsHotkeys: [
			t("settings.hotkeysRecordingTitle"),
			t("settings.hotkeysRecordingDescription"),
			t("settings.hotkeySection.recordingTitle"),
			t("settings.hotkeySection.dictationKey"),
			t("settings.hotkeySection.repasteKey"),
			t("settings.hotkeySection.recordingMode"),
			t("settings.hotkeySection.stopOnSilence"),
			t("settings.hotkeySection.escToCancel"),
			t("settings.hotkeySection.autoPaste"),
			t("settings.hotkeySection.soundFeedback"),
			t("settings.hotkeySection.testStartSound"),
			t("settings.hotkeySection.testStopSound"),
			t("settings.hotkeySection.warnPasswordPaste"),
			t("settings.hotkeySection.silenceWarning"),
			t("settings.hotkeySection.maxRecordingTime"),
		],
		settingsTranscription: [
			t("settings.textEnhancementTitle"),
			t("settings.textEnhancementDescription"),
			t("settings.postProcessing"),
			t("settings.transcriptionLanguage"),
			t("settings.translationTarget"),
			t("settings.translationGlossary"),
			t("settings.translationModel"),
			t("settings.translationDownload"),
			t("settings.autoPunctuation"),
			t("settings.textCleanupLabel"),
		],
		settingsAudio: [
			t("settings.audioEnhancement.title"),
			t("settings.audioEnhancement.description"),
			t("settings.audioEnhancement.volumeBackend"),
			t("settings.audioEnhancement.autoDuckVolume"),
			t("settings.audioEnhancement.duckLevel"),
			t("settings.audioEnhancement.microphoneQuality"),
			t("settings.audioEnhancement.hallucinationFilter"),
			t("settings.audioEnhancement.highPassFilter"),
			t("settings.audioEnhancement.noiseSuppression"),
			t("settings.audioEnhancement.noiseGate"),
			t("settings.audioEnhancement.equalizer"),
			t("settings.audioEnhancement.compressor"),
			t("settings.audioEnhancement.limiter"),
			t("settings.audioEnhancement.notchFilter"),
		],
		settingsAppearance: [
			t("settings.appearance.title"),
			t("settings.appearance.description"),
			t("settings.appearance.colorScheme"),
			t("settings.appearance.themePreset"),
			t("settings.appearance.customTheme"),
			t("settings.appearance.textSize"),
		],
		settingsPrivacy: [
			t("settings.privacyConsentTitle"),
			t("settings.privacyConsentDescription"),
			t("settings.privacy.privacyTitle"),
			t("settings.privacy.audioRecoveryTitle"),
			t("settings.privacy.crashRecovery"),
			t("settings.privacy.huggingFaceDownloadsLabel"),
			t("settings.privacy.logTranscriptionsLabel"),
			t("settings.privacy.clipboardSaveRestoreLabel"),
			t("settings.privacy.voiceBiometricLabel"),
			t("settings.privacy.openaiCloudAsrLabel"),
			t("settings.privacy.groqCloudAsrLabel"),
			t("settings.privacy.deepgramCloudAsrLabel"),
			t("settings.privacy.llmTextPolishingLabel"),
			t("settings.privacy.exportAllDataLabel"),
			// About & Privacy is a section of this page; its labels stay
			// searchable here.
			t("aboutAndPrivacy.title"),
			t("aboutAndPrivacy.description", { appName: APP_NAME }),
			t("about.productTagline"),
			t("about.localTitle"),
			t("about.cloudTitle"),
			t("about.version"),
			t("about.checkForUpdates"),
			t("about.audioProcessingTitle"),
			t("about.modelWeightsTitle"),
			t("about.cloudAsrTitle"),
			t("about.voiceBiometricsTitle"),
			t("about.localDataTitle"),
			t("about.thirdPartyTitle"),
			t("about.viewThirdPartyNotices"),
		],
		settingsAdvanced: [
			t("settings.hub.advancedTitle"),
			t("settings.hub.advancedDescription"),
			t("settings.troubleshooting.title"),
			t("settings.troubleshooting.diagnostics"),
			t("settings.troubleshooting.reportBug"),
			...(import.meta.env.DEV
				? [t("settings.troubleshooting.reRunWizard")]
				: []),
			t("settings.troubleshooting.resetAccessibility"),
			t("settings.troubleshooting.resetLinux"),
			t("about.cacheTitle"),
			t("about.updatesTitle"),
		],
		chat: [t("nav.chat"), t("settings.hub.chatDescription"), t("chat.title")],
		providers: [
			t("nav.providers"),
			t("settings.hub.providersDescription"),
			t("providers.title"),
		],
	};
}
