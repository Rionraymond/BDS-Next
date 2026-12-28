# Feedback topology comparison

**Status:** experimental only. The existing BDS4/BDS8 second-order configurations remain the reference baselines.

## Added candidate

A first-order error-feedback candidate is now available for each profile with coefficients (a=1, b=0). It is intentionally a simple topology contrast, not a claim that lower order is better. The recurrence and ternary quantizer are unchanged; only the second feedback coefficient is zeroed and the first coefficient set to unity.

## Reconstructed-PCM matrix

Run `python3 tools/measure_topology_comparison.py`. The deterministic matrix covers both profiles, baseline and first-order candidates, four low-level amplitudes (0.0003, 0.001, 0.003, 0.01 FS), and three coherent frequency positions (10%, 30%, 45% of source Nyquist): 48 cases.

The runner evaluates both reconstructed stereo channels and reports fundamental tracking, gain, THD+N, residual bands, state peaks, and overload counters. The CI matrix uses a short 256-frame analysis window and 256-frame warmup to limit runtime. Use larger standalone windows before drawing conclusions.

## Interpretation limits

- The first-order candidate is a research branch only; no baseline coefficient is changed.
- The current coherent-tone runner reports FIR delay but does not yet use its fractional-delay helper for residual alignment. Its short CI window is a regression/screening instrument, not a final quality comparison.
- A candidate must show reliable fundamental tracking at every tested low-level point, bounded states, and improved reconstructed-PCM residual without regressions at ordinary levels or frequencies.
- Broader phase, amplitude, frequency, DC, idle, transient, long-run, alias, chunk-boundary and independent-analyzer checks remain required before any promotion.
- CI success means the diagnostic code ran and its invariants held; it is not a subjective listening result or a high-resolution quality certification.

## Phase-expanded follow-up

The matrix now repeats each amplitude/frequency/profile/topology point at two left-channel phases (0 and π/2 radians); the right channel retains a fixed +0.37-radian inter-channel offset. This expands the deterministic screening matrix from 48 to 96 cases and checks that candidate behavior is not an artifact of one input phase. It still does not replace broad phase sweeps, long records, delay-aligned waveform error, or independent measurement.
