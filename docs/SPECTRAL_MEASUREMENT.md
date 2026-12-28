# Spectral Measurement Protocol

**Status:** reference-tool protocol, version 1. Initial implementation is in
`tools/spectral_analysis.py`; it is not part of the audio encoder.

## FFT and normalization

- FFT size must be a power of two and at least 2 frames.
- The implementation is a deterministic radix-2 complex FFT using Python
  double precision; no third-party numerical dependency is required.
- The one-sided amplitude spectrum is normalized by the sum of window weights.
  Interior positive-frequency bins are doubled; DC and Nyquist are not.
- Supported windows are rectangular and symmetric Hann:
  `w[n] = 0.5 - 0.5 cos(2πn/(N-1))`.
- Coherent gain is `sum(w)/N`.
- ENBW in bins is `N sum(w²)/(sum(w))²`.
- One-sided PSD density is
  `P[k] = c[k] |FFT(xw)[k]|² / (Fs sum(w²))`,
  where `c[k]` is 1 at DC/Nyquist and 2 otherwise. Integrating PSD over
  frequency gives the window-weighted mean-square value.
- PSD units are FS²/Hz. Do not call PSD amplitude density or dBFS/Hz without
  applying and documenting the appropriate square-root/log conversion.

## Measurement selection

- Stationary coherent tones: rectangular window, exact integer DFT bin, known
  fundamental bin, and record length/sample rate recorded with the result.
- Non-coherent sweeps/chirps: Hann window for leakage control; report coherent
  gain and ENBW. Do not use the coherent-tone THD+N helper on a chirp.
- DC: report the arithmetic mean separately; do not hide it by subtracting
  the mean before reporting the original input's DC offset.
- Impulse/transient: report peak, RMS, record geometry, and window; use the
  unwindowed time-domain samples for peak and RMS.
- THD+N helper: requires a coherent stationary tone and caller-supplied
  fundamental bin. It excludes the fundamental and in-band harmonic bins from
  residual power. Its result depends on harmonic count and guard-bin width;
  both must accompany any published value. The current helper excludes DC
  from residual noise and is therefore not a complete standards-compliant
  audio analyzer.

## Limitations and next validation

This is a test/reference implementation. It has not been cross-checked against
an independent FFT library or laboratory analyzer. It does not yet implement
weighted noise bandwidths, A-weighting, true-peak oversampling, multichannel
crosstalk, or a complete standardized THD+N bandwidth protocol. It does not
measure BDS encoder fidelity until actual encoder output and decoded residual
are available. Do not publish SNR, THD+N, noise-floor, or fidelity claims from
the toy quantizer baseline.
