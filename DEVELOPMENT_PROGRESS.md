# BDS-Next Development Progress

Persistent implementation handoff log. Update after every completed roadmap step or meaningful milestone. Record verified facts only.

## Current milestone — Step 2: bounded-memory sequential reader

**Source implementation:** committed and CI-validated on 2026-12-28.\n\n**Validation commit:** `d5dfe434f3b5272fd85a860ad8c4c60bc626e868`\n\n**GitHub Actions:** Rust CI run `52270143552` — success. Formatting, all 9 integration tests, and Clippy passed.

**Commits:** reader `cd79ca0`, public API `4d062f0`, tests `49fc082`.

### Added
- Sequential `BdsnStreamReader<R: Read + Seek>` reads the fixed header and bounded metadata area, then processes one audio chunk at a time.
- Audio payloads are read into a caller-provided buffer; the reader does not allocate a payload-sized vector internally.
- Validates chunk header and payload CRCs, sequence, frame continuity, payload size, ternary byte range, and neutral trailing padding.
- Checks optional BDIX placement, magic, version, entry size, count, and total length.
- Tests cover successful chunk reading and truncated input.

### Limitations
- Reader requires a seekable input.
- Caller must provide a buffer large enough for the next chunk (maximum 16 MiB).
- Streaming reader deliberately skips BDIX entry CRC and per-entry cross-checks; indexed seeking is not exposed. The whole-buffer parser still validates BDIX entries.
- Writer still retains index entries in memory, with a one-million-entry cap.
- Parser's original complete-buffer API remains available.
- Metadata semantic validation, artwork/BDLR substructure validation, DSP, source adapters, DSD resampling, WASM, and browser integration remain future work.
- Local Rust toolchain is unavailable in this hosted editing environment; GitHub Actions is the compilation authority.

## Previous milestone — Step 1: BDSN v1 seekable writer

**Validation:** CI passed on commit `4da0824ffe6d7aa9af9122216b765059f4786c60`, run `52269367377`; 7 tests passed and Clippy passed.

### Added
- Public MetadataInput, WriterConfig, and BdsnWriter<W: Write + Seek> API.
- Incremental chunk writes with frame tracking, payload validation, and chunk CRCs.
- Optional BDIX index generation.
- Finalization patches the fixed header and checksums.
- Round-trip tests for indexed and non-indexed output.

## Roadmap state

1. [x] BDSN v1 seekable writer and parser round-trip tests — CI passed.
2. [x] Initial bounded-memory sequential reader — CI passed; 9 integration tests passed. Non-seekable adapters and bounded-memory writer index remain pending.
3. [ ] Metadata semantic validation, artwork and BDLR validation, expanded adversarial tests.
4. [ ] BDS4/BDS8 DSP design, implementation, and independent fidelity validation.
5. [ ] WAV/FLAC/ALAC/DSF adapters and DSD-to-PCM conversion.
6. [ ] Rust/WASM integration and browser application.
7. [ ] Performance, memory, compatibility, and release validation.

## Update protocol

After each completed roadmap step, update this file with date, commit, implementation scope, test results, limitations, and next step. Update README status only when verified. Inspect actual GitHub Actions results before claiming a commit passes. Never record planned work as completed.
