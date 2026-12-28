use crate::{crc32, Error};

#[derive(Debug, Clone, Copy)]
pub struct MetadataRecord<'a> {
    pub id: u16,
    pub flags: u16,
    pub value_type: u8,
    pub value: &'a [u8],
}

pub(crate) fn parse_records(mut bytes: &[u8]) -> Result<Vec<MetadataRecord<'_>>, Error> {
    let mut records = Vec::new();
    let mut singleton_ids = std::collections::HashSet::new();
    while !bytes.is_empty() {
        if bytes.len() < 16 { return Err(Error::Truncated("metadata record header")); }
        let id = u16::from_le_bytes([bytes[0], bytes[1]]);
        let flags = u16::from_le_bytes([bytes[2], bytes[3]]);
        let value_type = bytes[4];
        if bytes[5] != 0 || bytes[6] != 0 || bytes[7] != 0 || flags & !1 != 0 {
            return Err(Error::Invalid("metadata reserved fields/flags"));
        }
        let len = u64::from_le_bytes(bytes[8..16].try_into().unwrap());
        let len = usize::try_from(len).map_err(|_| Error::Overflow("metadata value length"))?;
        let padded = len.checked_add(7).ok_or(Error::Overflow("metadata padding"))? & !7;
        let total = 16usize.checked_add(padded).ok_or(Error::Overflow("metadata record size"))?;
        if total > bytes.len() { return Err(Error::Truncated("metadata record value")); }
        let value = &bytes[16..16+len];
        if bytes[16+len..total].iter().any(|&b| b != 0) {
            return Err(Error::Invalid("metadata record padding"));
        }
        if !(1..=5).contains(&value_type) { return Err(Error::Unsupported("metadata value type")); }
        validate_value(value_type, value)?;
        if !known_id(id) && flags & 1 != 0 { return Err(Error::Unsupported("unknown mandatory metadata record")); }
        if known_id(id) && !repeatable(id) && !singleton_ids.insert(id) {
            return Err(Error::Invalid("duplicate singleton metadata record"));
        }
        records.push(MetadataRecord { id, flags, value_type, value });
        bytes = &bytes[total..];
    }
    // Required records for a v1 writer: source format and encoder info.
    for required in [13u16, 15u16] {
        if !records.iter().any(|r| r.id == required) {
            return Err(Error::Invalid("missing required metadata record"));
        }
    }
    Ok(records)
}

fn known_id(id: u16) -> bool { (1..=20).contains(&id) }
fn repeatable(id: u16) -> bool { matches!(id, 5 | 11 | 17 | 19 | 20) }

fn validate_value(kind: u8, value: &[u8]) -> Result<(), Error> {
    match kind {
        1 => { std::str::from_utf8(value).map_err(|_| Error::Invalid("metadata UTF-8"))?; }
        2 | 3 if value.len() != 8 => return Err(Error::Invalid("integer metadata value length")),
        5 => {
            let s = std::str::from_utf8(value).map_err(|_| Error::Invalid("metadata JSON UTF-8"))?.trim();
            if !(s.starts_with('{') && s.ends_with('}')) { return Err(Error::Invalid("metadata JSON object")); }
        }
        _ => {}
    }
    Ok(())
}

#[allow(dead_code)]
fn _crc_reference(bytes: &[u8]) -> u32 { crc32(bytes) }
