import {
	FlaskConicalIcon,
	Globe02Icon,
	TextFontIcon,
} from "@hugeicons/core-free-icons";
import { HugeiconsIcon, type IconSvgElement } from "@hugeicons/react";
import {
	Tooltip,
	TooltipContent,
	TooltipTrigger,
} from "@/components/ui/tooltip";
import { t } from "@/i18n/i18n";
import { cn, focusRing } from "@/lib/utils";
import { LANGUAGE_LABEL_KEYS } from "@/lib/utils/languages";

// ── Metadata icon chips ────────────────────────────────────────────────
// Language scope (globe = multilingual or a declared language list,
// "Aa" = English-only) and distilled (flask) render as compact
// icon-only chips: the chip carries no visible text, its meaning
// lives in the hover/focus tooltip and in the button's accessible
// name.
// A real <button> trigger (not a span) so keyboard users can Tab to the
// chip and read the same tooltip a mouse user gets on hover.
//
// There is deliberately no "cloud" chip (removed 2026-10-11) and no
// speed chip (removed later): the cloud glyph restated its tab, and
// every row carried the same bolt, so neither told the user anything.

function MetadataIconChip({
	icon,
	label,
	ariaLabel,
	testId,
}: {
	icon: IconSvgElement;
	/** Tooltip text. */
	label: string;
	/** Accessible name; defaults to the tooltip text. */
	ariaLabel?: string;
	testId: string;
}) {
	return (
		<Tooltip>
			<TooltipTrigger asChild>
				<button
					type="button"
					aria-label={ariaLabel ?? label}
					data-testid={testId}
					className={cn(
						"inline-flex size-5 shrink-0 cursor-help items-center justify-center rounded-full border border-border/8 bg-foreground/5 p-0 text-muted-foreground",
						focusRing,
					)}
				>
					<HugeiconsIcon
						icon={icon}
						strokeWidth={2}
						className="h-3.5 w-3.5"
						aria-hidden="true"
					/>
				</button>
			</TooltipTrigger>
			<TooltipContent side="top" align="center" className="max-w-64">
				{label}
			</TooltipContent>
		</Tooltip>
	);
}

/** How many declared languages the tooltip names before "+N more". */
const LANGUAGE_PREVIEW_COUNT = 6;

export type LanguageScopeKind = "all" | "english-only" | "list";

/**
 * Classify a model's declared language support (backend
 * `supported_languages`): `null` = declared all languages,
 * a list = the model's own published list, `undefined`/empty =
 * undeclared (renders nothing — never a guessed tooltip).
 */
export function languageScopeKind(
	languages: readonly string[] | null | undefined,
): LanguageScopeKind | null {
	if (languages === undefined) return null;
	if (languages === null) return "all";
	if (languages.length === 0) return null;
	if (languages.every((code) => code.toLowerCase() === "en")) {
		return "english-only";
	}
	return "list";
}

function languageName(code: string): string {
	const labelKey = LANGUAGE_LABEL_KEYS[code];
	return labelKey ? t(labelKey) : code;
}

/**
 * Globe for multilingual / declared-list models, "Aa" text glyph for
 * English-only ones, nothing when support is undeclared. A declared
 * list names its languages: the tooltip shows the first names plus
 * "+N more", the accessible name carries the full list.
 */
export function LanguageScopeTag({
	languages,
}: {
	languages?: readonly string[] | null;
}) {
	const kind = languageScopeKind(languages);
	if (kind === null) return null;
	if (kind === "all") {
		return (
			<MetadataIconChip
				icon={Globe02Icon}
				label={t("models.card.multilingual")}
				testId="meta-icon-language-multilingual"
			/>
		);
	}
	if (kind === "english-only") {
		return (
			<MetadataIconChip
				icon={TextFontIcon}
				label={t("models.card.englishOnly")}
				testId="meta-icon-language-english-only"
			/>
		);
	}
	const codes = languages ?? [];
	const names = codes.map(languageName);
	const full = t("models.card.supportedLanguages", {
		languages: names.join(", "),
	});
	const truncated = names.length > LANGUAGE_PREVIEW_COUNT;
	const label = truncated
		? t("models.card.supportedLanguagesMore", {
				languages: names.slice(0, LANGUAGE_PREVIEW_COUNT).join(", "),
				count: String(names.length - LANGUAGE_PREVIEW_COUNT),
			})
		: full;
	return (
		<MetadataIconChip
			icon={Globe02Icon}
			label={label}
			ariaLabel={full}
			testId="meta-icon-language-list"
		/>
	);
}

/** Flask: distilled variants. */
export function DistilledTag() {
	return (
		<MetadataIconChip
			icon={FlaskConicalIcon}
			label={t("models.card.distilled")}
			testId="meta-icon-distilled"
		/>
	);
}
