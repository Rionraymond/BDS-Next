# BDS-Next

BDS-Next is the next-generation implementation of the experimental BDS audio format and codec. The project is being designed around a Rust core, WebAssembly delivery, and a browser-based interface.

> **Status: container specification frozen; implementation and DSP validation pending.** No encoder profile, DSD conversion path, or decoder is considered production-ready until it has passed documented numerical, compatibility, and listening tests.

## Core design

- **BDS4 / OSR32:** ordinary PCM sources below 192 kHz.
- **BDS8 / OSR64:** all DSD/DSF sources after conversion to PCM, and ordinary PCM sources at 192 kHz or above.
- Preserve ordinary PCM's source bit depth and sample rate. Do not impose a universal 192 kHz ceiling.
- Convert DSD/DSF to the defined PCM target rate before encoding, and record both source and conversion properties.
- Keep encoder, container, decoder, resampler, and browser playback responsibilities separated.
- Prioritize stable, measurable audio fidelity over compression ratio.
- Do not claim lossless or bit-perfect behavior without round-trip evidence.

## Container v1

The BDSN Container v1.0 binary layout is specified and frozen for implementation:
- 160-byte little-endian file header;
- typed, length-delimited metadata records;
- independently checksummed ternary-symbol audio chunks;
- optional BDIX seek index;
- explicit source/encoded rates, profile, channel layout, and conversion provenance.

See [docs/BDSN_CONTAINER_V1.md](docs/BDSN_CONTAINER_V1.md) and [docs/FORMAT_SPEC.md](docs/FORMAT_SPEC.md).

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
- `rust/` — Rust implementation workspace (to be added after the specifications stabilize).
- `web/` — browser application, workers, and audio integration.
- `tests/` — automated tests and conformance fixtures.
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
