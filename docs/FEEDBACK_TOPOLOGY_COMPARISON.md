# Feedback topology comparison

**Status:** experimental only. Existing BDS4/BDS8 second-order configurations remain unchanged reference baselines.

## Candidate under test

A simple first-order error-feedback candidate is evaluated for each profile with coefficients (a=1, b=0). A second experimental BDS8 candidate uses an integrator pole at 1 and a leaky pole at 0.99 (a=1.99, b=-0.99), following a raw-symbol sweep that improved low-level fundamental tracking. A new adaptive candidate smoothly transitions from that low-level pole to the original BDS8 baseline pole as input magnitude rises, aiming to retain low-level tracking without worsening high-level step overload. Neither is assumed better, and no baseline coefficient is changed.

## Four-phase reconstructed-PCM matrix

Run `python3 tools/measure_topology_comparison.py`. The matrix covers:
- BDS4/44.1 kHz and BDS8/48 kHz;
- existing second-order baseline and experimental first-order candidate for both profiles, plus BDS8 fixed-leak and adaptive-leak candidates;
- four low-level amplitudes (0.0003, 0.001, 0.003, 0.01 FS);
- three coherent frequency positions (10%, 30%, 45% of source Nyquist);
- four left-channel phases (0, π/2, π, 3π/2), with a fixed +0.37-radian right-channel phase offset.

This is 288 cases. The CI matrix uses 256 analyzed frames and a 256-frame warmup. Each case reports both reconstructed channels, fundamental tracking, gain, THD+N, residual bands, state peaks, and overload counters. Group summaries explicitly count missing/invalid fundamental tracking and compute median gain/THD+N only for validly tracked cases. If a channel does not track its fundamental, its relative dB metrics are JSON null rather than infinity or a misleading finite score.

## Interpretation and decision rule

- The first-order candidate is research-only; no coefficients are promoted.
- The BDS8 fixed-leak candidate improved low-level THD+N/tracking but increased near-full-scale step overload and peak overshoot; it is not promoted.
- The adaptive candidate is a screening experiment intended to combine low-level and high-level behavior. It must pass the expanded reconstructed-PCM matrix and step-stress sweep before any promotion.
- All four phases are a stronger phase-screening sample than the prior two-phase 96-case matrix, but are not an exhaustive phase sweep.
- A candidate must reliably track the fundamental at every tested low-level point, maintain bounded states, and improve reconstructed residual without ordinary-level or frequency regressions.
- These short coherent windows are not delay-aligned waveform validation, long-run proof, listening validation, or independent analyzer results.
- CI success means the diagnostic code ran and its invariants held. It is not evidence of transparent audio or high-resolution codec performance.

The follow-up broadband waveform procedure is documented in `WAVEFORM_ALIGNMENT.md`.
