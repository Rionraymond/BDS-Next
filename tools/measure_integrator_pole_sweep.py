"""Experimental integrator-plus-leaky-pole sweep for ternary EF modulators.

The first pole is fixed at z=1 to preserve DC tracking; the second pole is
varied. This is a raw-symbol screen only. Candidates require reconstructed-PCM
validation before any coefficient promotion.
"""
from __future__ import annotations
import argparse
import json
import math
from statistics import median
from modulator_candidate import BDS4_CANDIDATE, BDS8_CANDIDATE, ModulatorConfig, TernaryModulator
from spectral_analysis import analyze_spectrum

RECORD = 8192
AMPLITUDES = (0.0003, 0.001, 0.003, 0.01)
FREQUENCIES = (0.10, 0.30, 0.45)
PHASES = (0.0, math.pi / 2, math.pi, 3 * math.pi / 2)
POLES = {
    32: (0.90, 0.95, 0.975, 1.0),
    64: (0.875, 0.925, 0.95, 0.975, 0.99, 1.0),
}

def candidates(base: ModulatorConfig) -> tuple[ModulatorConfig, ...]:
    values = []
    for pole in POLES[base.osr]:
        values.append(ModulatorConfig(
            f"{base.name}-I1-L{pole:.3f}", base.osr,
            1.0 + pole, -pole, base.state_limit))
    return tuple(values)

def measure_case(config: ModulatorConfig, amplitude: float,
                 frequency_fraction: float, phase: float) -> dict:
    n = RECORD
    nyquist_bin = n // (2 * config.osr)
    tone_bin = round(nyquist_bin * frequency_fraction)
    source = tuple(amplitude * math.sin(
        2 * math.pi * tone_bin * i / n + phase) for i in range(n))
    result = TernaryModulator(config).process(source)
    spectrum = analyze_spectrum(result.symbols, 1.0, "rectangular")
    fundamental = spectrum.amplitude_peak[tone_bin]
    valid = fundamental > 1e-12
    residual_power = 0.0
    bin_width = 1.0 / n
    for k in range(1, nyquist_bin + 1):
        if k == tone_bin:
            continue
        residual_power += spectrum.psd_fs2_per_hz[k] * bin_width
    residual = math.sqrt(max(0.0, residual_power))
    return {
        "candidate": config.name,
        "osr": config.osr,
        "second_pole": -config.feedback_2,
        "amplitude": amplitude,
        "frequency_fraction_of_source_nyquist": frequency_fraction,
        "phase_rad": phase,
        "tracking_valid": valid,
        "fundamental_peak": fundamental,
        "fundamental_gain_db": 20 * math.log10(fundamental / amplitude) if valid else None,
        "inband_residual_rms": residual,
        "inband_residual_db_relative_to_fundamental": (
            20 * math.log10(residual / (fundamental / math.sqrt(2)))
            if valid and residual > 0 else None),
        "peak_state_1": result.peak_state_1,
        "peak_state_2": result.peak_state_2,
        "overload_count": result.overload_count,
        "nonzero_symbol_fraction": sum(v != 0 for v in result.symbols) / n,
    }

def run_matrix() -> dict:
    rows = []
    summaries = []
    for base in (BDS4_CANDIDATE, BDS8_CANDIDATE):
        for config in candidates(base):
            group = [measure_case(config, a, f, p)
                     for a in AMPLITUDES for f in FREQUENCIES for p in PHASES]
            rows.extend(group)
            tracked = [r for r in group if r["tracking_valid"]]
            residuals = [r["inband_residual_db_relative_to_fundamental"]
                         for r in tracked
                         if r["inband_residual_db_relative_to_fundamental"] is not None]
            summaries.append({
                "profile": "BDS4" if base.osr == 32 else "BDS8",
                "candidate": config.name,
                "second_pole": -config.feedback_2,
                "case_count": len(group),
                "tracking_valid_count": len(tracked),
                "median_inband_residual_db": median(residuals) if residuals else None,
                "worst_inband_residual_db": max(residuals) if residuals else None,
                "max_state_1": max(r["peak_state_1"] for r in group),
                "max_state_2": max(r["peak_state_2"] for r in group),
                "overload_count": sum(r["overload_count"] for r in group),
            })
    return {
        "status": "experimental_integrator_leaky_pole_sweep",
        "warning": "Raw-symbol screen only; no reconstructed PCM or production approval.",
        "record_symbols": RECORD,
        "amplitudes": list(AMPLITUDES),
        "frequency_fractions": list(FREQUENCIES),
        "phase_radians": list(PHASES),
        "case_count": len(rows),
        "summaries": summaries,
        "cases": rows,
    }

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    print(json.dumps(run_matrix(), indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
