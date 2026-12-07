// Bridge-agnostic screenshot-beta IPC helpers (Windows-only beta).
// Wire shapes mirror `ScreenshotHandlersMixin`
// (`voice_typer/server/handlers/screenshot_handlers.py`).
// The bubble window is sandboxed (SEC-026): under Tauri it gets ONLY
// `window.bubble`, never `window.python`, so every helper resolves
// `undefined` when the bridge is absent instead of throwing. Callers
// treat that as "backend unreachable", the recording keeps running.

// Cycle ids are minted by the renderer, one per recording
// (`YYYY-MM-DD_<epoch-ms>`). The backend treats the id opaquely
// (sanitized into `<profile>/screenshots/<date>/<cycle>/`), so a
// fresh id is inherently a clean one-shot cycle.
export function mintScreenshotCycleId(now: number = Date.now()): string {
	const d = new Date(now);
	const day = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
	return `${day}_${now}`;
}
