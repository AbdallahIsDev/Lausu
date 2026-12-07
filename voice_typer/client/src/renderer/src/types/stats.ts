/** Stats computed for the share image (selected period on Analytics,
 *  today on Home). */
export interface ShareStats {
	/** Minutes saved vs typing at 40 WPM (0 when no activity). */
	minutesSaved: number;
	/** Formatted display string (e.g. "18"). */
	minutesSavedDisplay: string;
	/** Dictations in the window (all time, or the sampled history count). */
	dictations: string;
	/** Active days count. */
	activeDays: string;
	/** Streak detail line (e.g. "5-day streak"); `null` when no streak. */
	activeDaysDetail: string | null;
	/** Words dictated (exact DB word count, same source as the Dashboard Words card). */
	words: string;
	/** Formatted recording time (e.g. "2h 14m"). */
	recordingTime: string;
}
