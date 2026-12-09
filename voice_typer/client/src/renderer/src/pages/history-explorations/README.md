# History header explorations (DEV only)

Header/toolbar arrangement previews H1–H5 for the History page, driven by
the in-memory `historyLayout` field and the `subtitleUnit` field in
`pages/home-explorations/store.ts`. Nothing persists: app restart =
`default` layout + `chars` subtitle. No backend changes.

The Home explorations are archived at git tag `home-explorations-archive`;
the History explorations in this folder are NOT tagged.

## Store fields

- `historyLayout`: `default` | `h1` | `h2` | `h3` | `h4` | `h5`
  (default `default` = today's header/toolbar, byte-identical DOM).
- `subtitleUnit`: `chars` | `words` (default `chars`).
- `resetHistoryExplorations()` restores only these two fields;
  `resetHomeExplorations()` (panel "Reset all") restores everything.

## Panel

`components/debug/DebugPanel.tsx` section "History explorations":
Header layout (Default/H1..H5), Subtitle unit (Characters/Words),
"Reset history explorations" button. The panel itself is mounted DEV-only
in App.tsx; the History page imports the layout components statically, but
production always renders `default` + `chars` because nothing can flip
the store there. Promoting a layout to production finishes that caveat.

## Subtitle

`subtitle.ts` builds the today subtitle from `get_today_stats` aggregates
(`count`, `chars`, `word_count` — all backend SUMs over today's rows, so
both units are exact regardless of loaded rows). Chars reproduces the
original expression verbatim (thousand separators via
`toLocaleString(getLocale())`). Words displays `word_count` with the
Analytics/Home compact formatter (`formatCompactNumber` in
`components/dashboard/StatCards.tsx`, e.g. `1.2K+`) and pluralizes via
`tChoice("history.wordsSuffix", …)` (new keys in all 8 locales).

## Layouts

- H1: Export + reload right of title; Favorites + sort left,
  Clear All far right (min 24px gap) below.
- H2: reload ghost icon on the subtitle line; Export + Clear All right
  of Favorites + sort.
- H3: reload + "more" menu (shared DropdownMenu: Export format submenu,
  divider, destructive Clear All last); Favorites + sort below.
- H4: H2 with sticky toolbar (page `bg-background`, bottom border once
  the scroll container scrolls). Day titles are not sticky: they live in
  ActivityList's `overflow-hidden` sections.
- H5: one icon-only row right of the title (Favorites, sort, Export,
  divider, Clear All, reload last) with shared `ui/tooltip` tooltips.

## Promote one layout

1. Make it the unconditional render in `pages/History.tsx` (delete the
   `default` branch if replacing it), keeping handler wiring identical.
2. H2/H4: extend `components/common/PageHeading.tsx` with a subtitle-line
   slot instead of the bespoke heading classes. H4 sticky day titles
   need ActivityList changes. H5: add icon variants to `SortSelect` and
   `ExportFormatMenu` instead of the exploration-local copies.
3. Hardcode the subtitle unit in `History.tsx` (or keep the `words`
   builder), then remove `historyLayout`/`subtitleUnit` from the store,
   the panel section, and this folder.

## Delete the explorations

Remove this folder, the `historyLayout`/`subtitleUnit` store fields and
`resetHistoryExplorations`, the panel "History explorations" section,
and the conditional branches in `pages/History.tsx` (keep the `default`
branch JSX). The `wordsSuffix*`/`moreActions` locale keys can stay or go
with the same pass.
