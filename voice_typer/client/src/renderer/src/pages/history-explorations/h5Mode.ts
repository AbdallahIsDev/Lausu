// H5 heading mode by content width. BP covers the widest locale's
// labeled row (fr: 4 buttons + gaps + reload ≈ 606px at 7px/char) plus
// margin; the title block is excluded because PageHeading wraps the
// action row below it instead of overflowing. Hysteresis stops flap.
export type H5Mode = "compact" | "regular";

export const H5_REGULAR_MIN_CONTENT_PX = 640;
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
