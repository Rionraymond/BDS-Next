"""Mid-level amplitude transition matrix for adaptive BDS8 feedback."""
from __future__ import annotations
import argparse
import json

from measure_end_to_end import run_case
from modulator_candidate import (
    BDS8_CANDIDATE,
    BDS8_EF2_ADAPTIVE_LEAK,
    BDS8_EF2_LEAK_099,
)

AMPLITUDES = (0.01, 0.02, 0.03, 0.05, 0.075, 0.10, 0.20, 0.50)
CANDIDATES = (
    ("BDS8-EF2-B", BDS8_CANDIDATE),
    ("BDS8-EF2-B-I1-L0.990", BDS8_EF2_LEAK_099),
    (BDS8_EF2_ADAPTIVE_LEAK.name, BDS8_EF2_ADAPTIVE_LEAK),
)


def run_matrix(analysis_frames: int = 256, warmup_frames: int = 256) -> dict:
    cases = []
    for amplitude in AMPLITUDES:
        for name, config in CANDIDATES:
            case = run_case(
                "BDS8", 48_000, 38, amplitude,
                analysis_frames, warmup_frames, config_override=config,
            )
            case["candidate"] = name
            case["input_peak"] = amplitude
            for channel in ("left", "right"):
                tracking_valid = case[channel]["fundamental_peak"] > 1e-12
                case[f"{channel}_tracking_valid"] = tracking_valid
                if not tracking_valid:
                    for metric in ("gain_db", "thdn_db",
                                   "in_band_residual_db_relative_to_fundamental",
                                   "above_cutoff_residual_db_relative_to_fundamental"):
                        case[channel][metric] = None
            cases.append(case)

    summaries = []
    for name, _ in CANDIDATES:
        for amplitude in AMPLITUDES:
            selected = [c for c in cases if c["candidate"] == name and c["input_peak"] == amplitude]
            left = [c["left"]["thdn_db"] for c in selected if c["left_tracking_valid"] and c["left"]["thdn_db"] is not None]
            right = [c["right"]["thdn_db"] for c in selected if c["right_tracking_valid"] and c["right"]["thdn_db"] is not None]
            summaries.append({
                "candidate": name,
                "input_peak": amplitude,
                "case_count": len(selected),
                "left_tracking_valid_count": sum(c["left_tracking_valid"] for c in selected),
                "right_tracking_valid_count": sum(c["right_tracking_valid"] for c in selected),
                "median_left_thdn_db": sorted(left)[len(left)//2] if left else None,
                "median_right_thdn_db": sorted(right)[len(right)//2] if right else None,
                "max_overload_count": max(
                    (max(c["overload_count_left"], c["overload_count_right"]) for c in selected),
                    default=0,
                ),
            })
    return {
        "status": "experimental_bds8_adaptive_feedback_amplitude_transition",
        "warning": "One coherent mid-band tone per amplitude; not a broad quality or production approval.",
        "analysis_frames": analysis_frames,
        "warmup_frames": warmup_frames,
        "frequency_hz": 38 * 48_000 / analysis_frames,
        "case_count": len(cases),
        "cases": cases,
        "summaries": summaries,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frames", type=int, default=256)
    parser.add_argument("--warmup", type=int, default=256)
    args = parser.parse_args()
    print(json.dumps(run_matrix(args.frames, args.warmup), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
