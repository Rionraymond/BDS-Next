"""Deterministic two-tone intermodulation characterization of ternary candidates."""
from __future__ import annotations

import argparse
import json
import math

from modulator_candidate import BDS4_CANDIDATE, BDS8_CANDIDATE, BDS8_EF2_LEAK_099, TernaryModulator
from spectral_analysis import analyze_spectrum

RECORD = 32768
AMPLITUDE_1 = 0.18
AMPLITUDE_2 = 0.14
AMPLITUDE_SCALES = (0.25, 0.5, 1.0, 1.5)


def run_profile(config, record_symbols: int = RECORD,
                amplitude_scale: float = 1.0) -> dict:
    if record_symbols < 1024 or record_symbols & (record_symbols - 1):
        raise ValueError("record_symbols must be a power of two and at least 1024")
    if not math.isfinite(amplitude_scale) or not 0.0 < amplitude_scale <= 2.0:
        raise ValueError("amplitude_scale must be finite and in (0, 2]")
    amplitude_1 = AMPLITUDE_1 * amplitude_scale
    amplitude_2 = AMPLITUDE_2 * amplitude_scale
    source_nyquist_bin = record_symbols // (2 * config.osr)
    bin_1 = max(2, round(source_nyquist_bin * 0.18))
    bin_2 = max(bin_1 + 2, round(source_nyquist_bin * 0.31))
    if bin_2 >= source_nyquist_bin:
        raise ValueError("record too short to place both tones below source Nyquist")
    im3_low = abs(2 * bin_1 - bin_2)
    im3_high = 2 * bin_2 - bin_1
    second_difference = bin_2 - bin_1
    second_sum = bin_1 + bin_2
    if not 0 < im3_low < source_nyquist_bin or im3_high >= source_nyquist_bin:
        raise ValueError("record geometry places an IM3 product outside source band")

    samples = tuple(
        amplitude_1 * math.sin(2.0 * math.pi * bin_1 * n / record_symbols + 0.17)
        + amplitude_2 * math.sin(2.0 * math.pi * bin_2 * n / record_symbols + 0.73)
        for n in range(record_symbols)
    )
    modulator = TernaryModulator(config)
    result = modulator.process(samples)
    spectrum = analyze_spectrum(result.symbols, 1.0, "rectangular")
    fundamental_peak = max(spectrum.amplitude_peak[bin_1],
                           spectrum.amplitude_peak[bin_2])

    def component(bin_index: int) -> dict:
        peak = spectrum.amplitude_peak[bin_index]
        return {
            "bin": bin_index,
            "cycles_per_symbol": bin_index / record_symbols,
            "peak": peak,
            "db_relative_to_larger_fundamental": (
                20.0 * math.log10(max(peak, 1e-300) / fundamental_peak)
            ),
        }

    excluded = {0, bin_1, bin_2}
    inband_bins = [k for k in range(1, source_nyquist_bin + 1)
                   if k not in excluded]
    worst_inband = max(inband_bins, key=lambda k: spectrum.amplitude_peak[k])
    return {
        "profile": config.name,
        "osr": config.osr,
        "record_symbols": record_symbols,
        "amplitude_scale": amplitude_scale,
        "input_peak_sum_bound": amplitude_1 + amplitude_2,
        "source_nyquist_bin": source_nyquist_bin,
        "input_tones": [
            {"bin": bin_1, "peak": amplitude_1},
            {"bin": bin_2, "peak": amplitude_2},
        ],
        "fundamental_output": {
            "tone_1": component(bin_1),
            "tone_2": component(bin_2),
        },
        "intermodulation_products": {
            "im2_difference": component(second_difference),
            "im2_sum": component(second_sum),
            "im3_lower": component(im3_low),
            "im3_upper": component(im3_high),
        },
        "worst_nonfundamental_inband_spur": component(worst_inband),
        "symbol_mean": result.symbol_mean,
        "peak_state_1": result.peak_state_1,
        "peak_state_2": result.peak_state_2,
        "overload_count": result.overload_count,
        "clipped_input_count": result.clipped_input_count,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record-symbols", type=int, default=RECORD)
    args = parser.parse_args()
    print(json.dumps({
        "status": "experimental_two_tone_intermodulation_amplitude_sweep",
        "warning": (
            "Raw ternary-stream bin diagnostics only; not reconstructed audio "
            "IMD, standardized SMPTE/ITU measurements, or production approval."
        ),
        "amplitude_scales": list(AMPLITUDE_SCALES),
        "profiles": [
            run_profile(config, args.record_symbols, scale)
            for config in (BDS4_CANDIDATE, BDS8_CANDIDATE, BDS8_EF2_LEAK_099)
            for scale in AMPLITUDE_SCALES
        ],
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
