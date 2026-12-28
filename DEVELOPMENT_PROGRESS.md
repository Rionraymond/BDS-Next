# Development Progress

**Last updated:** 2026-12-28
**Container:** BDS1 v1, .bds — unchanged
**Release status:** Experimental; not production-approved.

## Implemented

- Existing 44-byte BDS1 v1 header, JSON metadata, contiguous radix-3 payload, CRC32, parser, writer, and sequential reader.
- Rust ternary error-feedback primitive with persistent state and incremental five-trit packing.
- Source-rate-aware Kaiser FIR design and polyphase interpolation.
- Independent left/right stereo DSP states and deterministic frame → left phases → right phases ordering.
- FIR reconstruction/decimation and finite-stream tail flushing.
- Stateful PCM stereo to BDS1 encoder API with declared frame-count validation.
- Experimental DSD 10/147 rational low-pass resampler, streaming stereo DSF reader/deinterleaver, LSB-first byte unpacking, independent stereo contexts, and whole-file fractional-delay compensation/duration trimming.
- Minimal wasm-bindgen API exposing bounded PCM blocks and BDS1 finalization.
- Tests for chunk continuity, stereo independence, filter design, flush, radix-3 packing, file parsing, CRC and stream reading.

These are implementation milestones, not audio-quality certification. Current measured low-level tracking and distortion remain far from the desired high-resolution target.

## Validation state

- Previous full Python diagnostic workflow #176 passed.
- Rust DSP port run #184 passed cargo tests and Clippy; the longer Python diagnostic stages were still running at the last check.
- Later commits added the incremental packer, BDS1 integration tests and BdsEncoder API. Their exact latest CI results must be checked before being called green.
- See docs/VALIDATION_SNAPSHOT_2026-12-28.md for measured quality limitations.

## Remaining work, in order

1. Correct low-level tracking, noise floor, idle behavior, THD+N and BDS8 tracking.
2. Expand independent measurements: stereo crosstalk, channel balance, passband response, true peak, silence/DC, long broadband records and source-rate extremes.
3. Establish Python/Rust golden-vector parity for FIR taps, interpolated samples, symbols, reconstruction, flush tails and packed bytes.
4. Complete DSD/DSF import: add bounded-memory spooling, metadata provenance, and full-rate quality tests. DSF parsing, stereo deinterleaving, 10/147 conversion, fractional-delay compensation and nominal duration trimming now exist in an experimental whole-file path.
5. Finish WebAssembly packaging and browser-target tests. The wasm-bindgen API and target compile check exist; browser bundle validation is still being repaired.
6. Build browser workers, bounded streaming, file input/output, progress/cancellation, output-rate reporting and AudioWorklet playback.
7. Validate legacy BDS1 fixtures and cross-reader interoperability. Complete objective and listening tests before quality or bit-perfect claims.

## Release gates

- No encoder profile is production-approved.
- DSD conversion is not implemented.
- WebAssembly/browser encoding is not implemented.
- Python reference performance is not real-time; Rust performance must be benchmarked separately.
- Successful compilation and file parsing do not prove audio transparency.
