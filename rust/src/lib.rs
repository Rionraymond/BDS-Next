#![forbid(unsafe_code)]

mod chunk;
mod crc32;
mod header;
mod index;
mod metadata;

pub use chunk::Chunk;
pub use header::{Header, Profile, SourceKind};
pub use index::{IndexEntry, SeekIndex};
pub use metadata::MetadataRecord;

use std::convert::TryFrom;

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Error {
    Truncated(&'static str),
    Invalid(&'static str),
    Unsupported(&'static str),
    Overflow(&'static str),
    Checksum(&'static str),
}

impl std::fmt::Display for Error {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Error::Truncated(s) => write!(f, "truncated {s}"),
            Error::Invalid(s) => write!(f, "invalid {s}"),
            Error::Unsupported(s) => write!(f, "unsupported {s}"),
            Error::Overflow(s) => write!(f, "integer overflow: {s}"),
            Error::Checksum(s) => write!(f, "checksum mismatch: {s}"),
        }
    }
}

impl std::error::Error for Error {}

#[derive(Debug)]
pub struct Container<'a> {
    pub header: Header,
    pub metadata: Vec<MetadataRecord<'a>>,
    pub chunks: Vec<Chunk<'a>>,
    pub seek_index: Option<SeekIndex>,
}

/// Parse and structurally validate a complete, finalized BDSN v1.0 file.
///
/// Audio payloads are borrowed from the input slice; this function does not
/// copy the potentially large symbol stream into another allocation.
pub fn parse_container(data: &[u8]) -> Result<Container<'_>, Error> {
    let header = Header::parse(data)?;

    let metadata_start = header.header_size as usize;
    let metadata_end = metadata_start
        .checked_add(usize::try_from(header.metadata_bytes).map_err(|_| Error::Overflow("metadata length"))?)
        .ok_or(Error::Overflow("metadata end"))?;
    if metadata_end > data.len() {
        return Err(Error::Truncated("metadata area"));
    }

    let metadata = metadata::parse_records(&data[metadata_start..metadata_end])?;
    let mut cursor = header.data_offset as usize;
    let mut chunks = Vec::with_capacity(usize::try_from(header.chunk_count).map_err(|_| Error::Overflow("chunk count"))?);
    let mut expected_frame = 0u64;

    for sequence in 0..header.chunk_count {
        let chunk = Chunk::parse(data, cursor, sequence, expected_frame, header.channel_count, header.osr())?;
        expected_frame = expected_frame
            .checked_add(chunk.frame_count as u64)
            .ok_or(Error::Overflow("total frame count"))?;
        cursor = cursor
            .checked_add(chunk.total_size)
            .ok_or(Error::Overflow("chunk end offset"))?;
        chunks.push(chunk);
    }

    if expected_frame != header.total_frames {
        return Err(Error::Invalid("sum of chunk frames does not match total_frames"));
    }

    let seek_index = if header.index_offset != 0 {
        if cursor as u64 != header.index_offset {
            return Err(Error::Invalid("index_offset does not follow the final chunk"));
        }
        // The index is optional for sequential decoding. If its contents are
        // damaged, preserve sequential readability but do not expose seeking.
        index::parse_index(data, header.index_offset as usize, &chunks).ok()
    } else {
        None
    };

    if header.index_offset == 0 && cursor != data.len() {
        return Err(Error::Invalid("unexpected bytes after final audio chunk"));
    }
    if header.index_offset != 0 && cursor > data.len() {
        return Err(Error::Truncated("seek index"));
    }

    Ok(Container { header, metadata, chunks, seek_index })
}

/// CRC-32/ISO-HDLC (IEEE CRC-32).
pub fn crc32(bytes: &[u8]) -> u32 {
    crc32::checksum(bytes)
}

/// Pack five ternary symbols (-1, 0, +1) into one BDSN payload byte.
/// Returns None if the input does not contain exactly five valid symbols.
pub fn pack_five_symbols(symbols: &[i8]) -> Option<u8> {
    if symbols.len() != 5 { return None; }
    let mut value = 0u16;
    for (i, symbol) in symbols.iter().enumerate() {
        let trit = match symbol { -1 => 0u16, 0 => 1u16, 1 => 2u16, _ => return None };
        let weight = [81u16, 27, 9, 3, 1][i];
        value += trit * weight;
    }
    u8::try_from(value).ok()
}
