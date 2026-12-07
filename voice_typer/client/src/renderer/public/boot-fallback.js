// Boot-failure fallback: the themed error card when the renderer
// module graph never boots (transform/import failure, missing
// assets). React, i18n, and Tailwind are all UNAVAILABLE on this
// path by definition, so this file is dependency-free vanilla JS
// with inline styles, and its copy is English-only (no catalog to
// read from). Loaded as a classic script BEFORE main.tsx (module
// scripts always defer); same-origin, so no CSP hash plumbing
// (script-src 'self'). main.tsx sets window.__lausu_booted after
// first render; a slow-but-healthy boot that trips the watchdog
// self-corrects when React replaces #root children.
//
// Presentation mirrors the in-app ErrorState card (same tokens):
// colors resolve from the live CSS variables theme-bootstrap put
// on <html> when it ran, else from the saved theme mode's default
// palette — so even this earliest screen wears the app theme.
(() => {
	const TIMEOUT_MS = 20000;
	let shown = false;

	const el = (tag, style, text) => {
		const node = document.createElement(tag);
		if (style) node.setAttribute("style", style);
		if (text !== undefined) node.textContent = text;
		return node;
	};

	// Default-preset token values (index.css :root / .dark), used only
	// when the stylesheet and theme-bootstrap never ran.
	const DEFAULT_TOKENS = {
		dark: {
			background: "oklch(0.187 0 271.152)",
			surface: "oklch(0.22 0 0)",
			border: "oklch(1 0 0)",
			foreground: "oklch(1 0 0)",
			mutedForeground: "oklch(0.705 0.015 286.067)",
			primary: "oklch(0.424 0.199 265.638)",
			onPrimary: "oklch(0.97 0.014 254.604)",
			destructive: "oklch(0.55 0.25 27)",
		},
		light: {
			background: "oklch(1 0 0)",
			surface: "oklch(1 0 0)",
			border: "oklch(0 0 0)",
			foreground: "oklch(0.141 0.005 285.823)",
			mutedForeground: "oklch(0.48 0.016 285.938)",
			primary: "oklch(0.488 0.243 264.376)",
			onPrimary: "oklch(0.97 0.014 254.604)",
			destructive: "oklch(0.55 0.25 27)",
		},
	};

	const resolveTokens = () => {
		let mode = "";
		try {
			mode = localStorage.getItem("lausu-theme-mode") || "";
		} catch {
			mode = "";
		}
		const dark =
			mode === "dark" ||
			((mode === "system" || mode === "") &&
				window.matchMedia &&
				window.matchMedia("(prefers-color-scheme: dark)").matches);
		const fallback = dark ? DEFAULT_TOKENS.dark : DEFAULT_TOKENS.light;
		const rootStyle = getComputedStyle(document.documentElement);
		const tok = (name, fb) => {
			const v = rootStyle.getPropertyValue(name).trim();
			return v || fb;
		};
		return {
			dark,
			background: tok("--background", fallback.background),
			surface: tok("--surface", fallback.surface),
			border: tok("--border", fallback.border),
			foreground: tok("--foreground", fallback.foreground),
			mutedForeground: tok("--muted-foreground", fallback.mutedForeground),
			primary: tok("--primary", fallback.primary),
			onPrimary: tok("--primary-foreground", fallback.onPrimary),
			destructive: tok("--destructive", fallback.destructive),
		};
	};

	const show = (detail) => {
		if (shown || window.__lausu_booted) return;
		const root = document.getElementById("root");
		if (!root) return;
		shown = true;
		root.innerHTML = "";
		const T = resolveTokens();
		// No page scrollbar on the failure screen: the stylesheet that
		// normally owns body margin/height never loaded on this path.
		const killScroll = document.createElement("style");
		killScroll.textContent =
			"html,body{margin:0;padding:0;height:100%;overflow:hidden}";
		document.head.appendChild(killScroll);
		const wrap = el(
			"div",
			"position:fixed;inset:0;display:flex;align-items:center;justify-content:center;" +
				`background:${T.background};color-scheme:${T.dark ? "dark" : "light"};` +
				"padding:24px;box-sizing:border-box;" +
				"font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;",
		);
		const card = el(
			"div",
			"max-width:512px;width:100%;box-sizing:border-box;" +
				`background:${T.surface};color:${T.foreground};` +
				`border:1px solid color-mix(in oklch, ${T.border} 8%, transparent);` +
				"border-radius:20px;corner-shape:superellipse(2);" +
				"padding:32px 24px;text-align:center;",
		);
		const badge = el(
			"div",
			"width:64px;height:64px;border-radius:50%;margin:0 auto;" +
				`background:color-mix(in oklch, ${T.destructive} 10%, transparent);` +
				`color:${T.destructive};display:flex;align-items:center;justify-content:center;`,
		);
		badge.innerHTML =
			'<svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/><path d="M12 9v4"/><path d="M12 17h.01"/></svg>';
		card.appendChild(badge);
		card.appendChild(
			el(
				"div",
				"font-size:20px;font-weight:500;margin:16px 0 0;",
				"Couldn't start the interface",
			),
		);
		card.appendChild(
			el(
				"div",
				`color:${T.mutedForeground};font-size:14px;line-height:1.5;margin:16px 0 0;`,
				"A client file failed to load. Reload the app to try again.",
			),
		);
		const btn = el(
			"button",
			`margin-top:20px;background:${T.primary};color:${T.onPrimary};border:0;` +
				"border-radius:20px;corner-shape:superellipse(2);padding:9px 20px;" +
				"font-size:14px;font-weight:500;cursor:pointer;font-family:inherit;",
			"Reload app",
		);
		btn.onclick = () => window.location.reload();
		card.appendChild(btn);
		if (detail) {
			const det = document.createElement("details");
			det.setAttribute(
				"style",
				`margin-top:16px;color:${T.mutedForeground};font-size:12px;text-align:left;`,
			);
			const sum = document.createElement("summary");
			sum.textContent = "Error details";
			sum.setAttribute("style", "cursor:pointer;");
			const pre = document.createElement("pre");
			pre.setAttribute(
				"style",
				"white-space:pre-wrap;word-break:break-word;margin-top:8px;" +
					"font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:11px;",
			);
			// textContent, never innerHTML: loader messages echo paths.
			pre.textContent = String(detail).slice(0, 500);
			det.appendChild(sum);
			det.appendChild(pre);
			card.appendChild(det);
		}
		wrap.appendChild(card);
		root.appendChild(wrap);
	};

	window.__lausu_bootFailedDismiss = () => {
		if (!shown) return;
		shown = false;
		const root = document.getElementById("root");
		if (root) root.innerHTML = "";
	};

	// Module/import failures surface here (capture: resource errors don't
	// bubble). Script-only filter: image/font 404s must not trip the card.
	window.addEventListener(
		"error",
		(event) => {
			if (window.__lausu_booted) return;
			const target = event?.target ?? null;
			const src =
				target?.src !== undefined && target?.src !== null
					? String(target.src)
					: "";
			const msg = event?.message ? String(event.message) : "";
			if (target === window || /\.js(\?|$)/.test(src)) show(msg || src || null);
		},
		true,
	);
	window.addEventListener("unhandledrejection", (event) => {
		if (window.__lausu_booted) return;
		const reason = event?.reason ?? null;
		const msg =
			reason?.message !== undefined && reason?.message !== null
				? String(reason.message)
				: String(reason ?? "");
		show(msg || null);
	});
	setTimeout(() => {
		show(null);
	}, TIMEOUT_MS);
})();
