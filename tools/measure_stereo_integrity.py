"""Stereo independence, balance, swap symmetry and chunk-continuity diagnostics."""
from __future__ import annotations
import argparse
import json
import math
from end_to_end_reference import StereoEndToEndReference
from modulator_candidate import BDS8_EF2_ADAPTIVE_LEAK, BDS8_EF2_LEAK_099

def _rms(values):
    if not values:
        raise ValueError("empty stereo integrity window")
    return math.sqrt(sum(float(v) * float(v) for v in values) / len(values))

def _signal(frames, warmup, rate, amplitude, bin_number, phase=0.0):
    values = [0.0] * warmup
    values.extend(amplitude * math.sin(2 * math.pi * bin_number * i / frames + phase)
                  for i in range(frames))
    return tuple(values)

def _run(pipeline, left, right, chunk_sizes=None):
    out_l, out_r = [], []
    if chunk_sizes is None:
        block = pipeline.process(left, right)
        out_l.extend(block.left_pcm); out_r.extend(block.right_pcm)
    else:
        offset = 0; index = 0
        while offset < len(left):
            end = min(len(left), offset + chunk_sizes[index % len(chunk_sizes)])
            block = pipeline.process(left[offset:end], right[offset:end])
            out_l.extend(block.left_pcm); out_r.extend(block.right_pcm)
            offset = end; index += 1
    tail = pipeline.flush()
    out_l.extend(tail.left_pcm); out_r.extend(tail.right_pcm)
    return tuple(out_l), tuple(out_r)

def run_case(profile, rate, frames=512, warmup=512, config_override=None):
    left = _signal(frames, warmup, rate, 0.12, 17, 0.13)
    right = _signal(frames, warmup, rate, 0.12, 31, 0.71)
    total = len(left)
    reference_pipeline = StereoEndToEndReference(profile, rate, config_override=config_override)
    ref_l, ref_r = _run(reference_pipeline, left, right)
    lo_l, lo_r = _run(StereoEndToEndReference(profile, rate, config_override=config_override),
                      left, (0.0,) * total)
    ro_l, ro_r = _run(StereoEndToEndReference(profile, rate, config_override=config_override),
                      (0.0,) * total, right)
    sw_r, sw_l = _run(StereoEndToEndReference(profile, rate, config_override=config_override),
                      right, left)
    ch_l, ch_r = _run(StereoEndToEndReference(profile, rate, config_override=config_override),
                      left, right, (1, 17, 64, 129, 257))
    left_rms = _rms(ref_l[warmup:warmup + frames])
    right_rms = _rms(ref_r[warmup:warmup + frames])
    balance = 20 * math.log10(max(left_rms, 1e-300) / max(right_rms, 1e-300))
    cross_l = _rms(lo_r); cross_r = _rms(ro_l)
    wanted_l = _rms(lo_l); wanted_r = _rms(ro_r)
    cross_l_db = 20 * math.log10(cross_l / wanted_l) if cross_l and wanted_l else None
    cross_r_db = 20 * math.log10(cross_r / wanted_r) if cross_r and wanted_r else None
    swap_error = max(max(abs(a-b) for a,b in zip(ref_l, sw_l)),
                     max(abs(a-b) for a,b in zip(ref_r, sw_r)))
    chunk_error = max(max(abs(a-b) for a,b in zip(ref_l, ch_l)),
                      max(abs(a-b) for a,b in zip(ref_r, ch_r)))
    return {
        "profile": profile,
        "candidate": config_override.name if config_override else "profile-default",
        "sample_rate_hz": rate,
        "analysis_frames": frames, "warmup_frames": warmup,
        "left_rms": left_rms, "right_rms": right_rms,
        "channel_balance_db": balance,
        "left_to_right_crosstalk_db": cross_l_db,
        "right_to_left_crosstalk_db": cross_r_db,
        "left_to_right_crosstalk_exact_zero": cross_l == 0.0,
        "right_to_left_crosstalk_exact_zero": cross_r == 0.0,
        "max_channel_swap_error": swap_error,
        "max_chunk_continuity_error": chunk_error,
        "overload_count_left": reference_pipeline.encoder.left.modulator.overloads,
        "overload_count_right": reference_pipeline.encoder.right.modulator.overloads,
        "all_finite": all(math.isfinite(v) for v in
                          ref_l + ref_r + lo_l + lo_r + ro_l + ro_r + sw_l + sw_r + ch_l + ch_r),
    }

def run_matrix(frames=512, warmup=512):
    cases = [
        run_case("BDS4", 44_100, frames, warmup),
        run_case("BDS8", 48_000, frames, warmup),
        run_case("BDS8", 48_000, frames, warmup, BDS8_EF2_LEAK_099),
        run_case("BDS8", 48_000, frames, warmup, BDS8_EF2_ADAPTIVE_LEAK),
    ]
    return {"status":"experimental_stereo_integrity_matrix",
            "warning":"Synthetic reference diagnostic; not an independent hardware or listening validation.",
            "case_count":len(cases),"cases":cases}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frames", type=int, default=512)
    parser.add_argument("--warmup", type=int, default=512)
    args = parser.parse_args()
    print(json.dumps(run_matrix(args.frames, args.warmup), indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
