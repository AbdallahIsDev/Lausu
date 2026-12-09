# Home assistant preview (DEV only)

In-memory store for the Home assistant column preview. Nothing persists:
app restart = defaults. No backend, no audio (assistant is preview-only).

Spec: `docs/home-assistant-ui.md` (repo root).

## Store

`store.ts` (keep filename/API): `getHomeExplorations`,
`subscribeHomeExplorations`, `setHomeExplorations`, `useHomeExplorations`,
`resetHomeExplorations`, `cycleAssistantPreview`,
`ASSISTANT_HOTKEY_LABEL`, `ASSISTANT_UI_ENABLED`.

Fields: `showAssistant` (false), `trafficLights` (`native`|`muted`),
`platform` (`actual`|`macos`), `assistantPreview`
(`idle`|`listening`|`processing`|`speaking`), `panelVisible` (false).

Visibility = `ASSISTANT_UI_ENABLED || showAssistant` (`ASSISTANT_UI_ENABLED`
is false until live assistant ships). Assistant placeholder hotkey:
`Alt + Space`; clicking the assistant orb/keycaps cycles preview
Idle <-> Listening only, never the dictation toggle.

## Panel

Settings -> General -> "Exploration panel" switch ON (dev build only);
the panel (bottom-right) controls show-assistant, preview state,
platform, simulated traffic lights, and Reset all. See `DebugPanel.tsx`.

Archived explorations (V1–V5, joined cards, mascots, mac preview):
git tag `home-explorations-archive`.
