// Shared ASR transcription-language options.
// Single source of truth for the language codes the backend accepts
// (`config.language`) and their i18n label keys. Used by:
//   - the Settings transcription-language select
//     (PostProcessingSettingsSection)
// Dropdown option labels are translated at render time so they follow
// the user's chosen UI language. No `description` field is set on any
// entry, earlier versions shipped inconsistent per-language
// descriptions (only English and Auto-detect had them), which made the
// dropdown look broken in other languages. Descriptions were removed
// entirely for consistency.
export const LANGUAGE_OPTIONS = [
	{ value: "auto", labelKey: "settings.languageAutoDetect" },
	// The app's 8 UI locales lead, in the same order as
	// `SUPPORTED_LOCALES` (i18n/locale.ts): English first, then by global
	// speaker population. The JSON `settings.language*` key blocks mirror
	// this sequence, so keep the two in step.
	{ value: "en", labelKey: "settings.languageEnglish" },
	{ value: "zh", labelKey: "settings.languageChinese" },
	{ value: "hi", labelKey: "settings.languageHindi" },
	{ value: "es", labelKey: "settings.languageSpanish" },
	{ value: "ar", labelKey: "settings.languageArabic" },
	{ value: "fr", labelKey: "settings.languageFrench" },
	{ value: "ru", labelKey: "settings.languageRussian" },
	{ value: "de", labelKey: "settings.languageGerman" },
	// Remaining ASR languages the backend accepts, in their existing
	// relative order.
	{ value: "pt", labelKey: "settings.languagePortuguese" },
	{ value: "ja", labelKey: "settings.languageJapanese" },
	{ value: "ko", labelKey: "settings.languageKorean" },
	{ value: "it", labelKey: "settings.languageItalian" },
	{ value: "nl", labelKey: "settings.languageDutch" },
	{ value: "pl", labelKey: "settings.languagePolish" },
	{ value: "tr", labelKey: "settings.languageTurkish" },
	{ value: "vi", labelKey: "settings.languageVietnamese" },
	{ value: "th", labelKey: "settings.languageThai" },
	{ value: "id", labelKey: "settings.languageIndonesian" },
	{ value: "sv", labelKey: "settings.languageSwedish" },
	{ value: "da", labelKey: "settings.languageDanish" },
	{ value: "fi", labelKey: "settings.languageFinnish" },
	{ value: "no", labelKey: "settings.languageNorwegian" },
	{ value: "cs", labelKey: "settings.languageCzech" },
	{ value: "ro", labelKey: "settings.languageRomanian" },
	{ value: "hu", labelKey: "settings.languageHungarian" },
	{ value: "el", labelKey: "settings.languageGreek" },
	{ value: "he", labelKey: "settings.languageHebrew" },
] as const;

/**
 * Output-language targets the local translator supports (ADR-0021 scope
 * lock: the 8 core locales). Shared by the Settings output-language
 * select and the onboarding welcome step.
 */
export const TRANSLATION_TARGET_CODES: ReadonlySet<string> = new Set([
	"en",
	"zh",
	"hi",
	"es",
	"ar",
	"fr",
	"ru",
	"de",
]);

/**
 * Codes models declare in their published language lists
 * (`model_language_support.py`: Parakeet 25, Qwen3 30) that the spoken
 * dropdowns above do not offer. Label keys only — dropdown membership
 * stays `LANGUAGE_OPTIONS` above; these exist so a model row can name
 * every language its model declares.
 */
const MODEL_ONLY_LANGUAGE_LABEL_KEYS: Readonly<Record<string, string>> = {
	bg: "settings.languageBulgarian",
	hr: "settings.languageCroatian",
	et: "settings.languageEstonian",
	lv: "settings.languageLatvian",
	lt: "settings.languageLithuanian",
	mt: "settings.languageMaltese",
	sk: "settings.languageSlovak",
	sl: "settings.languageSlovenian",
	uk: "settings.languageUkrainian",
	yue: "settings.languageCantonese",
	fil: "settings.languageFilipino",
	fa: "settings.languagePersian",
	ms: "settings.languageMalay",
	mk: "settings.languageMacedonian",
};

/** Code → i18n label-key lookup for display (formatLanguage). */
export const LANGUAGE_LABEL_KEYS: Readonly<Record<string, string>> = {
	...Object.fromEntries(
		LANGUAGE_OPTIONS.map(({ value, labelKey }) => [value, labelKey]),
	),
	...MODEL_ONLY_LANGUAGE_LABEL_KEYS,
};
