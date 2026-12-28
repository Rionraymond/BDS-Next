"""Frequency/amplitude sweep and PSD partition for raw ternary candidates."""
from __future__ import annotations

import argparse
import json
import math

from modulator_candidate import BDS4_CANDIDATE, BDS8_CANDIDATE, BDS8_EF2_LEAK_099, TernaryModulator
from spectral_analysis import analyze_spectrum

RECORD = 32768
TONE_FRACTIONS = (0.07, 0.16, 0.27, 0.36, 0.45)
AMPLITUDES = (0.001, 0.01, 0.05, 0.10, 0.25, 0.50)


def _db_ratio(value: float, reference: float) -> float:
    if value <= 0.0 or reference <= 0.0:
        return -math.inf
    return 20.0 * math.log10(value / reference)


def run_case(config, record_symbols: int = RECORD,
             tone_fraction: float = 0.27, amplitude: float = 0.10) -> dict:
    if record_symbols < 8192 or record_symbols & (record_symbols - 1):
        raise ValueError("record_symbols must be a power of two and at least 8192")
    if not math.isfinite(tone_fraction) or not 0.0 < tone_fraction < 0.5:
        raise ValueError("tone_fraction must be finite and in (0, 0.5)")
    if not math.isfinite(amplitude) or not 0.0 < amplitude <= 0.90:
        raise ValueError("amplitude must be finite and in (0, 0.90]")
    source_nyquist_bin = record_symbols // (2 * config.osr)
    tone_bin = round(source_nyquist_bin * tone_fraction)
    if not 1 <= tone_bin < source_nyquist_bin:
        raise ValueError("record is too short for the requested tone position")

    samples = tuple(
        amplitude * math.sin(2.0 * math.pi * tone_bin * n / record_symbols + 0.31)
        for n in range(record_symbols)
    )
    result = TernaryModulator(config).process(samples)
    spectrum = analyze_spectrum(result.symbols, 1.0, "rectangular")
    fundamental_peak = spectrum.amplitude_peak[tone_bin]
    fundamental_rms = fundamental_peak / math.sqrt(2.0)
    bin_width = 1.0 / record_symbols
    inband_bins = list(range(1, source_nyquist_bin + 1))
    inband_residual_bins = [k for k in inband_bins if k != tone_bin]
    upper_bins = list(range(source_nyquist_bin + 1, record_symbols // 2 + 1))

    def integrated_rms(indices: list[int]) -> float:
        power = sum(spectrum.psd_fs2_per_hz[k] * bin_width for k in indices)
        return math.sqrt(max(0.0, power))

    def strongest(indices: list[int]) -> dict:
        if not indices:
            return {"bin": None, "peak": 0.0, "db_relative_to_fundamental": -math.inf}
        k = max(indices, key=lambda index: spectrum.amplitude_peak[index])
        peak = spectrum.amplitude_peak[k]
        return {
            "bin": k,
            "cycles_per_symbol": k / record_symbols,
            "peak": peak,
            "db_relative_to_fundamental": _db_ratio(peak, fundamental_peak),
        }

    inband_rms = integrated_rms(inband_residual_bins)
    upper_rms = integrated_rms(upper_bins)
    return {
        "profile": config.name,
        "osr": config.osr,
        "record_symbols": record_symbols,
        "tone_fraction_of_source_nyquist": tone_fraction,
        "tone_bin": tone_bin,
        "tone_cycles_per_symbol": tone_bin / record_symbols,
        "input_amplitude_peak": amplitude,
        "source_nyquist_bin": source_nyquist_bin,
        "fundamental_output_peak": fundamental_peak,
        "inband_residual_rms": inband_rms,
        "inband_residual_db_relative_to_fundamental": _db_ratio(
            inband_rms, fundamental_rms),
        "upperband_residual_rms": upper_rms,
        "upperband_residual_db_relative_to_fundamental": _db_ratio(
            upper_rms, fundamental_rms),
        "strongest_inband_nonfundamental": strongest(inband_residual_bins),
        "strongest_upperband_component": strongest(upper_bins),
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
    cases = [
        run_case(config, args.record_symbols, fraction, amplitude)
        for config in (BDS4_CANDIDATE, BDS8_CANDIDATE, BDS8_EF2_LEAK_099)
        for fraction in TONE_FRACTIONS
        for amplitude in AMPLITUDES
    ]
    print(json.dumps({
        "status": "experimental_raw_ternary_frequency_amplitude_psd_matrix",
        "warning": (
            "PSD is measured on the raw ternary stream, not reconstructed PCM. "
            "It is a diagnostic partition, not standardized noise or audio quality."
        ),
        "tone_fractions": list(TONE_FRACTIONS),
        "amplitudes": list(AMPLITUDES),
        "case_count": len(cases),
        "cases": cases,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
