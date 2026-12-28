use crate::{crc32, Error};

#[derive(Debug, Clone, Copy)]
pub struct Chunk<'a> {
    pub sequence: u64,
    pub first_frame: u64,
    pub frame_count: u32,
    pub payload: &'a [u8],
    pub file_offset: u64,
    pub total_size: usize,
}

impl<'a> Chunk<'a> {
    pub(crate) fn parse(
        file: &'a [u8], offset: usize, expected_sequence: u64,
        expected_first_frame: u64, channels: u8, osr: u64,
    ) -> Result<Self, Error> {
        let end_header = offset.checked_add(48).ok_or(Error::Overflow("chunk header offset"))?;
        if end_header > file.len() { return Err(Error::Truncated("audio chunk header")); }
        let h = &file[offset..end_header];
        if &h[0..4] != b"BDCH" || u16le(h, 4) != 48 { return Err(Error::Invalid("audio chunk header")); }
        if u16le(h, 6) != 0 || u32le(h, 28) != 0 { return Err(Error::Unsupported("chunk flags/reserved field")); }
        let sequence = u64le(h, 8);
        let first_frame = u64le(h, 16);
        let frame_count = u32le(h, 24);
        let payload_length = u64le(h, 32);
        if sequence != expected_sequence || first_frame != expected_first_frame {
            return Err(Error::Invalid("chunk sequence/frame continuity"));
        }
        if frame_count == 0 || frame_count > 65_536 { return Err(Error::Invalid("chunk frame_count limit")); }
        let symbols = (frame_count as u64)
            .checked_mul(channels as u64).and_then(|v| v.checked_mul(osr))
            .ok_or(Error::Overflow("chunk symbol count"))?;
        let expected_payload = symbols.checked_add(4).ok_or(Error::Overflow("payload length rounding"))? / 5;
        if payload_length != expected_payload || payload_length > 16 * 1024 * 1024 {
            return Err(Error::Invalid("chunk payload_length"));
        }
        let mut crc_header = [0u8; 48];
        crc_header.copy_from_slice(h);
        crc_header[44..48].fill(0);
        if crc32(&crc_header) != u32le(h, 44) { return Err(Error::Checksum("chunk header")); }
        let payload_len = usize::try_from(payload_length).map_err(|_| Error::Overflow("payload usize"))?;
        let end_payload = end_header.checked_add(payload_len).ok_or(Error::Overflow("payload end"))?;
        if end_payload > file.len() { return Err(Error::Truncated("audio chunk payload")); }
        let payload = &file[end_header..end_payload];
        if crc32(payload) != u32le(h, 40) { return Err(Error::Checksum("audio chunk payload")); }
        if payload.iter().any(|&b| b > 242) { return Err(Error::Invalid("ternary packed byte outside 0..242")); }
        let used = (symbols % 5) as usize;
        if used != 0 {
            let last = *payload.last().ok_or(Error::Invalid("empty chunk payload"))?;
            let mut value = last as u16;
            let mut trits = [0u8; 5];
            for i in (0..5).rev() { trits[i] = (value % 3) as u8; value /= 3; }
            if trits[used..].iter().any(|&t| t != 1) {
                return Err(Error::Invalid("non-neutral trailing symbol padding"));
            }
        }
        Ok(Self {
            sequence, first_frame, frame_count, payload,
            file_offset: offset as u64, total_size: 48 + payload_len,
        })
    }
}

fn u16le(b: &[u8], o: usize) -> u16 { u16::from_le_bytes([b[o], b[o+1]]) }
fn u32le(b: &[u8], o: usize) -> u32 { u32::from_le_bytes([b[o], b[o+1], b[o+2], b[o+3]]) }
fn u64le(b: &[u8], o: usize) -> u64 { u64::from_le_bytes(b[o..o+8].try_into().unwrap()) }
