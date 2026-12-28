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

For each channel and tone the JSON report includes fundamental peak amplitude, gain relative to input amplitude, residual RMS, THD+N ratio in dB, DC offset, output RMS/peak, modulator overload counters, loop-state peaks, and the FIR latency currently reported by the chain. It also partitions non-DC residual energy into 20 Hz-to-source-passband and above-passband-to-Nyquist bands, excluding only the fundamental bin (and any requested guard bins). Harmonics remain included in each band's residual.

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


## First CI measurement baseline

The first default matrix completed successfully in GitHub Actions run #122, commit `35071b53d42e19e1b1f23919efeb1d4760b80174`. Test conditions: 0.25 FS peak sine input, 512 startup frames discarded, 1,024 analyzed frames, independent left/right phases, default source-bandwidth filters, and the current experimental modulator coefficients.

| Profile | Tone | Left THD+N | Right THD+N | Left gain | Right gain |
|---|---:|---:|---:|---:|---:|
| BDS4 / 44.1 kHz | 904 Hz | -59.04 dB | -59.03 dB | -0.00001 dB | +0.00001 dB |
| BDS4 / 44.1 kHz | 9.17 kHz | -59.35 dB | -60.06 dB | +0.00075 dB | +0.00082 dB |
| BDS4 / 44.1 kHz | 19.38 kHz | -60.20 dB | -59.58 dB | +0.00427 dB | +0.00373 dB |
| BDS8 / 48 kHz | 984 Hz | -61.89 dB | -61.80 dB | -0.00002 dB | +0.00004 dB |
| BDS8 / 48 kHz | 9.98 kHz | -63.82 dB | -63.98 dB | +0.00042 dB | +0.00006 dB |
| BDS8 / 48 kHz | 21.09 kHz | -63.07 dB | -65.72 dB | -0.00384 dB | -0.00267 dB |

Across this limited matrix:
- Fundamental gain deviation was approximately -0.00384 dB to +0.00427 dB.
- THD+N ranged from approximately -59.0 dB to -65.7 dB.
- DC offsets remained below 2.1e-7 FS in magnitude.
- No modulator overload events were reported.
- The chain reported FIR-only latency of 106.96875 source samples for BDS4 and 100.15625 samples for BDS8. This excludes any separately modeled modulator latency.

**Interpretation:** fundamental amplitude tracking is encouraging in these stationary tests, but the measured residual level is not sufficient evidence for a high-resolution codec claim. The THD+N values are only prototype diagnostics, not standardized results; the measurement bandwidth extends to Nyquist, the startup discard is finite, and no independent analyzer has verified the helper. More work is required on in-band noise, idle tones, level sweeps, intermodulation, alias rejection, transients, longer settling, and delay compensation. The current modulator must remain experimental.


## Residual-band partition

The measurement helper now splits residual energy at the configured source passband cutoff. The lower band starts at 20 Hz and ends at the passband edge; the upper band starts above that edge and ends at Nyquist. This can show whether the current modulator/filter chain is pushing more residual energy above the audio passband, but it is not a pure noise-only measure: harmonic and intermodulation products remain included. The split is diagnostic and is not weighted or standardized.


The follow-up residual-band partition, validated in CI run #127, measured:
- In-band residual (20 Hz to source passband cutoff): approximately -59.84 dB to -66.18 dB relative to the fundamental.
- Above-cutoff residual (source passband cutoff to Nyquist): approximately -65.80 dB to -78.63 dB relative to the fundamental.

These ranges combine both profiles, all six test frequencies, and both channels. The above-cutoff band includes the reconstruction transition region and is therefore affected by the reconstruction FIR; it must not be interpreted as a standalone modulator noise-shaping result. The in-band residual remains the primary concern for further modulator work.
