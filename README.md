# BDS-Next

BDS-Next is the next-generation implementation of the existing BDS audio codec. It retains the established **BDS1 v1 container and .bds extension** while developing independently validated BDS4/OSR32 and BDS8/OSR64 DSP profiles. The implementation targets a Rust core, WebAssembly delivery, and a browser-based interface.

> **Container direction: BDS1 v1 compatibility. No BDSN container or .bdsn output is used.** The Rust core now includes the existing BDS1 parser/writer/reader, an experimental source-aware stereo DSP chain, incremental radix-3 packing, and a stateful PCM-to-BDS1 encoder API. DSD conversion, WASM, and browser integration remain under development.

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

The encoder API is stateful and processes bounded stereo blocks while retaining FIR, modulator and packer state. The file writer requires a declared frame count so it can validate payload geometry and patch the final header/CRC. DSP coefficients remain experimental. Measured low-level THD+N/tracking results are not acceptable for a high-resolution release, and successful file generation is not evidence of audio transparency.

See docs/RUST_DSP_PORT.md, docs/VALIDATION_SNAPSHOT_2026-12-28.md and DEVELOPMENT_PROGRESS.md.

## DSD conversion targets

| DSD source | PCM target | Encoder |
|---|---:|---|
| DSD64 | 192 kHz | BDS8 / OSR64 |
| DSD128 | 384 kHz | BDS8 / OSR64 |
| DSD256 | 768 kHz | BDS8 / OSR64 |
| DSD512 | 1.536 MHz | BDS8 / OSR64 |

An experimental Rust 10/147 rational low-pass resampler and LSB-first DSF-byte unpacker now exist, with independent stereo contexts. A DSF container parser, channel-block deinterleaver, delay compensation and exact duration trimming are still missing; this is not yet a usable end-to-end DSD/DSF import path. See [DSD conversion status](docs/DSD_CONVERSION.md).

## Repository layout

- docs/ — format, DSP, encoder, and architecture specifications.
- rust/ — Rust BDS1 parser/writer/reader, experimental DSP chain, stateful encoder, and tests.
- tools/ — deterministic DSP stimuli, FIR, spectral, and experimental modulator references.
- web/ — planned browser application.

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
