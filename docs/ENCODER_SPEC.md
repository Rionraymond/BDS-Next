# BDS-Next Encoder Specification

**Container:** established BDS1 v1 (.bds); no new container format.  
**Status:** DSP profiles remain experimental and are not yet validated.

## 1. Profiles

### BDS4 — OSR32
Supported for ordinary PCM rates from 44,100 through 96,000 Hz, inclusive.

### BDS8 — OSR64
Supported for ordinary PCM at any non-zero sample rate, including 96,000 Hz and below. It is mandatory for:
- all DSD/DSF sources after conversion to PCM;
- ordinary PCM at rates above 96,000 Hz.

The profiles overlap from 44.1 through 96 kHz. The application must expose the profile choice in this overlap. The selected profile is stored in the existing BDS1 header OSR field (32 or 64) and repeated in JSON metadata.

## 2. PCM handling

- Preserve ordinary PCM's native sample rate and bit depth.
- The BDS1 header sample_rate and bit_depth describe the PCM entering the encoder.
- Preserve original source format/rate/depth in JSON metadata.
- Do not force all PCM to 48 kHz or 192 kHz.
- Do not silently upsample ordinary PCM.
- Use checked arithmetic for frames, symbol count, payload size, and file offsets.

## 3. DSD handling

Convert DSD/DSF to the required PCM target before encoding:

| DSD | PCM target | Profile |
|---|---:|---|
| DSD64 | 192 kHz | BDS8 |
| DSD128 | 384 kHz | BDS8 |
| DSD256 | 768 kHz | BDS8 |
| DSD512 | 1.536 MHz | BDS8 |

Use rational resampling and a documented filter. The nominal ratio is 10/147. Record the DSD source family/rate, conversion ratio, filter design, implementation version, and parameters in JSON metadata.

## 4. DSP and numerical requirements

- Define independent validated DSP configurations for OSR32 and OSR64.
- Analyze modulator stability, overload, idle tones, noise shaping, and quantizer behavior at every supported rate/profile.
- Preserve stereo channel independence and deterministic frame/channel/phase ordering.
- Keep floating-point scaling, headroom, and clipping policy explicit. Current Rust source PCM is validated in [-1,1]; internal FIR overshoot up to magnitude 2 is passed to the ternary modulator without clipping. This transient allowance and the overload counters are experimental, not a final headroom policy.
- Diagnostics are optional JSON metadata; avoid bloating normal files with implementation-specific debug data.

## 5. Stateful streaming API

The encoder processes bounded input/output blocks while preserving all DSP state between calls. The final .bds file nevertheless contains one contiguous payload. A seekable output or temporary spool is required so the writer can patch the 44-byte BDS1 header and final payload CRC32.

## 6. Conformance and quality gates

Each profile requires:
- deterministic golden vectors;
- chunked-versus-contiguous DSP equivalence;
- payload geometry, Radix-3 range, and neutral-padding checks;
- long-duration stability and overload tests, including full-scale inter-sample overshoot and output telemetry;
- silence, DC, tones, chirps, multitone, impulse, and near-full-scale tests;
- spectral/noise analysis;
- decoder reconstruction and round-trip measurements;
- playback tests at supported rates.

Do not claim bit-exact parity with earlier BDS encoders unless fixtures prove it. Do not claim lossless or bit-perfect operation without evidence.

## 7. Finite-file interpolation timing

The production symbol encoder discards the known linear-phase interpolation startup delay and appends the matching FIR tail before finalizing the Radix-3 payload. The FIR design rounds its even order up to a multiple of 2 × OSR, making its group delay an integer number of PCM frames. This keeps the legacy frame/channel/phase ordering unchanged. The encoder emits exactly frame_count × channels × OSR symbols; the final partial Radix-3 byte uses neutral padding only. Streaming callers may call flush_dsp() before collecting final telemetry; finalize() performs the drain automatically when it has not already been called.
