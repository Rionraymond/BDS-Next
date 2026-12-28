# bdsn-core

Rust implementation of the BDSN Container v1 parser and seekable writer.

## Implemented

- Parse and validate the fixed 160-byte BDSN v1.0 header.
- Verify header and metadata CRC-32/ISO-HDLC checksums.
- Parse bounded metadata records, UTF-8 values, basic JSON-object values, padding, duplicate singleton rules, and required v1 records.
- Parse audio chunk headers and payloads; validate frame continuity, lengths, CRCs, ternary byte range, and neutral tail padding.
- Validate optional BDIX index entries against parsed chunk offsets and frame positions.
- Expose borrowed parser payload slices.
- Write metadata and validated audio chunks incrementally to a seekable Write + Seek sink.\n- Read finalized BDSN files sequentially through a Read + Seek source, validating each chunk into a caller-provided bounded buffer.
- Optionally write BDIX entries and finalize the 160-byte header and CRCs.
- Round-trip tests exercise writer output through the parser, with and without an index.

## Not implemented yet

- Non-seekable streaming sink and browser temporary-file adapter.
- Incremental reader API; current parser accepts a complete finalized byte slice.
- Full semantic validation of artwork and BDLR timed-lyrics substructures.
- Full semantic checks tying every metadata ID to its prescribed value type.
- BDS4/BDS8 encoder or decoder DSP.
- WAV/FLAC/ALAC/DSF input adapters and DSD-to-PCM conversion.
- WASM exports and browser integration.

The writer holds a bounded in-memory index list and currently caps output at one million chunks. This is an explicit safety limit, not an unbounded streaming-index solution.

## Development

Run cargo fmt --all, cargo test --all-targets, and cargo clippy --all-targets -- -D warnings.

GitHub Actions runs these checks. Passing container tests does not certify audio fidelity.
