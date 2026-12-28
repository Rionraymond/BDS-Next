# Raw ternary frequency/amplitude and PSD characterization

**Status:** experimental diagnostic only; not a production quality gate.

## Method

Run `python3 tools/measure_modulator_psd.py`. The deterministic matrix covers BDS4/OSR32 and BDS8/OSR64, five coherent tone positions (7%, 16%, 27%, 36%, and 45% of source Nyquist), and six input peak amplitudes (0.001, 0.01, 0.05, 0.10, 0.25, and 0.50 FS). The default 32,768-symbol records provide integer-bin coherent tones. The full matrix contains 60 cases.

For each case, the analyzer measures the raw ternary symbol stream with a rectangular-window one-sided PSD. It excludes DC and the exact coherent fundamental bin, then integrates PSD separately from the first non-DC bin through the source-Nyquist bin and from the next bin through modulator Nyquist. It also reports the strongest non-fundamental bin in each region, fundamental amplitude, state peaks, overloads, and clipped-input counters.

The source-Nyquist boundary is derived from the profile OSR: its bin is N/(2·OSR). PSD density is integrated using the exact DFT bin width, producing residual mean-square and RMS values.

## Interpretation and limitations

These are raw-symbol diagnostics, not reconstructed PCM noise, not standardized audio-band noise measurements, and not a codec quality certification. The in-band region includes harmonics and all non-fundamental energy except the selected fundamental. The upper region includes shaped quantization energy and any other spectral components above source Nyquist. Rectangular coherent records avoid window leakage for the input tone, but nonlinear/noise components may still occupy the fundamental bin and are excluded with it.

Use the matrix to find frequency- and level-dependent weaknesses and to compare future candidate revisions under identical conditions. Any promising change must be checked again through the complete interpolation → modulation → reconstruction path, with delay/tail handling, alias analysis, independent measurement, and listening tests. Do not tune coefficients from a single metric alone.
