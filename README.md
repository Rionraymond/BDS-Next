# BDS-Next

BDS-Next is the next-generation implementation of the experimental BDS audio format and codec. The project is designed around a Rust core, WebAssembly delivery, and a browser-based interface.

> **Status: BDSN v1.0 parser and seekable writer implemented; round-trip tests added.** Encoder DSP, DSD conversion, incremental reader, and browser integration remain under development.

## Core design

- **BDS4 / OSR32:** ordinary PCM sources below 192 kHz.
- **BDS8 / OSR64:** all DSD/DSF sources after conversion to PCM, and ordinary PCM sources at 192 kHz or above.
- Preserve ordinary PCM source bit depth and sample rate; do not impose a universal 192 kHz ceiling.
- Convert DSD/DSF to the defined PCM target rate before encoding and record source/conversion provenance.
- Keep encoder, container, decoder, resampler, and browser playback responsibilities separate.
- Prioritize stable, measurable audio fidelity over compression ratio.
- Do not claim lossless or bit-perfect behavior without round-trip evidence.

## Container v1

BDSN v1.0 defines a 160-byte little-endian header, typed metadata records, independently checksummed ternary-symbol chunks, and an optional BDIX seek index. See [docs/BDSN_CONTAINER_V1.md](docs/BDSN_CONTAINER_V1.md).

## Rust core

The Rust crate provides a structural parser and a seekable writer. The writer emits metadata and validated chunks incrementally, optionally writes BDIX, then patches the finalized header and CRCs. Tests parse writer-produced output back through the parser.

The writer currently targets seekable Write + Seek sinks and keeps a bounded in-memory list of index entries, capped at one million chunks. The parser still accepts a complete finalized byte slice; incremental reader and browser-specific streaming I/O remain future work.

CI runs formatting, tests, and Clippy. Passing these checks validates only the covered container behavior, not encoder/decoder audio fidelity.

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
- rust/ — Rust container parser, writer, and tests.
- web/ — planned browser application.
- tests/ and fixtures/ — future conformance fixtures.

## Development principles

1. Preserve the validated legacy BDS decoder as a separate compatibility target.
2. Never reinterpret legacy BDS1 as BDSN.
3. Keep source PCM, converted PCM, and encoded symbol rates distinct.
4. Use chunked processing and bounded memory for long files.
5. Validate each OSR and sample-rate profile independently.
6. Treat browser output-device limits separately from codec input support.

See docs/ARCHITECTURE.md, docs/ENCODER_SPEC.md, and docs/DSP_SPEC.md.

## License

GPL-3.0. See LICENSE.
