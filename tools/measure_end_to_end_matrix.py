"""Full-chain reconstructed-PCM frequency/level matrix for BDS candidates."""
from __future__ import annotations

import argparse
import json

from measure_end_to_end import run_case
from modulator_candidate import BDS8_EF2_LEAK_099

FREQUENCY_FRACTIONS_OF_NYQUIST = (0.05, 0.25, 0.50, 0.75, 0.90)
AMPLITUDES = (0.001, 0.01, 0.05, 0.25)
PROFILES = (("BDS4", 44100, None), ("BDS8", 48000, None),
            ("BDS8", 48000, BDS8_EF2_LEAK_099))


def build_cases(analysis_frames: int, warmup_frames: int) -> list[dict]:
    if analysis_frames < 256 or analysis_frames & (analysis_frames - 1):
        raise ValueError("analysis_frames must be a power of two and at least 256")
    if warmup_frames < 0:
        raise ValueError("warmup_frames must be non-negative")
    bins = tuple(round((analysis_frames / 2) * fraction)
                 for fraction in FREQUENCY_FRACTIONS_OF_NYQUIST)
    if any(not 1 <= value < analysis_frames // 2 for value in bins):
        raise ValueError("analysis record cannot represent requested frequency positions")
    return [
        {
            "profile": profile,
            "rate": rate,
            "config_override": candidate,
            "tone_bin": tone_bin,
            "amplitude": amplitude,
            "analysis_frames": analysis_frames,
            "warmup_frames": warmup_frames,
        }
        for profile, rate, candidate in PROFILES
        for tone_bin in bins
        for amplitude in AMPLITUDES
    ]


def run_matrix(analysis_frames: int = 1024, warmup_frames: int = 512) -> dict:
    cases = [
        run_case(item["profile"], item["rate"], item["tone_bin"],
                 item["amplitude"], item["analysis_frames"], item["warmup_frames"],
                 config_override=item["config_override"])
        for item in build_cases(analysis_frames, warmup_frames)
    ]
    return {
        "status": "experimental_reconstructed_pcm_frequency_level_matrix",
        "warning": (
            "Steady-state reference measurements only. The current chain does not "
            "apply fractional-delay compensation or finite-program FIR tail flushing; "
            "no production audio-quality claim is implied."
        ),
        "frequency_fractions_of_source_nyquist": list(FREQUENCY_FRACTIONS_OF_NYQUIST),
        "amplitudes": list(AMPLITUDES),
        "case_count": len(cases),
        "cases": cases,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frames", type=int, default=1024)
    parser.add_argument("--warmup", type=int, default=512)
    args = parser.parse_args()
    print(json.dumps(run_matrix(args.frames, args.warmup), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
