# BDS-Next Studio

Experimental browser UI for encoding stereo PCM WAV to the existing BDS1 v1 .bds container.

## Current input support

- RIFF/WAVE, integer PCM only.
- Stereo, 16-bit or 24-bit.
- Preserves the WAV sample rate and source bit depth in the BDS1 header.
- Automatic profile: BDS4 for 44.1–96 kHz, otherwise BDS8. The user may explicitly select a profile where valid.
- Uses 2,048-frame worker blocks and preserves encoder state between calls.
- Reports left/right modulator overload and near-full-scale counters after encoding; an overload warning does not automatically discard the file.
- Output is a single contiguous BDS1 v1 payload with CRC32.

Not supported in this build: FLAC, ALAC, mono/multichannel WAV, IEEE-float WAV, WAVE_FORMAT_EXTENSIBLE, RF64, DSD/DSF conversion, playback, and audio-device bit-perfect verification.

## Build

Install Rust, the wasm32-unknown-unknown target, wasm-pack, and Node.js 20+.

From this directory:

```sh
npm install
npm run dev
```

For a production bundle:

```sh
npm run build
npm run preview
```

The build script runs wasm-pack against ../rust and writes generated bindings into web/pkg. The generated package is intentionally not committed.

## Memory and quality limitations

The browser uses the streaming Rust BDS writer. In Chrome/Edge, the user-selected File System Access API destination receives the prefix and bounded payload blocks directly. Where that picker is unavailable, the worker uses a temporary Origin Private File System (OPFS) file and exposes the completed file as a download Blob. Only browsers without both storage APIs use the 256 MiB in-memory fallback. All paths patch the existing 44-byte header at finalization and preserve the same contiguous BDS1 v1 payload.

The DSP coefficients are experimental. Measured low-level THD+N/tracking is not acceptable for a high-resolution release. Successful encoding does not imply lossless, transparent, or bit-perfect output.
