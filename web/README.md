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

The current Rust BDS writer uses a seekable in-memory Cursor, so the complete output file is buffered in WASM memory. The UI rejects files whose estimated BDS output exceeds 256 MiB. This is a temporary safety limit, not the intended large-file architecture; a future implementation should spool to OPFS/File System Access API and patch the existing 44-byte header without changing the BDS1 format.

The DSP coefficients are experimental. Measured low-level THD+N/tracking is not acceptable for a high-resolution release. Successful encoding does not imply lossless, transparent, or bit-perfect output.
