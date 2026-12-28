# Raw ternary frequency/amplitude and PSD characterization

**Status:** experimental diagnostic only; not a production quality gate.

## Method

Run `python3 tools/measure_modulator_psd.py`. The deterministic matrix covers BDS4/OSR32 and BDS8/OSR64, five coherent tone positions (7%, 16%, 27%, 36%, and 45% of source Nyquist), and six input peak amplitudes (0.001, 0.01, 0.05, 0.10, 0.25, and 0.50 FS). The default 32,768-symbol records provide integer-bin coherent tones. The full matrix contains 60 cases.

For each case, the analyzer measures the raw ternary symbol stream with a rectangular-window one-sided PSD. It excludes DC and the exact coherent fundamental bin, then integrates PSD separately from the first non-DC bin through the source-Nyquist bin and from the next bin through modulator Nyquist. It also reports the strongest non-fundamental bin in each region, fundamental amplitude, state peaks, overloads, and clipped-input counters.

The source-Nyquist boundary is derived from the profile OSR: its bin is N/(2·OSR). PSD density is integrated using the exact DFT bin width, producing residual mean-square and RMS values.

## Interpretation and limitations

These are raw-symbol diagnostics, not reconstructed PCM noise, not standardized audio-band noise measurements, and not a codec quality certification. The in-band region includes harmonics and all non-fundamental energy except the selected fundamental. The upper region includes shaped quantization energy and any other spectral components above source Nyquist. Rectangular coherent records avoid window leakage for the input tone, but nonlinear/noise components may still occupy the fundamental bin and are excluded with it.

Use the matrix to find frequency- and level-dependent weaknesses and to compare future candidate revisions under identical conditions. Any promising change must be checked again through the complete interpolation → modulation → reconstruction path, with delay/tail handling, alias analysis, independent measurement, and listening tests. Do not tune coefficients from a single metric alone.


## Initial CI baseline

GitHub Actions run #145 (`52288474614`) passed the complete workflow, including 76 Python tests and the 60-case PSD matrix. No overload or clipped-input events occurred in the matrix. The table gives the range across the five tested tone positions for each input amplitude; values are dB relative to the measured fundamental.

| Profile | Input peak | In-band residual range | Above-source-Nyquist residual range |
|---|---:|---:|---:|
| BDS4 | 0.001 FS | -7.15 to -0.49 dB | +49.42 to +57.45 dB |
| BDS4 | 0.01 FS | -29.47 to -23.46 dB | +38.69 to +40.15 dB |
| BDS4 | 0.05 FS | -44.67 to -41.04 dB | +24.99 to +25.94 dB |
| BDS4 | 0.10 FS | -51.66 to -49.72 dB | +19.69 to +20.04 dB |
| BDS4 | 0.25 FS | -59.06 to -57.62 dB | +11.42 to +12.01 dB |
| BDS4 | 0.50 FS | -63.77 to -62.62 dB | +4.96 to +5.33 dB |
| BDS8 | 0.001 FS | -8.17 to +1.20 dB | +51.28 to +59.92 dB |
| BDS8 | 0.01 FS | -37.16 to -22.62 dB | +38.04 to +39.87 dB |
| BDS8 | 0.05 FS | -49.64 to -47.31 dB | +25.53 to +25.90 dB |
| BDS8 | 0.10 FS | -55.44 to -53.74 dB | +19.26 to +19.98 dB |
| BDS8 | 0.25 FS | -62.19 to -60.93 dB | +11.50 to +11.85 dB |
| BDS8 | 0.50 FS | -68.27 to -66.53 dB | +4.41 to +4.81 dB |

The very large positive above-source-Nyquist values at small input levels are ratios to a tiny fundamental, not a claim that the raw high-rate stream exceeds full scale. They reflect the strong high-frequency energy in the ternary stream relative to the small test tone; the reconstruction filter is expected to reject much of this region. The more decision-relevant result for this experiment is the in-band residual trend: it falls as input level increases, and at the lowest test level it becomes comparable to the wanted tone for some frequency positions. This indicates that low-level performance and idle/noise behavior deserve further investigation.

These measurements are still raw-symbol PSD partitions. They do not establish reconstructed audio noise, standardized SNR, or codec quality. The exact fundamental bin is excluded; any residual energy coincident with that bin is therefore not counted. The five frequencies and six levels are a finite characterization matrix, not exhaustive coverage.
