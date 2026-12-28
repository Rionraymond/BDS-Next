"""Measure reconstruction-filter rejection of decimation alias images.

This is a linear FIR frequency-response audit, not a full codec measurement.
"""
from __future__ import annotations
import math
from dataclasses import dataclass
from reconstruction_reference import TernaryReconstructor

@dataclass(frozen=True)
class AliasCase:
    osr: int
    sample_rate_hz: int
    baseband_fraction_of_nyquist: float
    baseband_frequency_hz: float
    first_image_rejection_db: float
    worst_image_rejection_db: float
    worst_image_frequency_hz: float
    image_count: int

def response_magnitude(taps: tuple[float, ...], cycles_per_sample: float) -> float:
    """Evaluate a real symmetric FIR response using its zero-phase cosine sum."""
    if not taps or not math.isfinite(cycles_per_sample) or not 0 <= cycles_per_sample <= 0.5:
        raise ValueError("non-empty taps and normalized frequency in [0, 0.5] required")
    midpoint = (len(taps) - 1) / 2.0
    return abs(sum(value * math.cos(2.0 * math.pi * cycles_per_sample * (i-midpoint))
                   for i, value in enumerate(taps)))

def alias_image_frequencies(osr: int, baseband_cycles_per_output: float) -> tuple[float, ...]:
    """Return distinct high-rate frequencies that fold to the selected output tone."""
    if osr not in (32, 64):
        raise ValueError("OSR must be 32 or 64")
    if not math.isfinite(baseband_cycles_per_output) or not 0 < baseband_cycles_per_output < 0.5:
        raise ValueError("baseband frequency must be strictly between DC and output Nyquist")
    base = baseband_cycles_per_output / osr
    images: set[float] = set()
    for k in range(1, osr // 2 + 1):
        for candidate in (k / osr - base, k / osr + base):
            folded = min(candidate, 1.0 - candidate)
            if 0 < folded <= 0.5:
                images.add(folded)
    return tuple(sorted(images))

def measure_profile(profile: str, sample_rate_hz: int,
                    positions: tuple[float, ...] = (0.05, 0.25, 0.50, 0.75, 0.90)) -> tuple[AliasCase, ...]:
    if profile not in ("BDS4", "BDS8"):
        raise ValueError("profile must be BDS4 or BDS8")
    osr = 32 if profile == "BDS4" else 64
    recon = TernaryReconstructor(osr, sample_rate_hz)
    output: list[AliasCase] = []
    for fraction in positions:
        if not math.isfinite(fraction) or not 0 < fraction < 1:
            raise ValueError("tone positions must be between 0 and 1 of Nyquist")
        baseband_cycles = fraction * 0.5
        base_mag = response_magnitude(recon.taps, baseband_cycles / osr)
        if base_mag <= 1e-15:
            raise RuntimeError("reconstruction passband response is numerically zero")
        images = alias_image_frequencies(osr, baseband_cycles)
        levels = [(20.0 * math.log10(max(response_magnitude(recon.taps, f), 1e-300)
                                     / base_mag), f) for f in images]
        worst_db, worst_frequency = max(levels, key=lambda item: item[0])
        first_db = max(level for level, _ in levels
                       if abs(_ - (1.0 / osr - baseband_cycles / osr)) < 1e-12)
        output.append(AliasCase(osr, sample_rate_hz, fraction,
            fraction * sample_rate_hz / 2.0, first_db, worst_db,
            worst_frequency * sample_rate_hz * osr, len(images)))
    return tuple(output)

def main() -> None:
    for profile, rate in (("BDS4", 44100), ("BDS8", 48000)):
        recon = TernaryReconstructor(32 if profile == "BDS4" else 64, rate)
        print(f"{profile} rate={rate}Hz taps={len(recon.taps)} "
              f"passband={recon.source_cutoff_hz:.1f}Hz stop={recon.stopband_edge_hz:.1f}Hz")
        for case in measure_profile(profile, rate):
            print(f"  {case.baseband_fraction_of_nyquist:>4.0%} Nyquist "
                  f"({case.baseband_frequency_hz:>8.1f}Hz): "
                  f"first-image={case.first_image_rejection_db:>8.2f}dB "
                  f"worst-image={case.worst_image_rejection_db:>8.2f}dB "
                  f"at {case.worst_image_frequency_hz:.1f}Hz "
                  f"({case.image_count} images)")
if __name__ == "__main__":
    main()
