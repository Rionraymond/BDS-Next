# BDS1 v1 stereo PCM decoder

## Implemented Rust reference path

- Reads the existing BDS1 v1 header, JSON metadata, and contiguous payload through BdsStreamReader.
- Streams payload bytes through TernaryUnpacker; arbitrary byte chunk sizes are supported, including chunks that split a stereo frame.
- Separates frame/channel/phase symbols into independent left and right reconstruction contexts.
- Uses the interpolator filter identity stored in JSON metadata when present; verifies revision, cutoff, transition, attenuation, tap count, and group delay. Legacy metadata without this descriptor falls back to the current default design.
- Flushes the reconstruction FIR, removes its declared group delay, and returns exactly the header's frame_count PCM frames.
- Validates Radix-3 byte range, neutral padding, exact symbol count, payload CRC32, stereo channel alignment, and finite output.
- Provides a bounded-memory block API and a whole-file convenience method returning normalized f64 samples with sample rate, bit depth, frame count, and metadata.

The encoder finite-file contract is also implemented: it advances the interpolation FIR by its integer-frame group delay, then uses the matching interpolation drain to complete the exact frame_count × channels × OSR symbol geometry. No file-level chunks or new extension were introduced.

## Interpolation pre-roll and compatibility

The BDS1 v1 header and contiguous payload geometry remain unchanged. New encoder output stores the discarded per-channel interpolation pre-roll in the existing JSON metadata object using the `pre_roll` member. Each channel is encoded as a radix-3 packed byte stream represented by hexadecimal text, with an explicit symbol count and encoding identifier. The pre-roll is metadata, not additional payload symbols; the header still declares exactly frame_count × channels × OSR payload symbols.

The decoder validates the encoding identifier, symbol count, hexadecimal representation, radix-3 byte range, and neutral padding. It primes independent left/right reconstruction FIR states with the pre-roll, then removes the reconstruction group delay across payload and flushed tail. This restores the initial filter history without changing frame count, payload size, CRC scope, or the .bds extension.

Legacy BDS1 files without a `pre_roll` member remain readable through the prior zero-state delay-trim path. Their initial boundary window has not been qualified for transparent restoration. Pre-roll parity currently has deterministic synthetic regression coverage; it is not a substitute for broad objective audio-quality tests or listening validation.

## Tests

- BDS4 and BDS8, including short files shorter than the FIR delay and longer files.
- Multiple payload chunk sizes and whole-file/block decode equivalence.
- Exact output frame count and finite stereo samples.
- CRC corruption rejection.
- Full deterministic waveform alignment against the delay-trimmed full DSP reference with pre-roll priming.
- Per-channel pre-roll decode/validation and malformed-hex rejection.
- Legacy metadata fallback when pre-roll is absent.
- Filter identity round-trip through JSON metadata.

## Release rule

The Rust reference decoder and WebAssembly block decoder are implemented. The browser worker streams BDS payload chunks, validates CRC/padding, reconstructs PCM, and writes a WAV file through File System Access API, OPFS, or a bounded memory fallback. WASM smoke tests cover BDS4 PCM and BDS8 DSF-derived files. Broad boundary/transient matrices, long-file stress, reconstructed-PCM quality acceptance, and listening comparison remain open. Do not advertise production playback, bit-perfect behavior, or transparent PCM restoration.
