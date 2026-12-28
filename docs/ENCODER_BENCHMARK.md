# Rust BDS encoder benchmark

`rust/examples/benchmark_encoder.rs` measures the actual BDS1 streaming writer path: PCM block validation, interpolation, ternary modulation, radix-3 packing, payload CRC, and final header generation. It does not include the diagnostic reconstruction FIR, because the file encoder does not need to reconstruct PCM while writing symbols.

The benchmark uses 4,096 synthetic stereo PCM frames in 2,048-frame chunks at BDS4/44.1 kHz and BDS8/48 kHz, 192 kHz, and 1.536 MHz. It reports file size, source frames per second, real-time factor, and per-channel overload counts.

This is throughput only. It does not establish codec transparency, finite-file latency/tail correctness, or real-world playback behavior.


## Measured baseline — 2026-12-28

GitHub Actions run #291 measured the symbol-only production streaming writer in release mode, with 4,096 stereo PCM frames in 2,048-frame chunks. These are CPU benchmark results only; no disk I/O or browser/WASM overhead is included.

| Profile / PCM rate | Elapsed | Source frames/s | Real-time factor | Payload bytes |
|---|---:|---:|---:|---:|
| BDS4 / 44.1 kHz | 0.01696 s | 241,531 | 5.48× | 52,429 |
| BDS8 / 48 kHz | 0.03187 s | 128,509 | 2.68× | 104,858 |
| BDS8 / 192 kHz | 0.03124 s | 131,095 | 0.683× | 104,858 |
| BDS8 / 1.536 MHz | 0.03106 s | 131,891 | 0.0859× | 104,858 |

No modulator overload was reported in these synthetic sine cases. Payload byte counts match the BDS1 geometry for the declared frame counts. The high-rate BDS8 cases are not real-time on this benchmark CPU: 192 kHz is about 1.46× slower than real time, and 1.536 MHz about 11.65× slower. This is a known performance limitation, not a reason to alter the BDS1 format or silently change the requested PCM rate.
