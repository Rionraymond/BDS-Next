# bdsn-core

Rust implementation of the BDSN Container v1 parser, seekable writer, and sequential reader.

## Implemented

- Parse and validate the fixed 160-byte BDSN v1.0 header.
- Verify header and metadata CRC-32/ISO-HDLC checksums.
- Parse bounded metadata records, UTF-8 values, strict JSON-object syntax, metadata ID/type registry rules, padding, duplicate singleton rules, and required v1 records.
- Parse audio chunk headers and payloads; validate frame continuity, lengths, CRCs, ternary byte range, and neutral tail padding.
- Validate optional BDIX index entries against parsed chunk offsets and frame positions in the whole-buffer parser.
- Expose borrowed parser payload slices.
- Write metadata and validated audio chunks incrementally to a seekable Write + Seek sink.
- Read finalized BDSN files sequentially through a Read + Seek source, validating one chunk at a time into a caller-provided buffer.
- Optionally write BDIX entries and finalize the 160-byte header and CRCs.
- Round-trip writer tests and streaming-reader tests cover valid output and truncated input. Metadata unit tests cover malformed JSON, ID/type mismatches, artwork bounds, BDLR timestamp order, padding, and trailing data.

## Not implemented yet

- Non-seekable streaming sink and browser temporary-file adapter.
- Streaming-reader validation of BDIX entry CRC and per-entry correspondence; it checks the index header, count, length, and placement, then skips the index. Indexed seeking is not exposed.
- Disk-backed or rescan-based writer index strategy; current writer retains entries in memory with a one-million-chunk safety cap.
- BDS4/BDS8 encoder or decoder DSP.
- WAV/FLAC/ALAC/DSF input adapters and DSD-to-PCM conversion.
- WASM exports and browser integration.

The streaming reader retains metadata (maximum 16 MiB) and reads audio payloads into a caller-owned buffer. The caller must provide a buffer large enough for the next chunk's exact payload length (up to 16 MiB).

## Development

Run cargo fmt --all, cargo test --all-targets, and cargo clippy --all-targets -- -D warnings.

GitHub Actions runs these checks. Passing container tests does not certify audio fidelity.
