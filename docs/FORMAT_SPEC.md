# BDS-Next Format Specification

**Status:** BDSN Container v1.0 is frozen for implementation.  
**Normative document:** [BDSN_CONTAINER_V1.md](BDSN_CONTAINER_V1.md)

This file is the short format overview. The linked document defines the complete binary layout, field offsets, metadata registry, chunk payload packing, integrity rules, index, finalization procedure, and conformance requirements.

## 1. Container identity and compatibility

- New container magic: `BDSN`, major version 1, minor version 0.
- Fixed 160-byte little-endian file header.
- BDSN is distinct from legacy `BDS1`; never reinterpret one as the other.
- Metadata is length-delimited, typed, padded to 8-byte boundaries, and forward-compatible through optional/mandatory record flags.
- Audio is stored in independently checksummed chunks. An optional `BDIX` index supports seeking.
- Finalized files carry exact lengths and totals; writers patch the header during finalization.

## 2. Signal properties

The fixed header keeps separate:
- source kind and source rate;
- source bit depth;
- encoded PCM rate and encoded PCM bit depth;
- BDS profile (BDS4/OSR32 or BDS8/OSR64);
- channel count and channel mask;
- total encoded PCM frames.

There is no format-level 192 kHz ceiling. Implementation limits must be explicit and based on validated DSP, arithmetic, and runtime constraints.

## 3. Profile selection

| Input | Required profile |
|---|---|
| Ordinary PCM below 192,000 Hz | BDS4 / OSR32 |
| Ordinary PCM at or above 192,000 Hz | BDS8 / OSR64 |
| Any DSD/DSF-derived PCM | BDS8 / OSR64 |

Ordinary PCM source rate and bit depth must be preserved as provenance and must not be silently replaced by an upsampled rate.

## 4. DSD/DSF conversion provenance

| DSD source | Required PCM target | Profile |
|---|---:|---|
| DSD64 | 192,000 Hz | BDS8 |
| DSD128 | 384,000 Hz | BDS8 |
| DSD256 | 768,000 Hz | BDS8 |
| DSD512 | 1,536,000 Hz | BDS8 |

The nominal rational conversion ratio is 10/147 for these standard pairs. A proper low-pass/rational-resampling implementation and its parameters must be identified in metadata. The container does not prescribe or certify filter coefficients.

## 5. Metadata and integrity

The v1 registry includes core tags, source/encoder/conversion provenance, embedded artwork, plain lyrics, and timed lyrics. CRC-32/ISO-HDLC protects the header, metadata, chunks, and optional index. CRC is not an authenticity or audio-fidelity guarantee.

## 6. Scope boundary

This specification freezes the **container**, not the DSP implementation. BDS4 and BDS8 modulators, filters, reconstruction behavior, resampling quality, and browser output compatibility require separate implementation and validation. No lossless or bit-perfect claim follows from container conformance.
