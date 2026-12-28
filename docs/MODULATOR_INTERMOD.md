# Two-tone modulator intermodulation characterization

**Status:** experimental raw-symbol diagnostic; not a production quality gate.

## Method

Run `python3 tools/measure_modulator_intermod.py`. For each BDS4/OSR32 and BDS8/OSR64 candidate, the runner creates a deterministic coherent two-tone input at the modulator rate. Both tones are placed below the source Nyquist boundary and use fixed but different phases. The default record contains 32,768 symbols.

The runner now sweeps four common amplitude scales (0.25×, 0.5×, 1.0×, and 1.5×) while preserving the two-tone amplitude ratio (base peaks 0.18 and 0.14 FS). The maximum algebraic peak bound is 0.48 FS, so the stimulus remains deliberately below full scale. This produces eight comparable cases across the two profiles.

The report measures output ternary-stream amplitudes at the two fundamentals, second-order sum/difference products, third-order intermodulation products (2f1-f2 and 2f2-f1), and the largest non-fundamental in-band bin. Product amplitudes are expressed relative to the larger measured fundamental. State peaks, overloads, clipping counters, input peak bound, and symbol mean are also reported.

## Interpretation and limitations

This is a raw modulator-rate spectral-bin test. It does not include interpolation or reconstruction, and the reported products are not standardized SMPTE/ITU intermodulation measurements or reconstructed-audio IMD. Quantization noise and any other energy landing in the same exact DFT bin are included in each product reading. A single two-tone frequency geometry does not characterize all frequency, phase, or program-material combinations.

Do not compare raw product levels directly with published audio-codec specifications. Use this matrix to compare candidate revisions under identical deterministic conditions, then corroborate changes with full-chain reconstructed PCM measurements, broadband residual PSD, frequency sweeps, overload and transient tests.


## Initial amplitude-sweep observations

GitHub Actions run #140 (`52287749341`) completed the complete workflow successfully and produced the following IM3-upper and worst in-band non-fundamental spur levels at the fixed two-tone geometry:

| Profile | Amplitude scale | IM3 upper (dB rel.) | Worst in-band spur (dB rel.) |
|---|---:|---:|---:|
| BDS4 | 0.25× | -78.20 | -58.25 |
| BDS4 | 0.50× | -98.57 | -61.26 |
| BDS4 | 1.00× | -84.72 | -68.39 |
| BDS4 | 1.50× | -90.18 | -72.79 |
| BDS8 | 0.25× | -77.00 | -60.37 |
| BDS8 | 0.50× | -85.79 | -66.36 |
| BDS8 | 1.00× | -95.26 | -71.48 |
| BDS8 | 1.50× | -86.39 | -77.29 |

No overload or clipped-input events were reported in these eight cases. IM3 is not monotonic with amplitude, which is a reason to keep the full sweep rather than characterize the candidate at one level. These values are single-bin raw-symbol readings at one tone pair; they do not establish overall performance or reconstructed-audio IMD.
