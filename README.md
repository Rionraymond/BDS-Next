# BDS-Next

BDS-Next is the next-generation implementation of the experimental BDS audio format and codec. The project is being designed around a Rust core, WebAssembly delivery, and a browser-based interface.

> **Status: BDSN v1.0 container specification frozen; initial Rust parser implemented and CI-validated.** Container writing, encoding, DSD conversion, and decoder DSP remain under development and are not production-ready.

## Core design

- **BDS4 / OSR32:** ordinary PCM sources below 192 kHz.
- **BDS8 / OSR64:** all DSD/DSF sources after conversion to PCM, and ordinary PCM sources at 192 kHz or above.
- Preserve ordinary PCM's source bit depth and sample rate. Do not impose a universal 192 kHz ceiling.
- Convert DSD/DSF to the defined PCM target rate before encoding, and record both source and conversion properties.
- Keep encoder, container, decoder, resampler, and browser playback responsibilities separated.
- Prioritize stable, measurable audio fidelity over compression ratio.
- Do not claim lossless or bit-perfect behavior without round-trip evidence.

## Container v1

The BDSN Container v1.0 binary layout is specified:
- 160-byte little-endian file header;
- typed, length-delimited metadata records;
- independently checksummed ternary-symbol audio chunks;
- optional BDIX seek index;
- explicit source/encoded rates, profile, channel layout, and conversion provenance.

See [docs/BDSN_CONTAINER_V1.md](docs/BDSN_CONTAINER_V1.md) and [docs/FORMAT_SPEC.md](docs/FORMAT_SPEC.md).

## Rust core status

The initial `rust/` crate now contains:
- BDSN v1 header validation and CRC-32/ISO-HDLC;
- bounded metadata-record parsing and validation;
- chunk framing, payload-length, ternary-range, padding, and CRC validation;
- BDIX index validation against parsed chunk offsets;
- a minimal valid-container fixture and corruption test.

The parser borrows audio payload slices rather than copying the full encoded stream. It is an initial structural parser, not yet a complete semantic validator for every metadata resource. The writer, streaming I/O API, and WebAssembly bindings are still pending.

GitHub Actions currently runs formatting, tests, and Clippy for the Rust crate. Passing these checks validates the current test suite only; it does not certify encoder/decoder audio fidelity.

## DSD conversion targets

| DSD source | PCM target | Encoder |
|---|---:|---|
| DSD64 | 192 kHz | BDS8 / OSR64 |
| DSD128 | 384 kHz | BDS8 / OSR64 |
| DSD256 | 768 kHz | BDS8 / OSR64 |
| DSD512 | 1.536 MHz | BDS8 / OSR64 |

The DSD conversion target is a design requirement, not a claim that the conversion is already implemented or validated. Use a properly designed low-pass/rational-resampling path, with alias rejection and ultrasonic-noise behavior measured.

## Repository layout

- `docs/` — format, DSP, encoder, and architecture specifications.
- `rust/` — Rust container parser core and tests.
- `web/` — planned browser application, workers, and audio integration.
- `tests/` — future cross-implementation conformance fixtures.
- `fixtures/` — small, redistributable test inputs and expected outputs.

## Development principles

1. Preserve the validated legacy BDS decoder as a separate compatibility target.
2. Do not silently reinterpret legacy BDS1 files as the new container.
3. Keep source/native PCM properties distinct from converted PCM properties and encoded symbol rate.
4. Use streaming/chunked processing for long files; avoid requiring the entire encoded file in WASM memory.
5. Validate each OSR and sample-rate profile independently.
6. Treat browser output-device limits separately from codec input/encoding support.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/ENCODER_SPEC.md](docs/ENCODER_SPEC.md), and [docs/DSP_SPEC.md](docs/DSP_SPEC.md).

## License

GPL-3.0. See [LICENSE](LICENSE).
