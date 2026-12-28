# Reconstructed-PCM frequency/level matrix

**Status:** experimental steady-state reference measurements; not a production quality gate.

## Method

Run `python3 tools/measure_end_to_end_matrix.py`. The matrix passes coherent sine tones through the complete reference chain: source-aware interpolation, independent ternary modulators, and reconstruction/decimation. It covers BDS4 at 44.1 kHz and BDS8 at 48 kHz, five tone positions (5%, 25%, 50%, 75%, and 90% of source Nyquist), and four peak amplitudes (0.001, 0.01, 0.05, and 0.25 FS), for 40 cases.

Each case includes a 512-frame warmup and a 1,024-frame coherent analysis window by default. The runner reuses the existing coherent-tone analyzer and reports fundamental gain, THD+N, total residual RMS, DC offset, output RMS/peak, in-band residual below the reconstruction cutoff, above-cutoff residual, modulator state peaks, and overload counters.

## Interpretation and limitations

Unlike the raw-symbol PSD diagnostic, these values are measured on reconstructed source-rate PCM. They are therefore more relevant to the intended output, but still belong to an experimental Python reference chain. The analysis window is taken from a continuous steady-state tone after a finite warmup; this is not a finite-program offline render. The current reference reports but does not compensate fractional FIR delay and does not flush the complete filter/modulator tail. The short coherent records and current residual definitions are diagnostic, not standardized analyzer measurements.

Compare amplitude and frequency trends within this matrix; do not interpret any single number as a production codec specification. Follow-up work must establish delay alignment, finite-input tail handling, alias rejection, transient response, long-run stability, and independent measurement before any coefficient tuning or fidelity claim.

## Finite-stream FIR tail contract

The reconstruction reference now exposes an explicit `flush()` operation. After the final real ternary symbol, it feeds exactly `tap_count - 1` neutral symbols through the FIR so the finite convolution tail is emitted. The flush operation is idempotent; additional processing is rejected until `reset()` starts a new stream. The injected neutral symbols are included in the high-rate processed-symbol counter.

This establishes the reconstruction filter's finite-input tail behavior only. It does not yet flush the interpolation FIR and modulator as one coordinated end-to-end operation, nor does it align/trim the combined chain's fractional group delay. Those remain separate integration tasks.

## CI execution record

The 40-case matrix was executed in GitHub Actions run #150 (commit `c1d1b98a9a8ad4dc44b35cdfba0a8081183ac5b0`) using a compact 256-frame coherent analysis window and 256-frame warmup. The workflow completed successfully, including the matrix step. This confirms the runner executes across both profiles and all configured frequency/level combinations in CI; the shorter window is a smoke/diagnostic run and has lower frequency resolution than the standalone 1,024-frame default.

## Fractional-delay accounting and offline alignment

The full-chain reference now exposes interpolation delay, reconstruction/decimation delay, their total, and an exact integer/fractional decomposition in source-rate samples. The decomposition is metadata for alignment; it does not alter the codec output or silently discard samples.

`tools/fractional_delay.py` provides an offline Blackman-windowed-sinc helper that advances a finite delayed signal by a known non-negative delay. It returns only the interior region with complete interpolation support and reports the first retained input index. Integer delays use an exact sample shift. The helper is intended for controlled reference analysis, not real-time playback.

Regression tests cover a fractional-delay coherent tone, exact zero-delay behavior, invalid values, short input, and recomposition of the full-chain delay components. The existing steady-state matrix still reports unaligned THD+N; applying an offline alignment to that matrix is a separate validation step. The helper does not change BDS1 file layout or codec behavior.

## Fractional-delay accounting and offline alignment

The full-chain reference now exposes interpolation delay, reconstruction/decimation delay, their total, and an exact integer/fractional decomposition in source-rate samples. The decomposition is metadata for alignment; it does not alter the codec output or silently discard samples.

`tools/fractional_delay.py` provides an offline Blackman-windowed-sinc helper that advances a finite delayed signal by a known non-negative delay. It returns only the interior region with complete interpolation support and reports the first retained input index. Integer delays use an exact sample shift. The helper is intended for controlled reference analysis, not real-time playback.

Regression tests cover a fractional-delay coherent tone, exact zero-delay behavior, invalid values, short input, and recomposition of the full-chain delay components. The existing steady-state matrix still reports unaligned THD+N; applying an offline alignment to that matrix is a separate validation step. The helper does not change BDS1 file layout or codec behavior.

## Validation note

GitHub Actions run #159 (`52290613543`, commit `3714c05e2f94ae17b493ff3bca1ade200b12b9cd`) passed the full workflow, including 84 Python tests and the 40-case reconstructed-PCM matrix. This run validates the fractional-delay coherent-tone helper and exact integer/zero-delay handling. The additional explicit delay-component recomposition test for both BDS profiles is in follow-up run #160 and remains pending at the time of this note.
