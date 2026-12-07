"""Compressor filter."""

from __future__ import annotations

from voice_typer.server._audio_constants import WHISPER_SAMPLE_RATE
from voice_typer.server.audio_filters.base import EnvelopeDbGainFilter


class Compressor(EnvelopeDbGainFilter):
    """OBS-style compressor with peak envelope follower and dB-domain gain."""

    def __init__(
        self,
        threshold_db: float = -18.0,
        ratio: float = 3.0,
        attack_ms: float = 6.0,
        release_ms: float = 60.0,
        output_gain_db: float = 0.0,
        sample_rate: int = WHISPER_SAMPLE_RATE,
    ) -> None:
        self.name = f"Compressor({ratio:.0f}:1,{threshold_db:.0f}dB)"
        self._ratio = max(float(ratio), 1.0)
        super().__init__(
            threshold_db=threshold_db,
            slope=1.0 - (1.0 / self._ratio),
            attack_ms=attack_ms,
            release_ms=release_ms,
            output_gain_db=output_gain_db,
            sample_rate=sample_rate,
        )
