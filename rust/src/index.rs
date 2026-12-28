use crate::{crc32, Chunk, Error};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct IndexEntry {
    pub sequence: u64,
    pub first_frame: u64,
    pub absolute_chunk_offset: u64,
    pub frame_count: u32,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SeekIndex {
    pub entries: Vec<IndexEntry>,
}

pub(crate) fn parse_index(
    data: &[u8],
    offset: usize,
    chunks: &[Chunk<'_>],
) -> Result<SeekIndex, Error> {
    let head_end = offset
        .checked_add(32)
        .ok_or(Error::Overflow("index header"))?;
    if head_end > data.len() {
        return Err(Error::Truncated("BDIX header"));
    }
    let h = &data[offset..head_end];
    if &h[0..4] != b"BDIX" || u16le(h, 4) != 1 || u16le(h, 6) != 32 {
        return Err(Error::Invalid("BDIX header"));
    }
    let count = u64le(h, 8);
    let length = u64le(h, 16);
    let expected_len = 32u64
        .checked_add(
            count
                .checked_mul(32)
                .ok_or(Error::Overflow("index entries"))?,
        )
        .ok_or(Error::Overflow("index length"))?;
    let index_end = (offset as u64)
        .checked_add(length)
        .ok_or(Error::Overflow("index end"))?;
    if count != chunks.len() as u64
        || length != expected_len
        || index_end != data.len() as u64
    {
        return Err(Error::Invalid("BDIX count/length"));
    }

    let mut header = [0u8; 32];
    header.copy_from_slice(h);
    header[28..32].fill(0);
    if crc32(&header) != u32le(h, 28) {
        return Err(Error::Checksum("BDIX header"));
    }

    let entries_end =
        usize::try_from(index_end).map_err(|_| Error::Overflow("index end"))?;
    let entries = &data[head_end..entries_end];
    if crc32(entries) != u32le(h, 24) {
        return Err(Error::Checksum("BDIX entries"));
    }
    let (entry_blocks, remainder) = entries.as_chunks::<32>();
    if !remainder.is_empty() || entry_blocks.len() != chunks.len() {
        return Err(Error::Invalid("BDIX entry alignment"));
    }

    let mut parsed: Vec<IndexEntry> = Vec::with_capacity(chunks.len());
    for (i, entry) in entry_blocks.iter().enumerate() {
        let item = IndexEntry {
            sequence: u64le(entry, 0),
            first_frame: u64le(entry, 8),
            absolute_chunk_offset: u64le(entry, 16),
            frame_count: u32le(entry, 24),
        };
        if u32le(entry, 28) != 0 {
            return Err(Error::Invalid("BDIX reserved field"));
        }
        let chunk = &chunks[i];
        if item.sequence != i as u64
            || item.first_frame != chunk.first_frame
            || item.frame_count != chunk.frame_count
            || item.absolute_chunk_offset != chunk.file_offset
        {
            return Err(Error::Invalid("BDIX entry does not match chunk"));
        }
        parsed.push(item);
    }
    Ok(SeekIndex { entries: parsed })
}

fn u16le(b: &[u8], o: usize) -> u16 {
    u16::from_le_bytes([b[o], b[o + 1]])
}
fn u32le(b: &[u8], o: usize) -> u32 {
    u32::from_le_bytes([b[o], b[o + 1], b[o + 2], b[o + 3]])
}
fn u64le(b: &[u8], o: usize) -> u64 {
    u64::from_le_bytes(b[o..o + 8].try_into().unwrap())
}
