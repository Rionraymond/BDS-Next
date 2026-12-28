# BDS-Next

BDS-Next is the next-generation implementation of the existing BDS audio codec. It retains the established **BDS1 v1 container and .bds extension** while developing independently validated BDS4/OSR32 and BDS8/OSR64 DSP profiles. The implementation targets a Rust core, WebAssembly delivery, and a browser-based interface.

> **Container direction: BDS1 v1 compatibility. No BDSN container or .bdsn output is used.** The Rust core includes the existing BDS1 parser/writer/reader, an experimental source-aware stereo DSP chain, incremental radix-3 packing, a stateful PCM-to-BDS1 encoder API, and an experimental 10/147 DSF-to-PCM path. A wasm-bindgen API and browser WAV encoder/decoder are built and smoke-tested in CI. The browser can decode BDS1 to WAV and preview it through the browser audio element. DSP quality remains experimental.

## Core design

- **BDS4 / OSR32:** ordinary PCM from 44.1 through 96 kHz, inclusive.
- **BDS8 / OSR64:** ordinary PCM at any non-zero rate, including 96 kHz and below, plus all DSD/DSF sources after conversion to PCM. BDS4 and BDS8 intentionally overlap from 44.1–96 kHz.
- Preserve ordinary PCM source sample rate and bit depth; do not silently upsample.
- Convert DSD/DSF to the defined PCM target rate before encoding and record source/conversion provenance in JSON metadata.
- Preserve BDS1 v1 header, JSON metadata, Radix-3 packing, payload CRC32, and .bds extension.
- Process large audio incrementally while keeping the on-disk payload contiguous.
- Prioritize stable, measurable audio fidelity over compression ratio.
- Do not claim lossless or bit-perfect behavior without round-trip evidence.

## Existing BDS1 v1 container

The format uses a 44-byte little-endian header, UTF-8 JSON metadata (maximum 1 MiB), and a contiguous ternary payload. Five ternary symbols are packed per byte using big-endian radix-3 digits. CRC-32/ISO-HDLC covers the payload only. The OSR field identifies BDS4 (32) or BDS8 (64). See [docs/FORMAT_SPEC.md](docs/FORMAT_SPEC.md).

## Rust core

The Rust crate bds-core provides the BDS1 v1 parser, incremental writer, bounded sequential reader, and an experimental end-to-end stereo PCM encoder. The DSP path includes source-aware Kaiser FIR design, polyphase interpolation, independent ternary modulators, FIR reconstruction/decimation, finite-stream flush, and incremental radix-3 packing. It writes the established 44-byte header and contiguous payload; no new container fields or chunk index are introduced.

The encoder API is stateful and processes bounded stereo blocks while retaining FIR, modulator and packer state. The file writer requires a declared frame count so it can validate payload geometry and patch the final header/CRC. A separate BdsStreamEncoder emits a small prefix, bounded payload blocks, and the final header/tail; the browser writes these blocks directly to a user-selected file where the File System Access API is available. The on-disk payload remains contiguous and the 44-byte header is patched at finalization. DSP coefficients remain experimental. Measured low-level THD+N/tracking results are not acceptable for a high-resolution release, and successful file generation is not evidence of audio transparency.

**Decoder status:** profile-matched Rust and WebAssembly BDS1 block decoders are implemented. New files carry paired per-channel pre-roll/post-roll metadata for finite-file reconstruction; the browser can stream-decode BDS1 to 16/24-bit PCM WAV, save it, or preview the decoded WAV. Browser preview is not a bit-perfect audio-device path, and reconstructed-PCM transparency remains under validation.

See docs/RUST_DSP_PORT.md, docs/VALIDATION_SNAPSHOT_2026-12-28.md and DEVELOPMENT_PROGRESS.md.

## DSD conversion targets

| DSD source | PCM target | Encoder |
|---|---:|---|
| DSD64 | 192 kHz | BDS8 / OSR64 |
| DSD128 | 384 kHz | BDS8 / OSR64 |
| DSD256 | 768 kHz | BDS8 / OSR64 |
| DSD512 | 1.536 MHz | BDS8 / OSR64 |

An experimental Rust 10/147 rational low-pass resampler is connected to a streaming stereo DSF reader/deinterleaver with LSB-first bit unpacking, fractional-delay compensation, nominal duration trimming and conversion provenance metadata. The browser worker uses the block API and does not load the complete DSF source into WebAssembly memory. The conversion and resulting BDS8 audio remain experimental and are not production-qualified. See [DSD conversion status](docs/DSD_CONVERSION.md).

## Repository layout

- docs/ — format, DSP, encoder, and architecture specifications.
- rust/ — Rust BDS1 parser/writer/reader, experimental DSP chain, stateful encoder, and tests.
- tools/ — deterministic DSP stimuli, FIR, spectral, and experimental modulator references.
- web/ — experimental Vite browser encoder for stereo PCM WAV/DSF and BDS1-to-WAV decoder with browser preview; see [web/README.md](web/README.md).

## Development principles

1. Preserve the existing BDS1 v1 .bds layout and extension.
2. Keep BDS4/OSR32 and BDS8/OSR64 distinguishable through the existing OSR field.
3. Keep source PCM, converted PCM, and encoded PCM rates distinct in metadata and processing.
4. Use bounded-buffer processing without changing the contiguous on-disk payload.
5. Validate each OSR and sample-rate profile independently.
6. Treat browser output-device limits separately from codec input support.

See docs/ARCHITECTURE.md, docs/ENCODER_SPEC.md, and docs/DSP_SPEC.md. Latest diagnostic results and release gates are recorded in [the 2026-12-28 validation snapshot](docs/VALIDATION_SNAPSHOT_2026-12-28.md).

## License

GPL-3.0. See LICENSE.


Additional synthetic headroom, DC, and silence diagnostics are described in [HEADROOM_DC_VALIDATION.md](docs/HEADROOM_DC_VALIDATION.md).
