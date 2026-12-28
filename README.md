# BDS-Next

BDS-Next is the next-generation implementation of the existing BDS audio codec. It retains the established **BDS1 v1 container and .bds extension** while developing independently validated BDS4/OSR32 and BDS8/OSR64 DSP profiles. The implementation targets a Rust core, WebAssembly delivery, and a browser-based interface.

> **Current container direction: BDS1 v1 compatibility. No BDSN container or .bdsn output is used.** The Rust core now parses and writes the existing 44-byte BDS1 header, JSON metadata, and contiguous Radix-3 payload. Encoder DSP, reconstruction, input adapters, and browser integration remain under development.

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

The Rust crate is named bds-core. It provides a full-slice parser, incremental payload writer, and bounded-buffer sequential reader for BDS1 v1. The writer patches the existing 44-byte header at finalization; it does not add chunk headers or a seek index.

An experimental Rust ternary error-feedback primitive has also been ported from the Python reference. It preserves state across blocks, exposes overload/state statistics, and packs five ternary symbols per byte using the existing BDS1 radix-3 mapping. This primitive is not yet connected to the FIR interpolation/reconstruction chain and is not approved as a production encoder. Its coefficients remain research baselines only.

Container and primitive tests validate file structure, metadata, payload geometry, Radix-3 range/padding, CRC32, OSR32/OSR64 identification, block-boundary determinism, and invalid-input handling. Passing these checks does not validate end-to-end encoder/decoder audio fidelity.

## DSD conversion targets

| DSD source | PCM target | Encoder |
|---|---:|---|
| DSD64 | 192 kHz | BDS8 / OSR64 |
| DSD128 | 384 kHz | BDS8 / OSR64 |
| DSD256 | 768 kHz | BDS8 / OSR64 |
| DSD512 | 1.536 MHz | BDS8 / OSR64 |

These are design targets, not claims of implemented or validated conversion. DSD must be properly low-pass filtered and rationally resampled; its 1-bit stream must never be reinterpreted as PCM.

## Repository layout

- docs/ — format, DSP, encoder, and architecture specifications.
- rust/ — Rust BDS1 parser, writer, streaming reader, and tests.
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
