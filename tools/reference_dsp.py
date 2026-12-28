#!/usr/bin/env python3
"""Transparent f64 ternary error-feedback baseline for BDS-Next.

This is an exploratory quantizer sanity model, NOT a production encoder:
it deliberately has no interpolation/reconstruction filters and makes no
fidelity, stability, or real-time claims. Run with Python 3.10+.
"""
from __future__ import annotations

import argparse
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Case:
    name: str
    samples: tuple[float, ...]


def make_cases(count: int, rate: int) -> list[Case]:
    if count < 64:
        raise ValueError("frame count must be at least 64")
    tone = tuple(0.25 * math.sin(2 * math.pi * 997 * n / rate) for n in range(count))
    multitone = tuple(
        0.12 * math.sin(2 * math.pi * 997 * n / rate)
        + 0.08 * math.sin(2 * math.pi * min(6011, rate * 0.4) * n / rate)
        for n in range(count)
    )
    impulse = tuple(0.8 if n == count // 2 else 0.0 for n in range(count))
    near_full = tuple(0.95 * math.sin(2 * math.pi * 997 * n / rate) for n in range(count))
    return [
        Case("silence", (0.0,) * count),
        Case("positive_dc", (0.25,) * count),
        Case("negative_dc", (-0.25,) * count),
        Case("low_tone", tone),
        Case("multitone", multitone),
        Case("impulse", impulse),
        Case("near_full_scale", near_full),
    ]


def quantize(value: float) -> int:
    if value > 0.5:
        return 1
    if value < -0.5:
        return -1
    return 0


def simulate(samples: tuple[float, ...], osr: int) -> dict[str, float | int]:
    """First-order ternary error-feedback baseline; state is continuous."""
    if osr not in (32, 64):
        raise ValueError("OSR must be 32 or 64")
    state = 0.0
    peak_state = 0.0
    overloads = 0
    symbols = [0, 0, 0]
    symbol_sum = 0
    symbol_count = 0
    input_peak = max((abs(x) for x in samples), default=0.0)
    if not all(math.isfinite(x) and abs(x) <= 1.0 for x in samples):
        raise ValueError("input must be finite and normalized to [-1, 1]")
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
            symbol_count += 1
    return {
        "input_peak": input_peak,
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
    for profile, rates in (
        ("BDS4", (44100, 48000, 88200, 96000)),
        ("BDS8", (8000, 11025, 16000, 22050, 32000, 44100, 48000,
                  88200, 96000, 176400, 192000, 384000, 768000, 1536000)),
    ):
        osr = 32 if profile == "BDS4" else 64
        for rate in rates:
            cases = make_cases(frames, rate)
            for case in cases:
                rows.append((profile, rate, case.name, simulate(case.samples, osr)))
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frames", type=int, default=2048,
                        help="synthetic PCM frames per case (default: 2048)")
    args = parser.parse_args()
    rows = run_matrix(args.frames)
    failures = []
    print("profile,pcm_rate_hz,case,symbols,peak_state,overloads,symbol_mean")
    for profile, rate, name, result in rows:
        print(f"{profile},{rate},{name},{result['symbol_count']},"
              f"{result['peak_state']:.9g},{result['overloads']},"
              f"{result['symbol_mean']:.9g}")
        if result["overloads"] != 0 or result["peak_state"] > 2.0:
            failures.append((profile, rate, name, result))
    print(f"\nCases: {len(rows)}; overload failures: {len(failures)}")
    print("NOTE: passing this baseline only checks this toy quantizer's bounded state.")
    print("It does NOT validate interpolation, spectral quality, decoder response, or BDS.")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
