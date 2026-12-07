// The device the dictation stream is REALLY capturing right now
// (C-UI-15). ``config.microphone`` is only the stored selection: a
// mid-recording change applies to the NEXT recording, so the page must
// read the backend's capturing identity (get_status / status_change)
// instead of printing the selection as live truth.

import { useEffect, useState } from "react";
import { useLatestRef } from "@/hooks/useLatestRef";
import { usePython, usePythonEvent } from "@/hooks/usePython";
import type { MicrophoneDevice } from "@/types/config";

export interface CapturingMicrophone {
	id: string | null;
	label: string | null;
}

interface CapturingStatus {
	capturing_microphone_id?: string | null;
	capturing_microphone_label?: string | null;
}

function fromStatus(
	status: CapturingStatus | null | undefined,
): CapturingMicrophone | null {
	const id = status?.capturing_microphone_id ?? null;
	const label = status?.capturing_microphone_label ?? null;
	if (id === null && label === null) return null;
	return { id, label };
}

function micIdOf(mic: MicrophoneDevice): string {
	return mic.id ?? String(mic.index);
}

/** Display name of the capturing device: backend label, else list lookup. */
export function capturingDeviceName(
	capturing: CapturingMicrophone | null,
	microphones: MicrophoneDevice[],
): string | null {
	if (!capturing) return null;
	if (capturing.label) return capturing.label;
	if (capturing.id === null) return null;
	return microphones.find((m) => micIdOf(m) === capturing.id)?.name ?? null;
}

/**
 * Whether the stored selection differs from what is capturing now.
 * A ``null`` selection (System Default) matches when the capturing
 * device IS the default device; an id-less capturing identity falls
 * back to matching the selection's name.
 */
export function capturingDiffersFromConfig(
	configMicId: string | null,
	microphones: MicrophoneDevice[],
	capturing: CapturingMicrophone | null,
): boolean {
	if (!capturing) return false;
	if (capturing.id !== null) {
		if (configMicId === capturing.id) return false;
		if (configMicId === null) {
			const capturingMic = microphones.find((m) => micIdOf(m) === capturing.id);
			return capturingMic?.default !== true;
		}
		return true;
	}
	if (capturing.label === null) return false;
	if (configMicId === null) {
		const capturingMic = microphones.find((m) => m.name === capturing.label);
		return capturingMic?.default !== true;
	}
	const selectedMic = microphones.find((m) => micIdOf(m) === configMicId);
	return selectedMic?.name !== capturing.label;
}

/**
 * Live capturing-device identity while this page is mounted. Reads
 * ``get_status`` on mount and every 3 s (the denoiser-note cadence),
 * and re-reads on every ``status_change`` push so start/stop land
 * immediately. Failures keep the last known value and never throw.
 */
export function useCapturingMicrophone(): CapturingMicrophone | null {
	const { call } = usePython();
	const callRef = useLatestRef(call);
	const [capturing, setCapturing] = useState<CapturingMicrophone | null>(null);

	useEffect(() => {
		let cancelled = false;
		const read = async () => {
			try {
				const status = await callRef.current<CapturingStatus>("get_status");
				if (!cancelled) setCapturing(fromStatus(status));
			} catch {
				/* informational only: a failed read must never break the page */
			}
		};
		void read();
		const timer = setInterval(() => void read(), 3000);
		return () => {
			cancelled = true;
			clearInterval(timer);
		};
	}, [callRef]);

	usePythonEvent("status_change", (data: unknown) => {
		const next = fromStatus(data as CapturingStatus | null);
		// The push carries the fields since this surface landed;
		// a bare legacy push just re-reads get_status.
		if (
			next !== null ||
			(data as CapturingStatus | null)?.capturing_microphone_id === null
		) {
			setCapturing(next);
			return undefined;
		}
		void callRef
			.current<CapturingStatus>("get_status")
			.then((status) => setCapturing(fromStatus(status)))
			.catch(() => undefined);
		return undefined;
	});

	return capturing;
}
