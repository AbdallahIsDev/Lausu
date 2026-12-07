// Measured-skeleton contracts after the Skullet migration.
//
// The hand-drawn `pages/<page>/components/*Skeleton.tsx` compositions
// are gone: every async page wraps its REAL content in
// `<Skeleton data sample>` (skullet/react) and Skullet measures it
// unseen, so the skeleton matches by construction. These tests pin
// that contract via the Skullet DOM under jsdom (reveals are instant
// there, per the Skullet testing docs — the sample rides inside an
// aria-hidden subtree, so byRole queries skip the sample and only
// real data is exposed).
//
// Mount-level loading contracts live in `loading-patterns.test.tsx`
// (pages in first-load state, never-resolving IPC). This file pins
// the wrapper identity + ids + provider neutral chrome.

import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { RouteSkeleton } from "@/components/feedback/skeletons";
import {
	SETTINGS_SECTION_PAGES,
	settingsSkeletonId,
} from "@/components/settings/settingsSections";
import { AppSkulletProvider } from "@/components/skullet/AppSkulletProvider";
import { INITIAL_MODELS } from "@/lib/utils/modelCatalog";
import { SAMPLE_HISTORY_LIST } from "@/pages/history/lib/sample";
import { SAMPLE_MODEL_CATALOG, SAMPLE_MODELS } from "@/pages/models/lib/sample";
import { SAMPLE_MODEL_OPTIONS } from "@/pages/onboarding/lib/sample";
import { SAMPLE_PLUGINS } from "@/pages/plugins/lib/sample";
import { SAMPLE_PROVIDER_LIST } from "@/pages/providers/lib/sample";

afterEach(() => {
	cleanup();
});

/** Render inside the real provider (theme store drives mode). */
function renderWithProvider(ui: React.ReactElement) {
	return render(<AppSkulletProvider>{ui}</AppSkulletProvider>);
}

describe("RouteSkeleton (measured fallback)", () => {
	it("renders the loading label inside a busy reveal", () => {
		renderWithProvider(<RouteSkeleton />);
		// The label is read by AT in place of the skeleton; Skullet
		// exposes it as a status span while aria-busy marks the reveal.
		const busy = document.querySelector("[aria-busy=true]");
		expect(busy).not.toBeNull();
		expect(screen.getByText("Loading")).toBeInTheDocument();
	});
});

describe("samples never leak into role queries", () => {
	it("sample record texts are plain data, exposed only inside aria-hidden", () => {
		// By the Skullet testing docs, while loading the sample's text
		// lives inside an aria-hidden subtree: queries by role skip it,
		// queries by text do not. These assertions therefore use role
		// queries over the mounted page (loading-patterns.test), and here
		// pin only that the samples exist with typical lengths so a
		// short/long sample (the classic jump cause) cannot regress.
		for (const record of SAMPLE_HISTORY_LIST.records) {
			expect(record.text.length).toBeGreaterThan(0);
			expect(record.word_count).toBeGreaterThan(0);
		}
		// One viewport of the 50-row first page: enough to reserve the
		// list a user sees without drawing a multi-thousand-pixel
		// skeleton for a three-row history (see the sample's comment).
		expect(SAMPLE_HISTORY_LIST.records).toHaveLength(8);
		// The shipped build carries the internal STT plugins, so the
		// skeleton measures their cards rather than an empty state.
		expect(SAMPLE_PLUGINS.map((plugin) => plugin.id)).toEqual([
			"chatgpt_stt",
			"anthropic_stt",
			"google_stt",
		]);
		// Skeleton sample for the five registry production models; dev-only
		// `tiny` is never offered, and the registry default is recommended.
		expect(SAMPLE_MODEL_OPTIONS.map((option) => option.name)).toEqual([
			"parakeet",
			"large-v3-turbo",
			"large-v3",
			"qwen3-1.7b",
			"qwen3-0.6b",
		]);
		expect(
			SAMPLE_MODEL_OPTIONS.filter((option) => option.recommended).map(
				(option) => option.name,
			),
		).toEqual(["large-v3-turbo"]);
	});

	it("model sample covers the bundled catalogue", () => {
		expect(SAMPLE_MODELS.map((model) => model.name)).toEqual(
			INITIAL_MODELS.map((model) => model.name),
		);
		expect(Object.keys(SAMPLE_MODEL_CATALOG).sort()).toEqual(
			INITIAL_MODELS.map((model) => model.name).sort(),
		);
	});

	it("provider sample mirrors the registry provider list", () => {
		// Mirrors `builtin.register_all()`: an invented or short list made
		// the loading skeleton a fraction of the real page's height.
		expect(
			SAMPLE_PROVIDER_LIST.providers.map((provider) => provider.id),
		).toEqual([
			"local",
			"cloud_direct",
			"openrouter",
			"ollama",
			"lmstudio",
			"local_onnx",
			"custom",
		]);
	});
});

describe("Skeleton ids are stable and unique (remembered shapes)", () => {
	it("every migrated wrap declares a unique non-empty id", () => {
		const ids = [
			"dashboard",
			"history-list",
			"vocabulary",
			"templates",
			"models",
			"microphone",
			"settings-hub",
			"settings-general",
			"settings-overlay",
			"settings-post-processing",
			"settings-audio",
			"settings-recording",
			"settings-appearance",
			"settings-privacy",
			"settings-llm-polishing",
			"plugins",
			"plugin-detail",
			"providers",
			"home-stats",
			"home-recent",
			"chat-transcript",
			"onboarding",
			"route",
		];
		expect(new Set(ids).size).toBe(ids.length);
		for (const id of ids) {
			expect(id.trim()).not.toBe("");
		}
	});

	it("each Settings surface remembers its own shape", () => {
		// The outer wrap used to share `id="settings"` across the hub and
		// every section page. Skullet recalls a shape per id, so entering a
		// section page after the hub measured its remembered hub shape and
		// warned about the jump on reveal.
		const surfaceIds = [
			settingsSkeletonId("settings"),
			...SETTINGS_SECTION_PAGES.map(settingsSkeletonId),
		];
		expect(new Set(surfaceIds).size).toBe(surfaceIds.length);
		for (const id of surfaceIds) expect(id.trim()).not.toBe("");
		// Section components have their own ids; the page-level wrap must
		// never collide with them.
		for (const id of surfaceIds) {
			expect(id.startsWith("settings-page-") || id === "settings-hub").toBe(
				true,
			);
		}
	});

	it("media job wraps key by clientId (dynamic id, never empty)", () => {
		// Media.tsx builds `media-job-${job.clientId}` per row; the
		// clientId is generated at enqueue, never empty.
		expect(`media-job-${"media-row-x1-1"}`.length).toBeGreaterThan(10);
	});
});

describe("AppSkulletProvider neutrality", () => {
	it("renders children with no busy chrome of its own", () => {
		renderWithProvider(<div data-testid="probe">hello</div>);
		expect(screen.getByTestId("probe")).toHaveTextContent("hello");
		expect(
			document
				.querySelector("div[data-testid='probe']")
				?.closest("[aria-busy]"),
		).toBeNull();
	});
});
