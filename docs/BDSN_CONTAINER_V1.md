# BDS-Next Binary Container Specification

**Document:** BDSN Container v1  
**Status:** frozen format specification for implementation  
**Container identity:** `BDSN`  
**Version:** major 1, minor 0  
**Byte order:** little-endian for all multibyte numeric fields  
**Integrity algorithm:** CRC-32/ISO-HDLC (IEEE CRC-32; reflected polynomial `0xEDB88320`, initial value `0xFFFFFFFF`, final XOR `0xFFFFFFFF`)

This document defines the on-disk container. It does not certify any encoder, decoder, resampler, or audio-quality claim. DSP profiles remain independently subject to validation.

## 1. Design rules

- BDSN is distinct from legacy `BDS1`. A reader must dispatch by the four-byte magic and must never reinterpret one format as the other.
- Version 1.0 uses a fixed 160-byte file header, a bounded metadata area, independently checksummed audio chunks, and an optional seek index.
- The file is finalized by patching its header after all chunks and the optional index have been written. A writer targeting a non-seekable destination must spool to a seekable temporary file/object before publishing the completed file.
- Audio payloads are chunked. Implementations must not require the entire decoded PCM or encoded symbol stream to be resident in memory.
- Unknown optional metadata records are skipped. Unknown mandatory records make the file unsupported. Unknown header flags, chunk flags, or non-zero reserved fields are invalid in v1.
- All offsets and lengths are byte counts from the beginning of the file unless explicitly stated otherwise.

## 2. File layout

A finalized v1 file has this layout:

```text
+------------------------------+
| File header (160 bytes)      |
+------------------------------+
| Metadata records             |  metadata_bytes bytes
| (each record padded to 8 B)  |
+------------------------------+  data_offset
| Audio chunk 0                |
+------------------------------+
| Audio chunk 1                |
+------------------------------+
| ...                          |
+------------------------------+
| Audio chunk N-1              |
+------------------------------+
| Optional seek index (BDIX)   |  index_offset, if present
+------------------------------+
| End of file                  |  file_size
```

The metadata area begins immediately after the fixed header. Its length is a multiple of 8. Therefore `data_offset = 160 + metadata_bytes`. Chunks are contiguous, in sequence order. If an index is present, it immediately follows the final chunk and ends at EOF. There is no implicit trailing padding.

## 3. Fixed file header (160 bytes)

All offsets below are decimal byte offsets from the start of the file.

| Offset | Size | Field | Definition |
|---:|---:|---|---|
| 0 | 4 | magic | ASCII `BDSN` |
| 4 | 2 | major_version | `1` |
| 6 | 2 | minor_version | `0` |
| 8 | 4 | header_size | `160` for v1 |
| 12 | 4 | header_flags | Bit 0: seek index present. All other bits zero. |
| 16 | 1 | profile | `4` = BDS4/OSR32; `8` = BDS8/OSR64 |
| 17 | 1 | source_kind | `1` PCM; `2` DSD/DSF-derived PCM |
| 18 | 1 | pcm_encoding | `1` signed integer PCM; `2` IEEE float PCM |
| 19 | 1 | channel_count | 1–8 in v1 |
| 20 | 2 | source_bit_depth | Original PCM depth; zero for DSD source |
| 22 | 2 | encoded_bit_depth | PCM precision presented to the BDS encoder |
| 24 | 4 | reserved_0 | Must be zero |
| 28 | 8 | source_rate | Original PCM sample rate, or native DSD bit clock, in Hz |
| 36 | 8 | encoded_pcm_rate | PCM sample rate presented to the BDS modulator, in frames/s |
| 44 | 8 | total_frames | Total encoded PCM frames across all channels |
| 52 | 8 | metadata_bytes | Exact byte length of metadata area, including record padding |
| 60 | 8 | chunk_count | Number of audio chunks |
| 68 | 8 | index_offset | Absolute byte offset of BDIX; zero when absent |
| 76 | 8 | data_offset | Must equal `160 + metadata_bytes` |
| 84 | 8 | file_size | Exact finalized file length in bytes |
| 92 | 8 | channel_mask | Speaker-position bit mask; zero means unspecified/discrete order |
| 100 | 4 | metadata_crc32 | CRC-32 of exactly the metadata area |
| 104 | 4 | header_crc32 | CRC-32 of all 160 header bytes with this field zeroed |
| 108 | 16 | stream_id | Opaque 16-byte stream identifier; all-zero is permitted |
| 124 | 36 | reserved_1 | Must be all zero |

### 3.1 Header validation

A parser must reject:
- wrong magic, unsupported major version, header size other than 160, or unsupported minor version;
- any non-zero reserved byte or unknown flag bit;
- channel count outside 1–8;
- zero source rate, encoded PCM rate, total frames, or chunk count;
- metadata length above 16 MiB;
- a data offset inconsistent with the header and metadata length;
- file size inconsistent with the actual file length;
- an index flag/offset mismatch;
- integer overflow in any offset, length, rate, or symbol-count calculation;
- header or metadata CRC mismatch.

Minor version 0 readers may ignore a later minor version only if all v1 structural rules remain unchanged and no unknown mandatory feature is signaled. Otherwise they must reject it.

### 3.2 Rates, precision, and profile consistency

Rates are unsigned 64-bit integers in Hz. There is no format-level 192 kHz ceiling. Practical encoder, DSP, decoder, and browser limits are implementation limits and must be reported separately.

For ordinary PCM:
- source_kind is 1;
- source_rate records the original PCM rate;
- encoded_pcm_rate records the actual rate entering the modulator;
- source_bit_depth records the source precision;
- encoded_bit_depth records the precision entering the modulator;
- profile 4 (BDS4/OSR32) is valid only from 44,100 through 96,000 Hz, inclusive;
- profile 8 (BDS8/OSR64) is valid at any non-zero PCM rate, including rates at or below 96,000 Hz. The two profiles intentionally overlap from 44.1 through 96 kHz; profile choice is not inferred solely from the sample rate.

For DSD/DSF-derived PCM:
- source_kind is 2 and source_bit_depth is zero;
- source_rate is the native DSD bit clock;
- encoded_pcm_rate is the actual converted PCM rate;
- profile must be 8;
- metadata must identify the DSD family/rate and conversion provenance.

BDS4 means OSR 32; BDS8 means OSR 64. Symbol rate per channel is derived as `encoded_pcm_rate × OSR`, using checked 128-bit or equivalent overflow-safe arithmetic. It is not stored as a separate authoritative field.

The DSD conversion targets are DSD64→192 kHz, DSD128→384 kHz, DSD256→768 kHz, and DSD512→1.536 MHz. The nominal rational rate ratio is 10/147. The container records the result and method; it does not define or certify filter coefficients.

## 4. Metadata record encoding

Metadata is a sequence of records. Each record begins with a 16-byte header:

| Offset | Size | Field |
|---:|---:|---|
| 0 | 2 | record_id |
| 2 | 2 | record_flags |
| 4 | 1 | value_type |
| 5 | 1 | reserved; zero |
| 6 | 2 | reserved; zero |
| 8 | 8 | value_length in bytes |

The value immediately follows. The complete record is padded with zero bytes to the next 8-byte boundary. Padding is included in `metadata_bytes` and in the metadata CRC. The value length excludes header and padding.

Record flags:
- bit 0: mandatory-to-understand. Unknown record IDs with this bit set require rejection.
- bits 1–15: reserved and zero in v1.

Value types:
- `1` UTF-8 text (must be valid UTF-8; no implicit NUL terminator);
- `2` unsigned integer, exactly 8 bytes, little-endian;
- `3` signed integer, exactly 8 bytes, little-endian two's complement;
- `4` binary blob;
- `5` UTF-8 JSON object (only for structured small metadata; not for artwork/audio payloads).

Unknown optional records are skipped using value_length and 8-byte padding. Parsers must validate bounds before reading or allocating. Duplicate singleton records are invalid; repeatable records are identified below.

### 4.1 v1 record registry

| ID | Name | Type | Cardinality | Meaning |
|---:|---|---:|---|---|
| 1 | title | 1 | 0–1 | Track title |
| 2 | artist | 1 | 0–1 | Track artist |
| 3 | album | 1 | 0–1 | Album |
| 4 | album_artist | 1 | 0–1 | Album artist |
| 5 | genre | 1 | 0–many | Genre; repeatable |
| 6 | date | 1 | 0–1 | Release/recording date as text |
| 7 | track_number | 2 | 0–1 | Track number |
| 8 | track_total | 2 | 0–1 | Total tracks |
| 9 | disc_number | 2 | 0–1 | Disc number |
| 10 | disc_total | 2 | 0–1 | Total discs |
| 11 | comment | 1 | 0–many | Free-form comment |
| 12 | source_provenance | 5 | 0–1 | Source and acquisition provenance |
| 13 | encoder_info | 5 | exactly 1 | Encoder name, version, build, and profile details |
| 14 | conversion_info | 5 | 0–1 | Conversion/resampler method, version, ratio, and parameters |
| 15 | source_format | 1 | exactly 1 | E.g. WAV, FLAC, ALAC, DSF |
| 16 | channel_layout | 5 | 0–1 | Ordered channel labels and optional mask explanation |
| 17 | artwork | 4 | 0–many | Embedded image resource |
| 18 | lyrics_plain | 1 | 0–1 | Plain-text lyrics |
| 19 | lyrics_timed | 4 | 0–many | Timed lyrics in the BDLR structure below |
| 20 | technical_notes | 5 | 0–many | Optional implementation/test notes |

A v1 writer must not emit duplicate singleton records. UTF-8 text must not contain an implicit terminator. Text normalization is not performed by the container.

### 4.2 Artwork value

Artwork is a binary value with this 16-byte prefix, followed by exactly `data_length` bytes:

| Offset | Size | Field |
|---:|---:|---|
| 0 | 2 | artwork_version = 1 |
| 2 | 2 | mime_length |
| 4 | 4 | width_px |
| 8 | 4 | height_px |
| 12 | 4 | data_length |

The UTF-8 MIME string follows the prefix, then the raw image bytes. The record value length must equal `16 + mime_length + data_length`. Dimensions must be non-zero and at most 16,384 each. MIME must identify the actual encoded image format. A v1 reader must support skipping artwork it cannot decode. Maximum individual artwork data length is 32 MiB; total metadata area remains subject to the 16 MiB header limit, so a larger artwork requires a future container revision or a separately defined resource area. Consequently, v1 artwork data is limited by the 16 MiB metadata-area ceiling.

### 4.3 Timed lyrics value (BDLR)

Timed lyrics use a compact binary value:
- 4-byte magic `BDLR`;
- 2-byte version = 1;
- 2-byte flags = 0;
- 4-byte cue_count;
- then cue records in ascending timestamp order.

Each cue record is: timestamp_ms (u64), text_length (u32), UTF-8 text bytes, then zero padding to a 4-byte boundary. Timestamps are relative to the beginning of the track. Empty cue text is allowed for explicit timing gaps. The complete value must fit within the metadata limit. A reader must reject out-of-order timestamps, invalid UTF-8, non-zero padding, and truncated records.

## 5. Audio chunk structure

Each chunk has a 48-byte header followed immediately by its payload. Chunks are contiguous and ordered by sequence number.

| Offset | Size | Field | Definition |
|---:|---:|---|---|
| 0 | 4 | magic | ASCII `BDCH` |
| 4 | 2 | header_size | `48` |
| 6 | 2 | chunk_flags | Zero in v1 |
| 8 | 8 | sequence | Zero-based chunk number |
| 16 | 8 | first_frame | First PCM frame represented by this chunk |
| 24 | 4 | frame_count | Number of PCM frames represented; non-zero |
| 28 | 4 | reserved | Zero |
| 32 | 8 | payload_length | Exact payload byte length |
| 40 | 4 | payload_crc32 | CRC-32 of payload bytes only |
| 44 | 4 | chunk_header_crc32 | CRC-32 of 48-byte header with this field zeroed |

A chunk must contain complete PCM-frame groups. `first_frame` of chunk 0 is zero. Every following chunk begins exactly where the previous chunk ends. The sum of all frame_count values must equal total_frames. The sum of chunk payload lengths and headers must land exactly at index_offset when an index exists, or at file_size when no index exists.

### 5.1 Ternary symbol payload

The v1 payload stores ternary symbols in base-3 groups of five symbols per byte.

Symbol values:
- -1 maps to trit 0;
- 0 maps to trit 1;
- +1 maps to trit 2.

For five consecutive trits `t0..t4`, the byte value is:

`value = 81*t0 + 27*t1 + 9*t2 + 3*t3 + t4`

Valid payload byte values are 0 through 242. Values 243 through 255 are invalid.

Symbol order is frame-major, then channel-major, then phase-major:
1. PCM frame index within the chunk;
2. channel index in the declared channel order;
3. oversampling phase from 0 through OSR-1.

Thus each PCM frame contributes `channel_count × OSR` symbols. Payload length is exactly:

`ceil(frame_count × channel_count × OSR / 5)`

All products and additions must be checked before use.

If the final group contains fewer than five real symbols, unused trailing trits are set to neutral symbol 0 (encoded trit 1). Padding trits are not part of the audio stream. A decoder must ignore them and must not expose them as additional samples. Because each chunk is packed independently, no symbol group crosses a chunk boundary.

The v1 format defines the symbol representation and ordering, not the modulator coefficients or decoder reconstruction filter. Those are profile-specific DSP specifications.

### 5.2 Chunk sizing and limits

- Maximum `frame_count` per chunk: 65,536.
- Maximum `payload_length` per chunk: 16 MiB.
- Writers should normally target bounded chunks (for example 4,096–16,384 frames) and tune based on measured memory and latency.
- A writer must split a chunk before either limit is exceeded.
- A parser must validate the exact expected payload length from frame_count, channel_count, and OSR before allocating or reading payload data.

## 6. Optional seek index (BDIX)

When header flag bit 0 is set, an index follows the final audio chunk and ends at EOF. Otherwise index_offset must be zero and the index flag must be clear.

The index begins with a 32-byte header:

| Offset | Size | Field |
|---:|---:|---|
| 0 | 4 | magic = ASCII `BDIX` |
| 4 | 2 | version = 1 |
| 6 | 2 | entry_size = 32 |
| 8 | 8 | entry_count |
| 16 | 8 | index_length = 32 + entry_count × 32 |
| 24 | 4 | entries_crc32 |
| 28 | 4 | index_header_crc32; this field zeroed for calculation |

Each 32-byte entry:

| Offset | Size | Field |
|---:|---:|---|
| 0 | 8 | sequence |
| 8 | 8 | first_frame |
| 16 | 8 | absolute_chunk_offset |
| 24 | 4 | frame_count |
| 28 | 4 | reserved = 0 |

There must be exactly one entry for every audio chunk, in sequence order. Entries must match the corresponding chunk headers and offsets. `entries_crc32` covers the concatenated entry bytes only. The index header CRC covers all 32 header bytes with its CRC field zeroed. Index length must equal `32 + entry_count × 32`, and the index must end exactly at file_size.

A reader may ignore the index and scan chunks sequentially. A reader using the index must validate the index CRCs and cross-check entries against chunk headers before trusting offsets. Invalid indexes make indexed seeking unavailable; they do not automatically invalidate otherwise sequentially readable audio if the audio chunk stream itself is valid.

## 7. Integrity, truncation, and safe parsing

- CRC-32 uses the exact algorithm stated at the top of this document.
- Header CRC covers all 160 header bytes with bytes 104–107 treated as zero.
- Metadata CRC covers exactly metadata_bytes bytes beginning at offset 160, including record padding.
- Chunk header CRC covers all 48 header bytes with bytes 44–47 treated as zero.
- Chunk payload CRC covers exactly payload_length bytes.
- Index entry CRC covers exactly entry_count × 32 bytes; index header CRC covers its 32-byte header with bytes 28–31 zeroed.
- CRC is for accidental-corruption detection, not authenticity or audio fidelity.
- Parsers must use checked arithmetic for every length, offset, frame, symbol, and allocation calculation; reject integer overflow, out-of-file ranges, overlaps, gaps where contiguity is required, and unreasonable allocations.
- Validate all structural lengths before allocating. Stream payload CRC calculation in bounded buffers.
- A truncated file is invalid as a finalized BDSN file. A recovery tool may salvage complete preceding chunks, but salvaged output must be marked as recovered and must not be presented as a valid finalized original.
- A reader must not trust metadata strings, JSON, MIME declarations, dimensions, or offsets as safe without validation.

## 8. Writer finalization and streaming

A writer may encode and append chunks incrementally while maintaining running frame/chunk totals. At finalization it:
1. finishes the last complete chunk;
2. writes the optional BDIX index, if requested;
3. computes final metadata/index/header integrity values;
4. patches the fixed header with final totals, offsets, file size, flags, and CRC;
5. flushes and closes the output.

For browser environments, implementations should use a seekable temporary sink such as an origin-private temporary file where available, or a bounded chunk spool followed by final assembly. They must not silently claim streaming-to-download if the chosen browser API requires the entire output Blob in memory.

## 9. Versioning and compatibility

- The four-byte magic and major version are the primary dispatch keys.
- BDSN major version 1 is not BDS1 and is not BDS2.
- Minor versions may add optional metadata record IDs and explicitly optional capabilities without changing existing field meanings or chunk encoding.
- Any change to fixed-header layout, payload trit mapping/order, chunk framing, checksum coverage, or interpretation of existing fields requires a new major version.
- Unknown optional metadata records may be skipped; unknown mandatory records require rejection.
- Legacy BDS1 readers must remain unchanged. A BDSN reader must not fall back to BDS1 parsing after a BDSN parse error.

## 10. Conformance checklist

A v1 implementation is not conformant until tests cover:
- exact header offsets, little-endian encoding, and CRC vectors;
- metadata parsing, UTF-8 validation, duplicate rules, unknown optional/mandatory records, and padding;
- artwork and BDLR bounds and malformed inputs;
- chunk sequence/frame continuity, expected payload lengths, trit byte range, and neutral padding;
- index length/CRC/entry cross-checks and no-index files;
- truncation, overflow, oversized lengths, and adversarial offsets;
- chunked versus single-stream symbol equivalence for each profile;
- ordinary PCM profile selection and all DSD target metadata mappings;
- interoperability fixtures independently produced and consumed by at least two implementations.

Passing container tests does not establish encoder stability, decoder fidelity, or bit-perfect playback.
