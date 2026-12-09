import { act, cleanup, fireEvent, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { useHelpOverlayShortcut } from "@/hooks/useHelpOverlayShortcut";

afterEach(cleanup);

function renderHook() {
	let api: ReturnType<typeof useHelpOverlayShortcut> | undefined;
	function Probe() {
		const value = useHelpOverlayShortcut();
		api = value;
		return (
			<div data-testid="probe">{value.showHelpOverlay ? "open" : "closed"}</div>
		);
	}
	const view = render(<Probe />);
	return {
		view,
		get api() {
			// Probe always runs during render, so `api` is assigned before
			// any test reads it. A cast (instead of `!`) keeps the getter
			// type-safe under noUncheckedIndexedAccess without a non-null
			// assertion.
			return api as ReturnType<typeof useHelpOverlayShortcut>;
		},
	};
}

function dispatchKey(
	key: string,
	opts: {
		ctrl?: boolean;
		meta?: boolean;
		alt?: boolean;
		shift?: boolean;
		code?: string;
		isComposing?: boolean;
	} = {},
) {
	fireEvent.keyDown(document, {
		key,
		code: opts.code ?? "",
		ctrlKey: opts.ctrl ?? false,
		metaKey: opts.meta ?? false,
		altKey: opts.alt ?? false,
		shiftKey: opts.shift ?? false,
		isComposing: opts.isComposing ?? false,
	});
}

describe("useHelpOverlayShortcut", () => {
	it("opens on bare '?' and closes on Escape", () => {
		const { view } = renderHook();
		expect(view.getByText("closed")).toBeTruthy();
		dispatchKey("?");
		expect(view.getByText("open")).toBeTruthy();
		dispatchKey("Escape");
		expect(view.getByText("closed")).toBeTruthy();
	});

	it("does not open when '?' is pressed with modifiers", () => {
		const { view } = renderHook();
		dispatchKey("?", { ctrl: true });
		dispatchKey("?", { meta: true });
		dispatchKey("?", { alt: true });
		expect(view.getByText("closed")).toBeTruthy();
	});

	it("does not open while focus is in an editable control", () => {
		const { view } = renderHook();
		const input = document.createElement("input");
		document.body.appendChild(input);
		input.focus();
		dispatchKey("?");
		expect(view.getByText("closed")).toBeTruthy();
		input.remove();
	});

	it("does not open while a Radix dialog is open", () => {
		const { view } = renderHook();
		const dialog = document.createElement("div");
		dialog.setAttribute("role", "dialog");
		dialog.setAttribute("data-state", "open");
		document.body.appendChild(dialog);
		dispatchKey("?");
		expect(view.getByText("closed")).toBeTruthy();
		dialog.remove();
		// Once the dialog closes, the shortcut works again.
		dispatchKey("?");
		expect(view.getByText("open")).toBeTruthy();
	});

	it("opens on Arabic-layout ؟ and on physical Slash+Shift, never on plain Slash", () => {
		const arabic = renderHook();
		dispatchKey("؟", { code: "Slash", shift: true });
		expect(arabic.view.getByText("open")).toBeTruthy();
		cleanup();

		const physical = renderHook();
		dispatchKey("/", { code: "Slash", shift: true });
		expect(physical.view.getByText("open")).toBeTruthy();
		cleanup();

		const plain = renderHook();
		dispatchKey("/", { code: "Slash" });
		expect(plain.view.getByText("closed")).toBeTruthy();
	});

	it("does not open while composing (IME owns the keystroke)", () => {
		const { view } = renderHook();
		dispatchKey("?", { isComposing: true });
		dispatchKey("؟", { code: "Slash", shift: true, isComposing: true });
		expect(view.getByText("closed")).toBeTruthy();
	});

	it("does not open while focus is in a textarea or contentEditable", () => {
		const { view } = renderHook();
		const textarea = document.createElement("textarea");
		document.body.appendChild(textarea);
		textarea.focus();
		dispatchKey("?");
		expect(view.getByText("closed")).toBeTruthy();
		textarea.remove();

		const editable = document.createElement("div");
		editable.contentEditable = "true";
		editable.tabIndex = -1;
		// jsdom does not derive isContentEditable from the attribute.
		Object.defineProperty(editable, "isContentEditable", { value: true });
		document.body.appendChild(editable);
		editable.focus();
		dispatchKey("?");
		expect(view.getByText("closed")).toBeTruthy();
		editable.remove();
	});

	it("closes on Shift+Escape but not on Escape during IME composition", () => {
		const { view } = renderHook();
		dispatchKey("?");
		expect(view.getByText("open")).toBeTruthy();
		// Composing: Escape confirms the IME, dialog stays open.
		dispatchKey("Escape", { isComposing: true });
		expect(view.getByText("open")).toBeTruthy();
		dispatchKey("Escape", { shift: true });
		expect(view.getByText("closed")).toBeTruthy();
	});

	it("openHelp/closeHelp callbacks are stable and functional", () => {
		const { api, view } = renderHook();
		const firstOpen = api.openHelp;
		act(() => {
			api.openHelp();
		});
		expect(view.getByText("open")).toBeTruthy();
		expect(api.openHelp).toBe(firstOpen);
		act(() => {
			api.closeHelp();
		});
		expect(view.getByText("closed")).toBeTruthy();
	});
});
