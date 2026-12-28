"""High-level step stress sweep for experimental BDS8 leaky-integrator candidates."""
from __future__ import annotations
import argparse
import json

from measure_headroom_dc import run_case
from modulator_candidate import BDS8_EF2_ADAPTIVE_LEAK, ModulatorConfig

LEAK_RADII = (0.980, 0.985, 0.990, 0.9925, 0.995, 0.9975, 0.999)


def run_matrix(frames: int = 512, warmup: int = 256) -> dict:
    configs = [("BDS8-EF2-B", None)]
    configs.extend(
        (f"BDS8-EF2-I1-L{radius:.4f}",
         ModulatorConfig(f"BDS8-EF2-I1-L{radius:.4f}", 64, 1.0 + radius, -radius))
        for radius in LEAK_RADII
    )
    configs.append((BDS8_EF2_ADAPTIVE_LEAK.name, BDS8_EF2_ADAPTIVE_LEAK))
    cases = [
        run_case("BDS8", 48_000, "near_full_scale_step", frames, warmup, config)
        for _, config in configs
    ]
    for label, case in zip((name for name, _ in configs), cases):
        case["candidate"] = label
    return {
        "status": "experimental_bds8_leaky_integrator_step_stress_sweep",
        "warning": "Synthetic step stress only; combine with low-level topology and broadband results before selecting coefficients.",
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
