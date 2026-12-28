"""Delay-aligned broadband waveform measurements for the experimental BDS chain."""
from __future__ import annotations

import argparse
import json
import math
from typing import Sequence

from end_to_end_reference import StereoEndToEndReference
from modulator_candidate import BDS8_EF2_ADAPTIVE_LEAK, BDS8_EF2_LEAK_099
from fractional_delay import advance_fractional_delay


def _rms(values: Sequence[float]) -> float:
    if not values:
        raise ValueError("measurement window is empty")
    return math.sqrt(sum(float(v) * float(v) for v in values) / len(values))


def _measure_aligned_channel(source: Sequence[float], reconstructed: Sequence[float],
                             delay_samples: float, warmup_frames: int,
                             analysis_frames: int, half_length: int = 32) -> dict:
    if len(source) != len(reconstructed):
        raise ValueError("source and reconstructed records must have equal length")
    aligned = advance_fractional_delay(reconstructed, delay_samples, half_length)
    start = max(aligned.first_input_index, warmup_frames)
    stop = min(aligned.first_input_index + len(aligned.samples),
               warmup_frames + analysis_frames, len(source))
    if stop <= start:
        raise ValueError("not enough interior samples remain for waveform analysis")
    offset = start - aligned.first_input_index
    output = aligned.samples[offset:offset + (stop - start)]
    reference = tuple(float(source[index]) for index in range(start, stop))
    error = tuple(a - b for a, b in zip(output, reference))
    reference_rms = _rms(reference)
    output_rms = _rms(output)
    error_rms = _rms(error)
    dot = sum(a * b for a, b in zip(output, reference))
    denom = math.sqrt(sum(v * v for v in output) * sum(v * v for v in reference))
    correlation = dot / denom if denom else 0.0
    return {
        "compensated_delay_input_samples": delay_samples,
        "fractional_delay_half_length": half_length,
        "first_compared_input_frame": start,
        "compared_frames": len(reference),
        "reference_rms": reference_rms,
        "reconstructed_rms": output_rms,
        "error_rms": error_rms,
        "error_db_relative_to_reference": 20.0 * math.log10(max(error_rms / max(reference_rms, 1e-300), 1e-300)),
        "snr_db": 20.0 * math.log10(max(reference_rms / max(error_rms, 1e-300), 1e-300)),
        "rms_gain_db": 20.0 * math.log10(max(output_rms / max(reference_rms, 1e-300), 1e-300)),
        "normalized_correlation": correlation,
        "max_absolute_error": max(abs(v) for v in error),
        "all_finite": all(math.isfinite(v) for v in output + reference + error),
    }


def _multitone(frames: int, warmup: int, rate: int, phase: float) -> tuple[float, ...]:
    bins = (3, 11, 41, 93, round(frames * 0.38))
    amplitudes = (0.16, 0.14, 0.12, 0.10, 0.08)
    phases = (0.1, 0.7, 1.3, 2.0, 2.6)
    total = warmup + frames
    values = []
    for index in range(total):
        n = index - warmup
        sample = sum(a * math.sin(2.0 * math.pi * k * n / frames + p + phase)
                     for a, k, p in zip(amplitudes, bins, phases))
        values.append(sample)
    return tuple(values)


def _chirp(frames: int, warmup: int, rate: int, cutoff_hz: float,
           phase: float) -> tuple[float, ...]:
    total = warmup + frames
    duration = total / rate
    start_hz = 80.0
    end_hz = min(cutoff_hz * 0.82, rate * 0.45)
    slope = (end_hz - start_hz) / duration
    values = []
    for index in range(total):
        t = index / rate
        angle = 2.0 * math.pi * (start_hz * t + 0.5 * slope * t * t) + phase
        values.append(0.35 * math.sin(angle))
    return tuple(values)


def run_case(profile: str, rate: int, signal_kind: str, frames: int = 1024,
             warmup: int = 512, config_override=None) -> dict:
    if frames < 512 or frames & (frames - 1):
        raise ValueError("analysis frames must be a power of two and >=512")
    if warmup < 0:
        raise ValueError("warmup must be non-negative")
    pipeline = StereoEndToEndReference(profile, rate, config_override=config_override)
    cutoff = pipeline.left_reconstructor.source_cutoff_hz
    generator = _multitone if signal_kind == "multitone" else _chirp
    if signal_kind not in ("multitone", "chirp"):
        raise ValueError("signal_kind must be multitone or chirp")
    if signal_kind == "multitone":
        left = generator(frames, warmup, rate, 0.0)
        right = generator(frames, warmup, rate, 0.43)
    else:
        left = generator(frames, warmup, rate, cutoff, 0.0)
        right = generator(frames, warmup, rate, cutoff, 0.43)
    processed = pipeline.process(left, right)
    delay = pipeline.filter_delay_input_samples
    left_metrics = _measure_aligned_channel(left, processed.left_pcm, delay,
                                             warmup, frames)
    right_metrics = _measure_aligned_channel(right, processed.right_pcm, delay,
                                              warmup, frames)
    return {
        "profile": profile, "candidate": config_override.name if config_override else "profile-default",
        "sample_rate_hz": rate, "signal": signal_kind,
        "analysis_frames_requested": frames, "warmup_frames": warmup,
        "source_cutoff_hz": cutoff,
        "interpolation_delay_input_samples": pipeline.interpolation_delay_input_samples,
        "reconstruction_delay_input_samples": pipeline.reconstruction_delay_input_samples,
        "total_fir_delay_input_samples": delay,
        "left": left_metrics, "right": right_metrics,
        "overload_count_left": processed.encoded.left.modulator.overload_count,
        "overload_count_right": processed.encoded.right.modulator.overload_count,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frames", type=int, default=1024)
    parser.add_argument("--warmup", type=int, default=512)
    args = parser.parse_args()
    cases = [
        *(run_case(profile, rate, signal, args.frames, args.warmup)
          for profile, rate in (("BDS4", 44100), ("BDS8", 48000))
          for signal in ("multitone", "chirp")),
        *(run_case("BDS8", 48000, signal, args.frames, args.warmup,
                   config_override=BDS8_EF2_LEAK_099)
        cases.append(run_case("BDS8", 48_000, signal, frames, warmup, BDS8_EF2_ADAPTIVE_LEAK))
          for signal in ("multitone", "chirp")),
    ]
    print(json.dumps({
        "status": "experimental_delay_aligned_waveform_measurement",
        "warning": "Diagnostic only; no production fidelity or transparency claim.",
        "cases": cases,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
