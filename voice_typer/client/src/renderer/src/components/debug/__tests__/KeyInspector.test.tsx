import { act, cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { KeyInspector } from "@/components/debug/KeyInspector";

interface SendInit {
	type?: "keydown" | "keyup";
	key: string;
	code?: string;
	keyCode?: number;
	shiftKey?: boolean;
	ctrlKey?: boolean;
	isComposing?: boolean;
}

function send(target: EventTarget, init: SendInit) {
	const ev = new KeyboardEvent(init.type ?? "keydown", {
		key: init.key,
		code: init.code ?? "",
		shiftKey: init.shiftKey ?? false,
		ctrlKey: init.ctrlKey ?? false,
		bubbles: true,
		cancelable: true,
	});
	Object.defineProperties(ev, {
		keyCode: { value: init.keyCode ?? 0 },
		isComposing: { value: init.isComposing ?? false },
	});
	act(() => {
		target.dispatchEvent(ev);
	});
	return ev;
}

function lastText(): string {
	return screen.getByTestId("key-inspector-last").textContent ?? "";
}

function renderInspector(withDialog = false) {
	const utils = render(
		<div>
			<input id="probe" className="probe-input" defaultValue="secret-text" />
			{withDialog && <div role="dialog" aria-label="probe dialog" />}
			<KeyInspector />
		</div>,
	);
	const input = document.getElementById("probe") as HTMLInputElement;
	input.focus();
	return { ...utils, input };
}

describe("KeyInspector", () => {
	afterEach(() => cleanup());

	it("'?' alone: summary row + matcher says would-open", async () => {
		const { input } = renderInspector();
		send(input, { key: "?", code: "Slash", keyCode: 191 });
		const row = screen.getByTestId("key-inspector-row-question-alone");
		expect(row.textContent).toContain("down");
		expect(row.textContent).toContain("key=?");
		expect(lastText()).toContain("Would open help (matcher)yes");
		expect(lastText()).toContain("Would close help (matcher)no");
		expect(lastText()).toContain("keyCode191");
		// Target summary carries tag/id/class only — never the input's value.
		expect(lastText()).toContain("input#probe");
		expect(lastText()).not.toContain("secret-text");
		await waitFor(() =>
			expect(lastText()).toContain("Dialog observed after (tick)no"),
		);
	});

	it("Shift+'?': lands in the Shift+? row, matcher still would-open", () => {
		const { input } = renderInspector();
		send(input, { key: "?", code: "Slash", shiftKey: true });
		expect(
			screen.getByTestId("key-inspector-row-question-shift").textContent,
		).toContain("key=?");
		expect(
			screen.getByTestId("key-inspector-row-question-alone").textContent,
		).toContain("no event yet");
		expect(lastText()).toContain("Would open help (matcher)yes");
		expect(lastText()).toContain("Shift");
	});

	it("Arabic '؟' alone counts as a help-open press", () => {
		const { input } = renderInspector();
		send(input, { key: "؟", code: "Slash" });
		expect(
			screen.getByTestId("key-inspector-row-question-alone").textContent,
		).toContain("key=؟");
		expect(lastText()).toContain("Would open help (matcher)yes");
	});

	it("plain Slash (no shift, no '?') never would-open and fills no row", () => {
		const { input } = renderInspector();
		send(input, { key: "/", code: "Slash" });
		expect(lastText()).toContain("Would open help (matcher)no");
		expect(
			screen.getByTestId("key-inspector-row-question-alone").textContent,
		).toContain("no event yet");
	});

	it("composing '?' never would-open (IME owns the keystroke)", () => {
		const { input } = renderInspector();
		send(input, { key: "?", code: "Slash", isComposing: true });
		expect(lastText()).toContain("Would open help (matcher)no");
		expect(lastText()).toContain("Composingyes");
		expect(
			screen.getByTestId("key-inspector-row-question-alone").textContent,
		).toContain("no event yet");
	});

	it("Escape alone vs Shift+Escape land in separate rows; both would-close", () => {
		const { input } = renderInspector();
		send(input, { key: "Escape", code: "Escape" });
		expect(
			screen.getByTestId("key-inspector-row-escape-alone").textContent,
		).toContain("key=Escape");
		expect(lastText()).toContain("Would close help (matcher)yes");

		send(input, { key: "Escape", code: "Escape", shiftKey: true });
		expect(
			screen.getByTestId("key-inspector-row-escape-shift").textContent,
		).toContain("shift=true");
		expect(lastText()).toContain("Would close help (matcher)yes");
		// Escape-alone row still holds the earlier press.
		expect(
			screen.getByTestId("key-inspector-row-escape-alone").textContent,
		).toContain("shift=false");
	});

	it("keyup shows Type up in the detailed table", () => {
		const { input } = renderInspector();
		send(input, { type: "keyup", key: "a", code: "KeyA" });
		expect(lastText()).toContain("Typeup");
		expect(lastText()).toContain("Keya");
	});

	it("defaultPrevented compares capture (false) to bubble (true)", () => {
		const { input } = renderInspector();
		input.addEventListener("keydown", (e) => e.preventDefault());
		send(input, { key: "?", code: "Slash" });
		expect(lastText()).toContain("defaultPrevented (capture → bubble)no → yes");
	});

	it("propagation stopped at the target: capture snapshot still shown, bubble unobserved", () => {
		const { input } = renderInspector();
		input.addEventListener("keydown", (e) => e.stopPropagation());
		send(input, { key: "Escape", code: "Escape" });
		expect(lastText()).toContain("Escape");
		expect(lastText()).toContain("defaultPrevented (capture → bubble)no → —");
	});

	it("observed dialog presence: present before and after the tick when a dialog exists", async () => {
		const { input } = renderInspector(true);
		send(input, { key: "Escape", code: "Escape" });
		expect(lastText()).toContain("Dialog observed before");
		await waitFor(() =>
			expect(lastText()).toContain("Dialog observed after (tick)yes"),
		);
	});

	it("unmount removes listeners (later keys do not throw or update)", () => {
		const { input, unmount } = renderInspector();
		send(input, { key: "?", code: "Slash" });
		expect(lastText()).toContain("?");
		unmount();
		expect(screen.queryByTestId("key-inspector")).toBeNull();
		expect(() => send(input, { key: "Escape", code: "Escape" })).not.toThrow();
	});
});
