import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
	return twMerge(clsx(inputs));
}

/** The one page shell: centred 896px measure, 64px side padding, 80/24 rhythm. */
export const PAGE_SHELL_CLASS =
	"mx-auto flex min-h-full w-full max-w-4xl flex-col gap-4 px-16 pt-20 pb-6";

/** Shared focus-ring class for interactive primitives (WCAG 1.4.11 / 2.4.7). */
export const focusRing =
	"focus-visible:border-ring focus-visible:ring-1 focus-visible:ring-ring outline-hidden";
