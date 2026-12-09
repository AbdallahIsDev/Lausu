# Home assistant UI

Home hero is the twin-orb layout (the former exploration V2, now the
default): a dictation column on the left and, only when the assistant is
visible, an assistant column on the right. Stats and Recent Activity
cards below are unchanged (two separate cards).

## Layout

- Two equal columns (`flex-1 min-w-0` each), column gap 48px
  (`gap-[48px]`), aligned at the start (`items-start`) so orbs stay level
  when hint text wraps.
- Each column is `items-center text-center`: its orb sits centered over
  its own hint line.
- One hint line directly under each orb, orb→label gap 8px (the measured
  V2 `gap-2`).
- Dictation orb = the real `MicToggleButton` at natural size (working
  copy `h-20 w-20` = 80px; committed HEAD was `h-21 w-21` = 84px — the
  button follows whichever lands, keep `DICTATION_ORB_PX` in
  `TwinOrbHero.tsx` in step for the assistant orb, currently 80).
- Assistant orb = same measured diameter (80px currently).
- With the assistant hidden there is one centered dictation column only:
  same orb size and hint, no reserved right-hand space.

## Visibility

`ASSISTANT_UI_ENABLED` in `pages/home-explorations/store.ts` is the single
switch (currently `false`; flips when live assistant ships).
Assistant column visible = `ASSISTANT_UI_ENABLED || showAssistant`.
`showAssistant` defaults false and is set by the DEV DebugPanel preview
switch. When false, the assistant column is absent entirely.

## Dictation hint

Preserves Home's existing state-dependent wording, with the trailing
"or click" removed everywhere:

- No model selected → red error button (`home.noModelSelectedHint`),
  navigates to Models.
- Recording error with a message → red error text (`lastError`).
- Transcribing → `home.transcribingHint`; loading (no download) →
  `home.loadingModel` (status variant).
- Otherwise → "Press" (`home.press`) + clickable keycap(s) for the real
  configured hotkey (Home's `formatHotkey` output from `config.hotkey`,
  one keycap per key incl. chords).

Dictation keycaps call Home's exact `useDictationToggle.handleToggle`
(same guards/disabled semantics as the mic orb). This line is Home's one
live region (`<output aria-live="polite">`, errors `role="alert"`).

## Assistant hint (preview only)

`Press [Alt][Space] to talk to assistant` — `ASSISTANT_HOTKEY_LABEL`
("Alt + Space") split into keycaps. No backend binding: the orb and its
keycaps only cycle the preview state Idle <-> Listening
(`cycleAssistantPreview`) and never call the dictation toggle.

## AssistantOrb contract

`pages/home/components/AssistantOrb.tsx` is a placeholder (top comment:
"PLACEHOLDER: to be replaced by the advanced orb component; keep the
props contract.").

```ts
interface AssistantOrbProps {
  state: "idle" | "listening" | "processing" | "speaking";
  size: number;
  onClick?: () => void;
}
```

Ring-color only, four states:

- `idle`: static, 50% opacity, no glow.
- `listening`: slow organic morph (4s), glow.
- `processing`: clean rotating conic gradient (1.8s spin).
- `speaking`: faster morph (1.3s), glow.

`prefers-reduced-motion` renders static; animation pauses when the orb
is off-screen (IntersectionObserver) or the document is hidden. With no
`onClick` it renders a static, `aria-hidden` placeholder; with `onClick`
it is a button (`Talk to assistant (preview)`).

## ClickableKeycap

`pages/home/components/ClickableKeycap.tsx`: shipped `Kbd` chip classes
(depth D = 4px). Press sinks 4px, shadow collapses to 1px, 60ms down /
120ms up ease-out; leaving while down cancels; Enter/Space activate;
`disabled` follows the orb semantics (`aria-disabled`, never activates).

## DEV preview controls

`DebugPanel.tsx` (DEV-only, Settings -> General dev row): "Show
assistant column (preview)" switch, "Assistant preview state",
"Platform" (Actual / Simulate macOS), "Simulated traffic lights"
(Native style / Muted until hover), "Reset all" (panel stays open).

## Swapping in the advanced orb

1. Replace the internals of `AssistantOrb.tsx`, keeping the props
   contract above and the placeholder comment until the swap lands.
2. Keep `size` as the footprint and the four `state` values; the hero
   passes the dictation orb's measured diameter.
3. Wire a real activation handler in place of `cycleAssistantPreview`
   when live assistant ships, and flip `ASSISTANT_UI_ENABLED` to true.

## Archive

Git tag `home-explorations-archive` holds the pre-promotion
explorations: V1–V5 hero variants, joined cards, mascot/mono assistant
visuals, and the macOS TitleBar preview.
