# Reconstructed-PCM frequency/level matrix

**Status:** experimental steady-state reference measurements; not a production quality gate.

## Method

Run `python3 tools/measure_end_to_end_matrix.py`. The matrix passes coherent sine tones through the complete reference chain: source-aware interpolation, independent ternary modulators, and reconstruction/decimation. It covers BDS4 at 44.1 kHz and BDS8 at 48 kHz, five tone positions (5%, 25%, 50%, 75%, and 90% of source Nyquist), and four peak amplitudes (0.001, 0.01, 0.05, and 0.25 FS), for 40 cases.

Each case includes a 512-frame warmup and a 1,024-frame coherent analysis window by default. The runner reuses the existing coherent-tone analyzer and reports fundamental gain, THD+N, total residual RMS, DC offset, output RMS/peak, in-band residual below the reconstruction cutoff, above-cutoff residual, modulator state peaks, and overload counters.

## Interpretation and limitations

Unlike the raw-symbol PSD diagnostic, these values are measured on reconstructed source-rate PCM. They are therefore more relevant to the intended output, but still belong to an experimental Python reference chain. The analysis window is taken from a continuous steady-state tone after a finite warmup; this is not a finite-program offline render. The current reference reports but does not compensate fractional FIR delay and does not flush the complete filter/modulator tail. The short coherent records and current residual definitions are diagnostic, not standardized analyzer measurements.

Compare amplitude and frequency trends within this matrix; do not interpret any single number as a production codec specification. Follow-up work must establish delay alignment, finite-input tail handling, alias rejection, transient response, long-run stability, and independent measurement before any coefficient tuning or fidelity claim.
