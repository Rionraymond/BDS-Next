# BDS-Next Architecture

**Status:** initial design. Components and interfaces are provisional until implemented and tested.

## High-level pipeline

```text
Input files
  ├─ PCM (WAV, FLAC, ALAC, ...)
  │    └─ decode while preserving native sample rate and bit depth
  └─ DSD (DSF, ...)
       └─ DSD-to-PCM conversion at the defined target rate
             ↓
Input validation and source metadata
             ↓
Automatic profile selection
  ├─ BDS4 / OSR32: ordinary PCM 44.1–96 kHz (user-selectable)
  └─ BDS8 / OSR64: any non-zero PCM rate; mandatory for DSD-derived PCM and ordinary PCM >96 kHz
             ↓
Stateful BDS encoder
             ↓
BDS-Next container writer
             ↓
BDS file
             ↓
Container parser → BDS decoder → browser audio output
```

## Modules

- **Input adapters:** file parsing and PCM/DSD decoding. Each adapter reports source format, source rate, bit depth where applicable, channel layout, and metadata.
- **DSD converter:** converts DSD bitstreams to the agreed PCM target rates. It must expose conversion parameters and diagnostics.
- **Profile selector:** deterministic selection of OSR32 or OSR64 based on source type and effective PCM rate.
- **Encoder:** stateful, chunk-oriented modulator and symbol packer. Encoder DSP state must persist across chunk boundaries.
- **Container:** versioned header, metadata records, payload integrity checks, and optional embedded artwork/lyrics.
- **Decoder:** independently versioned reconstruction path. Legacy BDS1 decoding remains separate.
- **Browser layer:** UI, file access, workers, WASM calls, buffering, seeking, and AudioWorklet integration.

## Profile selection

| Input after decoding/conversion | Selected profile |
|---|---|
| Ordinary PCM 44,100–96,000 Hz | BDS4 or BDS8 (user-selectable) |
| Ordinary PCM below 44,100 Hz | BDS8 / OSR64 |
| Ordinary PCM above 96,000 Hz | BDS8 / OSR64 |
| Any DSD/DSF source converted to PCM | BDS8 / OSR64 |

Bit depth is preserved for ordinary PCM where the decoder and container support it. Profile selection is based on the PCM sample rate and source class, not on an assumed 48 kHz processing constant.

## Processing and performance

The modulator symbol rate is:

`symbol_rate = pcm_sample_rate × OSR`

Examples:
- 48 kHz × 32 = 1.536 MHz per channel.
- 192 kHz × 64 = 12.288 MHz per channel.
- 1.536 MHz × 64 = 98.304 MHz per channel.

The highest DSD-derived target therefore creates a substantial computational workload. Do not promise real-time encoding or playback at every rate before profiling. Prefer SIMD-friendly Rust kernels, bounded worker queues, chunked processing, and explicit backpressure.

## Memory and streaming

- Do not require whole-file PCM and whole-file BDS payloads to coexist in memory.
- Provide stateful encoder/decoder contexts that accept and return bounded chunks.
- Preserve filter/modulator state between chunks.
- Make seeking behavior explicit: either restore a validated state checkpoint or decode from a known reset point.
- Validate integer overflow, allocation sizes, pointer ranges, and WASM memory growth.

## Compatibility

- Treat BDS1 and BDS-Next as distinct container versions.
- Do not change the legacy decoder while implementing BDS-Next.
- Add explicit format/version detection before dispatching to a decoder.
- Maintain golden fixtures for each supported profile and container version.
