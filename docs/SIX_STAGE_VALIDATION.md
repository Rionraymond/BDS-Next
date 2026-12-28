# BDS-Next six-stage validation campaign

This campaign expands the experimental reference; passing does not certify production quality, bit-perfect playback, or transparency.

1. **Alias rejection:** the reconstruction FIR response is evaluated at high-rate images folding into five output-band positions for BDS4/44.1 kHz and BDS8/48 kHz. This is filter-only analysis.
2. **Transient response:** deterministic impulse and swept chirp tests exercise reconstruction and both full reference chains.
3. **Long-record stability:** 131,072-symbol deterministic runs cover idle, low-level composite, and DC-biased input. Finite stress testing is not a proof of unconditional nonlinear-loop stability.
4. **Streaming/latency:** coordinated `flush()` drains interpolation history, clocks the modulator through the interpolation tail, then drains reconstruction. Chunked and contiguous outputs are compared including tails.
5. **Source compatibility:** BDS4 is restricted to ordinary PCM 44.1–96 kHz; BDS8 accepts positive PCM rates; 16/24-bit precision is supported; DSD64/128/256/512 map to PCM 192/384/768/1536 kHz at 10/147. This policy does not implement the production DSD decimator.
6. **Performance:** synthetic stereo multi-tone material with silence and a transient is processed in chunks. Throughput and Python traced memory are reported; this is not a Rust/WASM benchmark or real-file test.

All six stages are included in CI. Diagnostic numbers are not quality certification; acceptance criteria require independent reference and listening validation.
