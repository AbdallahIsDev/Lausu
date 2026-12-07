import type { PluginInfo } from "@/types/plugins";

// Measured-skeleton sample for the Plugins list: the three built-in
// plugins this surface exists for (mirrors tools/internal_plugins
// manifests), so the loading skeleton reserves the real card grid
// instead of flashing the empty state before the catalog lands.
export const SAMPLE_PLUGINS: PluginInfo[] = [
	{
		id: "chatgpt_stt",
		name: "ChatGPT STT",
		description:
			"Dictates through ChatGPT's own microphone in your own Chrome window.",
		vendor: "OpenAI",
		icon: "chatgpt",
		active: true,
	},
	{
		id: "anthropic_stt",
		name: "Claude STT",
		description:
			"Dictates through Claude's microphone in your own Chrome window.",
		vendor: "Anthropic",
		icon: "anthropic",
		active: false,
	},
	{
		id: "google_stt",
		name: "Google STT",
		description:
			"Dictates through Gemini's microphone in your own Chrome window.",
		vendor: "Google",
		icon: "google",
		active: false,
	},
];

// Measured-skeleton sample for the shared-settings block below the cards.
// It reserves the exact heading + two rows while `get_config` is in flight,
// so the page never grows when the real values land (C-SKELETON-1).
export const SAMPLE_ACTIVE_PLUGIN: PluginInfo = {
	id: "sample-active-plugin",
	name: "Sample Dictation",
	description: "Sample plugin description for skeleton measurement.",
	vendor: "Sample Vendor",
	icon: "",
	active: true,
};
