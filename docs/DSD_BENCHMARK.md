# DSD resampler benchmark

`rust/examples/benchmark_dsd.rs` measures the Rust rational 10/147 DSD-to-PCM resampler at DSD64, DSD128, DSD256, and DSD512. Each case processes a deterministic 1,048,576-bit synthetic stream in 4,096-bit chunks, flushes the FIR tail, and reports filter taps, output rate, group delay, finite-output status, throughput, and real-time factor.

This benchmark measures throughput only. It does not validate DSD spectral noise, passband response, audible transparency, or DSF file parsing. The synthetic bitstream is deliberately deterministic and is not representative of a mastered DSD recording.

The benchmark is included in CI after the PCM Rust benchmark. A real-time factor below 1.0 means the measured converter is slower than the corresponding native DSD input rate on that CI runner.


## Measured baseline — 2026-12-28

After replacing per-tap modulo history access with a triple-mirrored ring buffer and verifying the output against a direct reference implementation, GitHub Actions run #291 measured the raw rational resampler in release mode. Each case processed 1,048,576 synthetic DSD bits per channel.

| Native DSD rate | Throughput | Real-time factor | Output frames including FIR tail |
|---|---:|---:|---:|
| DSD64 / 2.8224 MHz | 18.05 Mbit/s | 6.40× | 71,382 |
| DSD128 / 5.6448 MHz | 18.06 Mbit/s | 3.20× | 71,382 |
| DSD256 / 11.2896 MHz | 18.46 Mbit/s | 1.64× | 71,382 |
| DSD512 / 22.5792 MHz | 18.55 Mbit/s | 0.822× | 71,382 |

The mirrored-history optimization is about 2.8× faster than the earlier 6.6 Mbit/s baseline. The DSD512 raw resampler remains approximately 18% slower than real time. This benchmark does not include DSF file I/O or the bounded fractional-delay streaming aligner, so end-to-end DSF conversion will be somewhat slower.
