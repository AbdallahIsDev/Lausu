import { memo } from "react";
import { APP_NAME } from "@/branding";
import { getLocale, isRtlLocale, type Locale, t } from "@/i18n/i18n";
import { mixHexColors } from "@/lib/color-utils";
import {
	FALLBACK_THEME_PALETTE,
	legibleOn,
	type StatsThemePalette,
} from "@/lib/theme-palette";
import type { ShareStats } from "@/types/stats";

interface StatsShareImageProps {
	stats: ShareStats;
	palette?: StatsThemePalette;
}

function StatsShareImageInner({
	stats,
	palette = FALLBACK_THEME_PALETTE,
}: StatsShareImageProps) {
	const locale: Locale = getLocale();
	const isRtl = isRtlLocale(locale);

	// Accent colour for the brand glyph, guaranteed legible on the surface.
	const accent = legibleOn(
		palette.primary,
		palette.surface,
		palette.foreground,
	);

	const fontFamily =
		"'Geist Variable', 'Inter', system-ui, -apple-system, sans-serif";

	return (
		<div
			style={{
				width: "1200px",
				height: "630px",
				position: "relative",
				overflow: "hidden",
				display: "flex",
				flexDirection: "column",
				background: palette.background,
				color: palette.foreground,
				fontFamily,
				direction: isRtl ? "rtl" : "ltr",
			}}
		>
			{/* ── Header: brand + mode chip ─────────────────────────── */}
			<div
				style={{
					display: "flex",
					alignItems: "center",
					justifyContent: "space-between",
					padding: "36px 48px 0",
				}}
			>
				<div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
					{/* Small on-brand mic glyph (inline SVG, no external
						assets so html-to-image captures it cleanly). */}
					<svg
						width="28"
						height="28"
						viewBox="0 0 24 24"
						fill="none"
						aria-hidden
						role="presentation"
					>
						<rect x="9" y="3" width="6" height="11" rx="3" fill={accent} />
						<path
							d="M5 11a7 7 0 0 0 14 0"
							stroke={accent}
							strokeWidth="2"
							strokeLinecap="round"
						/>
						<path
							d="M12 18v3"
							stroke={accent}
							strokeWidth="2"
							strokeLinecap="round"
						/>
					</svg>
					<div
						style={{
							fontSize: "22px",
							fontWeight: 700,
							letterSpacing: "-0.01em",
							lineHeight: 1.15,
						}}
					>
						{APP_NAME}
					</div>
				</div>
			</div>

			{/* ── Stats surface: ONE joined card, hairline dividers, the
			    same shape as the Analytics page's merged stat card. */}
			<div
				style={{
					flex: 1,
					margin: "28px 48px 36px",
					display: "grid",
					gridTemplateColumns: "repeat(5, 1fr)",
					borderRadius: "20px",
					border: `1px solid color-mix(in srgb, ${palette.border} 8%, transparent)`,
					background: mixHexColors(palette.surface, palette.foreground, 0.06),
					overflow: "hidden",
				}}
			>
				{[
					{
						value: stats.dictations,
						label: t("stats.shareImage.dictations"),
						detail: undefined,
					},
					{
						value: stats.words,
						label: t("stats.shareImage.words"),
						detail: undefined,
					},
					{
						value: stats.recordingTime,
						label: t("stats.shareImage.recordingTime"),
						detail: undefined,
					},
					{
						value: stats.minutesSavedDisplay,
						label: t("stats.shareImage.minutesSaved"),
						detail: t("stats.shareImage.savedVsTyping"),
					},
					{
						value: stats.activeDays,
						label: t("stats.shareImage.activeDays"),
						detail: stats.activeDaysDetail ?? undefined,
					},
				].map((cell, i) => (
					<div
						key={cell.label}
						style={{
							display: "flex",
							flexDirection: "column",
							justifyContent: "center",
							gap: "8px",
							padding: "26px 28px",
							...(i > 0
								? {
										borderLeft: `1px solid color-mix(in srgb, ${palette.border} 8%, transparent)`,
									}
								: {}),
						}}
					>
						<div
							style={{
								fontSize: "15px",
								fontWeight: 600,
								color: palette.mutedForeground,
							}}
						>
							{cell.label}
						</div>
						<div
							style={{
								fontSize: "44px",
								fontWeight: 750,
								letterSpacing: "-0.02em",
								lineHeight: 1,
								color: palette.foreground,
								fontVariantNumeric: "tabular-nums",
								whiteSpace: "nowrap",
							}}
						>
							{cell.value}
						</div>
						<div
							style={{
								fontSize: "13px",
								lineHeight: "1.2em",
								minHeight: "1.2em",
								color: palette.mutedForeground,
								opacity: cell.detail ? 0.8 : undefined,
							}}
						>
							{cell.detail ?? ""}
						</div>
					</div>
				))}
			</div>
		</div>
	);
}

// Wrap in React.memo so the off-screen share-image capture target
// doesn't re-render on every parent re-render. Both props are
// memoised at the call sites: `stats` via useMemo keyed on the
// underlying data, `palette` via useThemePalette (stable until the
// theme changes), the default shallow-equal comparator skips
// re-renders until one of them actually changes.
export const StatsShareImage = memo(StatsShareImageInner);
