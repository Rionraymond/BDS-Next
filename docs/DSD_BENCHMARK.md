# DSD resampler benchmark

`rust/examples/benchmark_dsd.rs` measures the Rust rational 10/147 DSD-to-PCM resampler at DSD64, DSD128, DSD256, and DSD512. Each case processes a deterministic 1,048,576-bit synthetic stream in 4,096-bit chunks, flushes the FIR tail, and reports filter taps, output rate, group delay, finite-output status, throughput, and real-time factor.

This benchmark measures throughput only. It does not validate DSD spectral noise, passband response, audible transparency, or DSF file parsing. The synthetic bitstream is deliberately deterministic and is not representative of a mastered DSD recording.

The benchmark is included in CI after the PCM Rust benchmark. A real-time factor below 1.0 means the measured converter is slower than the corresponding native DSD input rate on that CI runner.
