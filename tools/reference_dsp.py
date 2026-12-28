#!/usr/bin/env python3
"""Deterministic f64 stimulus and toy ternary-state baseline for BDS-Next.

No random/noise stimuli are used. Tone frequencies are coherent FFT-bin
frequencies derived from each test's actual sample rate and record length.
This module is a stimulus-validation baseline, NOT a production encoder.
"""
from __future__ import annotations

import argparse
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Case:
    name: str
    samples: tuple[float, ...]
    description: str


def _sine(count: int, rate: int, bin_number: int, amplitude: float,
          phase: float = 0.0) -> tuple[float, ...]:
    if count <= 0 or rate <= 0 or not 0 < bin_number < count // 2:
        raise ValueError("invalid coherent tone geometry")
    return tuple(amplitude * math.sin(
        2.0 * math.pi * bin_number * n / count + phase
    ) for n in range(count))


def _chirp(count: int, rate: int, start_bin: float,
           end_fraction_nyquist: float, amplitude: float) -> tuple[float, ...]:
    """Linear-frequency chirp; phase is the analytic integral of f(t)."""
    if count <= 1 or rate <= 0 or start_bin <= 0:
        raise ValueError("invalid chirp geometry")
    f0 = start_bin * rate / count
    f1 = end_fraction_nyquist * rate / 2.0
    if not f0 < f1 < rate / 2.0:
        raise ValueError("chirp must remain strictly below Nyquist")
    duration = count / rate
    slope = (f1 - f0) / duration
    return tuple(amplitude * math.sin(
        2.0 * math.pi * (f0 * t + 0.5 * slope * t * t)
    ) for t in (n / rate for n in range(count)))


def make_cases(count: int, rate: int) -> list[Case]:
    """Create reproducible, explicitly bounded stimuli for one PCM rate.

    Coherent tones use integer DFT bins, so a rectangular-window FFT has no
    leakage for stationary tone cases. The chirp is deliberately non-coherent
    and must be measured with a suitable window in later spectral tooling.
    """
    if count < 128 or rate <= 0:
        raise ValueError("need at least 128 frames and a positive sample rate")
    low_bin = 3
    mid_bin = max(5, count // 32)
    upper_bin = max(mid_bin + 2, (count // 2) - 5)
    if upper_bin >= count // 2:
        raise ValueError("record too short for test-bin plan")

    low = _sine(count, rate, low_bin, 0.01)
    mid = _sine(count, rate, mid_bin, 0.25)
    high = _sine(count, rate, upper_bin, 0.25)
    # Distinct coherent bins; amplitudes sum to 0.30 peak worst-case bound.
    multitone = tuple(
        0.12 * math.sin(2.0 * math.pi * (count // 64) * n / count)
        + 0.10 * math.sin(2.0 * math.pi * (count // 23) * n / count)
        + 0.08 * math.sin(2.0 * math.pi * (count // 11) * n / count)
        for n in range(count)
    )
    impulse = tuple(0.8 if n == count // 2 else 0.0 for n in range(count))
    near_full = _sine(count, rate, mid_bin, 0.95)
    chirp = _chirp(count, rate, 2.0, 0.90, 0.5)

    return [
        Case("silence", (0.0,) * count, "exact digital zero"),
        Case("dc_positive", (0.25,) * count, "constant +0.25 FS"),
        Case("dc_negative", (-0.25,) * count, "constant -0.25 FS"),
        Case("tone_low", low, f"0.01 FS, coherent bin {low_bin}"),
        Case("tone_mid", mid, f"0.25 FS, coherent bin {mid_bin}"),
        Case("tone_upper", high, f"0.25 FS, coherent bin {upper_bin}"),
        Case("multitone", multitone, "three coherent bins; peak bound 0.30 FS"),
        Case("chirp", chirp, "linear sweep from 2 record bins to 0.90 Nyquist"),
        Case("impulse", impulse, "single +0.8 FS sample at record midpoint"),
        Case("near_full_scale", near_full, f"0.95 FS, coherent bin {mid_bin}"),
    ]


def quantize(value: float) -> int:
    if value > 0.5:
        return 1
    if value < -0.5:
        return -1
    return 0


def simulate(samples: tuple[float, ...], osr: int) -> dict[str, float | int]:
    """First-order ternary error-feedback baseline; intentionally not BDS DSP."""
    if osr not in (32, 64):
        raise ValueError("OSR must be 32 or 64")
    if not all(math.isfinite(x) and abs(x) <= 1.0 for x in samples):
        raise ValueError("input must be finite and normalized to [-1, 1]")
    state = 0.0
    peak_state = 0.0
    overloads = 0
    symbols = [0, 0, 0]
    symbol_sum = 0
    for x in samples:
        for _ in range(osr):
            state += x
            q = quantize(state)
            state -= q
            peak_state = max(peak_state, abs(state))
            if abs(state) > 2.0:
                overloads += 1
            symbols[q + 1] += 1
            symbol_sum += q
    symbol_count = len(samples) * osr
    return {
        "input_peak": max((abs(x) for x in samples), default=0.0),
        "peak_state": peak_state,
        "overloads": overloads,
        "symbol_minus": symbols[0],
        "symbol_zero": symbols[1],
        "symbol_plus": symbols[2],
        "symbol_mean": symbol_sum / symbol_count if symbol_count else 0.0,
        "symbol_count": symbol_count,
    }


def run_matrix(frames: int) -> list[tuple[str, int, str, dict[str, float | int]]]:
    rows = []
    profiles = (
        ("BDS4", 32, (44100, 48000, 88200, 96000)),
        ("BDS8", 64, (8000, 11025, 16000, 22050, 32000, 44100, 48000,
                     88200, 96000, 176400, 192000, 384000, 768000, 1536000)),
    )
    for profile, osr, rates in profiles:
        for rate in rates:
            for case in make_cases(frames, rate):
                rows.append((profile, rate, case.name, simulate(case.samples, osr)))
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frames", type=int, default=4096,
                        help="synthetic PCM frames per case (default: 4096)")
    args = parser.parse_args()
    rows = run_matrix(args.frames)
    failures = []
    print("profile,pcm_rate_hz,case,symbols,peak_state,overloads,symbol_mean")
    for profile, rate, name, result in rows:
        print(f"{profile},{rate},{name},{result['symbol_count']},"
              f"{result['peak_state']:.12g},{result['overloads']},"
              f"{result['symbol_mean']:.12g}")
        if result["overloads"] != 0 or result["peak_state"] > 2.0:
            failures.append((profile, rate, name, result))
    print(f"\nCases: {len(rows)}; overload failures: {len(failures)}")
    print("This is a quantizer-state smoke test only; no fidelity claim is made.")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
