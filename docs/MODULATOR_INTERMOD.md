# Two-tone modulator intermodulation characterization

**Status:** experimental raw-symbol diagnostic; not a production quality gate.

## Method

Run `python3 tools/measure_modulator_intermod.py`. For each BDS4/OSR32 and BDS8/OSR64 candidate, the runner creates a deterministic coherent two-tone input at the modulator rate. Both tones are placed below the source Nyquist boundary and use fixed but different phases. The default record contains 32,768 symbols.

The runner now sweeps four common amplitude scales (0.25×, 0.5×, 1.0×, and 1.5×) while preserving the two-tone amplitude ratio (base peaks 0.18 and 0.14 FS). The maximum algebraic peak bound is 0.48 FS, so the stimulus remains deliberately below full scale. This produces eight comparable cases across the two profiles.

The report measures output ternary-stream amplitudes at the two fundamentals, second-order sum/difference products, third-order intermodulation products (2f1-f2 and 2f2-f1), and the largest non-fundamental in-band bin. Product amplitudes are expressed relative to the larger measured fundamental. State peaks, overloads, clipping counters, input peak bound, and symbol mean are also reported.

## Interpretation and limitations

This is a raw modulator-rate spectral-bin test. It does not include interpolation or reconstruction, and the reported products are not standardized SMPTE/ITU intermodulation measurements or reconstructed-audio IMD. Quantization noise and any other energy landing in the same exact DFT bin are included in each product reading. A single two-tone frequency geometry does not characterize all frequency, phase, or program-material combinations.

Do not compare raw product levels directly with published audio-codec specifications. Use this matrix to compare candidate revisions under identical deterministic conditions, then corroborate changes with full-chain reconstructed PCM measurements, broadband residual PSD, frequency sweeps, overload and transient tests.
