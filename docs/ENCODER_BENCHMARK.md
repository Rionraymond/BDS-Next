# Rust BDS encoder benchmark

`rust/examples/benchmark_encoder.rs` measures the actual BDS1 streaming writer path: PCM block validation, interpolation, ternary modulation, radix-3 packing, payload CRC, and final header generation. It does not include the diagnostic reconstruction FIR, because the file encoder does not need to reconstruct PCM while writing symbols.

The benchmark uses 4,096 synthetic stereo PCM frames in 2,048-frame chunks at BDS4/44.1 kHz and BDS8/48 kHz, 192 kHz, and 1.536 MHz. It reports file size, source frames per second, real-time factor, and per-channel overload counts.

This is throughput only. It does not establish codec transparency, finite-file latency/tail correctness, or real-world playback behavior.
