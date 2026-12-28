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

## Known boundary limitation

The v1 payload stores exactly frame_count × channels × OSR symbols and has no explicit pre-roll field. The decoder returns the exact declared duration, but the initial reconstruction window has a zero-state boundary transient because the encoder-advanced stream does not carry the discarded interpolation pre-roll symbols. Steady-state reconstructed samples match the full two-FIR reference after that startup window; the first boundary window is not yet qualified for transparent restoration.

This is a real codec limitation, not a parser or CRC failure. A future compatibility-preserving improvement must either define bounded pre-roll in JSON metadata (with deterministic writer patching), use a separately validated boundary reconstruction strategy, or otherwise preserve the same BDS1 v1 header/payload geometry. Do not silently redefine frame_count or claim bit-perfect reconstruction.

## Tests

- BDS4 and BDS8, including short files shorter than the FIR delay and longer files.
- Multiple payload chunk sizes and whole-file/block decode equivalence.
- Exact output frame count and finite stereo samples.
- CRC corruption rejection.
- Steady-state waveform equality against the delay-trimmed full DSP reference.
- Filter identity round-trip through JSON metadata.

## Release rule

The Rust reference decoder and WebAssembly block decoder are implemented. The browser worker streams BDS payload chunks, validates CRC/padding, reconstructs PCM, and writes a WAV file through File System Access API, OPFS, or a bounded memory fallback. WASM smoke tests cover BDS4 PCM and BDS8 DSF-derived files. Boundary-transient correction, long-file stress, reconstructed-PCM quality acceptance, and listening comparison remain open. Do not advertise production playback, bit-perfect behavior, or transparent PCM restoration.
