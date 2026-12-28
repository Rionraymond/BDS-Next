# DSD-to-PCM Conversion — Experimental Status

## Required rate mapping

The implementation recognizes four standard native DSD rates and uses the exact rational ratio 10/147:

| Source | Native rate | PCM target | BDS profile |
|---|---:|---:|---|
| DSD64 | 2,822,400 Hz | 192,000 Hz | BDS8 / OSR64 |
| DSD128 | 5,644,800 Hz | 384,000 Hz | BDS8 / OSR64 |
| DSD256 | 11,289,600 Hz | 768,000 Hz | BDS8 / OSR64 |
| DSD512 | 22,579,200 Hz | 1,536,000 Hz | BDS8 / OSR64 |

For each mapping, native_rate × 10 = pcm_rate × 147 exactly.

## Implemented conversion path

- DSF header/fmt/data parsing, stereo channel-block deinterleaving, LSB-first bit unpacking, and final block padding removal.
- Independent left/right 10/147 rational polyphase resamplers with Kaiser-windowed-sinc low-pass filters.
- Default passband edge 0.40× target PCM rate, stopband beginning at PCM Nyquist, and 80 dB design attenuation target.
- Causal block API for raw PCM inspection and a separate aligned block API for finite-file output.
- The aligned API uses a bounded 48-tap Blackman-windowed-sinc fractional-delay queue. It keeps only a short look-ahead window, compensates the measured fractional group delay, and emits exactly the nominal PCM frame count.
- Raw causal and aligned block APIs are mutually exclusive. The aligned flush is idempotent and rejects attempts to process more input after finalization.
- DsfBdsStreamEncoder connects the DSF reader directly to the BDS8 stream writer. DsdBdsBlockEncoder exposes the same conversion for browser workers that read DSF blocks from the File API without loading the complete source into WebAssembly memory.
- DSD-derived output uses BDS8 / OSR64 and the rate mapping above. The existing BDS1 v1 .bds header, JSON metadata, contiguous Radix-3 payload, and CRC32 remain unchanged.
- Metadata records DSF source rate/sample count, the 10/147 ratio, filter edges, attenuation target, and measured FIR delay.

## Validation and remaining qualification

The test suite checks all four rate mappings, block-boundary equivalence, fractional-delay stream equivalence to the whole-buffer oracle, bounded delay-queue size, nominal frame count, final-block padding, DSF-to-BDS8 output geometry, and byte-for-byte parity between the Rust DSF reader path and direct block API.

Still experimental:
- DFF/DSDIFF input.
- Full-scale, ultrasonic-noise, alias, passband ripple, and long-record certification across all four rates.
- Listening comparison against a trusted DSD decoder.
- A qualified production quantization/dither policy for the 24-bit BDS header and an inter-sample peak/headroom policy.

The converter is a building block, not a claim of transparent or lossless DSD playback. Passing unit tests establishes deterministic conversion geometry and state continuity, not perceptual quality.
