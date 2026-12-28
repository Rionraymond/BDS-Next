# Modulator amplitude and idle-tone characterization

**Status:** experimental raw-symbol diagnostics; not a production quality gate.

## Method

Run `python3 tools/measure_modulator_stability.py`. The deterministic matrix measures both current candidate profiles using 32,768 modulator-rate samples per case.

- Amplitude sweep: coherent sine input at one low normalized frequency, with peak levels from 0.001 to 0.95 FS. The exact coherent fundamental bin is excluded from the spur search so the wanted tone is not mislabeled as distortion.
- Idle/DC sweep: constant inputs from exact zero through small positive offsets.
- Reported values: ternary-symbol mean and input tracking error, symbol occupancy, loop-state peaks, overload/clipped-input counters, strongest non-DC spur, and exact repeating-period detection over the final 8,192 symbols.
- Spectral spur peaks are split at the input Nyquist boundary: bins at or below 1/(2 × OSR) cycles per modulator symbol are reported as in-band; higher bins are reported as out-of-band.

## Interpretation

These are measurements of the raw ternary symbol stream at the modulator input rate. A peak spur is a single-bin amplitude indicator, not integrated noise power or a standardized idle-tone measurement. The in-band/out-of-band split is a diagnostic based on the source Nyquist boundary; it is not an audio analyzer weighting curve. A detected exact tail period is evidence of a repeating finite sequence; no detected period does not prove absence of long or quasi-periodic tones.

The amplitude sweep is not yet a reconstructed audio THD+N test: it uses one coherent stimulus frequency and does not include interpolation or reconstruction. The DC sweep is a targeted idle-pattern probe. The full-chain reconstructed PCM measurements remain in `END_TO_END_MEASUREMENT.md`.

Do not tune or freeze feedback coefficients from this matrix alone. Interpret it alongside full-chain residual PSD, multi-tone intermodulation, overload margin, transient behavior, and longer-duration stability.
