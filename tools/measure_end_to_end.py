"""Run coherent-tone measurements through the experimental full stereo chain.

This produces diagnostics, not pass/fail audio-quality certification.
"""
from __future__ import annotations
import argparse
import json
import math
from end_to_end_reference import StereoEndToEndReference
from spectral_analysis import (
    analyze_spectrum, measure_coherent_tone, measure_coherent_band_residual
)

def run_case(profile: str, rate: int, bin_number: int,
             amplitude: float, analysis_frames: int, warmup_frames: int) -> dict:
    total = warmup_frames + analysis_frames
    frequency = bin_number * rate / analysis_frames
    left = tuple(amplitude * math.sin(2 * math.pi * bin_number * n / analysis_frames)
                 for n in range(total))
    right = tuple(amplitude * math.sin(2 * math.pi * bin_number * n / analysis_frames
                                      + 0.37) for n in range(total))
    pipeline = StereoEndToEndReference(profile, rate)
    result = pipeline.process(left, right)
    left_out = result.left_pcm[warmup_frames:]
    right_out = result.right_pcm[warmup_frames:]
    left_tone = measure_coherent_tone(left_out, rate, bin_number)
    right_tone = measure_coherent_tone(right_out, rate, bin_number)
    left_spec = analyze_spectrum(left_out, rate)
    right_spec = analyze_spectrum(right_out, rate)
    cutoff_hz = pipeline.left_reconstructor.source_cutoff_hz
    left_bands = measure_coherent_band_residual(
        left_out, rate, bin_number, cutoff_hz, low_hz=20.0)
    right_bands = measure_coherent_band_residual(
        right_out, rate, bin_number, cutoff_hz, low_hz=20.0)
    def channel(tone, spec, bands):
        gain = tone.fundamental_peak / amplitude
        return {
            "fundamental_peak": tone.fundamental_peak,
            "gain_db": 20 * math.log10(max(gain, 1e-300)),
            "thdn_db": tone.thdn_db,
            "residual_rms": tone.residual_rms,
            "dc_offset": spec.dc_offset,
            "output_rms": spec.input_rms,
            "output_peak": spec.input_peak,
            "in_band_residual_rms_20hz_to_cutoff": bands.low_band_rms,
            "in_band_residual_db_relative_to_fundamental": bands.low_band_db_relative_to_fundamental,
            "above_cutoff_residual_rms": bands.upper_band_rms,
            "above_cutoff_residual_db_relative_to_fundamental": bands.upper_band_db_relative_to_fundamental,
        }
    return {
        "profile": profile,
        "sample_rate_hz": rate,
        "tone_bin": bin_number,
        "tone_frequency_hz": frequency,
        "source_passband_cutoff_hz": cutoff_hz,
        "input_peak": amplitude,
        "analysis_frames": analysis_frames,
        "warmup_frames": warmup_frames,
        "interpolation_delay_input_samples": pipeline.interpolation_delay_input_samples,
        "reconstruction_delay_input_samples": pipeline.reconstruction_delay_input_samples,
        "reported_fir_latency_input_samples": pipeline.filter_delay_input_samples,
        "integer_delay_input_samples": pipeline.integer_delay_input_samples,
        "fractional_delay_input_samples": pipeline.fractional_delay_input_samples,
        "left": channel(left_tone, left_spec, left_bands),
        "right": channel(right_tone, right_spec, right_bands),
        "overload_count_left": result.encoded.left.modulator.overload_count,
        "overload_count_right": result.encoded.right.modulator.overload_count,
        "peak_state_1_left": result.encoded.left.modulator.peak_state_1,
        "peak_state_2_left": result.encoded.left.modulator.peak_state_2,
        "peak_state_1_right": result.encoded.right.modulator.peak_state_1,
        "peak_state_2_right": result.encoded.right.modulator.peak_state_2,
    }

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frames", type=int, default=1024,
                        help="power-of-two analysis frames (default: 1024)")
    parser.add_argument("--warmup", type=int, default=512,
                        help="discarded startup frames (default: 512)")
    args = parser.parse_args()
    if args.frames < 256 or args.frames & (args.frames - 1):
        parser.error("--frames must be a power of two and at least 256")
    if args.warmup < 0:
        parser.error("--warmup must be non-negative")
    cases = []
    for profile, rate in (("BDS4", 44100), ("BDS8", 48000)):
        for tone_bin in (21, 213, 450):
            cases.append(run_case(profile, rate, tone_bin, 0.25,
                                  args.frames, args.warmup))
    print(json.dumps({
        "status": "experimental_measurement_only",
        "warning": "No quality thresholds or production claims are implied.",
        "cases": cases,
    }, indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
