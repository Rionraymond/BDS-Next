# bdsn-core

Initial Rust implementation of the BDSN Container v1 parser.

## Current scope

- Parse and validate the fixed 160-byte BDSN v1.0 header.
- Verify header and metadata CRC-32/ISO-HDLC checksums.
- Parse length-delimited metadata records, UTF-8 values, basic JSON-object values, padding, duplicate singleton rules, and required v1 records.
- Parse audio chunk headers and payloads, validate frame continuity, lengths, CRCs, ternary byte range, and neutral tail padding.
- Validate an optional BDIX index against the parsed chunk sequence, frame positions, and absolute offsets.
- Expose borrowed payload slices to avoid copying the encoded stream.

## Not implemented yet

- Container writer and seekable/streaming output API.
- Full validation of artwork and BDLR timed-lyrics substructures.
- Full semantic checks tying each metadata ID to its prescribed value type.
- BDS4/BDS8 encoder or decoder DSP.
- WAV/FLAC/ALAC/DSF input adapters and DSD-to-PCM conversion.
- WASM exports and browser integration.

## Development

From this directory:

```sh
cargo fmt --all
cargo test --all-targets
cargo clippy --all-targets -- -D warnings
```

The CI workflow runs these checks on pushes and pull requests affecting `rust/**`.

The parser accepts a complete finalized file as a byte slice for this first iteration. A future reader API will support incremental file and network I/O without whole-file allocation.
