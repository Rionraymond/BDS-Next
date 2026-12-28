# Rust DSP and Encoder Port

**Status:** experimental implementation; not production-qualified.

## Implemented modules

- rust/src/modulator.rs: stateful ternary error-feedback primitive, state statistics, five-trit radix-3 conversion, and incremental TernaryPacker.
- rust/src/dsp.rs: source-rate-aware Kaiser FIR design, polyphase interpolation, independent stereo channel encoders, FIR reconstruction/decimation, and finite-stream flush.
- rust/src/encoder.rs: stateful stereo PCM block API that packs symbols and writes the existing BDS1 v1 .bds container.
- rust/src/dsd.rs: experimental 10/147 DSD-to-PCM rational resampler, filter design, streaming stereo DSF parser/deinterleaver, LSB-first unpacking, and independent stereo contexts.
- rust/src/wasm_api.rs: wasm-bindgen wrapper for bounded PCM blocks and final .bds bytes.
- rust/src/lib.rs: existing BDS1 v1 parser, writer, and bounded sequential reader.

## Processing order

For each PCM frame, the encoder generates OSR ternary symbols for the left channel and then OSR symbols for the right channel. The final sequence is frame → left phases → right phases. The packer preserves incomplete five-symbol groups between calls and only pads the final group with neutral symbols when finalized.

The on-disk payload remains one contiguous radix-3 byte sequence. The writer patches the original 44-byte header and CRC32 after all declared frames are written. No file-level chunk headers or index are introduced.

## Filter policy

The Rust FIR designer mirrors the Python Kaiser-windowed-sinc prototype:
- OSR32 or OSR64 only.
- Attenuation target validated in the 21–140 dB design range.
- Source-rate-aware passband and transition.
- Default policy retains a 20 kHz cutoff at 44.1 kHz when possible.
- Taps normalized to interpolation gain OSR; reconstruction taps normalized by 1/OSR.

The design target is not equivalent to measured end-to-end response. The modulator, quantizer, finite filter length, startup latency, reconstruction and playback path all affect audio quality.

## Streaming invariants

- FIR and modulator state persist across calls.
- Left and right channels use independent state.
- Interpolator output count is input frames × OSR.
- Stereo symbol order is deterministic.
- Reconstruction output is decimated to PCM frame rate.
- Flush drains interpolation history through the modulator and reconstruction FIR tail.
- The radix-3 packer keeps partial groups across arbitrary block boundaries.
- The encoder refuses excess or incomplete declared frame counts.
- BDS1 CRC32 and padding are verified by parser/stream-reader tests.

## Limitations

- Coefficients are experimental and measured low-level reconstructed-PCM quality is poor.
- Exact Python/Rust golden-vector parity is still needed across sample rates, cutoffs and signal classes.
- Real-time operation and memory bounds for long/high-rate input are not yet qualified.
- The DSD 10/147 resampler and streaming stereo DSF reader are implemented experimentally, including fractional-delay compensation, nominal duration trimming and conversion provenance. The whole-file conversion path buffers PCM and is not production-qualified.
- wasm-bindgen bindings, a Vite browser WAV worker, and a BDS1 CRC smoke test are implemented. AudioWorklet playback, large-file OPFS spooling, browser DSD/DSF input and device output verification are not implemented.
- No lossless, transparent or bit-perfect claim is warranted.


The shared Python/Rust interpolation FIR design rounds the even filter order up to a multiple of 2 × OSR. Its linear-phase delay is therefore an integer number of source PCM frames, enabling finite-file startup trimming and tail completion without changing symbol phase ordering.
