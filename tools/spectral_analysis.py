"""Deterministic, dependency-free FFT and spectral measurement helpers.

The implementation is intended for reference/test tooling, not real-time audio.
PSD uses |FFT(x*w)|^2 / (Fs * sum(w^2)); the one-sided spectrum doubles
positive-frequency bins except DC and Nyquist.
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
    n=len(samples)
    if n < 2 or n & (n-1):
        raise ValueError("frame count must be a power of two and at least 2")
    if not all(math.isfinite(x) for x in samples):
        raise ValueError("samples must all be finite")

def _window_values(n: int, name: str) -> tuple[float,...]:
    if name=="rectangular": return (1.0,)*n
    if name=="hann":
        if n<3: raise ValueError("Hann window requires at least 3 frames")
        return tuple(0.5-0.5*math.cos(2*math.pi*i/(n-1)) for i in range(n))
    raise ValueError("window must be 'rectangular' or 'hann'")

def _fft(values: Sequence[complex]) -> list[complex]:
    n=len(values); out=list(values); j=0
    for i in range(1,n):
        bit=n>>1
        while j&bit: j^=bit; bit>>=1
        j^=bit
        if i<j: out[i],out[j]=out[j],out[i]
    size=2
    while size<=n:
        half=size//2; angle=-2*math.pi/size
        root=complex(math.cos(angle),math.sin(angle))
        for start in range(0,n,size):
            twiddle=1+0j
            for off in range(half):
                even=out[start+off]; odd=twiddle*out[start+off+half]
                out[start+off]=even+odd; out[start+off+half]=even-odd
                twiddle*=root
        size*=2
    return out

def analyze_spectrum(samples: Sequence[float], sample_rate_hz: float,
                     window: str="rectangular") -> Spectrum:
    """Return one-sided peak-amplitude spectrum and PSD density in FS²/Hz."""
    _validate(samples,sample_rate_hz); n=len(samples); weights=_window_values(n,window)
    sw=sum(weights); sw2=sum(w*w for w in weights)
    if sw<=0 or sw2<=0: raise ValueError("invalid window normalization")
    transformed=_fft([complex(x*w,0) for x,w in zip(samples,weights)])
    half=n//2; frequencies=[]; amplitudes=[]; psd=[]
    for k in range(half+1):
        mag=abs(transformed[k]); frequencies.append(k*sample_rate_hz/n)
        scale=1.0 if k in (0,half) else 2.0
        amplitudes.append(scale*mag/sw)
        psd.append(scale*mag*mag/(sample_rate_hz*sw2))
    return Spectrum(sample_rate_hz,n,window,sw/n,n*sw2/(sw*sw),
        tuple(frequencies),tuple(amplitudes),tuple(psd),
        math.sqrt(sum(x*x for x in samples)/n),max(abs(x) for x in samples),
        sum(samples)/n)

@dataclass(frozen=True)
class ToneResult:
    fundamental_bin: int
    fundamental_peak: float
    fundamental_rms: float
    residual_rms: float
    thdn_ratio: float
    thdn_db: float
    total_rms: float


@dataclass(frozen=True)
class BandResidualResult:
    fundamental_bin: int
    low_band_rms: float
    upper_band_rms: float
    low_band_db_relative_to_fundamental: float
    upper_band_db_relative_to_fundamental: float
    low_band_hz: float
    split_hz: float
    high_band_hz: float

def measure_coherent_band_residual(
        samples: Sequence[float], sample_rate_hz: float,
        fundamental_bin: int, split_hz: float,
        low_hz: float = 20.0, high_hz: float | None = None,
        guard_bins: int = 0) -> BandResidualResult:
    """Partition non-DC residual power around a coherent fundamental.

    The fundamental and optional adjacent guard bins are excluded from both
    bands. Harmonics and all other bins remain included. The lower band is
    [low_hz, split_hz]; the upper band is (split_hz, high_hz]. This is a
    diagnostic partition, not a standardized noise measurement.
    """
    _validate(samples, sample_rate_hz)
    n = len(samples)
    nyquist = sample_rate_hz / 2.0
    upper = nyquist if high_hz is None else float(high_hz)
    if not 1 <= fundamental_bin < n // 2:
        raise ValueError("fundamental bin must be strictly between DC and Nyquist")
    if guard_bins < 0:
        raise ValueError("guard_bins must be non-negative")
    if (not math.isfinite(low_hz) or not math.isfinite(split_hz)
            or not math.isfinite(upper) or low_hz < 0
            or not low_hz < split_hz < upper <= nyquist):
        raise ValueError("bands must satisfy 0 <= low < split < high <= Nyquist")
    transformed = _fft([complex(float(x), 0.0) for x in samples])
    excluded = set(range(max(1, fundamental_bin - guard_bins),
                         min(n // 2, fundamental_bin + guard_bins) + 1))
    bin_hz = sample_rate_hz / n
    low_start = max(1, math.ceil(low_hz / bin_hz))
    split_bin = math.floor(split_hz / bin_hz)
    upper_end = min(n // 2, math.floor(upper / bin_hz))

    def band_power(first: int, last: int) -> float:
        power = 0.0
        for k in range(first, last + 1):
            if k in excluded:
                continue
            factor = 1.0 if k == n // 2 else 2.0
            power += factor * abs(transformed[k]) ** 2 / (n * n)
        return power

    low_rms = math.sqrt(band_power(low_start, min(split_bin, n // 2)))
    upper_rms = math.sqrt(band_power(max(low_start, split_bin + 1), upper_end))
    fundamental_peak = 2.0 * abs(transformed[fundamental_bin]) / n
    fundamental_rms = fundamental_peak / math.sqrt(2.0)
    def relative_db(value: float) -> float:
        return (20.0 * math.log10(value / fundamental_rms)
                if value > 0 and fundamental_rms > 0 else -math.inf)
    return BandResidualResult(fundamental_bin, low_rms, upper_rms,
        relative_db(low_rms), relative_db(upper_rms), low_hz,
        split_bin * bin_hz, upper_end * bin_hz)

def measure_coherent_tone(samples: Sequence[float], sample_rate_hz: float,
                          fundamental_bin: int, guard_bins: int=0) -> ToneResult:
    """Measure coherent-tone THD+N.

    Only the fundamental bin (and optional adjacent guard bins) is excluded.
    Harmonics remain in residual power and therefore count as distortion.
    DC is excluded by convention and must be reported separately. The full
    residual band extends to Nyquist; this is not a standardized analyzer.
    """
    spec=analyze_spectrum(samples,sample_rate_hz,"rectangular")
    n=spec.frame_count; half=n//2
    if not 1<=fundamental_bin<half:
        raise ValueError("fundamental bin must be strictly between DC and Nyquist")
    if guard_bins<0: raise ValueError("guard_bins must be non-negative")
    raw=_fft([complex(x,0) for x in samples])
    excluded=set(range(max(1,fundamental_bin-guard_bins),
                       min(half,fundamental_bin+guard_bins)+1))
    residual_power=0.0
    for k in range(1,half+1):
        if k in excluded: continue
        factor=1.0 if k==half else 2.0
        residual_power+=factor*abs(raw[k])**2/(n*n)
    peak=2*abs(raw[fundamental_bin])/n
    rms=peak/math.sqrt(2)
    residual=math.sqrt(residual_power)
    ratio=residual/rms if rms else math.inf
    db=20*math.log10(ratio) if ratio>0 else -math.inf
    return ToneResult(fundamental_bin,peak,rms,residual,ratio,db,spec.input_rms)
