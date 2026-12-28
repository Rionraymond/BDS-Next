"""Deterministic, dependency-free FFT and spectral measurement helpers.

The implementation is intended for reference/test tooling, not real-time audio.
PSD uses the periodogram normalization |FFT(x*w)|^2 / (Fs * sum(w^2)).
One-sided PSD doubles positive-frequency bins except DC and Nyquist.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence


@dataclass(frozen=True)
class Spectrum:
    sample_rate_hz: float
    frame_count: int
    window: str
    coherent_gain: float
    enbw_bins: float
    frequencies_hz: tuple[float, ...]
    amplitude_peak: tuple[float, ...]
    psd_fs2_per_hz: tuple[float, ...]
    input_rms: float
    input_peak: float
    dc_offset: float


def _validate(samples: Sequence[float], sample_rate_hz: float) -> None:
    if not math.isfinite(sample_rate_hz) or sample_rate_hz <= 0:
        raise ValueError("sample rate must be finite and positive")
    n = len(samples)
    if n < 2 or n & (n - 1):
        raise ValueError("frame count must be a power of two and at least 2")
    if not all(math.isfinite(x) for x in samples):
        raise ValueError("samples must all be finite")


def _window_values(n: int, name: str) -> tuple[float, ...]:
    if name == "rectangular":
        return (1.0,) * n
    if name == "hann":
        if n < 3:
            raise ValueError("Hann window requires at least 3 frames")
        return tuple(0.5 - 0.5 * math.cos(2.0 * math.pi * i / (n - 1))
                     for i in range(n))
    raise ValueError("window must be 'rectangular' or 'hann'")


def _fft(values: Sequence[complex]) -> list[complex]:
    n = len(values)
    out = list(values)
    j = 0
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j ^= bit
        if i < j:
            out[i], out[j] = out[j], out[i]

    size = 2
    while size <= n:
        half = size // 2
        angle = -2.0 * math.pi / size
        root = complex(math.cos(angle), math.sin(angle))
        for start in range(0, n, size):
            twiddle = 1.0 + 0.0j
            for offset in range(half):
                even = out[start + offset]
                odd = twiddle * out[start + offset + half]
                out[start + offset] = even + odd
                out[start + offset + half] = even - odd
                twiddle *= root
        size *= 2
    return out


def analyze_spectrum(samples: Sequence[float], sample_rate_hz: float,
                     window: str = "rectangular") -> Spectrum:
    """Return one-sided peak-amplitude spectrum and PSD density.

    Peak amplitude is normalized by the window coherent gain. PSD is normalized
    by window energy and sample rate. Integrating the one-sided PSD yields the
    window-weighted mean-square value (up to floating-point roundoff).
    """
    _validate(samples, sample_rate_hz)
    n = len(samples)
    weights = _window_values(n, window)
    sum_w = sum(weights)
    sum_w2 = sum(w * w for w in weights)
    if sum_w <= 0 or sum_w2 <= 0:
        raise ValueError("invalid window normalization")
    transformed = _fft([complex(x * w, 0.0) for x, w in zip(samples, weights)])
    half = n // 2
    frequencies = []
    amplitudes = []
    psd = []
    for k in range(half + 1):
        magnitude = abs(transformed[k])
        frequencies.append(k * sample_rate_hz / n)
        scale = 1.0 if k in (0, half) else 2.0
        amplitudes.append(scale * magnitude / sum_w)
        psd.append(scale * magnitude * magnitude / (sample_rate_hz * sum_w2))
    mean = sum(samples) / n
    rms = math.sqrt(sum(x * x for x in samples) / n)
    peak = max(abs(x) for x in samples)
    return Spectrum(
        sample_rate_hz=sample_rate_hz,
        frame_count=n,
        window=window,
        coherent_gain=sum_w / n,
        enbw_bins=n * sum_w2 / (sum_w * sum_w),
        frequencies_hz=tuple(frequencies),
        amplitude_peak=tuple(amplitudes),
        psd_fs2_per_hz=tuple(psd),
        input_rms=rms,
        input_peak=peak,
        dc_offset=mean,
    )


@dataclass(frozen=True)
class ToneResult:
    fundamental_bin: int
    fundamental_peak: float
    fundamental_rms: float
    residual_rms: float
    thdn_ratio: float
    thdn_db: float
    total_rms: float


def measure_coherent_tone(samples: Sequence[float], sample_rate_hz: float,
                          fundamental_bin: int, harmonics: int = 5,
                          guard_bins: int = 0) -> ToneResult:
    """Measure coherent-tone THD+N with a rectangular-window FFT.

    The caller supplies the known coherent fundamental bin. The fundamental
    and each in-band harmonic are excluded from residual power. This protocol
    is for stationary coherent records; it is not suitable for chirps or
    non-coherent tones. guard_bins may be increased for known modulation
    sidebands, but must be reported with the result.
    """
    spec = analyze_spectrum(samples, sample_rate_hz, "rectangular")
    n = spec.frame_count
    half = n // 2
    if not 1 <= fundamental_bin < half:
        raise ValueError("fundamental bin must be strictly between DC and Nyquist")
    if harmonics < 1 or guard_bins < 0:
        raise ValueError("harmonics must be positive and guard_bins non-negative")

    raw = _fft([complex(x, 0.0) for x in samples])
    excluded: set[int] = set()
    for harmonic in range(1, harmonics + 1):
        center = fundamental_bin * harmonic
        if center > half:
            break
        for k in range(max(0, center - guard_bins),
                       min(half, center + guard_bins) + 1):
            excluded.add(k)

    residual_power = 0.0
    for k in range(half + 1):
        if k in excluded or k == 0:
            continue
        factor = 1.0 if k == half else 2.0
        residual_power += factor * (abs(raw[k]) ** 2) / (n * n)
    residual_rms = math.sqrt(residual_power)
    fundamental_peak = 2.0 * abs(raw[fundamental_bin]) / n
    fundamental_rms = fundamental_peak / math.sqrt(2.0)
    ratio = residual_rms / fundamental_rms if fundamental_rms else math.inf
    db = 20.0 * math.log10(ratio) if ratio > 0 else -math.inf
    return ToneResult(
        fundamental_bin=fundamental_bin,
        fundamental_peak=fundamental_peak,
        fundamental_rms=fundamental_rms,
        residual_rms=residual_rms,
        thdn_ratio=ratio,
        thdn_db=db,
        total_rms=spec.input_rms,
    )
