// DEV-only key inspector (DebugPanel section): shows the last keyboard
// event and the help matchers' verdicts for it. Listeners live only while
// this component is mounted (panel section expanded); nothing persists.
import { useEffect, useRef, useState } from "react";
import { isHelpCloseKey, matchesOpenHelp } from "@/components/hotkey/shortcuts";

type PressCategory =
	| "question-alone"
	| "question-shift"
	| "escape-alone"
	| "escape-shift";

const CATEGORY_LABELS: Record<PressCategory, string> = {
	"question-alone": "? alone",
	"question-shift": "Shift+?",
	"escape-alone": "Escape alone",
	"escape-shift": "Shift+Escape",
};

interface KeySnapshot {
	seq: number;
	type: "down" | "up";
	key: string;
	code: string;
	keyCode: number;
	shift: boolean;
	ctrl: boolean;
	alt: boolean;
	meta: boolean;
	repeat: boolean;
	isComposing: boolean;
	target: string;
	activeElement: string;
	captureDefaultPrevented: boolean | null;
	bubbleDefaultPrevented: boolean | null;
	captureStopped: boolean | null;
	bubbleStopped: boolean | null;
	wouldOpenHelp: boolean;
	wouldCloseHelp: boolean;
	overlayBefore: boolean | null;
	overlayAfter: boolean | null;
}

function describeTarget(target: EventTarget | null): string {
	if (target == null) return "—";
	if (target === window) return "window";
	if (target === document) return "#document";
	if (target instanceof Element) {
		const id = target.id ? `#${target.id}` : "";
		const rawClass =
			typeof target.className === "string" ? target.className : "";
		const classes = rawClass.trim().split(/\s+/).filter(Boolean).slice(0, 3);
		const cls = classes.length > 0 ? `.${classes.join(".")}` : "";
		return `${target.tagName.toLowerCase()}${id}${cls}`;
	}
	return String(target);
}

function overlayPresent(): boolean {
	return document.querySelector('[role="dialog"]') !== null;
}

// Press category from snapshot fields (the event object may be gone later).
function categoryForSnapshot(snap: KeySnapshot): PressCategory | null {
	if (snap.isComposing) return null;
	if (snap.key === "Escape") {
		return snap.shift ? "escape-shift" : "escape-alone";
	}
	const isQuestion =
		snap.key === "?" ||
		snap.key === "؟" ||
		(snap.code === "Slash" && snap.shift);
	if (!isQuestion) return null;
	return snap.shift ? "question-shift" : "question-alone";
}

function boolText(value: boolean | null): string {
	if (value === null) return "—";
	return value ? "yes" : "no";
}

function summaryLine(snap: KeySnapshot): string {
	return `${snap.type} key=${snap.key} code=${snap.code} shift=${snap.shift} composing=${snap.isComposing}`;
}

export function KeyInspector() {
	const [last, setLast] = useState<KeySnapshot | null>(null);
	const [byCategory, setByCategory] = useState<
		Record<PressCategory, KeySnapshot | null>
	>({
		"question-alone": null,
		"question-shift": null,
		"escape-alone": null,
		"escape-shift": null,
	});
	const seqRef = useRef(0);
	const captureRef = useRef(new WeakMap<KeyboardEvent, KeySnapshot>());
	const timerRef = useRef<number | null>(null);

	useEffect(() => {
		const build = (
			e: KeyboardEvent,
			phase: "capture" | "bubble",
		): KeySnapshot => {
			const prior = captureRef.current.get(e);
			const snap: KeySnapshot = {
				seq: prior?.seq ?? ++seqRef.current,
				type: e.type === "keyup" ? "up" : "down",
				key: e.key,
				code: e.code,
				keyCode: e.keyCode,
				shift: e.shiftKey,
				ctrl: e.ctrlKey,
				alt: e.altKey,
				meta: e.metaKey,
				repeat: e.repeat,
				isComposing: e.isComposing,
				target: describeTarget(e.target),
				activeElement: describeTarget(document.activeElement),
				captureDefaultPrevented:
					phase === "capture"
						? e.defaultPrevented
						: (prior?.captureDefaultPrevented ?? null),
				bubbleDefaultPrevented: phase === "bubble" ? e.defaultPrevented : null,
				captureStopped:
					phase === "capture"
						? e.cancelBubble === true
						: (prior?.captureStopped ?? null),
				bubbleStopped: phase === "bubble" ? e.cancelBubble === true : null,
				wouldOpenHelp: matchesOpenHelp(e),
				wouldCloseHelp: isHelpCloseKey(e),
				overlayBefore:
					phase === "capture"
						? overlayPresent()
						: (prior?.overlayBefore ?? null),
				overlayAfter: null,
			};
			if (phase === "capture") captureRef.current.set(e, snap);
			return snap;
		};

		const publish = (snap: KeySnapshot) => {
			setLast(snap);
			const category = categoryForSnapshot(snap);
			if (category) {
				setByCategory((prev) => ({ ...prev, [category]: snap }));
			}
		};

		const onCapture = (e: KeyboardEvent) => publish(build(e, "capture"));
		const onBubble = (e: KeyboardEvent) => {
			const snap = build(e, "bubble");
			publish(snap);
			// Observed-after probe runs a tick later, once app handlers settle.
			timerRef.current = window.setTimeout(() => {
				const present = overlayPresent();
				setLast((prev) =>
					prev && prev.seq === snap.seq
						? { ...prev, overlayAfter: present }
						: prev,
				);
				setByCategory((prev) => {
					const next = { ...prev };
					for (const cat of Object.keys(next) as PressCategory[]) {
						const entry = next[cat];
						if (entry && entry.seq === snap.seq) {
							next[cat] = { ...entry, overlayAfter: present };
						}
					}
					return next;
				});
			}, 0);
		};

		for (const type of ["keydown", "keyup"] as const) {
			window.addEventListener(type, onCapture, { capture: true });
			window.addEventListener(type, onBubble, { capture: false });
		}
		return () => {
			for (const type of ["keydown", "keyup"] as const) {
				window.removeEventListener(type, onCapture, { capture: true });
				window.removeEventListener(type, onBubble, { capture: false });
			}
			if (timerRef.current !== null) window.clearTimeout(timerRef.current);
		};
	}, []);

	const rows: Array<[string, string]> = last
		? [
				["Type", last.type],
				["Key", last.key],
				["Code", last.code],
				["keyCode", String(last.keyCode)],
				["Shift", boolText(last.shift)],
				["Ctrl", boolText(last.ctrl)],
				["Alt", boolText(last.alt)],
				["Meta", boolText(last.meta)],
				["Repeat", boolText(last.repeat)],
				["Composing", boolText(last.isComposing)],
				["Target", last.target],
				["Active element", last.activeElement],
				[
					"defaultPrevented (capture → bubble)",
					`${boolText(last.captureDefaultPrevented)} → ${boolText(last.bubbleDefaultPrevented)}`,
				],
				[
					"Propagation stopped (capture → bubble)",
					`${boolText(last.captureStopped)} → ${boolText(last.bubbleStopped)}`,
				],
				["Would open help (matcher)", boolText(last.wouldOpenHelp)],
				["Would close help (matcher)", boolText(last.wouldCloseHelp)],
				["Dialog observed before", boolText(last.overlayBefore)],
				["Dialog observed after (tick)", boolText(last.overlayAfter)],
			]
		: [];

	return (
		<section
			data-testid="key-inspector"
			aria-label="Key inspector (dev)"
			className="px-3 py-2"
		>
			<div className="mb-1 text-[11px] font-medium text-muted-foreground">
				Key inspector
			</div>
			<div className="mb-2 text-[11px] text-muted-foreground">
				Live while expanded. Last event per press type:
			</div>
			{(Object.keys(CATEGORY_LABELS) as PressCategory[]).map((cat) => {
				const snap = byCategory[cat];
				return (
					<div
						key={cat}
						data-testid={`key-inspector-row-${cat}`}
						className="flex items-baseline justify-between gap-2 py-0.5 text-[11px]"
					>
						<span className="shrink-0 font-medium">{CATEGORY_LABELS[cat]}</span>
						<span className="min-w-0 truncate text-muted-foreground">
							{snap ? summaryLine(snap) : "no event yet"}
						</span>
					</div>
				);
			})}
			<div data-testid="key-inspector-last" className="mt-2">
				{last ? (
					<table className="w-full border-collapse text-[11px]">
						<tbody>
							{rows.map(([label, value]) => (
								<tr key={label} className="border-t border-border/8">
									<td className="py-0.5 pr-2 font-medium text-muted-foreground">
										{label}
									</td>
									<td className="py-0.5 break-all">{value}</td>
								</tr>
							))}
						</tbody>
					</table>
				) : (
					<div className="text-[11px] text-muted-foreground">
						No key event yet
					</div>
				)}
			</div>
		</section>
	);
}
