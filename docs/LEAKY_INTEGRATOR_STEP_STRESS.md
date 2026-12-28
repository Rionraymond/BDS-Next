# BDS8 leaky-integrator step stress sweep

The low-level topology matrix found a promising BDS8 leaky-integrator candidate at radius 0.990, but the independent headroom matrix also found more state overloads on a near-full-scale step than the original BDS8 baseline. This sweep evaluates radii 0.980, 0.985, 0.990, 0.9925, 0.995, 0.9975, and 0.999 under the same full-chain near-full-scale step.

It reports 4x interpolated output peak estimate, reconstructed SNR, state overload counts, and near-full-scale input counters. The test intentionally checks measurement validity rather than forcing a coefficient winner. A radius must be judged together with low-level tracking, multitone/chirp, PSD, and long-run stability results.
