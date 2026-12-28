# Reconstruction decimation alias-rejection audit

## Purpose

This audit evaluates the linear frequency response of the existing reconstruction FIR at every distinct high-rate spectral image that folds onto selected output-band tone frequencies after decimation by OSR 32 or 64. It is deliberately separate from the ternary modulator: this isolates the reconstruction filter's alias suppression without confusing it with modulator noise or quantization products.

## Method

- Use the actual reconstruction taps produced by `TernaryReconstructor`, including its OSR normalization.
- Evaluate the symmetric FIR's zero-phase magnitude response directly.
- For each output tone position (5%, 25%, 50%, 75%, and 90% of output Nyquist), enumerate high-rate image frequencies (k/OSR \pm f_{base}) and fold them into the high-rate Nyquist interval.
- Normalize each image magnitude to the FIR response at the desired baseband tone. Report the first image and the worst (largest) remaining image response in dB.
- Run BDS4 at 44.1 kHz and BDS8 at 48 kHz.

## Interpretation and limitations

This is a deterministic filter-response calculation, not a time-domain codec test. It does not include modulator noise, finite-record leakage, signal-dependent behavior, channel mismatch, or the full end-to-end chain. A frequency-response attenuation number is not by itself a complete audible aliasing score. The report is characterization only; no arbitrary pass threshold is asserted. The filter design's own stopband estimate and the measured alias-image response answer related but distinct questions.

Run locally with:

```sh
python3 tools/measure_alias_rejection.py
```
