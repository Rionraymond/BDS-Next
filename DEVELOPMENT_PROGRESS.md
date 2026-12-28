# Development Progress

**Last updated:** 2026-12-28
**Container:** BDS1 v1, .bds — unchanged
**Release status:** Experimental; no profile is production-approved.

## Implemented

### BDS1 container
- Existing 44-byte BDS1 v1 header, UTF-8 JSON metadata, contiguous radix-3 payload, CRC32.
- Full-slice parser, seekable incremental writer, bounded sequential reader, and a streaming header/CRC writer that emits a placeholder prefix plus a final 44-byte header patch.
- OSR32/BDS4 and OSR64/BDS8 share the same container.
- No .bdsn, no new container version, and no file-level chunk/index additions.

### Rust PCM encoder
- Stateful ternary error-feedback primitive and incremental five-trit radix-3 packer.
- Source-rate-aware Kaiser FIR design and polyphase interpolation.
- Independent left/right modulator and reconstruction state.
- Frame → left phases → right phases symbol order.
- FIR reconstruction/decimation and finite-stream flush.
- Stateful stereo PCM block encoder plus a bounded streaming encoder that emits payload chunks without retaining the complete .bds file.
- Golden-vector checks for modulator symbols and FIR taps, direct convolution checks for interpolation/reconstruction, block-boundary invariance, and BDS1 parser/stream-reader round trip.

### DSD/DSF research path
- Exact 10/147 mapping for DSD64/128/256/512.
- Kaiser low-pass rational resampler and independent stereo contexts.
- Streaming stereo DSF header/fmt/data reader, block deinterleaving, LSB-first bit unpacking, and final padding removal.
- Whole-file conversion with fractional-delay compensation, nominal duration trimming, and conversion provenance metadata.
- Still experimental; the whole-file path buffers PCM in memory. It is not yet a qualified production import path.

### WebAssembly and browser
- wasm-bindgen APIs for both buffered and streaming stereo PCM encoding; the streaming API returns only completed payload chunks and the final header/tail.
- Vite browser app with a dedicated worker, progress/cancellation, stereo 16/24-bit integer PCM WAV input, and .bds download.
- CI has built the browser bundle and passed a WASM smoke test that validates BDS1 header geometry, metadata identity, and payload CRC32.
- The browser uses a streaming BDS1 writer and writes bounded payload blocks directly to a user-selected file via the File System Access API, patching the existing 44-byte header at finalization. Browsers without that API use a 256 MiB Blob fallback. DSD/DSF and FLAC are not supported by the browser UI.
- A Rust regression test compares streaming and buffered encoder output byte-for-byte; a WASM smoke test performs the same parity check.

## Validation and research status

- Full Python diagnostic workflow #176 passed the earlier 192-case topology matrix and broadband tests.
- Later Rust tests and Clippy passed with the Rust DSP, encoder, DSF reader, delay compensation, and golden-vector checks.
- WASM target compilation, wasm-pack generation, Vite production build, and a real WASM-to-BDS1 CRC smoke test passed in CI run #213.
- Optimized Rust benchmark example, stereo integrity diagnostics, and a full-chain headroom/DC/silence matrix are now part of CI; latest numerical results remain pending the current validation run.
- A 480-case raw-symbol integrator/leaky-pole sweep found a promising BDS8 pole candidate at 0.99. It has not been promoted; reconstructed-PCM and broadband results are required first.
- The expanded 240-case reconstructed-PCM topology comparison is currently validating that BDS8 candidate.

## Remaining work, in order

1. Finish and interpret the expanded reconstructed-PCM candidate matrix. Keep the candidate experimental unless it improves low-level tracking and THD+N without ordinary-level regressions.
2. Complete independent quality measurements: passband gain/ripple, true peak/headroom, silence/DC, stereo balance/crosstalk, longer broadband and ultrasonic-noise rejection.
3. Complete Python/Rust golden-vector parity across all supported sample rates, source cutoffs, startup, flush, and BDS1 payload fixtures.
4. Optimize the Rust DSP path only after selecting a defensible quality baseline. Benchmark at 44.1 kHz through 1.536 MHz and define realistic offline/real-time targets.
5. Test the File System Access API streaming path on supported browsers, add bounded OPFS fallback where useful, and verify cancellation/error cleanup while preserving the existing 44-byte BDS1 header and contiguous payload.
6. Add browser DSD/DSF input only after a bounded-memory, delay-compensated conversion path and precision/quantization policy are validated. FLAC support also remains open.
7. Implement the BDS1 audio decoder: incremental radix-3 unpacking, stereo symbol deinterleave, profile-matched reconstruction/decimation, latency/gain handling, and streaming output. The current BDS1 parser is not a complete audio decoder.
8. Verify BDS1 interoperability with independent readers/writers and complete objective plus listening validation.

## Release gates

- No encoder profile is production-approved.
- Experimental DSD/DSF conversion is implemented but not fully qualified or integrated into the browser encoder.
- The browser WAV encoder has a streaming file-output path and a 256 MiB memory fallback; it remains experimental and needs cross-browser and long-file testing.
- A complete BDS1 audio decoder and browser playback path are not yet implemented; the current Rust reconstruction stage is a reference/encoder diagnostic primitive.
- Python reference performance is not real-time. Rust throughput must be judged from the current benchmark matrix.
- Successful compilation, container parsing, and CRC validation do not prove audio transparency or bit-perfect playback.
