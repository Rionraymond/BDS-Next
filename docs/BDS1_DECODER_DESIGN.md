# BDS1 audio decoder design gate

## Implemented foundations

- BDS1 v1 header/metadata/payload parsing and CRC validation.
- Independent Python reader that validates a real WASM-generated .bds file.
- Incremental Radix-3 TernaryUnpacker with arbitrary chunk boundaries, declared symbol-count enforcement, invalid-byte rejection, and neutral-padding validation.
- Stateful per-channel ternary reconstruction FIR in the Rust DSP layer.

## Why a complete PCM decoder is not marked complete yet

The current BdsEncoder and BdsStreamEncoder finalize the declared source-frame payload without appending the interpolation FIR drain symbols. The diagnostic StereoDsp::flush path does drain interpolation and reconstruction state, but that tail is not currently written into the .bds file.

The interpolation and reconstruction filters have non-zero group delay. A decoder that simply unpacks and reconstructs the declared symbols can produce finite PCM, but it cannot honestly promise source-duration-exact, delay-compensated output at both file boundaries with the current encoder payload geometry. Trimming leading delay without enough encoded tail would silently lose the final source samples.

## Required contract before implementation

1. Preserve the existing .bds extension and BDS1 v1 44-byte header.
2. Do not silently redefine frame_count or infer source duration from a guessed trim.
3. Measure impulse, short-file, long-file, and chunk-boundary behavior with the exact production encoder path, not only the Python diagnostic reference.
4. Choose and document a finite-file strategy: bounded lookahead/centered interpolation, explicit encoded tail frames represented in metadata, or another verified approach that keeps the header geometry unambiguous.
5. Implement a bounded-memory stereo decoder using the incremental unpacker and independent L/R reconstruction contexts.
6. Verify byte parsing, CRC, padding, exact output frame count, delay compensation, and cross-language golden vectors before browser playback is exposed.

## Release rule

Until those gates pass, the Rust unpacker and reconstruction FIR are decoder foundations only. The project must not advertise complete BDS audio decoding, bit-perfect playback, or duration-exact PCM restoration.
