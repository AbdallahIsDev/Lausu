"""Limiter (brick-wall, OBS-style)."""

from __future__ import annotations

from voice_typer.server._audio_constants import WHISPER_SAMPLE_RATE
from voice_typer.server.audio_filters.base import EnvelopeDbGainFilter

_ATTACK_TIME_SECONDS: float = 0.001  # 1 ms (matches OBS limiter-filter.c)


class Limiter(EnvelopeDbGainFilter):
    """Brick-wall limiter (OBS-style)."""

    def __init__(
        self,
        ceiling_db: float = -6.0,
        release_ms: float = 60.0,
        sample_rate: int = WHISPER_SAMPLE_RATE,
    ) -> None:
        self.name = f"Limiter({ceiling_db:.0f}dB)"
        super().__init__(
            threshold_db=float(ceiling_db),
            slope=1.0,
            attack_ms=_ATTACK_TIME_SECONDS * 1000.0,
            release_ms=release_ms,
            output_gain_db=0.0,
            sample_rate=sample_rate,
        )
