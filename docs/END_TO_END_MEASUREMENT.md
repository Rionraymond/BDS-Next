# End-to-End Coherent-Tone Measurement

**Status:** experimental diagnostics only. These measurements do not certify fidelity or production readiness.

## Procedure

`tools/measure_end_to_end.py` generates deterministic, coherent, normalized stereo sine waves and passes them through the current interpolation → ternary modulation → reconstruction chain. It discards a configurable startup region, then analyzes a power-of-two output record using the project FFT helper.

The default matrix covers:
- BDS4 at 44.1 kHz.
- BDS8 at 48 kHz.
- Three coherent tone bins per profile, including a high-frequency tone close to the configured passband edge.
- Left and right channels with different initial phase.

## Reported values

For each channel and tone the JSON report includes fundamental peak amplitude, gain relative to input amplitude, residual RMS, THD+N ratio in dB, DC offset, output RMS/peak, modulator overload counters, loop-state peaks, and the FIR latency currently reported by the chain.

The THD+N helper excludes the fundamental bin only; harmonic and all other non-DC residual energy remain in the measurement. The residual currently extends to Nyquist. It is not a standardized audio analyzer, and its number depends on the finite record and measurement bandwidth.

## Important interpretation limits

- The measurement is a smoke/characterization run, not a pass/fail quality gate. No arbitrary THD+N threshold is imposed on an unvalidated modulator.
- The FIR latency is reported but not delay-compensated. A coherent stationary tone's magnitude can be characterized without phase alignment, but this procedure does not measure transient fidelity or absolute phase.
- A fixed startup discard does not prove all internal states have reached a mathematically steady state. Longer-duration tests are still required.
- No independent analyzer cross-check, analog front-end model, standardized weighting, or true-peak measurement is included.
- Results are generated from the experimental reference modulator and cannot be represented as production BDS codec performance.

Run from the repository's `tools` directory:
```sh
python3 measure_end_to_end.py --frames 1024 --warmup 512
```
