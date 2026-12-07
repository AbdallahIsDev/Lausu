import { useEffect, useRef } from "react";
import { MOUNT_RERACE_FAST_WINDOW_MS } from "@/lib/snapshotCache";

export interface MountReraceOptions {
	/** Hover-prefetch flight to await before deciding (peek*Prefetch). */
	awaitPrefetch?: () => Promise<unknown> | null;
	/** True when a fresh cache snapshot makes the mount fetch redundant. */
	isFresh?: () => boolean;
	/** Hydrate from that snapshot instead of fetching (with isFresh). */
	hydrate?: () => void;
	/** Fire-and-forget side load alongside the mount load (Vocab usage). */
	afterLoad?: () => void;
}

/**
 * Mount load with a bounded cold-start re-race (C-CACHE-10): a mount
 * racing a still-booting backend fails fast, and exactly one retry
 * 8s later heals it without manual Retry; slow failures already had
 * the bridge's cold-start patience, so they keep the error screen.
 * Unmount cancels everything. `deps` mirrors each call site's prior
 * inline effect deps; load/options are read through refs so their
 * inline identities never re-trigger the effect.
 */
export function useMountRerace(
	load: () => Promise<boolean>,
	deps: readonly unknown[],
	options?: MountReraceOptions,
): void {
	const loadRef = useRef(load);
	loadRef.current = load;
	const optionsRef = useRef(options);
	optionsRef.current = options;

	useEffect(() => {
		let cancelled = false;
		let timer: ReturnType<typeof setTimeout> | null = null;
		const startedAt = Date.now();
		const run = () => {
			void loadRef.current().then((ok) => {
				// Re-race only fast failures (C-CACHE-10).
				if (
					!ok &&
					!cancelled &&
					Date.now() - startedAt < MOUNT_RERACE_FAST_WINDOW_MS
				) {
					timer = setTimeout(() => {
						if (!cancelled) void loadRef.current();
					}, 8000);
				}
			});
		};
		const start = () => {
			if (cancelled) return;
			const opts = optionsRef.current;
			if (opts?.isFresh?.() && opts.hydrate) {
				opts.hydrate();
				return;
			}
			run();
			opts?.afterLoad?.();
		};
		if (optionsRef.current?.awaitPrefetch) {
			void (optionsRef.current.awaitPrefetch() ?? Promise.resolve()).then(
				start,
			);
		} else {
			start();
		}
		return () => {
			cancelled = true;
			if (timer !== null) clearTimeout(timer);
		};
		// biome-ignore lint/correctness/useExhaustiveDependencies: deps are caller-supplied to mirror the previous inline effects; load/options ride refs by design.
	}, deps);
}
