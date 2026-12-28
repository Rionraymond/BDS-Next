"""Full-chain silence, DC, near-full-scale and intersample-peak diagnostics.

This is a deterministic synthetic reference measurement. The 4x interpolated
peak is an estimate, not an ITU-R BS.1770 true-peak certification.
"""
from __future__ import annotations

import argparse
import json
import math
from typing import Sequence

from end_to_end_reference import StereoEndToEndReference
from fractional_delay import advance_fractional_delay
from modulator_candidate import BDS8_EF2_ADAPTIVE_LEAK, BDS8_EF2_LEAK_099


def _rms(values: Sequence[float]) -> float:
    if not values:
        raise ValueError("empty measurement window")
    return math.sqrt(sum(float(v) * float(v) for v in values) / len(values))


def _sinc(value: float) -> float:
    return 1.0 if abs(value) < 1e-14 else math.sin(math.pi * value) / (math.pi * value)


def _peak_4x(values: Sequence[float], half_length: int = 16) -> float:
    """Estimate intersample peak with normalized Blackman-windowed sinc at 4x."""
    if len(values) < 2 * half_length + 1:
        raise ValueError("signal too short for 4x peak estimate")
    peak = max(abs(float(v)) for v in values)
    for step in range(1, (len(values) - 2 * half_length) * 4):
        position = half_length + step / 4.0
        center = math.floor(position)
        weighted = 0.0
        weight_sum = 0.0
        for index in range(center - half_length + 1, center + half_length + 1):
            distance = position - index
            normalized = distance / half_length
            if abs(normalized) >= 1.0:
                continue
            window = 0.42 + 0.5 * math.cos(math.pi * normalized) + 0.08 * math.cos(2 * math.pi * normalized)
            weight = _sinc(distance) * window
            weighted += float(values[index]) * weight
            weight_sum += weight
        if abs(weight_sum) > 1e-15:
            peak = max(peak, abs(weighted / weight_sum))
    return peak


def _signals(kind: str, frames: int, warmup: int, rate: int):
    total = frames + warmup
    if kind == "silence":
        left = right = (0.0,) * total
    elif kind == "dc":
        left, right = (0.25,) * total, (-0.25,) * total
    elif kind == "near_full_scale_sine":
        left = tuple(0.95 * math.sin(2 * math.pi * 997 * n / rate) for n in range(total))
        right = tuple(0.85 * math.sin(2 * math.pi * 1499 * n / rate + 0.37) for n in range(total))
    elif kind == "near_full_scale_step":
        left = (0.0,) * warmup + (0.95,) * frames
        right = (0.0,) * warmup + (-0.85,) * frames
    else:
        raise ValueError("unknown stimulus")
    return left, right


def _channel_metrics(source: Sequence[float], reconstructed: Sequence[float],
                     delay: float, warmup: int, frames: int) -> dict:
    aligned = advance_fractional_delay(reconstructed, delay, half_length=32)
    start = warmup - aligned.first_input_index
    output = aligned.samples[start:start + frames]
    reference = tuple(float(v) for v in source[warmup:warmup + frames])
    if len(output) != frames:
        raise ValueError("aligned measurement window is incomplete")
    error = tuple(a - b for a, b in zip(output, reference))
    reference_rms = _rms(reference)
    output_rms = _rms(output)
    error_rms = _rms(error)
    mean_output = sum(output) / len(output)
    ripple_rms = _rms(tuple(v - mean_output for v in output))
    snr = (20 * math.log10(reference_rms / error_rms)
           if reference_rms > 0 and error_rms > 0 else None)
    gain = (20 * math.log10(output_rms / reference_rms)
            if reference_rms > 0 and output_rms > 0 else None)
    return {
        "reference_rms": reference_rms,
        "output_rms": output_rms,
        "error_rms": error_rms,
        "output_mean": mean_output,
        "output_ripple_rms": ripple_rms,
        "snr_db": snr,
        "rms_gain_db": gain,
        "sample_peak": max(abs(v) for v in output),
        "peak_4x_estimate": _peak_4x(output),
        "all_finite": all(math.isfinite(v) for v in output + reference + error),
    }


def run_case(profile: str, rate: int, kind: str, frames: int = 512,
             warmup: int = 256, config_override=None) -> dict:
    left, right = _signals(kind, frames, warmup, rate)
    pipeline = StereoEndToEndReference(profile, rate, config_override=config_override)
    processed = pipeline.process(left, right)
    tail = pipeline.flush()
    out_l = processed.left_pcm + tail.left_pcm
    out_r = processed.right_pcm + tail.right_pcm
    delay = pipeline.filter_delay_input_samples
    left_metrics = _channel_metrics(left, out_l, delay, warmup, frames)
    right_metrics = _channel_metrics(right, out_r, delay, warmup, frames)
    return {
        "profile": profile,
        "candidate": config_override.name if config_override else "profile-default",
        "sample_rate_hz": rate,
        "stimulus": kind,
        "analysis_frames": frames,
        "warmup_frames": warmup,
        "left": left_metrics,
        "right": right_metrics,
        "overload_count_left": pipeline.encoder.left.modulator.overloads,
        "overload_count_right": pipeline.encoder.right.modulator.overloads,
        "near_full_scale_count_left": pipeline.encoder.left.modulator.clipped,
        "near_full_scale_count_right": pipeline.encoder.right.modulator.clipped,
    }


def run_matrix(frames: int = 512, warmup: int = 256) -> dict:
    if frames < 128 or frames & (frames - 1):
        raise ValueError("frames must be a power of two and at least 128")
    if warmup < 64:
        raise ValueError("warmup must be at least 64 frames")
    profiles = (
        ("BDS4", 44_100, None),
        ("BDS8", 48_000, None),
        ("BDS8", 48_000, BDS8_EF2_LEAK_099),
        ("BDS8", 48_000, BDS8_EF2_ADAPTIVE_LEAK),
    )
    stimuli = ("silence", "dc", "near_full_scale_sine", "near_full_scale_step")
    cases = [
        run_case(profile, rate, stimulus, frames, warmup, candidate)
        for profile, rate, candidate in profiles
        for stimulus in stimuli
    ]
    return {
        "status": "experimental_headroom_dc_and_noise_matrix",
        "warning": (
            "Synthetic reference diagnostics. 4x peak is an estimate, not "
            "ITU-R BS.1770 true-peak certification or listening validation."
        ),
        "case_count": len(cases),
        "cases": cases,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frames", type=int, default=512)
    parser.add_argument("--warmup", type=int, default=256)
    args = parser.parse_args()
    print(json.dumps(run_matrix(args.frames, args.warmup), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
