# BDS-Next File Format

**Normative container:** BDS1 v1  
**Filename extension:** .bds  
**Compatibility rule:** preserve the established BDS1 v1 binary layout. BDS-Next does not introduce a BDSN magic, a new extension, chunk headers, or a new seek-index structure.

## 1. File layout

A BDS1 v1 file is exactly:

```text
+----------------------------------+
| Fixed header: 44 bytes           |
+----------------------------------+
| UTF-8 JSON metadata              | metadata_size bytes (max 1 MiB)
+----------------------------------+
| Radix-3 ternary payload          | payload_size bytes
+----------------------------------+
| EOF                              |
```

No bytes may be appended after the payload. Metadata is a JSON object. The CRC field protects the payload only, as in the established BDS1 v1 files; it does not authenticate the header or metadata.

## 2. Fixed 44-byte header

All multibyte fields are little-endian.

| Offset | Size | Field | Definition |
|---:|---:|---|---|
| 0 | 4 | magic | ASCII `BDS1` |
| 4 | 2 | version | `1` |
| 6 | 2 | header_size | `44` |
| 8 | 4 | sample_rate | PCM rate presented to the encoder, Hz |
| 12 | 1 | bit_depth | Encoded PCM precision: 16 or 24 |
| 13 | 1 | channels | Channel count; supported by this implementation: 2 (stereo only) |
| 14 | 2 | osr | `32` = BDS4; `64` = BDS8 |
| 16 | 4 | reserved | Must be zero |
| 20 | 8 | frame_count | PCM frames per channel |
| 28 | 8 | payload_size | Exact payload byte count |
| 36 | 4 | payload_crc32 | CRC-32/ISO-HDLC of payload bytes only |
| 40 | 4 | metadata_size | UTF-8 JSON metadata byte count; 1–1,048,576 |

The exact file size must equal `44 + metadata_size + payload_size`. All products and sums must use checked arithmetic.

## 3. Profile mapping

The existing OSR field carries the profile without changing the header:

| Profile | Header OSR | PCM input support |
|---|---:|---|
| BDS4 | 32 | Ordinary PCM 44.1–96 kHz inclusive |
| BDS8 | 64 | Any non-zero PCM rate, subject to separately validated DSP/runtime limits |

The profiles overlap from 44.1 through 96 kHz; the user may choose either. BDS8 is required for ordinary PCM above 96 kHz and for all DSD/DSF-derived PCM. A BDS4 file with a sample rate outside 44.1–96 kHz is invalid.

The header sample_rate is the actual PCM rate entering the encoder. For ordinary PCM, preserve its native rate and bit depth. For DSD-derived PCM, record the native DSD source rate and conversion details in JSON metadata while writing the converted PCM rate to the header.

## 4. JSON metadata

Metadata remains a UTF-8 JSON object to preserve compatibility with existing BDS1 readers and tools. Do not replace it with typed BDSN records.

Recommended BDS-Next keys:

- `codec`: `"BDS"`
- `codec_version`: implementation version string
- `profile`: `"BDS4"` or `"BDS8"`
- `osr`: 32 or 64; must match header
- `symbol_mapping`: digits 0, 1, 2 map to symbols -1, 0, +1
- `packing`: `"5 ternary symbols per byte, big-endian radix-3 digits"`
- `symbol_order`: `"frame-channel-phase"`
- `padding_symbol`: 0
- `source`: original format, sample rate, bit depth, channels, and source kind
- `conversion`: DSD/DSF conversion ratio, filter, implementation version, and parameters when applicable
- `encoder`: implementation/build and profile details
- `latency`: interpolation group delay, whole-frame advance, and residual delay.
- `interpolator_filter`: reconstruction coefficient identity and parameters (`design`, `revision`, source cutoff, transition width, attenuation target, tap count, and group delay). A decoder must reproduce and validate this design; unknown revisions must not be silently interpreted as the current filter.
- `pre_roll` and `post_roll`: optional per-channel interpolation guard symbols for finite-file reconstruction. Each object contains `encoding: "radix3-5-trits-per-byte-hex"`, `symbols_per_channel`, and lowercase/uppercase hexadecimal `left` and `right` packed Radix-3 byte strings. New encoders write both fields with exactly one interpolator group-delay window per channel. Decoders prepend `pre_roll`, decode the contiguous payload, append `post_roll`, and then apply the reconstruction FIR delay. Legacy files without these fields remain readable with legacy edge handling; a file containing only one guard field or invalid guard symbols must be rejected.
- `encoder_diagnostics`: optional diagnostics, not required for playback.
- `tags`: optional title, artist, album, genre, date, track/disc information, comments, and lyrics.

Unknown JSON keys must be ignored by readers. Known profile/OSR identity fields must not contradict the fixed header. Readers may ignore diagnostic-only keys, but must honor a recognized interpolator filter descriptor and validate recognized pre/post-roll guard fields when decoding. Keep metadata at or below 1 MiB. Large artwork is not part of the legacy v1 binary payload; do not introduce a new binary metadata block or silently exceed the metadata limit.

## 5. Ternary payload packing

The payload stores five ternary symbols per byte using base 3:

| Symbol | Ternary digit |
|---:|---:|
| -1 | 0 |
| 0 | 1 |
| +1 | 2 |

For five consecutive digits `t0..t4`:

`byte = 81*t0 + 27*t1 + 9*t2 + 3*t3 + t4`

Valid byte values are 0–242. Values 243–255 are invalid.

Symbol order is frame-major, then channel-major, then oversampling-phase-major:

1. PCM frame index;
2. channel index in the declared channel order;
3. phase from 0 through OSR-1.

The required payload size is:

`ceil(frame_count × channels × OSR / 5)`

If the final byte contains fewer than five real symbols, all unused trailing digits must be the neutral symbol 0 (ternary digit 1). Padding symbols are not audio samples.

## 6. Integrity

CRC-32/ISO-HDLC (IEEE CRC-32, reflected polynomial `0xEDB88320`) covers the payload bytes only. The CRC is stored at header offset 36. Header and metadata are not covered by this legacy CRC field. Readers must still validate header geometry, reserved bytes, metadata JSON, payload length, ternary byte range, padding, and payload CRC.

## 7. Streaming implications

BDS1 v1 has one contiguous payload and no per-chunk headers or seek index. Encoder and decoder implementations may process the payload incrementally using bounded buffers and persistent DSP state, but the final file remains a single payload region. A seekable output is required to patch the final header and CRC after incremental writing. Random access to arbitrary encoded chunks is not part of this format.

## 8. Compatibility boundary

BDS4 files retain OSR32 and the established BDS1 v1 layout. BDS8 uses the same layout with OSR64 in the existing OSR field. Older decoders that hard-code OSR32 will need an OSR64-capable decoder for BDS8, but no new file container or extension is introduced.

This document specifies the container only. It does not certify modulator stability, reconstruction quality, losslessness, bit-perfect behavior, or real-time performance.
