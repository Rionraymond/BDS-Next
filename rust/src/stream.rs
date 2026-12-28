use crate::{crc32, Error, Header};
use std::io::{Read, Seek, SeekFrom};

const FILE_HEADER_SIZE: usize = 160;
const CHUNK_HEADER_SIZE: usize = 48;
const MAX_CHUNK_PAYLOAD: usize = 16 * 1024 * 1024;
const MAX_STREAM_CHUNKS: u64 = 1_000_000;

/// Sequential BDSN reader. Audio payload is read into caller-owned memory,
/// so memory use is bounded by the caller's buffer and the metadata limit.
pub struct BdsnStreamReader<R: Read + Seek> {
    input: R,
    pub header: Header,
    metadata: Vec<u8>,
    file_size: u64,
    next_sequence: u64,
    next_frame: u64,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct StreamChunk {
    pub sequence: u64,
    pub first_frame: u64,
    pub frame_count: u32,
    pub payload_length: usize,
    pub file_offset: u64,
}

impl<R: Read + Seek> BdsnStreamReader<R> {
    pub fn new(mut input: R) -> Result<Self, Error> {
        let file_size = input.seek(SeekFrom::End(0)).map_err(|_| Error::Io("measure input"))?;
        if file_size < FILE_HEADER_SIZE as u64 { return Err(Error::Truncated("BDSN file header")); }
        input.seek(SeekFrom::Start(0)).map_err(|_| Error::Io("rewind input"))?;
        let mut prefix = vec![0u8; FILE_HEADER_SIZE];
        input.read_exact(&mut prefix).map_err(|_| Error::Truncated("BDSN file header"))?;
        let metadata_len = u64::from_le_bytes(prefix[52..60].try_into().unwrap());
        if metadata_len > 16 * 1024 * 1024 { return Err(Error::Invalid("metadata size limit")); }
        let metadata_len = usize::try_from(metadata_len).map_err(|_| Error::Overflow("metadata length"))?;
        let full_len = FILE_HEADER_SIZE.checked_add(metadata_len).ok_or(Error::Overflow("header metadata allocation"))?;
        prefix.resize(full_len, 0);
        input.read_exact(&mut prefix[FILE_HEADER_SIZE..]).map_err(|_| Error::Truncated("metadata area"))?;
        let header = Header::parse_with_file_size(&prefix, file_size)?;
        crate::metadata::parse_records(&prefix[FILE_HEADER_SIZE..])?;
        let metadata = prefix.split_off(FILE_HEADER_SIZE);
        if header.chunk_count > MAX_STREAM_CHUNKS { return Err(Error::Invalid("stream reader chunk-count safety limit")); }
        input.seek(SeekFrom::Start(header.data_offset)).map_err(|_| Error::Io("seek audio data"))?;
        Ok(Self { input, header, metadata, file_size, next_sequence: 0, next_frame: 0 })
    }

    pub fn metadata_bytes(&self) -> &[u8] { &self.metadata }

    /// Reads and validates one chunk into caller-owned memory.
    pub fn read_next_chunk(&mut self, payload_buffer: &mut [u8]) -> Result<Option<StreamChunk>, Error> {
        if self.next_sequence == self.header.chunk_count { return Ok(None); }
        let offset = self.input.stream_position().map_err(|_| Error::Io("query chunk position"))?;
        let mut h = [0u8; CHUNK_HEADER_SIZE];
        self.input.read_exact(&mut h).map_err(|_| Error::Truncated("audio chunk header"))?;
        if &h[0..4] != b"BDCH" || u16le(&h, 4) != 48 || u16le(&h, 6) != 0 || u32le(&h, 28) != 0 {
            return Err(Error::Invalid("audio chunk header fields"));
        }
        let sequence = u64le(&h, 8);
        let first_frame = u64le(&h, 16);
        let frame_count = u32le(&h, 24);
        let payload_length = u64le(&h, 32);
        if sequence != self.next_sequence || first_frame != self.next_frame || frame_count == 0 || frame_count > 65_536 {
            return Err(Error::Invalid("audio chunk sequence/frame continuity"));
        }
        let symbols = (frame_count as u64).checked_mul(self.header.channel_count as u64)
            .and_then(|n| n.checked_mul(self.header.osr())).ok_or(Error::Overflow("stream symbol count"))?;
        let expected = symbols.checked_add(4).ok_or(Error::Overflow("stream payload rounding"))? / 5;
        if payload_length != expected || payload_length > MAX_CHUNK_PAYLOAD as u64 {
            return Err(Error::Invalid("stream payload length"));
        }
        let mut header_for_crc = h;
        header_for_crc[44..48].fill(0);
        if crc32::checksum(&header_for_crc) != u32le(&h, 44) { return Err(Error::Checksum("chunk header")); }
        let payload_len = usize::try_from(payload_length).map_err(|_| Error::Overflow("stream payload usize"))?;
        if payload_buffer.len() < payload_len {
            self.input.seek(SeekFrom::Start(offset)).map_err(|_| Error::Io("rewind undersized chunk read"))?;
            return Err(Error::Invalid("caller payload buffer too small"));
        }
        let payload = &mut payload_buffer[..payload_len];
        self.input.read_exact(payload).map_err(|_| Error::Truncated("audio chunk payload"))?;
        if crc32::checksum(payload) != u32le(&h, 40) { return Err(Error::Checksum("audio chunk payload")); }
        if payload.iter().any(|&b| b > 242) { return Err(Error::Invalid("ternary payload byte range")); }
        let used = (symbols % 5) as usize;
        if used != 0 {
            let mut value = payload[payload_len - 1] as u16;
            let mut trits = [0u8; 5];
            for i in (0..5).rev() { trits[i] = (value % 3) as u8; value /= 3; }
            if trits[used..].iter().any(|&t| t != 1) { return Err(Error::Invalid("non-neutral trailing symbol padding")); }
        }
        self.next_frame = self.next_frame.checked_add(frame_count as u64).ok_or(Error::Overflow("stream frame total"))?;
        self.next_sequence += 1;
        Ok(Some(StreamChunk { sequence, first_frame, frame_count, payload_length: payload_len, file_offset: offset }))
    }

    /// Completes sequential validation. BDIX is structurally checked but its
    /// entries and CRC are not loaded; random-access seeking is not exposed.
    pub fn finish(mut self) -> Result<R, Error> {
        if self.next_sequence != self.header.chunk_count || self.next_frame != self.header.total_frames {
            return Err(Error::Invalid("stream ended before declared chunk/frame totals"));
        }
        let position = self.input.stream_position().map_err(|_| Error::Io("query stream end"))?;
        if self.header.index_offset == 0 {
            if position != self.file_size { return Err(Error::Invalid("unexpected bytes after final audio chunk")); }
        } else {
            if position != self.header.index_offset { return Err(Error::Invalid("index offset does not follow final chunk")); }
            let mut h = [0u8; 32];
            self.input.read_exact(&mut h).map_err(|_| Error::Truncated("BDIX header"))?;
            if &h[0..4] != b"BDIX" || u16le(&h, 4) != 1 || u16le(&h, 6) != 32 {
                return Err(Error::Invalid("BDIX header"));
            }
            let count = u64le(&h, 8);
            let length = u64le(&h, 16);
            let expected = 32u64.checked_add(count.checked_mul(32).ok_or(Error::Overflow("BDIX entries"))?)
                .ok_or(Error::Overflow("BDIX length"))?;
            if count != self.header.chunk_count || length != expected || position.checked_add(length) != Some(self.file_size) {
                return Err(Error::Invalid("BDIX count/length"));
            }
            self.input.seek(SeekFrom::Start(self.file_size)).map_err(|_| Error::Io("skip BDIX index"))?;
        }
        Ok(self.input)
    }
}

fn u16le(b: &[u8], o: usize) -> u16 { u16::from_le_bytes([b[o], b[o + 1]]) }
fn u32le(b: &[u8], o: usize) -> u32 { u32::from_le_bytes(b[o..o + 4].try_into().unwrap()) }
fn u64le(b: &[u8], o: usize) -> u64 { u64::from_le_bytes(b[o..o + 8].try_into().unwrap()) }
