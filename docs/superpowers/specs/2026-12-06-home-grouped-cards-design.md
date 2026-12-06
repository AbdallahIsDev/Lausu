# Home grouped-cards experiment — short design (2026-12-06)

## Intent
Owner wants to trial the nested-card grouping style from a reference UI on
Home: a padded parent card holds the section header (title left, actions
right) and the existing inner cards with tighter gaps, for both Today's
Stats and Recent Activity. This is a temporary experiment, not a shipped
redesign.

## Approach chosen
Add a third value, `grouped`, to the existing debug-panel stats-layout
preference (`separated | joined | grouped`, default `separated`).

- Default look is byte-identical to today; the experiment exists only
  behind the owner-opted-in Debug Panel toggle.
- `grouped`: Home wraps the stats header row + `StatCards` in one padded
  parent surface (`rounded-lg border border-border/8`, parent surface
  token, `p-3`); inner stat cards keep their own border/background with
  `gap-2` (down from `gap-3`). Recent Activity gets the same parent wrap
  around its header + list.
- Heading consistency inside the variant only: both section headings use
  `text-xs font-medium text-foreground`. The original muted/tracked/
  capitalized "Today's Stats" heading stays unchanged in `separated`.
- Skeleton samples render through the same functions, so loading states
  inherit the variant geometry automatically.

## Alternatives rejected
- Replacing `joined` with the grouped style: destroys an existing
  experiment for no gain.
- Making grouped the new default: owner said temporary until chosen.

## Constraints / exceptions (owner-approved 2026-12-06)
- **C-UI-16 one-time exception:** nested padded cards are exactly what the
  rule forbids. Approved here as a debug-only experiment, logged in
  `worklog.md`. Removal path if rejected: delete the `grouped` value and
  the Home wrappers (one commit).
- **C-DESIGN-1:** `design-system.html` mirrors the shipped default design
  only while the variant is experimental (same precedent as the existing
  badge-hue debug variants). Sync if the owner picks grouped for shipping.
- **C-I18N-1/2:** new debug label translated genuinely into all 8 locales.

## Verification
Targeted vitest (debug prefs round-trip, panel choice, Home grouped
render/default absence), `typecheck:ci`, renderer build, contract gate,
and a real-app boot screenshot attempt (marked UNVERIFIED if the GUI
cannot be driven to the grouped state).
