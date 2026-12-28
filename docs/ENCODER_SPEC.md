# BDS-Next Encoder Specification

**Status:** design requirements. No encoder profile is yet validated.

## 1. Profiles

### BDS4 — OSR32
Supported only for ordinary PCM rates from 44,100 through 96,000 Hz, inclusive.

### BDS8 — OSR64
Supported for ordinary PCM at any non-zero sample rate, including 96,000 Hz and below. It is also mandatory for:
- all DSD/DSF sources after conversion to PCM;
- ordinary PCM at rates above 96,000 Hz.

The profiles intentionally overlap from 44.1 through 96 kHz. The application must expose the profile choice in this overlap rather than silently forcing BDS4. The selected profile must be written to the container header and encoder metadata and must be independently identifiable by the decoder.

## 2. PCM handling

- Preserve ordinary PCM's native sample rate and bit depth.
- Do not force all PCM to 48 kHz or 192 kHz.
- Do not silently upsample lower-rate PCM.
- Use checked arithmetic for frame counts, sample rates, OSR multiplication, payload sizes, and byte offsets.
- Validate input channel layout and supported numeric representation before processing.

## 3. DSD handling

Convert DSD/DSF to the required PCM target before encoder profile selection:

| DSD | PCM target | Profile |
|---|---:|---|
| DSD64 | 192 kHz | BDS8 |
| DSD128 | 384 kHz | BDS8 |
| DSD256 | 768 kHz | BDS8 |
| DSD512 | 1.536 MHz | BDS8 |

Use rational resampling and a documented filter design. The nominal rate ratio is 10/147 for these standard DSD-to-PCM target pairs. Conversion must be evaluated for passband ripple, stopband attenuation, alias rejection, DSD ultrasonic-noise rejection, transient behavior, DC behavior, and clipping.

## 4. DSP and numerical requirements

- Define separate validated DSP configurations where OSR32 and OSR64 require different filters or modulator coefficients.
- Do not assume that doubling OSR while reusing OSR32 coefficients creates a valid OSR64 encoder.
- Analyze modulator stability, overload behavior, idle tones, noise shaping, and quantizer behavior for every supported rate/profile.
- Preserve stereo channel independence and channel synchronization.
- Keep floating-point scaling, headroom, and clipping policy explicit.
- Record encoder diagnostics in test output; avoid bloating normal files with unstable or implementation-specific debug data.

## 5. Stateful streaming API

The encoder must support bounded input/output chunks while preserving all DSP state between calls. A future API should expose:
- create/configure encoder context;
- query required output capacity;
- encode next PCM chunk;
- flush final filter/modulator state;
- retrieve diagnostics;
- destroy context.

The exact ABI is deferred until the Rust implementation and WASM memory model are designed.

## 6. Conformance and quality gates

Each profile requires:
- deterministic golden-vector tests;
- chunked-versus-single-buffer equivalence tests;
- boundary and padding tests;
- randomized input and long-duration stability tests;
- clipping/overload and silence tests;
- channel isolation and stereo phase tests;
- spectral/noise analysis;
- decoder reconstruction and round-trip measurements;
- playback and seeking tests at supported rates.

Do not claim bit-exact parity with an earlier JavaScript encoder unless fixtures prove it. Do not claim lossless or bit-perfect operation without evidence.
