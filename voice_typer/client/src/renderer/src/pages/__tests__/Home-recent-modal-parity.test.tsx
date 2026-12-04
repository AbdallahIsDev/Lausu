/**
 * Home and History must open the SAME transcript modal with the SAME data.
 *
 * The Home list used to pass no full-record fetcher, so its viewer only had
 * the truncated list text: the Final / Original / Compare control never
 * rendered, even for a translated row. These tests pin both entry points.
 */
import {
	cleanup,
	fireEvent,
	render,
	screen,
	waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
	hugeiconsCoreMock,
	hugeiconsReactMock,
	navigationMock,
	pythonMock,
	resetStableMocks,
	sonnerMock,
	stableMocks,
} from "@/__tests__/helpers/stableMocks";
import { TooltipProvider } from "@/components/ui/tooltip";
import { t } from "@/i18n/i18n";
import { RECENT_CACHE_KEY } from "@/pages/home/lib/constants";
import type { HistoryRecord } from "@/types/ipc";

const { mockCall } = stableMocks;

vi.mock("@/hooks/usePython", () => pythonMock());
vi.mock("sonner", () => sonnerMock());
vi.mock("@hugeicons/react", () => hugeiconsReactMock());
vi.mock("@hugeicons/core-free-icons", () => hugeiconsCoreMock());
vi.mock("@/hooks/useNavigation", () => navigationMock());

const RECORD: HistoryRecord = {
	id: 42,
	text: "Truncated preview of the final text.",
	timestamp: "2026-12-03 23:01:00",
	duration: 372,
	model: "ChatGPT STT",
	device: "plugin",
	word_count: 1038,
	char_count: 5462,
	favorite: 0,
	language: "ar",
};

const FULL = {
	id: 42,
	text: "The full final text, longer than the preview.",
	original_text: "The full ORIGINAL text before translation.",
};

function seedRecent() {
	window.localStorage.setItem(RECENT_CACHE_KEY, JSON.stringify([RECORD]));
}

beforeEach(() => {
	resetStableMocks();
	window.localStorage.clear();
	seedRecent();
	mockCall.mockImplementation((command: string) => {
		if (command === "get_transcription_text") return Promise.resolve(FULL);
		// Home asks for a bare array (`HistoryRecord[]`), not a page object.
		if (command === "get_history") return Promise.resolve([RECORD]);
		if (command === "get_today_stats") {
			return Promise.resolve({
				count: 1,
				chars: 5462,
				word_count: 1038,
				duration: 372,
			});
		}
		return Promise.resolve(null);
	});
});

afterEach(() => {
	cleanup();
	window.localStorage.clear();
});

describe("Home recent-activity modal", () => {
	it("shows the Final / Original / Compare control from the Home list", async () => {
		const { default: Home } = await import("@/pages/Home");
		render(
			<TooltipProvider>
				<Home />
			</TooltipProvider>,
		);

		// Under a loaded renderer worker the dynamic import and the first
		// React commit can exceed the default 1 s findBy/waitFor window.
		// Keep the assertions strict; only give the async UI enough time.
		const row = await screen.findByText(RECORD.text, undefined, {
			timeout: 5000,
		});
		fireEvent.click(row);

		await waitFor(
			() => {
				expect(screen.getByText(FULL.text)).toBeTruthy();
			},
			{ timeout: 5000 },
		);
		// The segmented control only exists when the row carried an original.
		const dialog = screen.getByRole("dialog");
		const { within } = await import("@testing-library/react");
		expect(
			within(dialog).getByRole("radio", { name: t("history.viewFinal") }),
		).toBeTruthy();
		expect(
			within(dialog).getByRole("radio", { name: t("history.viewOriginal") }),
		).toBeTruthy();
		expect(
			within(dialog).getByRole("radio", { name: t("history.viewCompare") }),
		).toBeTruthy();
	});
});
