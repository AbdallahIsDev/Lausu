# Home explorations (DEV only)

In-memory Home hero/card variants for design exploration. Default state is
pixel-identical to shipped Home. Nothing persists: app restart = Default.
No localStorage, no backend, no audio (assistant is preview-only).

## Open the panel

1. Run the dev app (`npm run tauri:dev` in `voice_typer/client`).
2. Settings -> General -> "Exploration panel" switch ON (dev build only;
   the row renders only under `import.meta.env.DEV`).
3. The panel (bottom-right) appears. Controls:
   - Hero: Default | V1 | V2 | V3 | V4 | V5
   - Cards: Default | Joined
   - Assistant visual: Ring color | Ring mono | Mascot Clover | Flower | Ghost | Square
   - Platform: Actual | Simulate macOS
   - Assistant preview: Idle | Listening | Processing | Speaking
   - Reset all (panel stays open)

Assistant placeholder hotkey: `Alt + Space` (`ASSISTANT_HOTKEY_LABEL` in
`store.ts`). Clicking the assistant orb or its keycap cycles preview
Idle <-> Listening only; it never calls the dictation toggle.

Dictation keycaps call the exact same handler as the mic orb
(`useDictationToggle.handleToggle` via Home), including its busy guard.

## Variants

- V1: 64px orb left (wrapper-scaled MicToggleButton), single hint line right.
- V2: twin 80px orbs, gap 48px, captions Dictate / Talk to assistant.
- V3: dictation 80px center + hint; assistant 56px right, gap 40px, caption "Assistant".
- V4: one line "Press [Caps] to dictate · [Alt+Space] to talk", 20px frozen
  assistant icon before "to talk". Dictation size = today's orb size.
  MEASURED: working-copy MicToggleButton h-20 w-20 = 80px (choice: 80px,
  no 72px shrink); committed HEAD is h-21 w-21 = 84px — if the 84px build
  lands, V4 per spec becomes 72px and `DICTATION_ORB_PX` becomes 84.
- V5: hero left column 320px (dictation 80px + hint, assistant 56px right
  gap 40px), Today's Stats right flexible (min-w-0), Recent Activity full
  width below. Collapses to one column under 900px.

Joined cards: one outer border/radius around stats + recent, one divider
(`divide-border/10 dark:divide-border/8`), inner nested cards and
reload/share/View-all positions unchanged.

## macOS preview

Platform -> Simulate macOS (dev only): decorative traffic-light dots +
sidebar toggle + back/forward on the left, theme then "?" help far right,
real window controls hidden. Actual restores instantly. Real platform
detection is untouched.

Recommendation: keep the shipped help placement (left cluster, next to the
sidebar toggle). It is sidebar-owned (C-WIN-3: hides with the sidebar) and
sits beside the other layout controls; the far-right placement is shown
only as a dev simulation to compare, not a migration (TitleBar.tsx help
button is in the sidebarVisible-gated left cluster).

## Production exclusion

`DebugPanel` is lazy-imported in App.tsx only inside
`import.meta.env.DEV`; the Settings row and TitleBar macPreview are also
DEV-gated at their App.tsx call sites. Verified by production
`vite build` + grep of dist output for panel markers (see worker report).
