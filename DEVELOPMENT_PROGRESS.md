# BDS-Next Development Progress

Persistent implementation handoff log. Update after every completed roadmap step or meaningful milestone. Record verified facts only.

## Current milestone — Step 1: BDSN v1 seekable writer

**Source implementation:** committed and CI-validated on 2026-12-28.\n\n**Validation commit:** 4da0824ffe6d7aa9af9122216b765059f4786c60\n\n**GitHub Actions:** Rust CI run 52269367377 — success. Formatting, all 7 tests, and Clippy completed successfully.

### Added
- Public MetadataInput, WriterConfig, and BdsnWriter<W: Write + Seek> API.
- Placeholder header and metadata emission during writer initialization.
- Incremental chunk writes with sequence/frame tracking, exact payload sizing, ternary range checks, neutral tail-padding validation, and chunk CRCs.
- Optional BDIX index generation with entry and header CRCs.
- Finalization checks declared frame totals and patches the 160-byte header, metadata CRC, and header CRC.
- Explicit in-memory index safety cap of one million chunks.
- Round-trip tests for indexed and non-indexed output, plus invalid padding and frame-total cases.

### Boundaries and known limitations
- Output is not a finalized BDSN file until finalize() succeeds.
- Writer requires a seekable Write + Seek destination.
- Index entries are retained in memory up to the explicit one-million-entry cap; a disk-backed or rescan-based index strategy remains future work.
- Parser still accepts a complete finalized byte slice; incremental reader API is not implemented.
- Metadata validation currently uses parser structural rules. Full per-ID semantic validation and artwork/BDLR substructure validation remain pending.
- No encoder/decoder DSP, DSD resampler, WASM, or browser player has been implemented in this milestone.
- Hosted editing environment has no local Rust toolchain; GitHub Actions is the compilation/lint authority.

## Roadmap state

1. [x] BDSN v1 seekable writer and parser round-trip tests — CI passed; 7 tests passed, Clippy passed.
2. [ ] Streaming reader/writer adapters and bounded-memory index strategy.
3. [ ] Metadata semantic validation, artwork and BDLR validation, expanded adversarial tests.
4. [ ] BDS4/BDS8 DSP design, implementation, and independent fidelity validation.
5. [ ] WAV/FLAC/ALAC/DSF adapters and DSD-to-PCM conversion.
6. [ ] Rust/WASM integration and browser application.
7. [ ] Performance, memory, compatibility, and release validation.

## Update protocol

After each roadmap step, update this file with date, commit, implementation scope, test results, limitations, and next step. Update README status only when verified. Inspect actual GitHub Actions results before claiming a commit passes. Never record planned work as completed.
