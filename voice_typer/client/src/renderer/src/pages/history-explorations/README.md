# History header explorations (DEV only)

Header/toolbar arrangement previews H3 and H5 for the History page,
driven by the in-memory `historyLayout` field in
`pages/home-explorations/store.ts`. Nothing persists: app restart =
`default` layout. No backend changes.

The Home explorations are archived at git tag `home-explorations-archive`;
the History explorations in this folder are NOT tagged.

## Store fields

- `historyLayout`: `default` | `h3` | `h5`
  (default `default` = today's header/toolbar, byte-identical DOM).
- `resetHistoryExplorations()` restores only this field;
  `resetHomeExplorations()` (panel "Reset all") restores everything.

## Panel

`components/debug/DebugPanel.tsx` section "History explorations":
Header layout (Default/H3/H5) and the "Reset history explorations"
button. The panel itself is mounted DEV-only in App.tsx; the History
page imports the layout components statically, but production always
renders `default` because nothing can flip the store there. Promoting
a layout to production finishes that caveat.

## Subtitle

`subtitle.ts` builds the today subtitle permanently in words from
`get_today_stats` aggregates (`count`, `word_count` — backend SUMs
over today's rows, so the totals are exact regardless of loaded
rows). Words display with the Analytics/Home compact formatter
(`formatCompactNumber` in `components/dashboard/StatCards.tsx`, e.g.
`1.2K+`) and pluralize via `tChoice("history.wordsSuffix", …)` (keys
in all 8 locales). A zero word total omits the suffix; null stats
render `history.noTranscriptionsToday`.

## Layouts

- H3: heading identical to Default (title + reload only); below it,
  Favorites + sort left and a square "more" button far right
  (`ms-auto`).
- H5: right of the title, in `H5_ROW_ORDER` (Favorites, sort, reload,
  more). Export and Clear All live only inside the shared more menu
  (`HistoryMoreMenu.tsx`, also used by H3): Export format submenu
  first, Clear All as a normal item second, no separator. Below
  `H5_REGULAR_MIN_CONTENT_PX` content width (`h5Mode.ts`, 8px
  hysteresis, ResizeObserver on the page shell in `History.tsx`) the
  controls are icon-only with shared tooltips; at or above it
  Favorites and sort show their Default labels (reload and more stay
  icon-only). The breakpoint budgets the widest locale's labeled row;
  the title block is excluded because PageHeading wraps the row below
  it instead of overflowing.

## Promote one layout

1. Make it the unconditional render in `pages/History.tsx` (delete the
   `default` branch if replacing it), keeping handler wiring identical.
2. H5: add icon variants to `SortSelect` and `ExportFormatMenu`
   instead of the exploration-local copies.
3. Remove `historyLayout` from the store, the panel section, and this
   folder.

## Delete the explorations

Remove this folder, the `historyLayout` store field and
`resetHistoryExplorations`, the panel "History explorations" section,
and the conditional branches in `pages/History.tsx` (keep the
`default` branch JSX). The `wordsSuffix*`/`moreActions` locale keys
can stay or go with the same pass.
