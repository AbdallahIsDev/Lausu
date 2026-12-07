/**
 * PluginsPanel — the developer-only Plugins surface, mounted as a Models tab.
 *
 * The content (cards, activation, the two shared settings) comes from the
 * existing `usePlugins` hook and the same `PluginCard` / `SettingRow` building
 * blocks the old standalone page used. The page shell is owned by Models:
 * this panel never renders a PageHeading, and the shell hides the tab unless
 * BOTH the local developer reveal and the backend `get_plugins.available`
 * flag are on. The backend remains the only authority that can run a plugin.
 */

import { PuzzleIcon } from "@hugeicons/core-free-icons";
import { useCallback } from "react";
import { Skeleton } from "skullet/react";
import { SettingRow } from "@/components/common/SettingRow";
import { SettingsSection } from "@/components/common/SettingsSection";
import { EmptyState } from "@/components/feedback/EmptyState";
import { skeletonLoadingLabel } from "@/components/feedback/skeletons";
import { Switch } from "@/components/ui/switch";
import { useT } from "@/i18n/i18n";
import { PluginCard } from "@/pages/plugins/components/PluginCard";
import { usePlugins } from "@/pages/plugins/hooks/usePlugins";
import { SAMPLE_PLUGINS } from "@/pages/plugins/lib/sample";

export function PluginsPanel() {
	const t = useT();
	const {
		plugins,
		shared,
		loading,
		loadError,
		loadPlugins,
		setActivePlugin,
		setSharedSetting,
	} = usePlugins();

	const handleActivate = useCallback(
		(pluginId: string, active: boolean) => {
			setActivePlugin(active ? pluginId : "");
		},
		[setActivePlugin],
	);

	return (
		<section aria-label={t("plugins.title")} className="flex flex-col gap-4">
			<h2 className="font-sans text-lg font-medium text-foreground">
				{t("plugins.title")}
			</h2>
			{loadError ? (
				<EmptyState
					variant="error"
					icon={PuzzleIcon}
					title={t("plugins.loadFailedTitle")}
					description={loadError}
					actionLabel={t("plugins.retry")}
					onAction={() => void loadPlugins()}
				/>
			) : (
				// Measured skeleton while the catalog loads: the empty
				// state only renders after a load completes, never as a
				// first-frame flash.
				<Skeleton
					data={loading ? null : plugins}
					sample={SAMPLE_PLUGINS}
					id="plugins-panel"
					label={skeletonLoadingLabel()}
				>
					{(items) =>
						items.length === 0 ? (
							<EmptyState
								icon={PuzzleIcon}
								title={t("plugins.emptyTitle")}
								description={t("plugins.emptyDescription")}
								actionLabel={t("plugins.retry")}
								onAction={() => void loadPlugins()}
							/>
						) : (
							<div
								className="grid gap-4"
								style={{
									gridTemplateColumns: `repeat(${Math.min(items.length, 2)}, minmax(0, 1fr))`,
								}}
							>
								{items.map((plugin) => (
									<PluginCard
										key={plugin.id}
										plugin={plugin}
										onActivate={handleActivate}
									/>
								))}
							</div>
						)
					}
				</Skeleton>
			)}

			<SettingsSection
				title={t("plugins.settingsSection")}
				description={t("plugins.sharedSettingsDescription")}
				descriptionMode="tooltip"
			>
				<SettingRow
					label={t("plugins.visibleLabel")}
					info={t("plugins.visibleDescription")}
				>
					<Switch
						checked={shared.visible}
						onCheckedChange={(value) => void setSharedSetting("visible", value)}
						aria-label={t("plugins.visibleLabel")}
						data-testid="plugin-setting-visible"
					/>
				</SettingRow>
				<SettingRow
					label={t("plugins.notifyLabel")}
					info={t("plugins.notifyDescription")}
				>
					<Switch
						checked={shared.notify}
						onCheckedChange={(value) => void setSharedSetting("notify", value)}
						aria-label={t("plugins.notifyLabel")}
						data-testid="plugin-setting-notify"
					/>
				</SettingRow>
			</SettingsSection>
		</section>
	);
}
