"""Low-level pole-radius/angle sweep for experimental ternary feedback candidates.

This is a raw-symbol research diagnostic. It does not approve coefficients or
measure reconstructed PCM quality.
"""
from __future__ import annotations
import argparse
import json
import math
from dataclasses import dataclass
from modulator_candidate import BDS4_CANDIDATE, BDS8_CANDIDATE, ModulatorConfig, TernaryModulator
from spectral_analysis import analyze_spectrum

DEFAULT_RECORD = 8192
AMPLITUDES = (0.0003, 0.001, 0.003, 0.01)
TONE_FRACTIONS = (0.10, 0.30, 0.45)
POLE_PAIRS = ((0.85, 0.08), (0.85, 0.16), (0.92, 0.08), (0.92, 0.16))


@dataclass(frozen=True)
class Candidate:
    config: ModulatorConfig
    radius: float | None
    angle_rad: float | None


def build_candidates(base: ModulatorConfig) -> tuple[Candidate, ...]:
    candidates = [Candidate(base, None, None)]
    for radius, angle in POLE_PAIRS:
        a = 2.0 * radius * math.cos(angle)
        b = -(radius * radius)
        name = f"{base.name}-P{radius:.2f}-T{angle:.2f}"
        candidates.append(Candidate(
            ModulatorConfig(name, base.osr, a, b, base.state_limit),
            radius, angle))
    return tuple(candidates)


def run_case(config: ModulatorConfig, record_symbols: int,
             tone_fraction: float, amplitude: float) -> dict:
    if record_symbols < 8192 or record_symbols & (record_symbols - 1):
        raise ValueError("record_symbols must be a power of two and at least 8192")
    if not math.isfinite(tone_fraction) or not 0.0 < tone_fraction < 0.5:
        raise ValueError("tone_fraction must be finite and in (0, 0.5)")
    if not math.isfinite(amplitude) or not 0.0 < amplitude <= 0.1:
        raise ValueError("amplitude must be finite and in (0, 0.1]")
    source_nyquist_bin = record_symbols // (2 * config.osr)
    tone_bin = round(source_nyquist_bin * tone_fraction)
    if not 1 <= tone_bin < source_nyquist_bin:
        raise ValueError("record is too short for requested tone position")
    samples = tuple(amplitude * math.sin(
        2.0 * math.pi * tone_bin * n / record_symbols + 0.31)
        for n in range(record_symbols))
    result = TernaryModulator(config).process(samples)
    spectrum = analyze_spectrum(result.symbols, 1.0, "rectangular")
    fundamental_peak = spectrum.amplitude_peak[tone_bin]
    fundamental_rms = fundamental_peak / math.sqrt(2.0)
    bin_width = 1.0 / record_symbols
    low_bins = [k for k in range(1, source_nyquist_bin + 1) if k != tone_bin]
    upper_bins = list(range(source_nyquist_bin + 1, record_symbols // 2 + 1))
    low_power = sum(spectrum.psd_fs2_per_hz[k] * bin_width for k in low_bins)
    upper_power = sum(spectrum.psd_fs2_per_hz[k] * bin_width for k in upper_bins)
    low_rms = math.sqrt(max(0.0, low_power))
    upper_rms = math.sqrt(max(0.0, upper_power))
    def db(value: float) -> float | None:
        return (20.0 * math.log10(value / fundamental_rms)
                if value > 0 and fundamental_rms > 0 else None)
    nonzero_symbols = sum(symbol != 0 for symbol in result.symbols)
    tracking_valid = fundamental_peak > 1e-12
    return {
        "candidate": config.name,
        "tracking_valid": tracking_valid,
        "nonzero_symbol_fraction": nonzero_symbols / len(result.symbols),
        "fundamental_gain_db": (
            20.0 * math.log10(fundamental_peak / amplitude)
            if tracking_valid else None
        ),
        "tone_fraction": tone_fraction,
        "tone_bin": tone_bin,
        "input_peak": amplitude,
        "fundamental_peak": fundamental_peak,
        "inband_residual_rms": low_rms,
        "inband_residual_db_rel_fundamental": db(low_rms),
        "upperband_residual_rms": upper_rms,
        "upperband_residual_db_rel_fundamental": db(upper_rms),
        "symbol_mean_error": result.symbol_mean - sum(samples) / len(samples),
        "peak_state_1": result.peak_state_1,
        "peak_state_2": result.peak_state_2,
        "overload_count": result.overload_count,
        "clipped_input_count": result.clipped_input_count,
    }


def run_matrix(record_symbols: int = DEFAULT_RECORD) -> dict:
    all_cases = []
    summaries = []
    for base in (BDS4_CANDIDATE, BDS8_CANDIDATE):
        for candidate in build_candidates(base):
            cases = [run_case(candidate.config, record_symbols, fraction, level)
                     for fraction in TONE_FRACTIONS for level in AMPLITUDES]
            all_cases.extend(cases)
            valid_cases = [case for case in cases if case["tracking_valid"]]
            values = [case["inband_residual_db_rel_fundamental"]
                      for case in valid_cases
                      if case["inband_residual_db_rel_fundamental"] is not None]
            summaries.append({
                "profile": "BDS4" if base.osr == 32 else "BDS8",
                "candidate": candidate.config.name,
                "radius": candidate.radius,
                "angle_rad": candidate.angle_rad,
                "case_count": len(cases),
                "tracking_valid_case_count": len(valid_cases),
                "no_tone_tracking_case_count": len(cases) - len(valid_cases),
                "residual_measurable_case_count": len(values),
                "median_inband_residual_db": (
                    sorted(values)[len(values) // 2] if values else None),
                "worst_inband_residual_db": max(values) if values else None,
                "best_inband_residual_db": min(values) if values else None,
                "max_state_1": max(case["peak_state_1"] for case in cases),
                "max_state_2": max(case["peak_state_2"] for case in cases),
                "overload_count": sum(case["overload_count"] for case in cases),
            })
    return {
        "status": "experimental_low_level_feedback_pole_sweep",
        "warning": ("Raw ternary PSD only. No reconstructed PCM, listening test, "
                    "standardized noise measurement, or production approval."),
        "record_symbols": record_symbols,
        "amplitudes": list(AMPLITUDES),
        "tone_fractions_of_source_nyquist": list(TONE_FRACTIONS),
        "pole_pairs": [{"radius": r, "angle_rad": t} for r, t in POLE_PAIRS],
        "case_count": len(all_cases),
        "summaries": summaries,
        "cases": all_cases,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record-symbols", type=int, default=DEFAULT_RECORD)
    args = parser.parse_args()
    print(json.dumps(run_matrix(args.record_symbols), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
