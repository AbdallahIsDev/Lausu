"""Audio filter base class."""

from __future__ import annotations

import contextlib
import logging
import math
import threading
from abc import ABC, abstractmethod

from voice_typer.server._lazy_import import lazy_module

np = lazy_module("numpy")

# module-level logger used by ``FilterChain.process``'s
log = logging.getLogger(__name__)

# Anti-denormal epsilon. Added to IIR filter state to prevent CPU-killing
ANTIDENORMAL_EPSILON: float = 1.0 / 4294967295.0


def db_to_mul(db: float) -> float:
    """Convert decibels to linear amplitude multiplier.

    Returns 0.0 for -inf.
    """
    if db == float("-inf"):
        return 0.0
    return 10.0 ** (db / 20.0)


def mul_to_db(mul: float) -> float:
    """Convert linear amplitude multiplier to decibels.

    Returns -inf for mul <= 0.
    """
    if mul <= 0.0:
        return float("-inf")
    return 20.0 * math.log10(mul)


def one_pole_coeff(sample_rate: int, time_seconds: float) -> float:
    """OBS-style one-pole envelope smoother coefficient."""
    if time_seconds <= 0.0 or sample_rate <= 0:
        return 0.0
    return math.exp(-1.0 / (sample_rate * time_seconds))


class AudioFilter(ABC):
    """Base class for all audio filters in the chain."""

    name: str = "AudioFilter"

    # per-filter runtime bypass flag. When False, FilterChain.process
    enabled: bool = True

    @abstractmethod
    def process(self, audio: np.ndarray, sample_rate: int) -> np.ndarray | None:
        """Process a chunk of mono float32 audio.

        Returns:
        """
        ...

    @abstractmethod
    def reset(self) -> None:
        """Reset internal state. Override if stateful."""
        ...

    @property
    def latency_ms(self) -> float:
        """Added latency in milliseconds (0 for sample-by-sample filters)."""
        return 0.0

    @property
    def is_degraded(self) -> bool:
        """True if this filter fell back to a degraded mode (e.g. missing library)."""
        return False

    @property
    def degraded_reason(self) -> str:
        """Human-readable reason for degradation, or empty string."""
        return ""

    def _check_sample_rate(self, sample_rate: int) -> None:
        """Debug-only guard: coefficients were designed at ``self._sample_rate``."""
        assert sample_rate == self._sample_rate, (
            f"{type(self).__name__} built at {self._sample_rate} Hz, called with {sample_rate} Hz"
        )


class EnvelopeDbGainFilter(AudioFilter):
    """Shared envelope-follower dB-gain core behind Compressor and Limiter.

    The limiter is exactly this core with a brick-wall slope (1.0) and
    unity output gain; the compressor is the same core with a ratio
    slope and a makeup gain.
    """

    def __init__(
        self,
        *,
        threshold_db: float,
        slope: float,
        attack_ms: float,
        release_ms: float,
        output_gain_db: float,
        sample_rate: int,
    ) -> None:
        self._threshold_db = float(threshold_db)
        self._slope = float(slope)
        self._output_gain = db_to_mul(output_gain_db)
        self._sample_rate = int(sample_rate)
        self._attack_coeff = one_pole_coeff(self._sample_rate, attack_ms / 1000.0)
        self._release_coeff = one_pole_coeff(self._sample_rate, release_ms / 1000.0)
        self._envelope: float = 0.0
        self._attack_b = np.array([1.0 - self._attack_coeff], dtype=np.float64)
        self._attack_a = np.array([1.0, -self._attack_coeff], dtype=np.float64)
        self._release_b = np.array([1.0 - self._release_coeff], dtype=np.float64)
        self._release_a = np.array([1.0, -self._release_coeff], dtype=np.float64)
        self._zi_buf = np.zeros(1, dtype=np.float64)
        self._env_db_buf: np.ndarray | None = None
        self._gain_buf: np.ndarray | None = None
        self._output_f64_buf: np.ndarray | None = None
        self._output_f32_buf: np.ndarray | None = None

    def process(self, audio: np.ndarray, sample_rate: int) -> np.ndarray | None:
        self._check_sample_rate(sample_rate)
        if audio.size == 0:
            return audio

        original_shape = audio.shape
        samples = np.ravel(audio).astype(np.float32, copy=False)
        n = len(samples)
        if n == 0:
            return audio

        abs_x = np.abs(samples).astype(np.float64)

        # Envelope follower via two parallel one-pole IIR filters.
        self._zi_buf[0] = self._envelope
        attack_env, _ = _get_lfilter()(
            self._attack_b,
            self._attack_a,
            abs_x,
            zi=self._zi_buf,
        )
        self._zi_buf[0] = self._envelope
        release_env, _ = _get_lfilter()(
            self._release_b,
            self._release_a,
            abs_x,
            zi=self._zi_buf,
        )
        env = np.maximum(attack_env, release_env, out=attack_env)

        # dB-domain gain (vectorized). env_db = 20*log10(env) where env>1e-10
        above_floor = env > 1e-10
        if self._env_db_buf is None or self._env_db_buf.shape[0] < n:
            cap = max(n, 1024)
            self._env_db_buf = np.empty(cap, dtype=np.float64)
        env_db = self._env_db_buf[:n]
        np.copyto(env_db, env, where=above_floor)
        env_db[~above_floor] = 1.0
        np.log10(env_db, out=env_db)
        env_db *= 20.0
        # gain_db = slope * (threshold_db - env_db) in-place.
        env_db *= -self._slope
        env_db += self._slope * self._threshold_db
        np.minimum(env_db, 0.0, out=env_db)
        gain_db = env_db
        if self._gain_buf is None or self._gain_buf.shape[0] < n:
            cap = max(n, 1024)
            self._gain_buf = np.empty(cap, dtype=np.float64)
            self._output_f64_buf = np.empty(cap, dtype=np.float64)
            self._output_f32_buf = np.empty(cap, dtype=np.float32)
        gain = self._gain_buf[:n]
        np.divide(gain_db, 20.0, out=gain)
        np.power(10.0, gain, out=gain)
        gain *= self._output_gain
        np.copyto(gain, self._output_gain, where=~above_floor)

        assert self._output_f64_buf is not None
        assert self._output_f32_buf is not None
        output_f64 = self._output_f64_buf[:n]
        np.multiply(samples, gain, out=output_f64, casting="same_kind")
        output = self._output_f32_buf[:n]
        np.copyto(output, output_f64, casting="same_kind")
        self._envelope = float(env[-1])
        return output.reshape(original_shape)

    def reset(self) -> None:
        self._envelope = 0.0
        if self._env_db_buf is not None:
            self._env_db_buf.fill(0)
        for buf in (self._gain_buf, self._output_f64_buf, self._output_f32_buf):
            if buf is not None:
                buf.fill(0)


class FilterChain:
    """Ordered list of :class:`AudioFilter` instances."""

    def __init__(self, filters: list[AudioFilter] | None = None) -> None:
        self._filters: list[AudioFilter] = list(filters) if filters else []
        self._lock = threading.Lock()

    def process(self, audio: np.ndarray, sample_rate: int) -> np.ndarray | None:
        """Run audio through all filters in order."""
        # Snapshot under the lock. O(n_filters), typically <7 elements.
        with self._lock:
            filters_snapshot = list(self._filters)
        # Run lock-free. Filter.process() implementations are
        for f in filters_snapshot:
            if audio is None or audio.size == 0:
                return audio
            # skip disabled filters without calling process() so
            if not getattr(f, "enabled", True):
                continue
            try:
                result = f.process(audio, sample_rate)
            except Exception as exc:
                log.warning(
                    "audio filter %s raised %s; dropping chunk",
                    getattr(f, "name", f.__class__.__name__),
                    exc,
                )
                return None
            if result is None:
                return None
            audio = result
        return audio

    def reset(self) -> None:
        """Reset all filters' internal state."""
        # snapshot under the lock, reset lock-free. Filter
        with self._lock:
            filters_snapshot = list(self._filters)
        for f in filters_snapshot:
            with contextlib.suppress(Exception):
                f.reset()

    @property
    def filters(self) -> list[AudioFilter]:
        """List of filters in chain order (copy)."""
        # snapshot under the lock, returns a fresh list the
        with self._lock:
            return list(self._filters)

    @property
    def filter_names(self) -> list[str]:
        """Display names of active filters."""
        # snapshot under the lock, read filter.name lock-free.
        with self._lock:
            snapshot = list(self._filters)
        return [f.name for f in snapshot]

    @property
    def is_degraded(self) -> bool:
        """True if any filter is in degraded mode."""
        # snapshot under the lock, read filter.is_degraded
        with self._lock:
            snapshot = list(self._filters)
        return any(f.is_degraded for f in snapshot)

    @property
    def degraded_reasons(self) -> list[str]:
        """List of degradation reasons from all filters."""
        # snapshot under the lock, read filter attributes
        with self._lock:
            snapshot = list(self._filters)
        return [f.degraded_reason for f in snapshot if f.is_degraded]

    @property
    def total_latency_ms(self) -> float:
        """Sum of all filters' latency."""
        # snapshot under the lock, read filter.latency_ms
        with self._lock:
            snapshot = list(self._filters)
        return sum(f.latency_ms for f in snapshot)

    def swap(self, new_filters: list[AudioFilter]) -> None:
        """Atomically swap the filter list. Used for live config rebuilds."""
        # Build the new list first (outside the lock, no contention
        new_list = list(new_filters)
        with self._lock:
            old = self._filters
            # Atomic reference swap, single bytecode STORE. Concurrent
            self._filters = new_list
        # zero state on old filters AFTER the swap (outside
        for f in old:
            with contextlib.suppress(Exception):
                f.reset()


# Cached lazy import of scipy.signal.lfilter.
_lfilter = None
_lfilter_import_error: Exception | None = None
_sosfilt = None
_sosfilt_import_error: Exception | None = None


def _get_sosfilt():
    """Return scipy.signal.sosfilt, importing it lazily on first call."""
    global _sosfilt, _sosfilt_import_error
    if _sosfilt is not None:
        return _sosfilt
    if _sosfilt_import_error is not None:
        raise _sosfilt_import_error
    try:
        from scipy.signal import sosfilt as _sf

        _sosfilt = _sf
    except ImportError as exc:
        _sosfilt_import_error = exc
        raise
    return _sosfilt


def _get_lfilter():
    """Return scipy.signal.lfilter, importing it lazily on first call."""
    global _lfilter, _lfilter_import_error
    if _lfilter is not None:
        return _lfilter
    if _lfilter_import_error is not None:
        raise _lfilter_import_error
    try:
        from scipy.signal import lfilter as _lf

        _lfilter = _lf
        return _lf
    except ImportError as exc:
        _lfilter_import_error = exc
        raise
