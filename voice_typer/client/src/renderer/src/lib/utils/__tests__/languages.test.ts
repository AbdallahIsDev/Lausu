import { describe, expect, it } from "vitest";
import {
	LANGUAGE_LABEL_KEYS,
	LANGUAGE_OPTIONS,
	TRANSLATION_TARGET_CODES,
} from "@/lib/utils/languages";

// Union of the backend's published per-model lists
// (`voice_typer/server/model_language_support.py`: PARAKEET_LANGUAGES
// 25 + QWEN3_LANGUAGES 30). Every code a model declares must resolve
// to a localized name, so a model row never falls back to a raw code.
const DECLARED_MODEL_CODES = [
	"bg",
	"hr",
	"cs",
	"da",
	"nl",
	"en",
	"et",
	"fi",
	"fr",
	"de",
	"el",
	"hu",
	"it",
	"lv",
	"lt",
	"mt",
	"pl",
	"pt",
	"ro",
	"sk",
	"sl",
	"es",
	"sv",
	"ru",
	"uk",
	"zh",
	"yue",
	"ar",
	"id",
	"ko",
	"th",
	"vi",
	"ja",
	"tr",
	"hi",
	"ms",
	"fil",
	"fa",
	"mk",
];

describe("language label keys", () => {
	it("every declared model language code resolves to a label key", () => {
		for (const code of DECLARED_MODEL_CODES) {
			expect(LANGUAGE_LABEL_KEYS[code], code).toBeTypeOf("string");
		}
	});

	it("dropdown membership is unchanged: zh appears once, output set stays 8", () => {
		// The spoken-language rename is label-only: `LANGUAGE_OPTIONS`
		// (transcription, 27 + auto) and `TRANSLATION_TARGET_CODES`
		// (output, 8) keep exactly their previous membership.
		const values = LANGUAGE_OPTIONS.map((option) => option.value);
		expect(values.filter((value) => value === "zh")).toHaveLength(1);
		expect(values).toHaveLength(28);
		expect(TRANSLATION_TARGET_CODES.size).toBe(8);
		expect(TRANSLATION_TARGET_CODES.has("zh")).toBe(true);
	});
});
