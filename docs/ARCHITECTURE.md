# BDS-Next Architecture

**Container compatibility:** established BDS1 v1, .bds extension.  
**DSP status:** experimental; no profile is yet production-validated.

## High-level pipeline

```text
Input files
  ├─ PCM WAV (implemented in browser; integer 16/24-bit stereo)
  │    └─ decode while preserving native sample rate and bit depth
  ├─ Other PCM formats (FLAC/ALAC: planned)
  └─ DSD/DSF (experimental Rust reader + 10/147 PCM conversion)
       └─ float64 PCM result; quantization/headroom integration still open
             ↓
Input validation and source metadata
             ↓
Profile selection (BDS4/OSR32 or BDS8/OSR64)
             ↓
Stateful FIR interpolation + ternary modulator
             ↓
Radix-3 symbol packing
             ↓
BDS1 v1 writer: 44-byte header + JSON metadata + contiguous payload
             ↓
.bds file

Future path: BDS1 parser → profile-specific decoder → browser audio output
```

## Modules

- **Input adapters:** browser WAV parser supports stereo integer 16/24-bit PCM. A Rust DSF reader/deinterleaver is experimental; FLAC/ALAC and browser DSF are not implemented.
- **DSD converter:** experimental 10/147 rational resampler, 80 dB Kaiser low-pass, fractional-delay alignment and conversion provenance. Whole-file conversion buffers float64 PCM; no 24-bit dither/headroom policy or BDS encoder integration yet.
- **Profile selector:** selects OSR32 or OSR64 based on source type, effective PCM rate, and user choice in the overlap.
- **Encoder:** stateful FIR, modulator, and symbol packer. DSP state persists across internal processing chunks.
- **Container:** existing BDS1 v1 header, JSON metadata, contiguous Radix-3 payload, payload CRC32, and .bds extension. No BDSN or new container is introduced.
- **Decoder:** a complete profile-specific BDS audio decoder is not yet implemented.
- **Browser layer:** experimental Vite/wasm-bindgen WAV encoder runs in a worker. It streams bounded payload blocks directly to a user-selected file through the File System Access API, then patches the 44-byte header; a 256 MiB Blob fallback is used where the API is unavailable. AudioWorklet playback and output-device verification remain future work.

## Profile selection

| Input after decoding/conversion | Profile |
|---|---|
| Ordinary PCM 44,100–96,000 Hz | BDS4 or BDS8 (user-selectable) |
| Ordinary PCM below 44,100 Hz | BDS8 / OSR64 |
| Ordinary PCM above 96,000 Hz | BDS8 / OSR64 |
| Any DSD/DSF source converted to PCM | BDS8 / OSR64 |

The BDS1 header's sample_rate is the PCM rate entering the encoder, bit_depth is its PCM precision, and OSR identifies the profile. Original source format/rate/depth and DSD conversion details remain in JSON metadata. Ordinary PCM is not silently resampled.

## Processing and performance

The modulator symbol rate is:

`symbol_rate = pcm_sample_rate × OSR`

Examples per channel:
- 48 kHz × 32 = 1.536 MHz (BDS4).
- 48 kHz × 64 = 3.072 MHz (BDS8).
- 192 kHz × 64 = 12.288 MHz (BDS8).
- 1.536 MHz × 64 = 98.304 MHz (BDS8, DSD512-derived).

Do not promise real-time encoding or playback at every rate before profiling.

## Memory and streaming

- The final BDS1 payload is contiguous; there are no file-level audio chunks or seek index.
- Internal processing may use bounded blocks while preserving FIR/modulator state.
- The Rust BdsStreamWriter emits a prefix, accepts bounded contiguous payload blocks while calculating CRC32, and returns the final 44-byte header for patching at file offset zero. The browser uses this path for direct file output.
- A BDS1 reader may incrementally consume the payload and verify CRC32 at the end.
- Random access requires a separate future state/checkpoint design; do not add an index to the container.

## Compatibility

- Preserve BDS1 v1 and the .bds extension.
- BDS4 uses OSR32; BDS8 uses OSR64 in the existing header field.
- Older readers that only accept OSR32 cannot decode BDS8 until updated, but BDS4 files remain in the established layout.
- Keep golden fixtures from the legacy BDS v5.2/v5.3 family and add BDS-Next OSR64 fixtures.
