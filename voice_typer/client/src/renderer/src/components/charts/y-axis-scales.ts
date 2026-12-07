/** Default axis id when `yAxisId` is omitted (Recharts-style `0` / primary left axis). */
export const DEFAULT_Y_AXIS_ID = "left";

export function normalizeYAxisId(id?: string | number): string {
	if (id == null || id === "") {
		return DEFAULT_Y_AXIS_ID;
	}
	return String(id);
}
