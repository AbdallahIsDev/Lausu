/**
 * Locale-aware formatting for the Models surface: model sizes and speeds,
 * VRAM/WER cells, id-derived display names, caught-error text, and the
 * backend's cloud-test failure tokens.
 *
 * Split out of `lib/utils/models.ts`; the barrel (`./models`) re-exports
 * every symbol below, so existing import paths keep resolving.
 */

import { t } from "@/i18n/i18n";
import {
	formatVram as _formatVram,
	formatWer as _formatWer,
} from "@/lib/format";

/**
 * Map the backend's `test_cloud_connection` failure token to the i18n
 * key that explains it in words. The backend deliberately returns a
 * short stable token (`_http_error_message` in
 * `server/handlers/cloud_test_handlers.py`) so the wording stays a
 * renderer concern; rendering the token raw is what produced the
 * meaningless "Connection failed: 400 http_error".
 *
 * `no_api_key` maps to the existing "enter a key first" copy: it means
 * the same thing to the user as the pre-flight guard's message.
 */
export function connectionFailureKey(token: string): string {
	switch (token) {
		case "auth_failed":
			return "models.test.failure.auth";
		case "rate_limited":
			return "models.test.failure.rateLimited";
		case "server_error":
			return "models.test.failure.server";
		case "network_error":
			return "models.test.failure.network";
		case "no_api_key":
			return "models.test.needApiKey";
		default:
			return "models.test.failure.http";
	}
}

const MODEL_SIZE_NORMALIZER = /^(?:~|≈)?\s*(\d+(?:[.,]\d+)?)\s*([A-Za-z]+)$/;
const MODEL_SIZE_UNITS = ["B", "KB", "MB", "GB", "TB"] as const;

function formatSizeMantissa(value: number): string {
	if (value >= 100) return String(Math.round(value));
	const oneDecimal = value.toFixed(1);
	return oneDecimal.endsWith(".0") ? oneDecimal.slice(0, -2) : oneDecimal;
}

export function formatModelSize(size: string): string {
	const trimmed = size.trim();
	if (trimmed === "Variable") return t("models.variable");
	const match = MODEL_SIZE_NORMALIZER.exec(trimmed);
	if (!match) return trimmed;
	// optional, hence the explicit guard before formatting).
	const [, number, unit] = match;
	if (number === undefined || unit === undefined) return trimmed;
	const unitIndex = MODEL_SIZE_UNITS.indexOf(
		unit.toUpperCase() as (typeof MODEL_SIZE_UNITS)[number],
	);
	if (unitIndex < 0) return `${number} ${unit.toUpperCase()}`;
	// Promote units so the number never exceeds three digits
	// ("1297 MB" -> "1.3 GB"); the largest unit keeps its mantissa.
	let value = Number(number.replace(",", "."));
	let idx = unitIndex;
	while (value >= 1000 && idx < MODEL_SIZE_UNITS.length - 1) {
		value /= 1024;
		idx += 1;
	}
	let mantissa = formatSizeMantissa(value);
	// Rounding up to 1000 (e.g. 999.6) earns one more promotion.
	if (mantissa === "1000" && idx < MODEL_SIZE_UNITS.length - 1) {
		value /= 1024;
		idx += 1;
		mantissa = formatSizeMantissa(value);
	}
	return `${mantissa} ${MODEL_SIZE_UNITS[idx]}`;
}

const SPEED_I18N_MAP: Record<string, string> = {
	Fastest: "models.speed.fastest",
	Fast: "models.speed.fast",
	Medium: "models.speed.medium",
	Slow: "models.speed.slow",
	Variable: "models.speed.variable",
};

/**
 * Capitalize the first letter of a word ("fast" → "Fast"). Defensive:
 * backend catalog entries may omit the field (ERR-1: qwen catalog-only
 */
function capitalizeFirst(value: string | null | undefined): string {
	if (typeof value !== "string") return "";
	return value.length > 0
		? value.charAt(0).toUpperCase() + value.slice(1)
		: value;
}

/**
 * Format a speed rating for display. Accepts both the legacy
 * capitalized source values ("Fast", "Fastest") and the backend
 */
export function formatModelSpeed(speed: string | null | undefined): string {
	if (typeof speed !== "string" || speed.length === 0) return "";
	const key = SPEED_I18N_MAP[speed] ?? SPEED_I18N_MAP[capitalizeFirst(speed)];
	return key ? t(key) : capitalizeFirst(speed);
}

// `voice_typer/client/src`, so there is nothing to wire, the helper
export function formatVram(mb: number): string {
	return _formatVram(mb);
}

/**
 * Re-export of the locale-aware WER percent formatter (see lib/format.ts).
 */
export function formatWer(wer: number): string {
	return _formatWer(wer);
}

/**
 * : format an unknown caught value as a user-friendly string.
 *
 */
export function formatErrorMessage(
	err: unknown,
	fallback: string = t("models.errors.unknown"),
): string {
	if (err instanceof Error) {
		return err.message || fallback;
	}
	if (typeof err === "string") {
		return err || fallback;
	}
	if (err && typeof err === "object") {
		const obj = err as { _error?: unknown; message?: unknown; error?: unknown };
		if (typeof obj._error === "string" && obj._error) return obj._error;
		if (typeof obj.message === "string" && obj.message) return obj.message;
		if (typeof obj.error === "string" && obj.error) return obj.error;
	}
	return fallback;
}

export function formatModelDisplayName(rawId: string): string {
	return rawId
		.split("-")
		.filter((part) => part.length > 0)
		.map((part) => part.charAt(0).toUpperCase() + part.slice(1))
		.join(" ");
}

// Words that stay uppercase when a technical id is rendered as a label, and
// brand spellings that a simple Title Case pass would get wrong.
const LABEL_ACRONYMS: ReadonlySet<string> = new Set([
	"stt",
	"tts",
	"llm",
	"api",
	"ai",
	"gpt",
]);
const LABEL_SPELLINGS: Record<string, string> = {
	openai: "OpenAI",
	// The plugin is presented by its product name, not its vendor id; this
	// also relabels legacy history rows written as `anthropic-stt-web`.
	anthropic: "Claude",
};

/**
 * User-facing label for the engine that produced a transcription, used by
 * History and Recent Activity. `google-stt-web` → `Google STT`: the `web`
 * suffix is an internal marker for browser plugins and is never shown, the
 * plugin name comes from the same words the sidebar caption uses, and
 * acronyms keep their casing (C-UI-1).
 */
export function formatSourceDisplayName(
	rawId: string | null | undefined,
): string {
	const trimmed = rawId?.trim();
	if (!trimmed) return "";
	return trimmed
		.split(/[-\s]+/)
		.filter((part) => part.length > 0 && part.toLowerCase() !== "web")
		.map((part) => {
			const lower = part.toLowerCase();
			if (LABEL_ACRONYMS.has(lower)) return lower.toUpperCase();
			if (LABEL_SPELLINGS[lower]) return LABEL_SPELLINGS[lower];
			return part.charAt(0).toUpperCase() + part.slice(1);
		})
		.join(" ");
}
