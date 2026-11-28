export interface GetConfigRequest {
	type: "get_config";
}

export interface SetConfigRequest {
	type: "set_config";
	data: Record<string, unknown>;
}

// Pushes localized tray-menu labels to the host so the native tray can be
// rebuilt in the user's language without a backend restart.
export interface SetTrayLocaleRequest {
	type: "set_tray_locale";
	data: { locale: string; labels: Record<string, string> };
}

export interface OnboardingResetRequest {
	type: "onboarding_reset";
}

export interface OnboardingCheckPermissionsRequest {
	type: "onboarding_check_permissions";
}

export interface ResetMacosAccessibilityRequest {
	type: "reset_macos_accessibility";
}

export interface ResetLinuxPermissionsRequest {
	type: "reset_linux_permissions";
}

// Probing may report `suggest_reset` in its response payload; the renderer
// must treat a missing flag as "no action suggested".
export interface CheckAccessibilityRequest {
	type: "check_accessibility";
}

export interface GetStatusRequest {
	type: "get_status";
}

/** Local TTS engine/pack inventory + the active voice/language + cache map. */
export interface TtsStatusRequest {
	type: "tts_status";
}

/** Download one engine's runtime + model pack (idempotent). */
export interface TtsPrepareRequest {
	type: "tts_prepare";
	data: { engine: string };
}

/**
 * Render a clip (or play the cached voice sample) and START playback.
 * The call returns as soon as audio starts; `tts_playback_state` drives the
 * control from then on. Failures arrive as `{ok: false, error: <code>}` so the
 * renderer can show plain-language copy instead of an engine message.
 */
export interface TtsSpeakRequest {
	type: "tts_speak";
	data: { text?: string; engine?: string; voice?: string; sample?: boolean };
}

/** Remove one engine's downloaded pack. The backend clears `tts_engine`
 *  when the deleted engine was active, so the UI never shows it selected. */
export interface TtsDeleteRequest {
	type: "tts_delete";
	data: { engine: string };
}

/** Interrupt the clip that is playing (no payload). */
export interface TtsStopRequest {
	type: "tts_stop";
}

/**
 * Voice conversation (Chat page): arm capture on the level monitor's single
 * stream. `started: false` means a turn is already in flight or the capture
 * could not open; the page keeps its current phase in that case.
 */
export interface ChatListenStartRequest {
	type: "chat_listen_start";
}

/** Disarm capture and run the turn on a worker (returns immediately). */
export interface ChatListenStopRequest {
	type: "chat_listen_stop";
}

/** Reattach snapshot: `{messages, busy, phase}`. */
export interface ChatStateRequest {
	type: "chat_state";
}

/** Abort any in-flight turn and clear the conversation. */
export interface ChatResetRequest {
	type: "chat_reset";
}

/**
 * GPU capability snapshot (read-only): hardware / driver / stack state,
 * per-backend readiness, install progress and the activation record.
 * Re-read after a respawn before letting the device pill move to GPU.
 */
export interface GetGpuCapabilityRequest {
	type: "get_gpu_capability";
}

/**
 * Start the pinned CUDA 12 install job (single-flight: calling again while
 * a job is live returns its snapshot instead of starting a second one).
 * The response carries the same shape as `cuda_progress`.
 */
export interface StartCudaDownloadRequest {
	type: "start_cuda_download";
}

/** Ask the running install job to stop at the next chunk boundary. */
export interface CancelCudaDownloadRequest {
	type: "cancel_cuda_download";
}

/**
 * Clear a shown `activation.state == "failed"` record. Called once the
 * renderer has surfaced the reason, so the failure is not re-reported on
 * every capability read.
 */
export interface AckCudaActivationRequest {
	type: "ack_cuda_activation";
}

export interface LevelMonitorStartRequest {
	type: "level_monitor_start";
	data: { mic_id: string };
}

export interface LevelMonitorStopRequest {
	type: "level_monitor_stop";
}

/**
 * Start/stop the backend-streamed Listen Live preview. Replies with
 * `live_preview_status` = `{active, monitoring, sample_rate, filtered}`; the
 * frames themselves arrive as `live_preview_audio` push events. Requires a
 * running level monitor (the preview has no capture path of its own,
 * C-MIC-10), so `active` is `false` when there is nothing to filter.
 */
export interface LivePreviewRequest {
	type: "live_preview";
	data: { enabled: boolean };
}

export interface MicrophoneTestGetLevelRequest {
	type: "microphone_test_get_level";
}

export interface GetMicrophonesRequest {
	type: "get_microphones";
}

// Plugins page: installed-plugin discovery (read-only). The response is
// the `plugins` payload normalized by `pages/plugins/lib/pluginTypes.ts`.
export interface GetPluginsRequest {
	type: "get_plugins";
}

export interface ToggleDictationRequest {
	type: "toggle_dictation";
}

export interface GetHistoryRequest {
	type: "get_history";
	data?: {
		limit?: number;
		offset?: number;
		/** UTC window bounds ("YYYY-MM-DD HH:MM:SS") for custom ranges. */
		start_ts?: string;
		end_ts?: string;
		/** Keyset cursor for deep paging past the offset guard. */
		before_timestamp?: string;
		before_id?: number;
	};
}

export interface DeleteHistoryRequest {
	type: "delete_history";
	data: { id: number };
}

export interface ClearHistoryRequest {
	type: "clear_history";
}

export interface ToggleFavoriteRequest {
	type: "toggle_favorite";
	data: { id: number };
}

export interface GetFavoritesRequest {
	type: "get_favorites";
	data?: { limit?: number; offset?: number };
}

export interface SearchHistoryRequest {
	type: "search_history";
	data: { query: string; limit?: number; offset?: number };
}

export interface GetTodayStatsRequest {
	type: "get_today_stats";
}

export interface GetHistoryCountRequest {
	type: "get_history_count";
}

export interface GetTranscriptionTextRequest {
	type: "get_transcription_text";
	data: { id: number };
}

export interface GetVocabularyRequest {
	type: "get_vocabulary";
}

export interface SaveVocabularyRequest {
	type: "save_vocabulary";
	data: Record<string, unknown>;
}

export interface TestVocabularyCorrectionRequest {
	type: "test_vocabulary_correction";
	data: { text: string };
}

export interface GetCorrectionUsageRequest {
	type: "get_correction_usage";
}

// catch command-name typos at compile time without pinning a wire
// (no-data) or stricter ``data:`` shapes as the wire contracts are

export interface CancelModelDownloadRequest {
	type: "cancel_model_download";
	data?: Record<string, unknown>;
}

export interface ForceCancelTranscriptionRequest {
	type: "force_cancel_transcription";
	data?: Record<string, unknown>;
}

// command-name typos at compile time without pinning a wire shape
// stricter ``data:`` shapes as the wire contracts are verified

export interface GetDefaultsRequest {
	type: "get_defaults";
	data?: Record<string, unknown>;
}

export interface DownloadModelRequest {
	type: "download_model";
	data?: Record<string, unknown>;
}

export interface ImportModelRequest {
	type: "import_model";
	data?: Record<string, unknown>;
}

export interface DeleteModelRequest {
	type: "delete_model";
	data?: Record<string, unknown>;
}

export interface GetDownloadQueueRequest {
	type: "get_download_queue";
	data?: Record<string, unknown>;
}

export interface TestCloudConnectionRequest {
	type: "test_cloud_connection";
	data?: Record<string, unknown>;
}

export interface SetEscCancelPausedRequest {
	type: "set_esc_cancel_paused";
	data?: Record<string, unknown>;
}

export interface MicrophoneTestStartRequest {
	type: "microphone_test_start";
	data?: Record<string, unknown>;
}

export interface GetVolumeBackendStatusRequest {
	type: "get_volume_backend_status";
	data?: Record<string, unknown>;
}

// thread, see prewarm/status.run_prewarm_now). The wire shape is
export interface RunPrewarmRequest {
	type: "run_prewarm";
	data?: Record<string, unknown>;
}

export interface OpenPrewarmLogRequest {
	type: "open_prewarm_log";
	data?: Record<string, unknown>;
}

// Opens the OS microphone privacy page (mic-permission refusal toast
// action). No payload; the target is fixed server-side per platform.
export interface OpenMicSettingsRequest {
	type: "open_mic_settings";
	data?: Record<string, unknown>;
}

// Opens the app config (data) dir in the OS file manager (Models
// storage card + Diagnostics button). No payload; the target is
// fixed server-side and containment-checked there.
export interface OpenDataFolderRequest {
	type: "open_data_folder";
	data?: Record<string, unknown>;
}

export interface OnboardingGetModelOptionsRequest {
	type: "onboarding_get_model_options";
	data?: Record<string, unknown>;
}

export interface OnboardingGetHotkeyPresetsRequest {
	type: "onboarding_get_hotkey_presets";
	data?: Record<string, unknown>;
}

export interface AddTrustedEndpointRequest {
	type: "add_trusted_endpoint";
	data?: Record<string, unknown>;
}

// (`src-tauri/src/commands/sidecar_cmds/allowlist.rs`) in lockstep.
// Pinned by `tests/test_event_types_parity.py`.
// Wire shape (mirrors `PACK_EVENT_TYPES` in
export interface TranscribeOfflineRequest {
	type: "transcribe_offline";
	data: {
		audio_path: string;
		sample_rate: number;
		language: string | null;
	};
}

// ADR-0023 universal media-to-text: local files and pasted URLs.
export interface MediaTranscribeStartRequest {
	type: "media_transcribe_start";
	data: {
		source: string;
		export_path?: string | null;
		export_format?: string | null;
		/** ADR-0023 E13: opt-in subtitle fast-path (default off). */
		use_subtitles?: boolean;
		/** Renderer correlation token, echoed on every event for this job so
		 * a push that beats the start ack still lands on the right row. */
		client_id?: string | null;
	};
}

export interface MediaTranscribeCancelRequest {
	type: "media_transcribe_cancel";
	/** Omit `data` to cancel every running job (the page's "Cancel all"). */
	data?: { job_id?: string };
}

export interface MediaTranscribeStatusRequest {
	type: "media_transcribe_status";
}

// GitHub Releases pack-manifest check (always-on pack auto-update).
export interface CheckPackUpdateRequest {
	type: "check_offline_pack_update";
	data?: Record<string, unknown>;
}

/** Instant control: stop the active pack transfer at the next chunk. */
export interface CancelPackDownloadRequest {
	type: "cancel_offline_pack_download";
}

// One-shot screenshot beta (Windows-only): region capture attached
// to the active recording. `cycle_id` is minted by the renderer per
// recording (`mintScreenshotCycleId` in `lib/screenshot.ts`); `rect`
// is in DEVICE pixels (CSS pixels scaled by `devicePixelRatio`).
// Mirrors `ScreenshotHandlersMixin` (`handlers/screenshot_handlers.py`).
export interface ScreenshotCaptureRequest {
	type: "screenshot_capture";
	data: {
		cycle_id: string;
		rect: { left: number; top: number; width: number; height: number };
	};
}

// Delete one cycle's screenshot dir (history-entry deletion path).
export interface ScreenshotClearCycleRequest {
	type: "screenshot_clear_cycle";
	data: { cycle_id: string };
}

// Read the backend status ({supported, enabled, consent} plus store
// status when `cycle_id` is given).
export interface ScreenshotGetStatusRequest {
	type: "screenshot_get_status";
	data?: { cycle_id?: string };
}

// Persist the screenshot consent flag (also grantable point-of-use
// via the shared consent gate, `consentDialog.field.screenshot_consent`).
export interface ScreenshotSetConsentRequest {
	type: "screenshot_set_consent";
	data: { consented: boolean };
}

export interface GetModelCatalogRequest {
	type: "get_model_catalog";
	data?: Record<string, unknown>;
}

export interface GetModelStatusRequest {
	type: "get_model_status";
	data?: Record<string, unknown>;
}

export interface GetPrewarmStatusRequest {
	type: "get_prewarm_status";
	data?: Record<string, unknown>;
}

export interface GetTemplatesRequest {
	type: "get_templates";
	data?: Record<string, unknown>;
}

export interface MicrophoneTestCancelRequest {
	type: "microphone_test_cancel";
	data?: Record<string, unknown>;
}

export interface MicrophoneTestStopRequest {
	type: "microphone_test_stop";
	data?: Record<string, unknown>;
}

export interface MicrophoneTestReadAudioRequest {
	type: "microphone_test_read_audio";
	data?: Record<string, unknown>;
}

export interface OnboardingApplyRequest {
	type: "onboarding_apply";
	data?: Record<string, unknown>;
}

export interface OnboardingGetMicrophonesRequest {
	type: "onboarding_get_microphones";
	data?: Record<string, unknown>;
}

export interface OnboardingIsFirstRunRequest {
	type: "onboarding_is_first_run";
	data?: Record<string, unknown>;
}

export interface OnboardingNextStepRequest {
	type: "onboarding_next_step";
	data?: Record<string, unknown>;
}

export interface OnboardingPrevStepRequest {
	type: "onboarding_prev_step";
	data?: Record<string, unknown>;
}

export interface OnboardingSetHotkeyRequest {
	type: "onboarding_set_hotkey";
	data?: Record<string, unknown>;
}

export interface OnboardingSetMicrophoneRequest {
	type: "onboarding_set_microphone";
	data?: Record<string, unknown>;
}

export interface OnboardingSetModelRequest {
	type: "onboarding_set_model";
	data?: Record<string, unknown>;
}

export interface OnboardingSetBackendRequest {
	type: "onboarding_set_backend";
	data?: Record<string, unknown>;
}

export interface OnboardingSkipRequest {
	type: "onboarding_skip";
	data?: Record<string, unknown>;
}

export interface OnboardingStartRequest {
	type: "onboarding_start";
	data?: Record<string, unknown>;
}

export interface PauseModelDownloadRequest {
	type: "pause_model_download";
	data?: Record<string, unknown>;
}

export interface RepasteLastRequest {
	type: "repaste_last";
	data?: Record<string, unknown>;
}

export interface RestoreHistoryRequest {
	type: "restore_history";
	data?: Record<string, unknown>;
}

export interface ResumeModelDownloadRequest {
	type: "resume_model_download";
	data?: Record<string, unknown>;
}

export interface SaveTemplatesRequest {
	type: "save_templates";
	data?: Record<string, unknown>;
}

export interface UndoLastRequest {
	type: "undo_last";
	data?: Record<string, unknown>;
}

export type PythonRequest =
	| GetConfigRequest
	| GetMicrophonesRequest
	| GetPluginsRequest
	| ToggleDictationRequest
	| GetHistoryRequest
	| DeleteHistoryRequest
	| ClearHistoryRequest
	| ToggleFavoriteRequest
	| GetFavoritesRequest
	| SearchHistoryRequest
	| GetTodayStatsRequest
	| GetVocabularyRequest
	| SaveVocabularyRequest
	| TestVocabularyCorrectionRequest
	| GetCorrectionUsageRequest
	| GetHistoryCountRequest
	| GetTranscriptionTextRequest
	| SetConfigRequest
	| GetStatusRequest
	| LevelMonitorStartRequest
	| LevelMonitorStopRequest
	| LivePreviewRequest
	| MicrophoneTestGetLevelRequest
	| SetTrayLocaleRequest
	| OnboardingResetRequest
	| OnboardingCheckPermissionsRequest
	| ResetMacosAccessibilityRequest
	| ResetLinuxPermissionsRequest
	| CheckAccessibilityRequest
	| CancelModelDownloadRequest
	| ForceCancelTranscriptionRequest
	| GetModelCatalogRequest
	| GetModelStatusRequest
	| GetPrewarmStatusRequest
	| RunPrewarmRequest
	| GetTemplatesRequest
	| MicrophoneTestCancelRequest
	| MicrophoneTestStopRequest
	| MicrophoneTestReadAudioRequest
	| OnboardingApplyRequest
	| OnboardingGetMicrophonesRequest
	| OnboardingIsFirstRunRequest
	| OnboardingNextStepRequest
	| OnboardingPrevStepRequest
	| OnboardingSetHotkeyRequest
	| OnboardingSetMicrophoneRequest
	| OnboardingSetModelRequest
	| OnboardingSetBackendRequest
	| OnboardingSkipRequest
	| OnboardingStartRequest
	| CheckPackUpdateRequest
	| CancelPackDownloadRequest
	| MediaTranscribeStartRequest
	| MediaTranscribeCancelRequest
	| MediaTranscribeStatusRequest
	| OpenPrewarmLogRequest
	| OpenDataFolderRequest
	| OpenMicSettingsRequest
	| PauseModelDownloadRequest
	| RepasteLastRequest
	| RestoreHistoryRequest
	| ResumeModelDownloadRequest
	| SaveTemplatesRequest
	| UndoLastRequest
	| GetDefaultsRequest
	| DownloadModelRequest
	| GetDownloadQueueRequest
	| ImportModelRequest
	| DeleteModelRequest
	| TestCloudConnectionRequest
	| SetEscCancelPausedRequest
	| MicrophoneTestStartRequest
	| GetVolumeBackendStatusRequest
	| OnboardingGetModelOptionsRequest
	| OnboardingGetHotkeyPresetsRequest
	| AddTrustedEndpointRequest
	// worker). See `TranscribeOfflineRequest` above for the wire
	// shape + rationale. Pinned by `tests/test_event_types_parity.py`.
	| TranscribeOfflineRequest
	// One-shot screenshot beta (Windows-only): region capture flow.
	// No new push events: status is polled via `screenshot_get_status`
	// and consent refusal arrives on the existing `consent_required`
	// channel (`consent_field: "screenshot_consent"`).
	| ScreenshotCaptureRequest
	| ScreenshotClearCycleRequest
	| ScreenshotGetStatusRequest
	| ScreenshotSetConsentRequest
	// Local text-to-speech (Models page engine rows + the icon-only control).
	| TtsStatusRequest
	| TtsPrepareRequest
	| TtsDeleteRequest
	| TtsSpeakRequest
	| TtsStopRequest
	// Push-to-talk voice conversation (Chat page).
	| ChatListenStartRequest
	| ChatListenStopRequest
	| ChatStateRequest
	| ChatResetRequest
	// GPU switch + CUDA install flow (capability read, single-flight
	// install job, cancel, activation-failure acknowledgement).
	| GetGpuCapabilityRequest
	| StartCudaDownloadRequest
	| CancelCudaDownloadRequest
	| AckCudaActivationRequest;
