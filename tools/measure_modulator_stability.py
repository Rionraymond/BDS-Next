"""Deterministic amplitude-sweep and idle-tone characterization for the ternary modulator."""
from __future__ import annotations

import argparse
import json
import math
from modulator_candidate import BDS4_CANDIDATE, BDS8_CANDIDATE, BDS8_EF2_LEAK_099, TernaryModulator
from spectral_analysis import analyze_spectrum

RECORD = 32768
TONE_BIN = 137
AMPLITUDES = (0.001, 0.01, 0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95)
IDLE_LEVELS = (0.0, 1e-6, 1e-4, 1e-3, 0.01)


def _minimal_period(values: tuple[int, ...]) -> int | None:
    """Return exact period of a finite sequence, or None if it is not periodic."""
    if not values:
        return None
    prefix = [0] * len(values)
    for i in range(1, len(values)):
        j = prefix[i - 1]
        while j and values[i] != values[j]:
            j = prefix[j - 1]
        if values[i] == values[j]:
            j += 1
        prefix[i] = j
    candidate = len(values) - prefix[-1]
    return candidate if len(values) % candidate == 0 and candidate < len(values) else None


def _spectrum_metrics(symbols: tuple[int, ...],
                      excluded_bins: tuple[int, ...] = (),
                      osr: int | None = None) -> dict:
    spectrum = analyze_spectrum(symbols, 1.0, "rectangular")
    excluded = set(excluded_bins)
    all_bins = [k for k in range(1, len(spectrum.amplitude_peak))
                if k not in excluded]
    if not all_bins:
        raise ValueError("spectrum has no bins available for spur analysis")

    def peak_metrics(bins: list[int], prefix: str) -> dict:
        if not bins:
            return {
                f"{prefix}_bin": None,
                f"{prefix}_cycles_per_symbol": None,
                f"{prefix}_peak": 0.0,
                f"{prefix}_dbfs_peak": -math.inf,
            }
        peak_bin = max(bins, key=lambda k: spectrum.amplitude_peak[k])
        peak = spectrum.amplitude_peak[peak_bin]
        return {
            f"{prefix}_bin": peak_bin,
            f"{prefix}_cycles_per_symbol": peak_bin / len(symbols),
            f"{prefix}_peak": peak,
            f"{prefix}_dbfs_peak": 20.0 * math.log10(max(peak, 1e-300)),
        }

    result = peak_metrics(all_bins, "dominant_spur")
    if osr is not None:
        if osr not in (32, 64):
            raise ValueError("OSR must be 32 or 64")
        input_nyquist_bin = len(symbols) // (2 * osr)
        inband = [k for k in all_bins if k <= input_nyquist_bin]
        outband = [k for k in all_bins if k > input_nyquist_bin]
        result.update(peak_metrics(inband, "dominant_inband_spur"))
        result.update(peak_metrics(outband, "dominant_out_of_band_spur"))
    return result


def run_profile(config, record_symbols: int = RECORD) -> dict:
    if record_symbols < 256 or record_symbols & (record_symbols - 1):
        raise ValueError("record_symbols must be a power of two and at least 256")
    amplitude_results = []
    tone_bin = min(TONE_BIN, max(1, record_symbols // (4 * config.osr)))
    for amplitude in AMPLITUDES:
        samples = tuple(amplitude * math.sin(
            2.0 * math.pi * tone_bin * n / record_symbols)
            for n in range(record_symbols))
        modulator = TernaryModulator(config)
        result = modulator.process(samples)
        amplitude_results.append({
            "input_peak": amplitude,
            "input_frequency_cycles_per_symbol": tone_bin / record_symbols,
            "symbol_mean": result.symbol_mean,
            "symbol_mean_error": result.symbol_mean - sum(samples) / len(samples),
            "peak_state_1": result.peak_state_1,
            "peak_state_2": result.peak_state_2,
            "overload_count": result.overload_count,
            "clipped_input_count": result.clipped_input_count,
            "symbol_minus_fraction": result.symbol_minus / record_symbols,
            "symbol_zero_fraction": result.symbol_zero / record_symbols,
            "symbol_plus_fraction": result.symbol_plus / record_symbols,
            **_spectrum_metrics(result.symbols, (tone_bin,), config.osr),
        })

    idle_results = []
    for level in IDLE_LEVELS:
        modulator = TernaryModulator(config)
        result = modulator.process((level,) * record_symbols)
        tail = result.symbols[-min(8192, record_symbols):]
        idle_results.append({
            "input_dc": level,
            "symbol_mean": result.symbol_mean,
            "symbol_mean_error": result.symbol_mean - level,
            "peak_state_1": result.peak_state_1,
            "peak_state_2": result.peak_state_2,
            "overload_count": result.overload_count,
            "clipped_input_count": result.clipped_input_count,
            "exact_tail_period_symbols": _minimal_period(tail),
            **_spectrum_metrics(tail, osr=config.osr),
        })
    return {
        "profile": config.name,
        "osr": config.osr,
        "record_symbols": record_symbols,
        "amplitude_sweep": amplitude_results,
        "idle_dc_sweep": idle_results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    print(json.dumps({
        "status": "experimental_modulator_characterization",
        "warning": (
            "Raw ternary-stream diagnostics only; not reconstructed audio "
            "quality, standardized noise measurements, or production approval."
        ),
        "profiles": [run_profile(BDS4_CANDIDATE), run_profile(BDS8_CANDIDATE), run_profile(BDS8_EF2_LEAK_099)],
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
