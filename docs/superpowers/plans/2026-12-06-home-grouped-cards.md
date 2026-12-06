# Home Grouped Cards (debug experiment) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a debug-panel-only "Grouped" Home layout: padded parent surfaces wrap the Today's Stats header+cards and the Recent Activity header+list, with consistent heading styles inside the variant. Default design unchanged.

**Architecture:** Extend the existing debug-pref variant system (`StatsLayout` in `useDebugPrefs`, consumed by `Home.tsx` via `useDebugPrefs()` and passed as `StatCards variant={statsLayout}`). Home conditionally wraps sections in parent surfaces when `grouped`; `StatCards`/`StatCard` and `ActivityList` gain opt-in styling props used only by that variant. Skeletons render through the same functions, so they inherit the geometry.

**Tech Stack:** React + TypeScript + Tailwind v4 tokens, vitest, existing i18n (8 locales).

**Spec:** `docs/superpowers/specs/2026-12-06-home-grouped-cards-design.md`

## Global Constraints

- Default (`separated`) rendering must stay visually and structurally identical; no behavior change when the toggle is off.
- **C-UI-16 exception (owner-approved 2026-12-06):** nested padded cards allowed *only* behind this debug toggle; log the exception in `worklog.md`.
- **C-DESIGN-2:** borders `border-border/8`; no literal palette steps — semantic tokens only (`bg-surface-subtle` parent, `bg-surface` inner in grouped).
- **C-I18N-1/2:** any new/changed user-facing string lands in all 8 locales, genuinely translated, never English pasted into non-English files.
- **C-CACHE-6:** Share/Reload stay always mounted (disabled when unavailable) — the grouped header only relocates them.
- **E6:** focused tests with the change; deps mocked at OS boundary (`renderApp()` harness for Home).
- **C-TEST-19:** no full pytest suite; frontend targeted vitest + contract gate only.

## Review Focus

- Toggling grouped on/off mid-session (Debug Panel click while Home mounted): both sections must swap wrappers without remounting the mic button or losing scroll/data — `useDebugPrefs` window-event sync already handles prefs; wrappers are plain conditional divs, no `key` changes.
- Empty Recent Activity in grouped mode: empty-state card inside the parent must keep the raised surface and consistent heading.
- Skeleton first paint in grouped mode: `MeasuredSkeleton`/`Skeleton` samples render the same functions, so wrapper height must come from the sample render, not a fixed guess (no layout shift skeleton→content).
- Light theme: `bg-surface-subtle` parent is transparent there, so separation rides on borders (house token intent) — inner `bg-surface` cards must still read as distinct cards.
- Stats values loading (`initialLoading`): grouped wrapper must not gate on `stats` differently from today (`stats || initialLoading` unchanged).

---

### Task 1: Debug pref + panel choice + i18n

**Files:**
- Modify: `voice_typer/client/src/renderer/src/hooks/useDebugPrefs.ts:14,28`
- Modify: `voice_typer/client/src/renderer/src/components/debug/DebugPanel.tsx:95-111`
- Modify: all 8 `voice_typer/client/src/renderer/src/i18n/translations/*.json` (`debug` block, ~line 2485)
- Test: `voice_typer/client/src/renderer/src/components/debug/__tests__/DebugPanel.test.tsx`

**Interfaces:**
- Consumes: `ChoiceRow` in DebugPanel; `useDebugPrefs()` return shape unchanged.
- Produces: `StatsLayout = "separated" | "joined" | "grouped"`; panel test id `debug-stats-grouped`; i18n keys `debug.grouped` (new) and `debug.statsLayout` retitled "Home layout".

- [ ] **Step 1: Write the failing test** — in `DebugPanel.test.tsx`, add:
  `flips to grouped layout and persists it`: click `debug-stats-grouped`, expect probe `data-layout="grouped"` and `localStorage "lausu-ui-debug-stats-layout" === "grouped"`; then click `debug-reset`, expect `"separated"`.
- [ ] **Step 2: Run it, verify fail** — `npx vitest run src/components/debug/__tests__/DebugPanel.test.tsx` (cwd `voice_typer/client`): FAIL (no such test id).
- [ ] **Step 3: Implement** — extend the union + `readPrefs` accept-list; add the third `ChoiceRow` choice; add/retitle i18n strings in all 8 locales:
  `statsLayout`: en "Home layout", zh "主页布局", hi "होम लेआउट", es "Diseño del inicio", ar "تخطيط الصفحة الرئيسية", fr "Disposition de l'accueil", ru "Раскладка главного экрана", de "Layout der Startseite".
  `grouped`: en "Grouped", zh "分组卡片", hi "समूहीकृत", es "Agrupadas", ar "مجمّعة", fr "Groupées", ru "Сгруппированные", de "Gruppiert".
- [ ] **Step 4: Run tests** — DebugPanel suite PASS; also `src/i18n/__tests__` completeness suite PASS.
- [ ] **Step 5: Commit** — `debug panel: add grouped home layout choice` (prefs + panel + i18n files).

### Task 2: Grouped inner surfaces (StatCard / StatCards / ActivityList)

**Files:**
- Modify: `voice_typer/client/src/renderer/src/components/dashboard/StatCard.tsx:24,84` (new opt-in prop)
- Modify: `voice_typer/client/src/renderer/src/components/dashboard/StatCards.tsx:65-96`
- Modify: `voice_typer/client/src/renderer/src/components/dashboard/ActivityList.tsx:709,784` (new opt-in prop; default unchanged)
- Test: `.../dashboard/__tests__/StatCard.test.tsx` (extend), `.../dashboard/__tests__/ActivityList.grouped.test.tsx` (extend)

**Interfaces:**
- Consumes: `variant: "separated" | "joined" | "grouped"` from Task 1.
- Produces: `StatCardProps.raised?: boolean` (inner bg `bg-surface` instead of `bg-surface-subtle` when `!inGroup`); `StatCards` grouped ⇒ `gap-2` + raised cards; `ActivityListProps.raisedList?: boolean` (list/empty surfaces use `bg-surface`).

- [ ] **Step 1: Write failing tests** — StatCard: `raised` renders `bg-surface` and not `bg-surface-subtle`; default unchanged. ActivityList: with `raisedList`, the list container carries `bg-surface`; without it, `bg-surface-subtle` (existing tests already pin the default).
- [ ] **Step 2: Run, verify fail** — targeted vitest on both files: FAIL (props don't exist).
- [ ] **Step 3: Implement** — minimal prop additions; grouped branch in `StatCards`: `gap-2`, pass `raised` to each `StatCard`; `joined`/`separated` branches byte-identical.
- [ ] **Step 4: Run tests** — both suites PASS, incl. all pre-existing ActivityList cases.
- [ ] **Step 5: Commit** — `dashboard: raised inner surfaces for grouped variant`.

### Task 3: Home grouped wrappers + consistent headings

**Files:**
- Modify: `voice_typer/client/src/renderer/src/pages/Home.tsx:143,624-646,679-690`
- Test: `voice_typer/client/src/renderer/src/pages/__tests__/Home.test.tsx` (or sibling; follow its harness)

**Interfaces:**
- Consumes: `statsLayout` from `useDebugPrefs()` (already read at line 143); `ActivityListProps.raisedList` from Task 2.
- Produces: parent wrappers `data-testid="home-stats-grouped"` and `data-testid="home-recent-grouped"`, rendered only when `statsLayout === "grouped"`; wrapper classes exactly `rounded-lg border border-border/8 bg-surface-subtle p-3` with inner `flex flex-col gap-3`; grouped stats heading class exactly `text-xs font-medium text-foreground`.

- [ ] **Step 1: Write failing test** — with `localStorage "lausu-ui-debug-stats-layout"="grouped"` before render: both grouped testids present, stats heading carries `text-foreground` (not `text-muted-foreground`); default render: both testids absent (existing Home tests cover default).
- [ ] **Step 2: Run, verify fail** — targeted vitest: FAIL (testids absent).
- [ ] **Step 3: Implement** — in the stats render fn: when grouped, wrap header row + `<StatCards stats={d} variant="grouped" />` in the parent div and use the consistent heading class; when not grouped, today's JSX unchanged. In the recent render fn: when grouped, wrap `<ActivityList … raisedList />` in the same parent classes. Keep the `<StatCards stats={d} variant={statsLayout} />` source line intact if possible (DebugPanel test pins it) — map grouped explicitly only if needed and update that pin in the same commit.
- [ ] **Step 4: Run tests** — Home suites PASS (`Home.test.tsx`, recording-flow/refactor siblings touched by Home), then `npx tsc -p tsconfig.web.json --noEmit` via `npm run typecheck`.
- [ ] **Step 5: Commit** — `home: grouped parent-card experiment behind debug toggle`.

### Task 4: Worklog exception, full verification, push

**Files:**
- Modify: `worklog.md` (append experiment entry)
- No code files.

**Interfaces:**
- Consumes: Tasks 1–3. Produces: recorded C-UI-16 exception + removal instructions.

- [ ] **Step 1:** Append worklog entry: owner-approved C-UI-16 one-time exception for the debug-only grouped experiment (2026-12-06), default unchanged, removal = revert the grouped commits; C-DESIGN-1 showcase sync deferred until/unless grouped ships.
- [ ] **Step 2:** `npx vitest run` scoped to touched suites (debug, dashboard, Home, i18n) PASS; `npm run typecheck` PASS; `npm run build` PASS.
- [ ] **Step 3:** `python scripts/run_contract_tests.py` PASS (from repo root, `.venv` python). Full pytest suite NOT run (C-TEST-19).
- [ ] **Step 4:** Boot `npm run tauri:dev`, screenshot default Home and (panel opt-in + Grouped) variant if drivable; if GUI cannot be driven to grouped, record exact blocker in worklog `## Known Limitations` and mark visual UNVERIFIED in the report.
- [ ] **Step 5:** `git fetch` + `git status -sb`; commit worklog via `git_safe_commit.py`; `git push` (pre-push hooks must pass).
