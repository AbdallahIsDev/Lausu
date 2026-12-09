import {
	cleanup,
	fireEvent,
	render,
	screen,
	waitFor,
} from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import {
	DistilledTag,
	LanguageScopeTag,
	languageScopeKind,
} from "@/components/models/ModelMetaIconTags";
import { TooltipProvider } from "@/components/ui/tooltip";

// The chip's icon is the only visual; the glyph identity is asserted
// through the shared hugeicons mock's data-name attribute.
vi.mock("@hugeicons/react", () => ({
	HugeiconsIcon: ({
		icon,
	}: {
		children?: React.ReactNode;
		icon?: { name?: string };
	}) => (
		<span data-testid="hugeicon" data-name={icon?.name}>
			{""}
		</span>
	),
}));

vi.mock("@hugeicons/core-free-icons", async () => {
	const { createHugeiconsMock } = await import(
		"@/__tests__/helpers/hugeicons-mock"
	);
	return createHugeiconsMock();
});

/** Wrap in the shared TooltipProvider the App root mounts. */
function renderChip(node: React.ReactNode) {
	return render(<TooltipProvider delayDuration={200}>{node}</TooltipProvider>);
}

// nvidia/parakeet-tdt-0.6b-v3's published list, mirrored from
// `voice_typer/server/model_language_support.py` PARAKEET_LANGUAGES.
const PARAKEET_CODES = [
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
];

describe("metadata icon chips, icon-only with a hover/focus tooltip", () => {
	afterEach(() => cleanup());

	it("null (declared all languages) renders a globe chip labelled 'Multilingual'", () => {
		// Backend `supported_languages=None` means "every language the
		// decode accepts" (Whisper) — the onboarding badge reads the
		// same case as "Multilingual", so the chip keeps that wording.
		renderChip(<LanguageScopeTag languages={null} />);
		const chip = screen.getByRole("button", { name: "Multilingual" });
		expect(chip.querySelector('[data-testid="hugeicon"]')).toHaveAttribute(
			"data-name",
			"Globe02Icon",
		);
		// Icon-only: the chip's own subtree carries no visible text.
		expect(chip.textContent).toBe("");
	});

	it("a declared list renders a globe chip naming the languages", () => {
		renderChip(<LanguageScopeTag languages={["en", "ar"]} />);
		const chip = screen.getByRole("button", {
			name: "Supported languages: English, Arabic",
		});
		expect(chip.querySelector('[data-testid="hugeicon"]')).toHaveAttribute(
			"data-name",
			"Globe02Icon",
		);
		expect(chip.textContent).toBe("");
	});

	it("a long declared list truncates the tooltip but keeps the full list accessible", async () => {
		renderChip(<LanguageScopeTag languages={PARAKEET_CODES} />);
		const chip = screen.getByRole("button", { name: /Supported languages:/ });
		// Accessible name carries EVERY declared language, first to last.
		const aria = chip.getAttribute("aria-label") ?? "";
		expect(aria).toContain("Bulgarian");
		expect(aria).toContain("Ukrainian");
		// Tooltip shows the first names plus the "+N more" remainder.
		chip.focus();
		const tip = await screen.findByRole("tooltip");
		expect(tip.textContent).toContain("Bulgarian");
		expect(tip.textContent).toContain("+19 more");
		expect(tip.textContent).not.toContain("Ukrainian");
	});

	it("the zh entry reads 'Chinese (Mandarin)' in a language list", () => {
		renderChip(<LanguageScopeTag languages={["zh", "en"]} />);
		expect(
			screen.getByRole("button", {
				name: "Supported languages: Chinese (Mandarin), English",
			}),
		).toBeInTheDocument();
	});

	it("English-only renders the 'Aa' text glyph chip", () => {
		renderChip(<LanguageScopeTag languages={["en"]} />);
		const chip = screen.getByRole("button", { name: "English Only" });
		expect(chip.querySelector('[data-testid="hugeicon"]')).toHaveAttribute(
			"data-name",
			"TextFontIcon",
		);
	});

	it("undeclared support (undefined or empty) renders no chip at all", () => {
		const { unmount } = renderChip(<LanguageScopeTag languages={undefined} />);
		expect(screen.queryByRole("button")).toBeNull();
		unmount();
		renderChip(<LanguageScopeTag languages={[]} />);
		expect(screen.queryByRole("button")).toBeNull();
	});

	it("languageScopeKind classifies declared-all, english-only, list, undeclared", () => {
		expect(languageScopeKind(null)).toBe("all");
		expect(languageScopeKind(["en"])).toBe("english-only");
		expect(languageScopeKind(["en", "ar"])).toBe("list");
		expect(languageScopeKind(undefined)).toBeNull();
		expect(languageScopeKind([])).toBeNull();
	});

	it("the distilled chip is a flask labelled 'Distilled'", () => {
		renderChip(<DistilledTag />);
		const chip = screen.getByRole("button", { name: "Distilled" });
		expect(chip.querySelector('[data-testid="hugeicon"]')).toHaveAttribute(
			"data-name",
			"FlaskConicalIcon",
		);
	});

	// There is deliberately no cloud chip: its only caller was the Cloud
	// Models tab, where every row is a cloud model, so the chip plus its
	// "Cloud" tooltip only restated the tab. And no speed chip: every
	// model row carried the same bolt, which told the user nothing.
	// These guards keep both from being reintroduced on their own.
	it("exports no cloud or speed chip", async () => {
		const mod = await import("@/components/models/ModelMetaIconTags");
		expect("CloudTag" in mod).toBe(false);
		expect("SpeedTag" in mod).toBe(false);
	});

	it("clicking the globe chip while hovered keeps its tooltip open; leaving closes", async () => {
		renderChip(<LanguageScopeTag languages={null} />);
		const chip = screen.getByRole("button", { name: "Multilingual" });
		fireEvent.pointerMove(chip, { pointerType: "mouse" });
		await screen.findByRole("tooltip");

		fireEvent.pointerDown(chip, { pointerType: "mouse" });
		fireEvent.click(chip);
		expect(screen.getByRole("tooltip")).toBeInTheDocument();

		fireEvent.pointerLeave(chip, { pointerType: "mouse" });
		fireEvent.pointerMove(document, {
			pointerType: "mouse",
			clientX: 999,
			clientY: 999,
		});
		await waitFor(() =>
			expect(chip.getAttribute("aria-describedby")).toBeFalsy(),
		);
	});

	it("focusing a chip opens a tooltip carrying the same meaning", async () => {
		renderChip(<LanguageScopeTag languages={["en", "ar"]} />);
		screen
			.getByRole("button", {
				name: "Supported languages: English, Arabic",
			})
			.focus();
		// Radix opens on focus as well as hover, so the tooltip text is
		// assertable without synthetic pointer events.
		const tip = await screen.findByRole("tooltip");
		expect(tip.textContent).toContain("Supported languages: English, Arabic");
	});
});
