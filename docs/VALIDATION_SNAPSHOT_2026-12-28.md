# Validation snapshot — 2026-12-28

## Implementation update

The project has advanced beyond the earlier 192-case snapshot:

- Rust FIR interpolator/reconstructor now use mirrored contiguous history buffers instead of per-frame history shifting and per-tap modulo indexing. Golden-vector, direct-convolution and chunk-invariance tests pass.
- The modulator now accepts bounded internal FIR overshoot up to magnitude 2.0 without clipping; source PCM itself is still validated in [-1,1]. The browser reports per-channel overload counts and near-full-scale counts.
- A streaming BDS1 encoder emits the prefix, bounded payload chunks, and final 44-byte header/tail. The browser uses File System Access API direct saving, OPFS temporary-file fallback, then a 256 MiB Blob-memory fallback. All paths preserve the original contiguous BDS1 v1 payload.
- WASM smoke validation now compares buffered and streaming encoder output byte-for-byte. A standalone Python BDS1 reader validates header geometry, metadata, CRC32, radix-3 byte range, and neutral final padding against the actual WASM-generated file; the corrected CI path is in run #265.
- DSF validation now covers all four 10/147 rate mappings, 80 dB stopband response, multi-block stereo deinterleave, malformed/truncated inputs, and 48-tap fractional-delay accuracy through 0.4 cycles/output-frame.
- CI run #261 has passed Rust formatting/tests/Clippy, WASM compilation, Vite production build, browser WAV parser tests, WASM buffered/streaming parity, and the full Python unit suite. Its expanded reconstructed-PCM, broadband, headroom and benchmark stages are still running.
- The BDS8 integrator-preserving leaky-pole candidate (feedback coefficients 1.99 and −0.99) remains experimental. It has not been promoted to the Rust/browser default.


## Scope and status

This snapshot records the latest completed full diagnostic workflow available at the time of writing: GitHub Actions run **#176** (commit `2e1538e6f251b6c54efab32aed6e0f2ba2e1656e`). It completed successfully, including Rust format/tests/Clippy, the Python DSP test suite, the 192-case topology matrix, broadband waveform diagnostics, and the Python reference benchmark.

A successful diagnostic run means the procedures executed and their invariants passed. It does **not** mean the BDS4/BDS8 encoder is production-ready, transparent, lossless, or high-resolution certified.

## 192-case feedback topology screen

Each candidate group contains 48 cases: 4 low amplitudes × 3 frequency positions × 4 left-channel phases. No candidate exceeded the overload counter in this short screen.

| Profile / candidate | Left tracking | Right tracking | Both channels valid | Median THD+N L/R when tracked |
|---|---:|---:|---:|---:|
| BDS4-EF2-A (existing baseline) | 48/48 | 48/48 | 48/48 | −12.30 / −9.84 dB |
| BDS8-EF2-B (existing baseline) | 40/48 | 38/48 | 38/48 | −14.18 / −14.62 dB |
| BDS4-EF1-X (experimental) | 10/48 | 8/48 | 8/48 | +3.17 / +3.17 dB |
| BDS8-EF1-X (experimental) | 16/48 | 16/48 | 16/48 | −1.46 / −0.10 dB |

Amplitude-specific baseline behavior (median THD+N, left/right, among tracked cases):

| Input peak | BDS4-EF2-A tracking | BDS4 THD+N L/R | BDS8-EF2-B tracking | BDS8 THD+N L/R |
|---:|---:|---:|---:|---:|
| 0.0003 FS | 12/12 | +10.70 / +10.04 dB | 4/12 | +12.81 / +11.45 dB |
| 0.001 FS | 12/12 | −5.13 / −3.41 dB | 10/12 | −4.16 / −3.76 dB |
| 0.003 FS | 12/12 | −17.66 / −15.82 dB | 12/12 | −14.59 / −14.62 dB |
| 0.01 FS | 12/12 | −28.88 / −32.01 dB | 12/12 | −29.16 / −31.42 dB |

This makes the limiting behavior clearer: at 0.01 FS the reconstructed THD+N is still only around −29 to −32 dB, while at 0.0003 FS the measured residual exceeds the fundamental. The present ternary modulator/reconstruction combination is therefore far from a high-resolution target, even though it avoids overload in this short matrix.

Interpretation:
- The first-order candidates are rejected: too many low-level cases fail to track the fundamental.
- The current second-order baselines remain the least-bad candidates in this comparison, but their low-level THD+N and BDS8 tracking gaps are not acceptable evidence of a qualified encoder.
- No coefficient change is promoted. The matrix is a short coherent screening test, not a complete stability or listening certification.

## Delay-aligned broadband waveform diagnostic

| Profile | Stimulus | Left SNR | Right SNR |
|---|---|---:|---:|
| BDS4 | Multitone | 59.74 dB | 60.06 dB |
| BDS4 | Chirp | 62.19 dB | 61.76 dB |
| BDS8 | Multitone | 63.33 dB | 63.85 dB |
| BDS8 | Chirp | 65.85 dB | 66.34 dB |

Normalized correlation was approximately 0.9999995–0.9999999 after declared FIR-delay compensation. The correlation is high, but the residual SNR remains modest for a high-resolution audio target. This confirms that the delay alignment is functioning; it does not establish transparency.

## Python reference performance

The 512-frame, 128-frame-chunk benchmark reported:

| Profile | Elapsed time | Source frames/s | Real-time factor | Python traced peak allocation |
|---|---:|---:|---:|---:|
| BDS4, 44.1 kHz | 4.06 s | 126.0 | 0.00286× | 564,344 bytes |
| BDS8, 48 kHz | 7.46 s | 68.7 | 0.00143× | 1,069,120 bytes |

The reference implementation is hundreds of times slower than real time. The memory column is Python traced allocation, not total process RSS. Performance optimization is required, but it must follow algorithm qualification rather than conceal signal-quality problems.

## Rust port progress

The repository now includes an experimental Rust ternary error-feedback primitive:
- independent state retained across input blocks;
- deterministic chunked-versus-contiguous processing;
- explicit state peaks, overload counts, clipping counters, and symbol counts;
- five-trit radix-3 packing with neutral-symbol padding;
- transactional block validation (a rejected block does not partially advance state).

This primitive is not connected to the FIR interpolation/reconstruction chain and is not a complete encoder. Its coefficients remain experimental. The BDS1 v1 44-byte header, metadata, CRC32, contiguous payload, and `.bds` extension remain unchanged.

## Remaining roadmap and gates

1. **Fix signal quality first.** Investigate low-level fundamental loss, noise shaping, idle behavior, BDS8 tracking, and the measured THD+N/SNR floor. Do not promote a coefficient based on pole locations or short-run stability alone.
2. **Expand independent measurements.** Add amplitude/frequency sweeps, stereo crosstalk and balance, passband gain/ripple, true-peak/headroom, silence/DC, and longer broadband records. Compare against trusted independent analysis and listening references.
3. **Qualify reconstruction and streaming.** Verify FIR response, flush/tail behavior, phase alignment, and chunk invariance across the supported sample-rate range.
4. **Port the qualified DSP path to Rust.** The current Rust modulator is only a primitive. FIR design/interpolation, stereo orchestration, reconstruction, and end-to-end golden vectors remain to be ported and cross-checked.
5. **Implement DSD/DSF conversion.** The required 10/147 rational conversion and the DSD64/128/256/512 target rates remain design requirements, not implemented conversion.
6. **Build WASM and browser integration.** Add bounded worker queues, file streaming, playback/output-rate reporting, memory limits, and browser tests only after the Rust DSP path is validated.
7. **Verify BDS1 compatibility end to end.** Cross-check files with independent readers/writers and preserve the existing `.bds` format; do not introduce `.bdsn`.

## Release decision

**Not production-approved.** Keep BDS4-EF2-A and BDS8-EF2-B as research baselines only. Reject both EF1 alternatives. Prioritize low-level noise-shaping and BDS8 tracking improvements before expanding into a full browser encoder.


## New findings after the initial snapshot

### Adaptive BDS8 feedback screening

The 288-case reconstructed-PCM comparison evaluated six candidates. The adaptive BDS8 candidate (low-level pole 0.990, smoothly returning to baseline pole 0.875 between 0.01 and 0.10 FS) tracked all 48/48 cases on both channels, matching the fixed-leak candidate's low-level metrics:

| Input peak | Both-channel tracking | Median THD+N L/R |
|---:|---:|---:|
| 0.0003 FS | 12/12 | −11.24 / −7.16 dB |
| 0.001 FS | 12/12 | −14.81 / −18.76 dB |
| 0.003 FS | 12/12 | −29.16 / −32.98 dB |
| 0.01 FS | 12/12 | −41.34 / −46.72 dB |

The fixed-leak candidate worsened the near-full-scale step test (258 left-channel overload events and peak estimate 1.005, versus baseline 54 and 0.987). The adaptive candidate returned to baseline-like behavior: 53 overload events and peak estimate 0.987. This is a promising research candidate, not a production default. Its mid-level transition matrix and independent broadband/headroom tests are still being completed. Low-level THD+N remains far from a high-resolution target.

### Rust performance

The symbol-only production BDS1 writer skips diagnostic PCM reconstruction and is substantially faster than the full reference DSP path. The DSD resampler's mirrored-ring optimization is verified against a direct ring-buffer reference. Measured throughput and remaining high-rate limitations are recorded in [ENCODER_BENCHMARK.md](ENCODER_BENCHMARK.md) and [DSD_BENCHMARK.md](DSD_BENCHMARK.md).

### Finite-file timing

The production Rust interpolator now aligns its FIR group delay to whole PCM frames, discards startup symbols, and appends the matching FIR tail so the stored payload contains exactly the declared number of symbols. The existing BDS1 header and .bds extension are unchanged. An optional JSON latency metadata object records the interpolation advance and residual delay.
