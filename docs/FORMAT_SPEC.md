# BDS-Next Format Requirements

**Status:** requirements draft, not a finalized binary specification.

## 1. Compatibility and versioning

BDS-Next must use an explicit container version distinct from legacy BDS1. A reader must identify the container version before interpreting fields. Never silently reinterpret BDS1 payloads using BDS-Next rules.

The final binary layout, endianness, integer widths, mandatory fields, and extension rules must be frozen in a later specification revision before implementation is declared conformant.

## 2. Signal properties

The container must distinguish these values rather than collapsing them into one sample-rate field:

- **Source format:** e.g. WAV/FLAC/ALAC/DSF.
- **Source sample rate:** original PCM rate or native DSD bit clock/rate.
- **Source bit depth:** where applicable; DSD must be identified as DSD rather than assigned a misleading PCM bit depth.
- **Converted PCM rate:** present for DSD-to-PCM conversion.
- **Encoded PCM rate:** rate presented to the BDS modulator.
- **PCM bit depth:** bit depth presented to the encoder, where applicable.
- **OSR/profile:** BDS4/OSR32 or BDS8/OSR64.
- **Channel layout:** explicit channel count and layout.
- **Conversion provenance:** algorithm/profile identifier, filter/resampler version, and relevant parameters.

## 3. Adaptive PCM requirements

Ordinary PCM must not be globally capped at 192 kHz.

- Preserve the source sample rate and bit depth through the input pipeline whenever the source decoder and BDS representation support them.
- PCM below 192,000 Hz selects OSR32.
- PCM at or above 192,000 Hz selects OSR64.
- A 24-bit/48 kHz source remains identified as 24-bit/48 kHz input to the encoder; it must not be silently changed to 192 kHz.
- Upsampling must never be represented as creating additional source detail.
- The implementation must define explicit numeric limits based on field capacity, arithmetic safety, filter design, and tested resource constraints—not an arbitrary 192 kHz ceiling.

## 4. DSD/DSF requirements

DSD/DSF input is converted to PCM before BDS modulation. DSD-derived PCM always selects OSR64.

| DSD source | Required PCM target |
|---|---:|
| DSD64 | 192,000 Hz |
| DSD128 | 384,000 Hz |
| DSD256 | 768,000 Hz |
| DSD512 | 1,536,000 Hz |

For standard DSD rates, these targets correspond to rational rate conversion by 10/147. The implementation must still use a properly designed conversion filter and verify passband response, stopband attenuation, alias rejection, ultrasonic noise handling, headroom, and clipping behavior.

Metadata must retain the original DSD type/rate and identify the resulting PCM rate and conversion implementation. Do not label converted PCM as native PCM source material.

## 5. Metadata and embedded resources

The format should support:
- title, artist, album, album artist, genre, date/year;
- track and disc numbers;
- comments and source/provenance information;
- encoder name, version, profile, and relevant DSP configuration;
- source format/rate/bit depth and any conversion history;
- embedded album artwork with declared MIME type and dimensions;
- embedded plain-text and timestamped lyrics;
- optional future metadata extensions.

Prefer length-delimited binary records or another bounded representation for large artwork and lyrics. Avoid Base64 expansion inside JSON for binary artwork.

## 6. Integrity and robustness

The finalized format should define:
- checksums and the exact byte ranges they cover;
- maximum metadata and artwork sizes;
- unknown mandatory versus optional record behavior;
- duplicate-field rules;
- truncation and malformed-length handling;
- integer-overflow and allocation limits;
- streaming/chunk boundaries and payload padding semantics.

A checksum detects accidental corruption; it does not establish audio fidelity.

## 7. Open decisions before format freeze

- Exact fixed-header layout and version identifiers.
- Sample-rate and frame-count integer widths and limits.
- Channel-count and channel-layout support.
- Payload symbol packing and padding definition.
- Chunk index/checkpoint design for seeking.
- Metadata record registry and forward-compatibility policy.
- Whether integrity checks are per-chunk, whole-stream, or both.
