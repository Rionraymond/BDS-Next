# Feedback topology comparison

**Status:** experimental only. Existing BDS4/BDS8 second-order configurations remain unchanged reference baselines.

## Candidate under test

A simple first-order error-feedback candidate is evaluated for each profile with coefficients (a=1, b=0). This is a topology contrast, not an assumption that a lower order is better. No baseline coefficient is changed.

## Four-phase reconstructed-PCM matrix

Run `python3 tools/measure_topology_comparison.py`. The matrix covers:
- BDS4/44.1 kHz and BDS8/48 kHz;
- existing second-order baseline and experimental first-order candidate;
- four low-level amplitudes (0.0003, 0.001, 0.003, 0.01 FS);
- three coherent frequency positions (10%, 30%, 45% of source Nyquist);
- four left-channel phases (0, π/2, π, 3π/2), with a fixed +0.37-radian right-channel phase offset.

This is 192 cases. The CI matrix uses 256 analyzed frames and a 256-frame warmup. Each case reports both reconstructed channels, fundamental tracking, gain, THD+N, residual bands, state peaks, and overload counters. Group summaries explicitly count missing/invalid fundamental tracking and compute median gain/THD+N only for validly tracked cases. If a channel does not track its fundamental, or a relative dB ratio is mathematically unbounded (for example, zero measured residual), that metric is JSON null rather than a non-standard JSON infinity.

## Interpretation and decision rule

- The first-order candidate is research-only; no coefficients are promoted.
- All four phases are a stronger phase-screening sample than the prior two-phase 96-case matrix, but are not an exhaustive phase sweep.
- A candidate must reliably track the fundamental at every tested low-level point, maintain bounded states, and improve reconstructed residual without ordinary-level or frequency regressions.
- These short coherent windows are not delay-aligned waveform validation, long-run proof, listening validation, or independent analyzer results.
- CI success means the diagnostic code ran and its invariants held. It is not evidence of transparent audio or high-resolution codec performance.

The follow-up broadband waveform procedure is documented in `WAVEFORM_ALIGNMENT.md`.
