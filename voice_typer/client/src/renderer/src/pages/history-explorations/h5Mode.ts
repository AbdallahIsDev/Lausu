// H5 heading mode by content width. BP covers the widest locale's
// labeled row (Favorites + Sort + Reload + More) plus margin; the
// title block is excluded because PageHeading wraps the action row
// below it instead of overflowing. Hysteresis stops flap.
// Width budget (px, 7px/char at text-sm): Favorites = 46 + 7*len
// (px-3 + border + 16px icon + gap-1), Sort = 50 + 7*longest-label
// (px-3 + border + 16px icon + gap-2), Reload 36, More 32, gaps
// 3*8. Widest is es (9 / 21 chars): 109 + 197 + 36 + 32 + 24 = 398;
// BP = 398 + 42 margin. de/ru 349, fr 377, en 335, ar 321, hi 314,
// zh 237 (7px/char understates CJK glyphs; margin covers it).
export type H5Mode = "compact" | "regular";

export const H5_REGULAR_MIN_CONTENT_PX = 440;
export const H5_HYSTERESIS_PX = 8;

export function nextH5Mode(prev: H5Mode, width: number): H5Mode {
	if (!Number.isFinite(width) || width <= 0) return "compact";
	if (prev === "regular") {
		return width < H5_REGULAR_MIN_CONTENT_PX - H5_HYSTERESIS_PX
			? "compact"
			: "regular";
	}
	return width >= H5_REGULAR_MIN_CONTENT_PX ? "regular" : "compact";
}
