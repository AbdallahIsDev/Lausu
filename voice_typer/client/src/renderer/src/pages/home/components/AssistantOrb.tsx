// PLACEHOLDER: to be replaced by the advanced orb component; keep the props contract.
import { useEffect, useState } from "react";
import { cn } from "@/lib/utils";

const KEYFRAME_CSS = `
@keyframes hxMorphListening{0%,100%{border-radius:42% 58% 61% 39%/45% 42% 58% 55%}33%{border-radius:58% 42% 39% 61%/42% 58% 42% 58%}66%{border-radius:39% 61% 55% 45%/61% 39% 61% 39%}}
@keyframes hxMorphSpeaking{0%,100%{border-radius:46% 54% 54% 46%/50% 46% 54% 50%}50%{border-radius:54% 46% 46% 54%/46% 54% 46% 54%}}
@keyframes hxSpin{to{transform:rotate(360deg)}}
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

export interface AssistantOrbProps {
	state: "idle" | "listening" | "processing" | "speaking";
	size: number;
	onClick?: () => void;
}

export function AssistantOrb({ state, size, onClick }: AssistantOrbProps) {
	const [root, setRoot] = useState<HTMLDivElement | null>(null);
	const [inView, setInView] = useState(true);
	const [docVisible, setDocVisible] = useState(true);
	const reduced = usePrefersReducedMotion();
	const paused = !inView || !docVisible || reduced;
	const playState = paused ? "paused" : "running";
	const animated = !reduced && state !== "idle";

	useEffect(() => {
		if (!root || typeof IntersectionObserver === "undefined") return;
		const io = new IntersectionObserver(
			(entries) => {
				for (const e of entries) setInView(e.isIntersecting);
			},
			{ threshold: 0.05 },
		);
		io.observe(root);
		return () => io.disconnect();
	}, [root]);

	useEffect(() => {
		const onVis = () => setDocVisible(document.visibilityState === "visible");
		onVis();
		document.addEventListener("visibilitychange", onVis);
		return () => document.removeEventListener("visibilitychange", onVis);
	}, []);

	let visual: React.ReactNode;
	if (state === "processing" && animated) {
		visual = (
			<div className="relative h-full w-full overflow-hidden rounded-full">
				<div
					className="absolute -inset-[60%]"
					style={{
						background:
							"conic-gradient(from 0deg, transparent, #d946ef, #8b5cf6, #22d3ee, transparent)",
						animation: `hxSpin 1.8s linear infinite ${playState}`,
					}}
				/>
				<div
					className="absolute inset-[14%] rounded-full"
					style={{
						background:
							"radial-gradient(circle at 35% 30%, #f0abfc, #8b5cf6 60%, #22d3ee)",
					}}
				/>
			</div>
		);
	} else {
		const morph =
			state === "listening"
				? "hxMorphListening 4s ease-in-out infinite"
				: state === "speaking"
					? "hxMorphSpeaking 1.3s ease-in-out infinite"
					: undefined;
		visual = (
			<div
				className="relative h-full w-full"
				style={{
					animation: animated && morph ? `${morph} ${playState}` : undefined,
					opacity: state === "idle" ? 0.5 : 1,
					borderRadius: "46% 54% 54% 46% / 50% 46% 54% 50%",
					background:
						"radial-gradient(circle at 32% 28%, #f9a8d4 0%, #d946ef 38%, #8b5cf6 68%, #22d3ee 100%)",
					boxShadow:
						state === "idle" || reduced
							? undefined
							: "0 0 28px rgb(217 70 239 / .45)",
				}}
			>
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

	const inner = (
		<>
			<style>{KEYFRAME_CSS}</style>
			{visual}
		</>
	);
	const boxStyle: React.CSSProperties = {
		width: size,
		height: size,
		flexShrink: 0,
	};

	if (!onClick) {
		return (
			<div
				ref={setRoot}
				style={boxStyle}
				data-testid="assistant-orb-static"
				data-state={state}
				aria-hidden="true"
			>
				{inner}
			</div>
		);
	}

	return (
		<div ref={setRoot} style={boxStyle} data-state={state}>
			<button
				type="button"
				onClick={onClick}
				aria-label="Talk to assistant (preview)"
				data-testid="assistant-orb"
				data-state={state}
				className={cn(
					"block h-full w-full cursor-pointer rounded-full transition-transform hover:scale-105 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring",
				)}
			>
				{inner}
			</button>
		</div>
	);
}
