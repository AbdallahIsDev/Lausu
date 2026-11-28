import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const { callMock, hookState } = vi.hoisted(() => ({
	callMock: vi.fn(),
	hookState: {
		status: "idle",
		error: null,
		isReady: false,
		progress: null,
		outdatedInfo: null,
		speedBytesPerSec: null,
		etaSeconds: null,
		failureReason: null,
	} as {
		status: string;
		error: string | null;
		isReady: boolean;
		progress: number | null;
		outdatedInfo: { version: string; min_proto_version: number } | null;
		speedBytesPerSec: number | null;
		etaSeconds: number | null;
		failureReason: string | null;
	},
}));

vi.mock("@/hooks/usePython", () => ({ usePython: () => ({ call: callMock }) }));
vi.mock("@/hooks/useOfflinePackDownload", () => ({
	useOfflinePackDownload: () => hookState,
}));
vi.mock("@hugeicons/react", () => ({ HugeiconsIcon: () => null }));
vi.mock("@hugeicons/core-free-icons", () => ({ CircleQuestionMarkIcon: {} }));

import OfflinePackSection from "@/components/settings/OfflinePackSection";

function setHook(partial: Partial<typeof hookState>) {
	Object.assign(hookState, {
		status: "idle",
		error: null,
		isReady: false,
		progress: null,
		outdatedInfo: null,
		speedBytesPerSec: null,
		etaSeconds: null,
		failureReason: null,
		...partial,
	});
}

beforeEach(() => {
	callMock.mockReset();
	callMock.mockResolvedValue({ offline_pack: { state: "missing" } });
	setHook({});
});
afterEach(cleanup);

describe("OfflinePackSection first-launch states", () => {
	it("names what is needed, its size and that it is automatic", async () => {
		setHook({ status: "missing" });
		render(<OfflinePackSection />);
		expect(
			await screen.findByText(
				"Local dictation needs the offline speech engine (~118 MB). It downloads automatically.",
			),
		).toBeInTheDocument();
		expect(screen.getByRole("status")).toHaveTextContent(
			"Local dictation needs",
		);
	});

	it("shows a specific hash-mismatch reason with a keyboard-reachable Retry", async () => {
		setHook({ status: "failed", failureReason: "sha256_mismatch" });
		render(<OfflinePackSection />);
		expect(
			await screen.findByText(
				"The downloaded pack failed its integrity check and was discarded. Try again.",
			),
		).toBeInTheDocument();
		const retry = screen.getByRole("button", {
			name: "Download the offline speech engine pack",
		});
		expect(retry).toHaveTextContent("Retry download");
		expect(retry).not.toBeDisabled();
		expect(retry).toHaveAttribute("aria-label");
	});

	it("keeps the help line AFTER the persistent action control", async () => {
		setHook({ status: "missing" });
		render(<OfflinePackSection />);
		await waitFor(() =>
			expect(screen.getByRole("status")).toHaveTextContent(
				"Local dictation needs the offline speech engine",
			),
		);
		const button = screen.getByRole("button", {
			name: "Download the offline speech engine pack",
		});
		const help = screen.getByRole("status");
		expect(
			button.compareDocumentPosition(help) & Node.DOCUMENT_POSITION_FOLLOWING,
		).toBeTruthy();
	});
});
