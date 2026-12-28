# Spectral Measurement Protocol

**Status:** reference-tool protocol, not part of the encoder.

## FFT and normalization
- Power-of-two frame count, minimum 2; deterministic radix-2 complex FFT in Python double precision.
- One-sided peak amplitude is normalized by sum(window weights); interior bins are doubled, DC and Nyquist are not.
- Rectangular and symmetric Hann windows are supported. Coherent gain is sum(w)/N; ENBW is N*sum(w²)/(sum(w))².
- One-sided PSD is c[k]*|FFT(xw)[k]|²/(Fs*sum(w²)), in FS²/Hz. Integrating bins with Fs/N spacing yields the window-weighted mean square.
- For non-coherent tones/chirps use Hann and report coherent gain/ENBW. Coherent-tone measurement is only for stationary integer-bin tones.

## THD+N helper contract
- Requires a coherent stationary tone and caller-supplied fundamental DFT bin.
- Excludes only the fundamental bin plus optional adjacent guard bins. All other in-band bins, including harmonics, remain in residual power and count toward THD+N.
- DC is excluded by convention and separately reported. Residual bandwidth extends from the first positive-frequency bin to Nyquist.
- The result depends on record length, sample rate, fundamental bin, and guard-bin count; publish those parameters with any result.
- This is a project regression metric, not a complete standards-compliant audio analyzer. It lacks selectable measurement bandwidth, weighting, analyzer cross-validation, true-peak measurement, and a standardized analog front-end model.

## Limitations
The helper has not been cross-checked against an independent FFT implementation or laboratory analyzer. It does not establish BDS encoder fidelity. Do not publish SNR, THD+N, noise-floor, or fidelity claims from the toy quantizer baseline.
