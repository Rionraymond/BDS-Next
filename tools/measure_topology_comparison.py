"""Compare feedback topologies through a four-phase reconstructed-PCM matrix."""
from __future__ import annotations
import argparse
import json
import math
from statistics import median
from measure_end_to_end import run_case
from modulator_candidate import (BDS4_CANDIDATE, BDS8_CANDIDATE,
    BDS4_EF1_CANDIDATE, BDS8_EF1_CANDIDATE, BDS8_EF2_LEAK_099, BDS8_EF2_ADAPTIVE_LEAK)

PROFILES = (("BDS4", 44100, (BDS4_CANDIDATE, BDS4_EF1_CANDIDATE)),
            ("BDS8", 48000, (BDS8_CANDIDATE, BDS8_EF1_CANDIDATE, BDS8_EF2_LEAK_099, BDS8_EF2_ADAPTIVE_LEAK)))
AMPLITUDES = (0.0003, 0.001, 0.003, 0.01)
FREQUENCY_FRACTIONS = (0.10, 0.30, 0.45)
PHASES = (0.0, math.pi / 2.0, math.pi, 3.0 * math.pi / 2.0)


def _group_summary(cases: list[dict]) -> list[dict]:
    summaries = []
    groups = sorted({(case["profile"], case["candidate"]) for case in cases})
    for profile, candidate in groups:
        group = [case for case in cases
                 if case["profile"] == profile and case["candidate"] == candidate]
        left_valid = [case for case in group if case["left_tracking_valid"]]
        right_valid = [case for case in group if case["right_tracking_valid"]]
        both_valid = [case for case in group
                      if case["left_tracking_valid"] and case["right_tracking_valid"]]
        def median_metric(rows: list[dict], channel: str, metric: str):
            values = [row[channel][metric] for row in rows
                      if row[channel][metric] is not None and math.isfinite(row[channel][metric])]
            return median(values) if values else None
        summaries.append({
            "profile": profile, "candidate": candidate, "case_count": len(group),
            "left_tracking_valid_count": len(left_valid),
            "right_tracking_valid_count": len(right_valid),
            "both_channels_tracking_valid_count": len(both_valid),
            "invalid_channel_measurement_count": 2 * len(group) - len(left_valid) - len(right_valid),
            "median_left_gain_db_when_tracking": median_metric(left_valid, "left", "gain_db"),
            "median_right_gain_db_when_tracking": median_metric(right_valid, "right", "gain_db"),
            "median_left_thdn_db_when_tracking": median_metric(left_valid, "left", "thdn_db"),
            "median_right_thdn_db_when_tracking": median_metric(right_valid, "right", "thdn_db"),
            "max_overload_count": max(
                max(row["overload_count_left"], row["overload_count_right"])
                for row in group),
        })
    return summaries


def _normalize_channel_metrics(channel: dict) -> None:
    """Use JSON null for undefined dB ratios; never serialize +/-infinity."""
    keys = ("gain_db", "thdn_db",
            "in_band_residual_db_relative_to_fundamental",
            "above_cutoff_residual_db_relative_to_fundamental")
    if channel["fundamental_peak"] <= 1e-12:
        for key in keys:
            channel[key] = None
        return
    for key in keys:
        value = channel[key]
        if value is not None and not math.isfinite(value):
            channel[key] = None


def run_matrix(frames: int = 256, warmup: int = 256) -> dict:
    if frames < 256 or frames & (frames - 1):
        raise ValueError("frames must be a power of two >=256")
    cases = []
    for profile, rate, candidates in PROFILES:
        for candidate in candidates:
            for fraction in FREQUENCY_FRACTIONS:
                bin_number = max(1, round(frames * 0.5 * fraction))
                for amplitude in AMPLITUDES:
                    for phase in PHASES:
                        case = run_case(profile, rate, bin_number, amplitude,
                                        frames, warmup, candidate,
                                        left_phase_rad=phase,
                                        right_phase_rad=phase + 0.37)
                        case["frequency_fraction_of_nyquist"] = fraction
                        case["left_tracking_valid"] = case["left"]["fundamental_peak"] > 1e-12
                        case["right_tracking_valid"] = case["right"]["fundamental_peak"] > 1e-12
                        _normalize_channel_metrics(case["left"])
                        _normalize_channel_metrics(case["right"])
                        cases.append(case)
    return {
        "status": "experimental_reconstructed_pcm_topology_phase_comparison",
        "warning": "Short coherent diagnostic only; not standardized, phase-aligned certification or production approval.",
        "case_count": len(cases),
        "profiles": ["BDS4", "BDS8"],
        "topologies": ["existing second-order baseline", "experimental first-order error feedback",
                       "experimental integrator-preserving leaky-pole candidate"],
        "amplitudes": list(AMPLITUDES),
        "frequency_fractions_of_nyquist": list(FREQUENCY_FRACTIONS),
        "left_phase_radians": list(PHASES),
        "group_summaries": _group_summary(cases),
        "cases": cases,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frames", type=int, default=256)
    parser.add_argument("--warmup", type=int, default=256)
    args = parser.parse_args()
    print(json.dumps(run_matrix(args.frames, args.warmup), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
