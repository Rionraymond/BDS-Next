use crate::Error;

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
        let raw_len = u64::from_le_bytes(bytes[8..16].try_into().unwrap());
        let len = usize::try_from(raw_len).map_err(|_| Error::Overflow("metadata value length"))?;
        let padded = len.checked_add(7).ok_or(Error::Overflow("metadata padding"))? & !7;
        let total = 16usize.checked_add(padded).ok_or(Error::Overflow("metadata record size"))?;
        if total > bytes.len() { return Err(Error::Truncated("metadata record value")); }
        let value = &bytes[16..16 + len];
        if bytes[16 + len..total].iter().any(|&b| b != 0) {
            return Err(Error::Invalid("metadata record padding"));
        }
        if !(1..=5).contains(&value_type) { return Err(Error::Unsupported("metadata value type")); }
        validate_record(id, value_type, value)?;
        if !known_id(id) && flags & 1 != 0 { return Err(Error::Unsupported("unknown mandatory metadata record")); }
        if known_id(id) && !repeatable(id) && !singleton_ids.insert(id) {
            return Err(Error::Invalid("duplicate singleton metadata record"));
        }
        records.push(MetadataRecord { id, flags, value_type, value });
        bytes = &bytes[total..];
    }
    for required in [13u16, 15u16] {
        if !records.iter().any(|r| r.id == required) {
            return Err(Error::Invalid("missing required metadata record"));
        }
    }
    Ok(records)
}

fn known_id(id: u16) -> bool { (1..=20).contains(&id) }
fn repeatable(id: u16) -> bool { matches!(id, 5 | 11 | 17 | 19 | 20) }

fn validate_record(id: u16, kind: u8, value: &[u8]) -> Result<(), Error> {
    let expected = match id {
        1..=6 | 15 | 18 => Some(1),
        7..=10 => Some(2),
        12..=14 | 16 | 20 => Some(5),
        17 | 19 => Some(4),
        11 => Some(1),
        _ => None,
    };
    if let Some(expected) = expected {
        if kind != expected { return Err(Error::Invalid("metadata record type does not match registry")); }
    }

    match kind {
        1 => {
            let text = std::str::from_utf8(value).map_err(|_| Error::Invalid("metadata UTF-8"))?;
            if matches!(id, 1..=6 | 15) && text.trim().is_empty() {
                return Err(Error::Invalid("empty required metadata text"));
            }
        }
        2 | 3 if value.len() != 8 => return Err(Error::Invalid("integer metadata value length")),
        5 => {
            let text = std::str::from_utf8(value).map_err(|_| Error::Invalid("metadata JSON UTF-8"))?;
            let parsed: serde_json::Value = serde_json::from_str(text)
                .map_err(|_| Error::Invalid("metadata JSON syntax"))?;
            if !parsed.is_object() { return Err(Error::Invalid("metadata JSON object")); }
        }
        _ => {}
    }

    match id {
        17 => validate_artwork(value)?,
        19 => validate_bdlr(value)?,
        _ => {}
    }
    Ok(())
}

fn validate_artwork(value: &[u8]) -> Result<(), Error> {
    if value.len() < 16 { return Err(Error::Truncated("artwork header")); }
    let version = u16le(value, 0);
    let mime_len = u16le(value, 2) as usize;
    let width = u32le(value, 4);
    let height = u32le(value, 8);
    let data_len = u32le(value, 12) as usize;
    if version != 1 { return Err(Error::Unsupported("artwork version")); }
    if width == 0 || height == 0 || width > 16_384 || height > 16_384 {
        return Err(Error::Invalid("artwork dimensions"));
    }
    let data_start = 16usize.checked_add(mime_len).ok_or(Error::Overflow("artwork MIME offset"))?;
    let expected = data_start.checked_add(data_len).ok_or(Error::Overflow("artwork length"))?;
    if expected != value.len() { return Err(Error::Invalid("artwork data length")); }
    let mime = std::str::from_utf8(&value[16..data_start]).map_err(|_| Error::Invalid("artwork MIME UTF-8"))?;
    if !mime.starts_with("image/") || mime.len() <= 6 || mime.bytes().any(|b| b.is_ascii_whitespace() || !b.is_ascii()) {
        return Err(Error::Invalid("artwork MIME type"));
    }
    if data_len == 0 { return Err(Error::Invalid("empty artwork data")); }
    Ok(())
}

fn validate_bdlr(value: &[u8]) -> Result<(), Error> {
    if value.len() < 12 { return Err(Error::Truncated("BDLR header")); }
    if &value[0..4] != b"BDLR" || u16le(value, 4) != 1 || u16le(value, 6) != 0 {
        return Err(Error::Invalid("BDLR header fields"));
    }
    let count = u32le(value, 8) as usize;
    // Every cue requires at least a 12-byte fixed portion. Bound the loop by input size.
    if count > (value.len().saturating_sub(12) / 12) {
        return Err(Error::Truncated("BDLR cue records"));
    }
    let mut cursor = 12usize;
    let mut previous = None;
    for _ in 0..count {
        let fixed_end = cursor.checked_add(12).ok_or(Error::Overflow("BDLR cue header"))?;
        if fixed_end > value.len() { return Err(Error::Truncated("BDLR cue header")); }
        let timestamp = u64::from_le_bytes(value[cursor..cursor + 8].try_into().unwrap());
        let text_len = u32le(value, cursor + 8) as usize;
        if previous.is_some_and(|p| timestamp < p) { return Err(Error::Invalid("BDLR timestamps out of order")); }
        previous = Some(timestamp);
        let padded = text_len.checked_add(3).ok_or(Error::Overflow("BDLR text padding"))? & !3;
        let end = fixed_end.checked_add(padded).ok_or(Error::Overflow("BDLR cue length"))?;
        if end > value.len() { return Err(Error::Truncated("BDLR cue text")); }
        std::str::from_utf8(&value[fixed_end..fixed_end + text_len])
            .map_err(|_| Error::Invalid("BDLR cue UTF-8"))?;
        if value[fixed_end + text_len..end].iter().any(|&b| b != 0) {
            return Err(Error::Invalid("BDLR cue padding"));
        }
        cursor = end;
    }
    if cursor != value.len() { return Err(Error::Invalid("BDLR trailing bytes")); }
    Ok(())
}

fn u16le(b: &[u8], o: usize) -> u16 { u16::from_le_bytes([b[o], b[o + 1]]) }
fn u32le(b: &[u8], o: usize) -> u32 { u32::from_le_bytes(b[o..o + 4].try_into().unwrap()) }
