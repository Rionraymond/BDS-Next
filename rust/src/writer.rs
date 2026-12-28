use crate::{crc32, metadata, Error, Profile, SourceKind};
use std::io::{Seek, SeekFrom, Write};

const HEADER_SIZE: usize = 160;
const MAX_METADATA: usize = 16 * 1024 * 1024;
const MAX_INDEX_ENTRIES: usize = 1_000_000;

#[derive(Debug, Clone)]
pub struct MetadataInput {
    pub id: u16,
    pub flags: u16,
    pub value_type: u8,
    pub value: Vec<u8>,
}

#[derive(Debug, Clone)]
pub struct WriterConfig {
    pub profile: Profile,
    pub source_kind: SourceKind,
    pub pcm_encoding: u8,
    pub channel_count: u8,
    pub source_bit_depth: u16,
    pub encoded_bit_depth: u16,
    pub source_rate: u64,
    pub encoded_pcm_rate: u64,
    pub total_frames: u64,
    pub channel_mask: u64,
    pub stream_id: [u8; 16],
    pub include_index: bool,
}

#[derive(Debug, Clone, Copy)]
struct PendingIndexEntry {
    sequence: u64,
    first_frame: u64,
    offset: u64,
    frame_count: u32,
}

/// Incremental writer for a seekable destination. Output is finalized only
/// after finalize() successfully patches the fixed header.
pub struct BdsnWriter<W: Write + Seek> {
    sink: W,
    config: WriterConfig,
    metadata_bytes: Vec<u8>,
    entries: Vec<PendingIndexEntry>,
    frames_written: u64,
    data_offset: u64,
}

impl<W: Write + Seek> BdsnWriter<W> {
    pub fn new(mut sink: W, config: WriterConfig, records: &[MetadataInput]) -> Result<Self, Error> {
        validate_config(&config)?;
        let metadata_bytes = encode_metadata(records)?;
        sink.seek(SeekFrom::Start(0)).map_err(|_| Error::Io("seek output"))?;
        sink.write_all(&[0u8; HEADER_SIZE]).map_err(|_| Error::Io("write placeholder header"))?;
        sink.write_all(&metadata_bytes).map_err(|_| Error::Io("write metadata"))?;
        let data_offset = (HEADER_SIZE as u64).checked_add(metadata_bytes.len() as u64)
            .ok_or(Error::Overflow("writer data offset"))?;
        Ok(Self { sink, config, metadata_bytes, entries: Vec::new(), frames_written: 0, data_offset })
    }

    pub fn write_chunk(&mut self, frame_count: u32, payload: &[u8]) -> Result<(), Error> {
        if frame_count == 0 || frame_count > 65_536 { return Err(Error::Invalid("writer chunk frame_count limit")); }
        if self.entries.len() >= MAX_INDEX_ENTRIES { return Err(Error::Invalid("writer chunk/index entry safety limit")); }
        let symbols = (frame_count as u64).checked_mul(self.config.channel_count as u64)
            .and_then(|v| v.checked_mul(self.config.profile.osr()))
            .ok_or(Error::Overflow("writer symbol count"))?;
        let expected_len = symbols.checked_add(4).ok_or(Error::Overflow("writer payload rounding"))? / 5;
        if payload.len() as u64 != expected_len || payload.len() > 16 * 1024 * 1024 {
            return Err(Error::Invalid("writer payload length"));
        }
        validate_payload(payload, symbols)?;
        let next_frames = self.frames_written.checked_add(frame_count as u64)
            .ok_or(Error::Overflow("writer frame total"))?;
        if next_frames > self.config.total_frames { return Err(Error::Invalid("writer exceeds declared total_frames")); }

        let offset = self.sink.stream_position().map_err(|_| Error::Io("query output position"))?;
        let sequence = self.entries.len() as u64;
        let mut header = [0u8; 48];
        header[0..4].copy_from_slice(b"BDCH");
        put_u16(&mut header, 4, 48);
        put_u64(&mut header, 8, sequence);
        put_u64(&mut header, 16, self.frames_written);
        put_u32(&mut header, 24, frame_count);
        put_u64(&mut header, 32, payload.len() as u64);
        put_u32(&mut header, 40, crc32(payload));
        let checksum = crc32(&header);
        put_u32(&mut header, 44, checksum);
        self.sink.write_all(&header).map_err(|_| Error::Io("write chunk header"))?;
        self.sink.write_all(payload).map_err(|_| Error::Io("write chunk payload"))?;
        self.entries.push(PendingIndexEntry { sequence, first_frame: self.frames_written, offset, frame_count });
        self.frames_written = next_frames;
        Ok(())
    }

    pub fn finalize(mut self) -> Result<W, Error> {
        if self.frames_written != self.config.total_frames || self.entries.is_empty() {
            return Err(Error::Invalid("writer frame/chunk totals do not match configuration"));
        }
        let index_offset = if self.config.include_index { self.write_index()? } else { 0 };
        let file_size = self.sink.stream_position().map_err(|_| Error::Io("query final output position"))?;
        let mut header = [0u8; HEADER_SIZE];
        header[0..4].copy_from_slice(b"BDSN");
        put_u16(&mut header, 4, 1);
        put_u16(&mut header, 6, 0);
        put_u32(&mut header, 8, HEADER_SIZE as u32);
        put_u32(&mut header, 12, if index_offset != 0 { 1 } else { 0 });
        header[16] = match self.config.profile { Profile::Bds4 => 4, Profile::Bds8 => 8 };
        header[17] = match self.config.source_kind { SourceKind::Pcm => 1, SourceKind::DsdDerivedPcm => 2 };
        header[18] = self.config.pcm_encoding;
        header[19] = self.config.channel_count;
        put_u16(&mut header, 20, self.config.source_bit_depth);
        put_u16(&mut header, 22, self.config.encoded_bit_depth);
        put_u64(&mut header, 28, self.config.source_rate);
        put_u64(&mut header, 36, self.config.encoded_pcm_rate);
        put_u64(&mut header, 44, self.config.total_frames);
        put_u64(&mut header, 52, self.metadata_bytes.len() as u64);
        put_u64(&mut header, 60, self.entries.len() as u64);
        put_u64(&mut header, 68, index_offset);
        put_u64(&mut header, 76, self.data_offset);
        put_u64(&mut header, 84, file_size);
        put_u64(&mut header, 92, self.config.channel_mask);
        put_u32(&mut header, 100, crc32(&self.metadata_bytes));
        header[108..124].copy_from_slice(&self.config.stream_id);
        let checksum = crc32(&header);
        put_u32(&mut header, 104, checksum);
        self.sink.seek(SeekFrom::Start(0)).map_err(|_| Error::Io("seek header for finalization"))?;
        self.sink.write_all(&header).map_err(|_| Error::Io("patch finalized header"))?;
        self.sink.seek(SeekFrom::Start(file_size)).map_err(|_| Error::Io("restore end position"))?;
        self.sink.flush().map_err(|_| Error::Io("flush finalized output"))?;
        Ok(self.sink)
    }

    fn write_index(&mut self) -> Result<u64, Error> {
        let offset = self.sink.stream_position().map_err(|_| Error::Io("query index offset"))?;
        let entries_len = self.entries.len().checked_mul(32).ok_or(Error::Overflow("index entries length"))?;
        let mut bytes = Vec::with_capacity(entries_len);
        for entry in &self.entries {
            let start = bytes.len();
            bytes.resize(start + 32, 0);
            put_u64(&mut bytes, start, entry.sequence);
            put_u64(&mut bytes, start + 8, entry.first_frame);
            put_u64(&mut bytes, start + 16, entry.offset);
            put_u32(&mut bytes, start + 24, entry.frame_count);
        }
        let mut header = [0u8; 32];
        header[0..4].copy_from_slice(b"BDIX");
        put_u16(&mut header, 4, 1);
        put_u16(&mut header, 6, 32);
        put_u64(&mut header, 8, self.entries.len() as u64);
        put_u64(&mut header, 16, 32 + entries_len as u64);
        put_u32(&mut header, 24, crc32(&bytes));
        let checksum = crc32(&header);
        put_u32(&mut header, 28, checksum);
        self.sink.write_all(&header).map_err(|_| Error::Io("write index header"))?;
        self.sink.write_all(&bytes).map_err(|_| Error::Io("write index entries"))?;
        Ok(offset)
    }
}

fn validate_config(c: &WriterConfig) -> Result<(), Error> {
    if !(1..=8).contains(&c.channel_count) || c.source_rate == 0 || c.encoded_pcm_rate == 0 || c.total_frames == 0 {
        return Err(Error::Invalid("writer channel/rate/frame configuration"));
    }
    if !matches!(c.pcm_encoding, 1 | 2) { return Err(Error::Unsupported("writer PCM encoding")); }
    if c.source_kind == SourceKind::DsdDerivedPcm {
        if c.source_bit_depth != 0 || c.profile != Profile::Bds8 { return Err(Error::Invalid("writer DSD source configuration")); }
    } else {
        if c.source_bit_depth == 0 {
            return Err(Error::Invalid("writer PCM source bit depth"));
        }
        if c.profile == Profile::Bds4 && !(44_100..=96_000).contains(&c.encoded_pcm_rate) {
            return Err(Error::Invalid("writer BDS4 PCM rate must be 44.1–96 kHz"));
        }
    }
    Ok(())
}

fn encode_metadata(records: &[MetadataInput]) -> Result<Vec<u8>, Error> {
    let mut bytes = Vec::new();
    for record in records {
        if record.flags & !1 != 0 || !(1..=5).contains(&record.value_type) {
            return Err(Error::Invalid("writer metadata flags/type"));
        }
        let padded = record.value.len().checked_add(7).ok_or(Error::Overflow("metadata padding"))? & !7;
        let total = 16usize.checked_add(padded).ok_or(Error::Overflow("metadata record size"))?;
        let new_len = bytes.len().checked_add(total).ok_or(Error::Overflow("metadata area size"))?;
        if new_len > MAX_METADATA { return Err(Error::Invalid("writer metadata size limit")); }
        let start = bytes.len();
        bytes.resize(new_len, 0);
        put_u16(&mut bytes, start, record.id);
        put_u16(&mut bytes, start + 2, record.flags);
        bytes[start + 4] = record.value_type;
        put_u64(&mut bytes, start + 8, record.value.len() as u64);
        bytes[start + 16..start + 16 + record.value.len()].copy_from_slice(&record.value);
    }
    metadata::parse_records(&bytes)?;
    Ok(bytes)
}

fn validate_payload(payload: &[u8], symbols: u64) -> Result<(), Error> {
    if payload.iter().any(|&b| b > 242) { return Err(Error::Invalid("writer ternary byte range")); }
    let used = (symbols % 5) as usize;
    if used != 0 {
        let mut value = *payload.last().ok_or(Error::Invalid("writer empty payload"))? as u16;
        let mut trits = [0u8; 5];
        for i in (0..5).rev() { trits[i] = (value % 3) as u8; value /= 3; }
        if trits[used..].iter().any(|&t| t != 1) { return Err(Error::Invalid("writer non-neutral trailing padding")); }
    }
    Ok(())
}

fn put_u16(b: &mut [u8], o: usize, v: u16) { b[o..o + 2].copy_from_slice(&v.to_le_bytes()); }
fn put_u32(b: &mut [u8], o: usize, v: u32) { b[o..o + 4].copy_from_slice(&v.to_le_bytes()); }
fn put_u64(b: &mut [u8], o: usize, v: u64) { b[o..o + 8].copy_from_slice(&v.to_le_bytes()); }
