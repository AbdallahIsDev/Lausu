// Assistant visual for Home explorations (preview only, never audio).
// Ring: organic wobble / rotating gradient. Mascots: 4 SVG blob shapes
// with blinking, pointer-following eyes. Pauses off-screen/hidden;
// prefers-reduced-motion renders static + opacity only.
import { useEffect, useId, useRef, useState } from "react";
import { cn } from "@/lib/utils";
import type { AssistantPreviewState, AssistantVisual } from "./store";

const KEYFRAME_CSS = `
@keyframes hxMorphListening{0%,100%{border-radius:42% 58% 61% 39%/45% 42% 58% 55%}33%{border-radius:58% 42% 39% 61%/42% 58% 42% 58%}66%{border-radius:39% 61% 55% 45%/61% 39% 61% 39%}}
@keyframes hxMorphSpeaking{0%,100%{border-radius:46% 54% 54% 46%/50% 46% 54% 50%}50%{border-radius:54% 46% 46% 54%/46% 54% 46% 54%}}
@keyframes hxSpin{to{transform:rotate(360deg)}}
@keyframes hxBreathe{0%,100%{transform:scale(1)}50%{transform:scale(1.03)}}
@keyframes hxWobble{0%,100%{transform:rotate(-2deg)}50%{transform:rotate(2deg)}}
@keyframes hxSquishRotate{0%{transform:rotate(0deg) scale(1.06,.92)}50%{transform:rotate(180deg) scale(.94,1.05)}100%{transform:rotate(360deg) scale(1.06,.92)}}
@keyframes hxPulse{0%,100%{transform:scale(1)}50%{transform:scale(1.04)}}
@keyframes hxBlink{0%,92%,100%{transform:scaleY(1)}95%{transform:scaleY(.12)}}
.hx-eye{transform-box:fill-box;transform-origin:center;animation:hxBlink 4.6s ease-in-out infinite}
`;

function usePrefersReducedMotion(): boolean {
	const [reduced, setReduced] = useState(
		() =>
			typeof window !== "undefined" &&
			typeof window.matchMedia === "function" &&
			window.matchMedia("(prefers-reduced-motion: reduce)").matches,
	);
	useEffect(() => {
		if (
			typeof window === "undefined" ||
			typeof window.matchMedia !== "function"
		)
			return;
		const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
		const onChange = () => setReduced(mq.matches);
		mq.addEventListener?.("change", onChange);
		return () => mq.removeEventListener?.("change", onChange);
	}, []);
	return reduced;
}

const MASCOT_GRADIENTS: Record<string, [string, string, string]> = {
	clover: ["#34d399", "#10b981", "#059669"],
	flower: ["#f472b6", "#ec4899", "#a855f7"],
	ghost: ["#c4b5fd", "#a78bfa", "#818cf8"],
	square: ["#fbbf24", "#f59e0b", "#fb923c"],
};

function MascotSvg({
	kind,
	state,
	reduced,
	frozen,
	eyeOffset,
	paused,
}: {
	kind: string;
	state: AssistantPreviewState;
	reduced: boolean;
	frozen: boolean;
	eyeOffset: { x: number; y: number };
	paused: boolean;
}) {
	const uid = useId().replace(/[^a-zA-Z0-9]/g, "");
	const gid = `hxg-${kind}-${uid}`;
	const [c1, c2, c3] =
		MASCOT_GRADIENTS[kind] ?? (["#c4b5fd", "#a78bfa", "#818cf8"] as const);
	const anim =
		frozen || reduced
			? undefined
			: state === "idle"
				? "hxBreathe 3s ease-in-out infinite"
				: state === "listening"
					? "hxWobble 2.4s ease-in-out infinite"
					: state === "processing"
						? "hxSquishRotate 2.2s linear infinite"
						: "hxPulse .9s ease-in-out infinite";
	const eyes = (
		<g
			style={{
				transform: `translate(${eyeOffset.x}px, ${eyeOffset.y}px)`,
				transition: "transform 120ms ease-out",
			}}
		>
			<ellipse
				className="hx-eye"
				style={{
					animationPlayState:
						reduced || frozen || paused ? "paused" : undefined,
				}}
				cx="40"
				cy="46"
				rx="4.5"
				ry="6"
				fill="#171717"
			/>
			<ellipse
				className="hx-eye"
				style={{
					animationPlayState:
						reduced || frozen || paused ? "paused" : undefined,
				}}
				cx="60"
				cy="46"
				rx="4.5"
				ry="6"
				fill="#171717"
			/>
			{state === "speaking" && (
				<ellipse cx="50" cy="62" rx="5" ry="3.5" fill="#171717" />
			)}
			{state === "listening" && (
				<path
					d="M43 63 Q50 68 57 63"
					stroke="#171717"
					strokeWidth="2.5"
					fill="none"
					strokeLinecap="round"
				/>
			)}
		</g>
	);
	const petals = [0, 60, 120, 180, 240, 300].map((deg) => (
		<ellipse
			key={deg}
			cx="50"
			cy="28"
			rx="13"
			ry="20"
			fill={`url(#${gid})`}
			transform={`rotate(${deg} 50 50)`}
		/>
	));
	return (
		<svg
			viewBox="0 0 100 100"
			width="100%"
			height="100%"
			aria-hidden="true"
			style={{
				// Play-state rides the shorthand: mixing `animation` with the
				// `animationPlayState` longhand trips React's rerender warning.
				animation: anim
					? `${anim} ${paused ? "paused" : "running"}`
					: undefined,
			}}
		>
			<defs>
				<linearGradient id={gid} x1="0" y1="0" x2="1" y2="1">
					<stop offset="0%" stopColor={c1} />
					<stop offset="55%" stopColor={c2} />
					<stop offset="100%" stopColor={c3} />
				</linearGradient>
			</defs>
			{kind === "clover" && (
				<g fill={`url(#${gid})`}>
					<circle cx="37" cy="37" r="21" />
					<circle cx="63" cy="37" r="21" />
					<circle cx="37" cy="63" r="21" />
					<circle cx="63" cy="63" r="21" />
					<circle cx="50" cy="50" r="20" />
				</g>
			)}
			{kind === "flower" && (
				<g>
					{petals}
					<circle cx="50" cy="50" r="17" fill="#fde68a" />
				</g>
			)}
			{kind === "ghost" && (
				<path
					d="M24 86 V46 a26 26 0 0 1 52 0 V86 l-9-7 -8 7 -9-7 -9 7 -8-7 Z"
					fill={`url(#${gid})`}
				/>
			)}
			{kind === "square" && (
				<rect
					x="17"
					y="17"
					width="66"
					height="66"
					rx="18"
					fill={`url(#${gid})`}
				/>
			)}
			{eyes}
		</svg>
	);
}

function RingVisual({
	mono,
	state,
	reduced,
	frozen,
	paused,
}: {
	mono: boolean;
	state: AssistantPreviewState;
	reduced: boolean;
	frozen: boolean;
	paused: boolean;
}) {
	const animated = !reduced && !frozen && state !== "idle";
	const playState = paused ? "paused" : "running";
	if (state === "processing" && animated) {
		return (
			<div className="relative h-full w-full overflow-hidden rounded-full">
				<div
					className="absolute -inset-[60%]"
					style={{
						background: mono
							? "conic-gradient(from 0deg, transparent, #a3a3a3, #525252, transparent)"
							: "conic-gradient(from 0deg, transparent, #d946ef, #8b5cf6, #22d3ee, transparent)",
						animation: `hxSpin 1.8s linear infinite ${playState}`,
					}}
				/>
				<div
					className="absolute inset-[14%] rounded-full"
					style={{
						background: mono
							? "radial-gradient(circle at 35% 30%, #e5e5e5, #737373)"
							: "radial-gradient(circle at 35% 30%, #f0abfc, #8b5cf6 60%, #22d3ee)",
					}}
				/>
			</div>
		);
	}
	const morph =
		state === "listening"
			? "hxMorphListening 4s ease-in-out infinite"
			: state === "speaking"
				? "hxMorphSpeaking 1.3s ease-in-out infinite"
				: undefined;
	return (
		<div
			className="relative h-full w-full"
			style={{
				animation: animated && morph ? `${morph} ${playState}` : undefined,
				opacity: state === "idle" ? 0.5 : 1,
				borderRadius: "46% 54% 54% 46% / 50% 46% 54% 50%",
				background: mono
					? "radial-gradient(circle at 35% 30%, #d4d4d4, #737373 70%)"
					: "radial-gradient(circle at 32% 28%, #f9a8d4 0%, #d946ef 38%, #8b5cf6 68%, #22d3ee 100%)",
				boxShadow:
					state === "idle" || reduced
						? undefined
						: mono
							? "0 0 24px rgb(115 115 115 / .35)"
							: "0 0 28px rgb(217 70 239 / .45)",
			}}
		>
			{/* warm highlight */}
			<div
				className="absolute inset-0 rounded-[inherit]"
				style={{
					background:
						"radial-gradient(circle at 70% 18%, rgb(255 214 165 / .55), transparent 45%)",
				}}
			/>
		</div>
	);
}

interface AssistantOrbProps {
	/** Footprint in px (same as the variant's dictation orb where spec says so). */
	size: number;
	visual: AssistantVisual;
	state: AssistantPreviewState;
	/** When set, the orb is a button and activates this (preview cycle). */
	onActivate?: () => void;
	/** Freeze animation (V4 20px static icon). */
	frozen?: boolean;
}

export function AssistantOrb({
	size,
	visual,
	state,
	onActivate,
	frozen = false,
}: AssistantOrbProps) {
	const wrapRef = useRef<HTMLDivElement | null>(null);
	const [inView, setInView] = useState(true);
	const [docVisible, setDocVisible] = useState(true);
	const [eyeOffset, setEyeOffset] = useState({ x: 0, y: 0 });
	const reduced = usePrefersReducedMotion();
	const paused = !inView || !docVisible;

	useEffect(() => {
		const el = wrapRef.current;
		if (!el || typeof IntersectionObserver === "undefined") return;
		const io = new IntersectionObserver(
			(entries) => {
				for (const e of entries) setInView(e.isIntersecting);
			},
			{ threshold: 0.05 },
		);
		io.observe(el);
		return () => io.disconnect();
	}, []);

	useEffect(() => {
		const onVis = () => setDocVisible(document.visibilityState === "visible");
		onVis();
		document.addEventListener("visibilitychange", onVis);
		return () => document.removeEventListener("visibilitychange", onVis);
	}, []);

	const isMascot = visual.startsWith("mascot-");
	const mascotKind = visual.replace("mascot-", "");

	const handlePointerMove = (e: React.PointerEvent) => {
		if (!isMascot || reduced) return;
		const rect = wrapRef.current?.getBoundingClientRect();
		if (!rect || rect.width === 0) return;
		const dx = (e.clientX - rect.left) / rect.width - 0.5;
		const dy = (e.clientY - rect.top) / rect.height - 0.5;
		setEyeOffset({
			x: Math.max(-2.5, Math.min(2.5, dx * 5)),
			y: Math.max(-2, Math.min(2, dy * 4)),
		});
	};

	const inner = (
		<>
			<style>{KEYFRAME_CSS}</style>
			{isMascot ? (
				<MascotSvg
					kind={mascotKind}
					state={state}
					reduced={reduced}
					frozen={frozen}
					eyeOffset={eyeOffset}
					paused={paused}
				/>
			) : (
				<RingVisual
					mono={visual === "ring-mono"}
					state={state}
					reduced={reduced}
					frozen={frozen}
					paused={paused}
				/>
			)}
		</>
	);

	const boxStyle: React.CSSProperties = {
		width: size,
		height: size,
		flexShrink: 0,
	};

	if (!onActivate) {
		return (
			<div
				ref={wrapRef}
				style={boxStyle}
				data-testid="assistant-orb-static"
				aria-hidden="true"
			>
				{inner}
			</div>
		);
	}

	return (
		<div
			ref={wrapRef}
			style={boxStyle}
			onPointerMove={handlePointerMove}
			onPointerLeave={() => setEyeOffset({ x: 0, y: 0 })}
		>
			<button
				type="button"
				onClick={onActivate}
				aria-label="Talk to assistant (preview)"
				data-testid="assistant-orb"
				className={cn(
					"block h-full w-full cursor-pointer rounded-full transition-transform hover:scale-105 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring",
				)}
			>
				{inner}
			</button>
		</div>
	);
}
