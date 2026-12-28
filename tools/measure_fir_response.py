"""Source-rate-aware interpolation FIR passband/stopband response matrix."""
from __future__ import annotations
import argparse
import json
import math

from fir_design import design_interpolator_for_rate


CASES = (
    ("BDS4", 32, 44_100, None),
    ("BDS4", 32, 96_000, None),
    ("BDS8", 64, 32_000, None),
    ("BDS8", 64, 48_000, None),
    ("BDS8", 64, 96_000, None),
    ("BDS8", 64, 192_000, None),
    ("BDS8", 64, 384_000, None),
    ("BDS8", 64, 768_000, None),
    ("BDS8", 64, 1_536_000, None),
    ("BDS8", 64, 192_000, 30_000.0),
    ("BDS8", 64, 384_000, 80_000.0),
)


def run_matrix() -> dict:
    cases = []
    for profile, osr, rate, cutoff in CASES:
        design = design_interpolator_for_rate(osr, rate, source_cutoff_hz=cutoff)
        dc_error = 20.0 * math.log10(max(design.dc_gain / osr, 1e-300))
        cases.append({
            "profile": profile,
            "osr": osr,
            "sample_rate_hz": rate,
            "source_cutoff_hz": design.source_cutoff_hz,
            "transition_hz": design.transition_hz,
            "tap_count": len(design.taps),
            "passband_ripple_db": design.passband_ripple_db,
            "stopband_attenuation_db": design.stopband_attenuation_db,
            "dc_gain": design.dc_gain,
            "dc_gain_error_db": dc_error,
            "symmetry_error": design.symmetry_error,
            "finite": all(math.isfinite(value) for value in design.taps),
        })
    return {
        "status": "source_rate_aware_fir_response_matrix",
        "warning": "FIR-only numerical response; not full codec passband or audible-quality certification.",
        "case_count": len(cases),
        "cases": cases,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    print(json.dumps(run_matrix(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
