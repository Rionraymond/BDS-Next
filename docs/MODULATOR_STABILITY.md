# Modulator amplitude and idle-tone characterization

**Status:** experimental raw-symbol diagnostics; not a production quality gate.

## Method

Run `python3 tools/measure_modulator_stability.py`. The deterministic matrix measures both current candidate profiles using 32,768 modulator-rate samples per case.

- Amplitude sweep: coherent sine input at one fixed low normalized frequency, with peak levels from 0.001 to 0.95 FS.
- Idle/DC sweep: constant inputs from exact zero through small positive offsets.
- Reported values: ternary-symbol mean and input tracking error, symbol occupancy, loop-state peaks, overload/clipped-input counters, and strongest non-DC spectral component.
- Idle cases also inspect the final 8,192 symbols for an exact repeating period.

## Interpretation

These are measurements of the raw ternary symbol stream at the modulator input rate. The dominant spectral component is a spur indicator, not an integrated noise-power or standardized idle-tone metric. A detected exact tail period is evidence of a repeating finite sequence; no detected period does not prove absence of long or quasi-periodic tones.

The amplitude sweep is not yet an audio-band THD+N test: it uses one coherent stimulus frequency and does not include interpolation or reconstruction. The DC sweep is a targeted idle-pattern probe. The full-chain reconstructed PCM measurements remain in `END_TO_END_MEASUREMENT.md`.

Do not tune or freeze feedback coefficients from this matrix alone. Interpret it alongside full-chain residual PSD, multi-tone intermodulation, overload margin, transient behavior, and longer-duration stability.
