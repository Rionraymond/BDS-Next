# Development Progress

**Last updated:** 2026-12-28
**Container:** BDS1 v1, .bds — unchanged
**Release status:** Experimental; no profile is production-approved.

## Implemented

### BDS1 container
- Existing 44-byte BDS1 v1 header, UTF-8 JSON metadata, contiguous radix-3 payload, CRC32.
- Full-slice parser, seekable incremental writer, bounded sequential reader, streaming header/CRC writer, and an independent Python BDS1 reader for cross-checking real WASM-generated files.
- OSR32/BDS4 and OSR64/BDS8 share the same container.
- No .bdsn, no new container version, and no file-level chunk/index additions.

### Rust PCM encoder
- Stateful ternary error-feedback primitive, incremental five-trit radix-3 packer, and incremental radix-3 symbol unpacker with neutral-padding validation.
- Source-rate-aware Kaiser FIR design and polyphase interpolation.
- Independent left/right modulator and reconstruction state.
- Frame → left phases → right phases symbol order.
- FIR reconstruction/decimation and finite-stream flush.
- Stateful stereo PCM block encoder plus a bounded streaming encoder that emits payload chunks without retaining the complete .bds file.
- Mirrored contiguous FIR history buffers remove per-frame history shifting and per-tap modulo indexing in the Rust interpolator/reconstructor; golden-vector and direct-convolution parity tests remain passing.
- Golden-vector checks for modulator symbols and FIR taps, direct convolution checks for interpolation/reconstruction, block-boundary invariance, and BDS1 parser/stream-reader round trip.

### DSD/DSF research path
- Exact 10/147 mapping for DSD64/128/256/512.
- Kaiser low-pass rational resampler and independent stereo contexts.
- Streaming stereo DSF header/fmt/data reader, block deinterleaving, LSB-first bit unpacking, and final padding removal.
- Bounded-memory aligned DSF block conversion with fractional-delay compensation, nominal duration trimming, and conversion provenance metadata; whole-file convenience output is built on the same aligned block API.
- A deterministic DSD64/128/256/512 throughput benchmark is included in CI; it reports native-rate real-time factor and FIR-tail output geometry.
- A source-rate-aware FIR response matrix measures passband ripple, stopband attenuation, DC gain, and symmetry from 32 kHz through 1.536 MHz.
- A separate BDS8 leaky-integrator high-level step stress sweep is used to reject low-level candidates that worsen transient overload.
- Still experimental and not production-qualified, but both the Rust DSF-reader stream and direct channel-block-to-BDS8 path now avoid buffering the full source or intermediate PCM file.

### WebAssembly and browser
- wasm-bindgen APIs for buffered/streaming PCM encoding and direct DSF channel-block-to-BDS8 encoding; both streaming APIs return completed payload chunks and final header/tail.
- Vite browser app with a dedicated worker, progress/cancellation, stereo 16/24-bit integer PCM WAV and stereo DSF64/128/256/512 input, and .bds download.
- CI has built the browser bundle and passed a WASM smoke test that validates BDS1 header geometry, metadata identity, and payload CRC32.
- The browser uses a streaming BDS1 writer and writes bounded payload blocks directly to a user-selected file via the File System Access API, or a temporary OPFS file where the picker is unavailable. Only browsers without both APIs use a 256 MiB Blob fallback. WAV and DSF both use the existing 44-byte BDS1 header and contiguous payload; DSF is converted to PCM and encoded as BDS8.
- Rust regression tests compare buffered/streaming PCM output and DSF-reader/direct-block output byte-for-byte. The WASM smoke test validates WAV and DSF-derived BDS1 output; an independent Python reader checks header, geometry, metadata, CRC32, radix-3 validity, and neutral padding.

## Validation and research status

- Full Python diagnostic workflow #176 passed the earlier 192-case topology matrix and broadband tests.
- Later Rust tests and Clippy passed with the Rust DSP, encoder, DSF reader, delay compensation, and golden-vector checks.
- CI run #302 passed Rust formatting/tests/Clippy, WebAssembly compilation, wasm-pack/Vite production build, browser WAV/DSF parser tests, PCM and DSF-block WASM smoke tests, and independent Python BDS1 validation for both generated files. The expanded candidate quality matrices are still running; later runs #303–#305 cover follow-up DSF finalization and browser block-reader tests.
- An independent Python BDS1 v1 reader is now wired to parse the actual WASM-generated file; the corrected workflow step is queued in run #265.
- Optimized Rust benchmark example, stereo integrity diagnostics, and a full-chain headroom/DC/silence matrix are now part of CI; latest numerical results remain pending the current validation run.
- A 480-case raw-symbol integrator/leaky-pole sweep found a promising BDS8 pole candidate at 0.99. It has not been promoted; reconstructed-PCM and broadband results are required first.
- The 240-case reconstructed-PCM matrix found that fixed BDS8 leak 0.990 improves low-level tracking and THD+N but worsens near-full-scale step overload/overshoot. It remains experimental.
- An adaptive leak candidate is being tested in a 288-case reconstructed-PCM matrix, nine-candidate high-level step stress sweep, and a 24-case mid-level amplitude-transition matrix.

## Remaining work, in order

1. Finish and interpret the expanded reconstructed-PCM candidate matrix. Keep the candidate experimental unless it improves low-level tracking and THD+N without ordinary-level regressions.
2. Complete independent quality measurements: passband gain/ripple, true peak/headroom, silence/DC, stereo balance/crosstalk, longer broadband and ultrasonic-noise rejection.
3. Complete Python/Rust golden-vector parity across all supported sample rates, source cutoffs, startup, flush, and BDS1 payload fixtures.
4. Optimize the Rust DSP path only after selecting a defensible quality baseline. Benchmark at 44.1 kHz through 1.536 MHz and define realistic offline/real-time targets.
5. Validate the File System Access API and OPFS streaming paths in supported browsers; verify cancellation/error cleanup and long-file behavior while preserving the existing 44-byte BDS1 header and contiguous payload.
6. Add DFF/DSDIFF and FLAC input, and complete DSD-derived 24-bit quantization/dither and inter-sample headroom policy. Browser DSF block streaming is now implemented but still requires cross-browser and long-file validation.
7. Verify BDS1 interoperability with independent readers/writers and complete objective plus listening validation.
8. Expand decoder boundary/transient validation across more sample rates and real audio; complete PCM fidelity acceptance. New BDS1 files now store paired per-channel pre-roll/post-roll guards in JSON metadata, and Rust/WASM/browser decoders consume them without changing the 44-byte header or contiguous payload geometry. Integer WAV output now uses deterministic TPDF dither seeded from the BDS payload CRC and sample format. See [BDS1_DECODER_DESIGN.md](docs/BDS1_DECODER_DESIGN.md).

## Release gates

- No encoder profile is production-approved.
- Experimental DSD/DSF conversion is integrated into the Rust and browser BDS8 encoders, but not yet qualified for production audio transparency.
- The browser WAV/DSF encoder streams to a selected file or temporary OPFS file; a 256 MiB Blob-memory fallback remains for browsers without either API. Cross-browser and long-file testing is still required.
- Python reference performance is not real-time. Rust throughput must be judged from the current benchmark matrix.
- Successful compilation, container parsing, and CRC validation do not prove audio transparency or bit-perfect playback.

- Corrected finite-file interpolation timing in the production Rust encoder: startup FIR delay is removed, the matching tail is appended, and exact BDS1 symbol geometry is retained. Buffered and streaming paths share the same drain; the WASM worker drains before final statistics and writes those bounded bytes to the selected file/OPFS spool.


## Latest measured performance (2026-12-28)

- Production symbol-only BDS1 streaming encoder: 5.48× real time at BDS4/44.1 kHz; 2.68× at BDS8/48 kHz; 0.683× at BDS8/192 kHz; 0.0859× at BDS8/1.536 MHz.
- Raw 10/147 DSD resampler after mirrored-ring optimization: 18.05–18.55 Mbit/s; DSD64 6.40×, DSD128 3.20×, DSD256 1.64×, DSD512 0.822× real time.
- High-rate BDS8 and DSD512 remain performance bottlenecks. Keep native sample rates and profile requirements; optimize the implementation rather than silently resampling or changing the format.

## Recent implementation updates (2026-12-28)

- Aligned the interpolation FIR order to a multiple of 2 × OSR in both Python and Rust, making the linear-phase delay an integer number of PCM frames. Buffered and streaming BDS writers now remove startup delay and append the matching finite-stream tail exactly once; short files shorter than the delay are covered by regression tests.
- Added a bounded-memory fractional-delay streaming queue for DSF-to-PCM conversion. It matches the whole-buffer reference, retains only a small look-ahead window, emits exactly the nominal 10/147 frame count, and has explicit raw/aligned mode separation.
- Added a Rust DSF reader-to-BDS8 streaming encoder and a direct DSF channel-block-to-BDS8 encoder. A parity test compares both routes byte-for-byte, including metadata and BDS1 header/payload geometry.
- Added a WebAssembly API and smoke test for direct DSF block encoding. The independent Python BDS1 reader validates the generated DSF-derived .bds file.
- Added strict browser-side DSF header and channel-block geometry parsing, plus a worker path that reads DSF channel blocks incrementally and writes BDS8 output through File System Access API, OPFS, or the bounded memory fallback. The browser UI now accepts stereo DSF alongside PCM WAV.
- Updated reference validation after FIR delay alignment: FIR-cost estimates, headroom/DC matrix coverage, reconstruction-tail tolerance, and broadband waveform candidate syntax are corrected. CI is re-running the full suite and browser build for the latest commits.

- The source-rate-aware interpolation FIR now uses a frame-aligned group delay (order rounded to 2 × OSR); updated resource estimates are 3,265 taps for BDS4 and 6,529 for BDS8. This increases the FIR delay slightly but preserves exact source-frame alignment in finite-file encoding.
- The Rust DSF-to-BDS8 path now has both a generic DSF reader stream and a direct channel-block API intended for browser workers. A WebAssembly wrapper and browser DSF parser/worker path have been added; final CI validation of the combined WAV/DSF browser build and independent BDS1 checks is still running.

- Added an experimental bounded-memory Rust BDS1 stereo PCM decoder. It validates the streaming reader/CRC, Radix-3 unpacking and neutral padding, reconstructs independent L/R channels, flushes the reconstruction FIR, uses the filter descriptor from metadata, and emits exactly the declared PCM frame count. The decoder now restores both finite-file boundaries using metadata guard symbols; full-frame BDS4/BDS8 reference comparisons pass. The browser/WASM decode path is implemented; broad real-audio and long-file validation remain open.

- Added a browser BDS1 v1 parser and incremental WebAssembly decoder path. The worker validates header/metadata/file geometry, streams payload chunks through the Rust block decoder, verifies Radix-3 padding and CRC32, then writes 16/24-bit stereo PCM WAV through File System Access API, OPFS, or the 256 MiB fallback. WASM smoke tests decode both BDS4 PCM and BDS8 DSF-derived BDS files; browser parser/WAV-output tests passed in CI run #345.


- Added compatibility-preserving BDS1 interpolation pre-roll metadata. This was extended with paired post-roll symbols so the decoder primes FIR history and supplies the finite-file tail before trimming reconstruction delay. Legacy files without either guard retain the previous decoder path.
- Added decoder regression coverage for pre-roll metadata validity, malformed hex, legacy fallback, short-file frame counts, and full-chain waveform alignment. CI run #327 passed all Rust unit tests; the subsequent Clippy style issues were corrected and later CI runs passed Clippy.

- Added per-channel interpolation post-roll to the existing BDS1 JSON metadata. The encoder captures the second half of the finite FIR drain without adding payload symbols; both Rust decoder paths consume it before final reconstruction flush. This addresses the BDS8 final-sample boundary mismatch while preserving BDS1 header/payload geometry.

- CI run #345: Rust tests, Clippy, WebAssembly packaging, browser build, browser parser tests, WASM decoder smoke tests, and independent Python BDS1 validation passed with paired pre/post-roll support.
- CI run #349: the bounded-memory Rust decoder benchmark step passed for BDS4 44.1 kHz, BDS8 48 kHz, and BDS8 192 kHz. Full diagnostic matrices are still running; numerical benchmark output is not yet captured in this progress note.
- Added browser-side paired pre-roll/post-roll validation, including hexadecimal length, radix-3 byte range, and neutral padding checks.
- Added a BDS preview control. It decodes the complete `.bds` file to a temporary WAV and exposes browser audio controls; this is a convenience preview, not direct streaming playback. Real-time AudioWorklet playback and sample-rate adaptation remain future work.

- Added deterministic TPDF dither to browser BDS-to-WAV integer quantization. The seed derives from payload CRC, sample rate, and bit depth, so repeated decodes are reproducible while dither state remains continuous across arbitrary payload blocks. Unit tests cover block continuity, deterministic seeding, bounded silence output, and near-zero mean.

- Encoder throughput benchmark (Rust release, 4,096 synthetic frames): production streaming BDS writer measured BDS4/44.1 kHz 8.11×, BDS8/48 kHz 3.99×, BDS8/192 kHz 1.02×, and BDS8/1.536 MHz 0.128× real time. The lower-level DSP benchmark measured 3.70×, 1.84×, 0.46×, and 0.057× respectively. These synthetic throughput values are CI-runner-specific and do not qualify audio quality.
- Decoder throughput benchmark (Rust release, 8,192 synthetic frames, 64 KiB payload reads): BDS4/44.1 kHz 292,846 frames/s (6.64× real time); BDS8/48 kHz 154,194 frames/s (3.21×); BDS8/192 kHz 153,349 frames/s (0.80×). The 192 kHz BDS8 path is not yet real-time on the CI runner, so direct streaming playback at that rate remains blocked on decoder optimization. These are throughput measurements only, not audio-quality certification.
- DSD 10/147 resampler benchmark on a 1 MiB synthetic bitstream: DSD64 6.89×, DSD128 3.38×, DSD256 1.77×, DSD512 0.89× real time. DSD512 remains below real-time on the CI runner; this is a performance result, not a DSD fidelity qualification.
- The adaptive BDS8 transition diagnostic was updated to use explicit fundamental-peak tracking validity. Its previous CI failure was a stale measurement-schema key, not a codec or decoder failure; a regression test now covers zero-fundamental cases.

- CI run #363 completed successfully across the full 40-step workflow after the adaptive-transition metric-schema fix. Rust tests/Clippy, WebAssembly build and smoke tests, browser parser/output tests, independent BDS1 validation, and the full diagnostic campaign all passed on that revision.
- Experimental safe SIMD FIR work is now under separate validation: reconstruction uses portable wide::f64x4 dot products; encoder interpolation has a second path that vectorizes multiplies while preserving scalar accumulation order bit-for-bit. CI and throughput benchmarks are pending for these optimization commits; no speedup is claimed yet.

## Execution update — 2026-12-29

- Verified the latest main-branch revision: `0c27db459bc77dad70cfc47b4cc570601261ff21`.
- GitHub Actions Rust CI run **#379** completed successfully on that exact revision. All 40 substantive workflow steps passed: Rust formatting/tests/Clippy, wasm32 compilation, Vite production build, browser parser and playback tests, WASM encoder/decoder smoke tests, independent Python BDS1 validation, DSP diagnostic matrices, stereo/headroom/alias/transient/stability checks, and Rust encoder/decoder/DSD benchmarks.
- The workflow uploaded a production browser artifact. Its current nested-ZIP packaging requires two extraction steps; the workflow is being simplified so the next artifact contains the deployable `dist/` files directly.
- Browser functionality now includes stereo PCM WAV and DSF-to-BDS8 encoding, BDS1-to-WAV decoding, and AudioWorklet playback for stored rates from 8–192 kHz when the browser can create an AudioContext at the exact rate. Playback verifies the complete payload CRC before starting and uses a two-second prebuffer. Browser output is not device-level bit-perfect.
- The format remains BDS1 v1, 44-byte header, contiguous radix-3 payload, CRC32, and `.bds`; no `.bdsn` or container-version change.

### Remaining release blockers

1. No BDS4/BDS8 DSP profile is production-approved. The automated synthetic matrices pass their invariants, but the reconstructed-PCM residual/low-level behavior still does not establish transparent high-resolution audio.
2. Real music validation and independent listening/measurement comparison are still required; no representative user audio has been qualified in this run.
3. DFF/DSDIFF and FLAC input are not implemented. DSD/DSF conversion is experimental and needs further transparency qualification.
4. High-rate throughput remains below real time in some paths, notably BDS8 at 192 kHz and DSD512. Optimize without changing source-rate/profile rules.
5. Cross-browser File System Access API/OPFS, long-file memory, cancellation/error cleanup, and playback behavior need real-browser stress testing.
6. The release package is a static browser site; it still needs deployment/host verification and a documented browser compatibility matrix.

**Release decision:** automated CI is green and a runnable browser build exists, but BDS-Next remains experimental. Do not label the codec lossless, transparent, bit-perfect, or production-ready.

## Experimental DSP improvement — Rust adaptive BDS8 research path

Branch: `research/bds8-adaptive-leak-rust`

- Added an opt-in `TernaryModulator::new_with_adaptive_leak` research constructor.
- It ports the previously screened smoothstep transition: the low-level pole is 0.990, returning smoothly to the baseline 0.875 between absolute modulator-input levels 0.01 and 0.10.
- The existing `TernaryModulator::new` and all production encoder defaults remain unchanged. The adaptive candidate is not promoted.
- Added tests for both exact transition endpoints, arbitrary chunk invariance, state/statistics parity, and invalid parameter rejection.
- Awaiting branch CI before considering this port validated. Even if it passes, this primitive still requires integration into the full stereo FIR pipeline and independent reconstructed-PCM, transient, headroom, and long-run testing.
