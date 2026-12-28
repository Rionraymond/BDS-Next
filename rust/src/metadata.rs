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

#[cfg(test)]
mod tests {
    use super::parse_records;

    fn record(id: u16, kind: u8, value: &[u8], out: &mut Vec<u8>) {
        let padded = (value.len() + 7) & !7;
        let start = out.len();
        out.resize(start + 16 + padded, 0);
        out[start..start + 2].copy_from_slice(&id.to_le_bytes());
        out[start + 4] = kind;
        out[start + 8..start + 16].copy_from_slice(&(value.len() as u64).to_le_bytes());
        out[start + 16..start + 16 + value.len()].copy_from_slice(value);
    }

    fn required(out: &mut Vec<u8>) {
        record(15, 1, b"WAV", out);
        record(13, 5, br#"{"name":"test","version":1}"#, out);
    }

    #[test]
    fn validates_json_as_a_real_object() {
        let mut bytes = Vec::new();
        required(&mut bytes);
        record(12, 5, b"{broken}", &mut bytes);
        assert!(parse_records(&bytes).is_err());
    }

    #[test]
    fn rejects_metadata_type_registry_mismatch() {
        let mut bytes = Vec::new();
        required(&mut bytes);
        record(7, 1, b"12", &mut bytes);
        assert!(parse_records(&bytes).is_err());
    }

    #[test]
    fn validates_artwork_structure_and_bounds() {
        let mut artwork = Vec::new();
        artwork.extend_from_slice(&1u16.to_le_bytes());
        artwork.extend_from_slice(&9u16.to_le_bytes());
        artwork.extend_from_slice(&640u32.to_le_bytes());
        artwork.extend_from_slice(&480u32.to_le_bytes());
        artwork.extend_from_slice(&3u32.to_le_bytes());
        artwork.extend_from_slice(b"image/png");
        artwork.extend_from_slice(&[1, 2, 3]);
        let mut bytes = Vec::new();
        required(&mut bytes);
        record(17, 4, &artwork, &mut bytes);
        assert!(parse_records(&bytes).is_ok());

        artwork.pop();
        let mut invalid = Vec::new();
        required(&mut invalid);
        record(17, 4, &artwork, &mut invalid);
        assert!(parse_records(&invalid).is_err());
    }

    fn bdlr(cues: &[(u64, &str)]) -> Vec<u8> {
        let mut value = b"BDLR".to_vec();
        value.extend_from_slice(&1u16.to_le_bytes());
        value.extend_from_slice(&0u16.to_le_bytes());
        value.extend_from_slice(&(cues.len() as u32).to_le_bytes());
        for (timestamp, text) in cues {
            value.extend_from_slice(&timestamp.to_le_bytes());
            value.extend_from_slice(&(text.len() as u32).to_le_bytes());
            value.extend_from_slice(text.as_bytes());
            while value.len() % 4 != 0 { value.push(0); }
        }
        value
    }

    #[test]
    fn validates_bdlr_and_rejects_out_of_order_timestamps() {
        let valid = bdlr(&[(0, "Intro"), (1250, "Hello")]);
        let mut bytes = Vec::new();
        required(&mut bytes);
        record(19, 4, &valid, &mut bytes);
        assert!(parse_records(&bytes).is_ok());

        let invalid = bdlr(&[(1250, "Later"), (500, "Earlier")]);
        let mut bytes = Vec::new();
        required(&mut bytes);
        record(19, 4, &invalid, &mut bytes);
        assert!(parse_records(&bytes).is_err());
    }

    #[test]
    fn rejects_nonzero_bdlr_padding_and_trailing_bytes() {
        let mut value = bdlr(&[(10, "x")]);
        *value.last_mut().unwrap() = 1;
        let mut bytes = Vec::new();
        required(&mut bytes);
        record(19, 4, &value, &mut bytes);
        assert!(parse_records(&bytes).is_err());

        let mut value = bdlr(&[]);
        value.push(0);
        let mut bytes = Vec::new();
        required(&mut bytes);
        record(19, 4, &value, &mut bytes);
        assert!(parse_records(&bytes).is_err());
    }
}


#[cfg(test)]
mod adversarial_tests {
    use super::parse_records;

    fn record(id: u16, flags: u16, kind: u8, value: &[u8], out: &mut Vec<u8>) {
        let padded = (value.len() + 7) & !7;
        let start = out.len();
        out.resize(start + 16 + padded, 0);
        out[start..start + 2].copy_from_slice(&id.to_le_bytes());
        out[start + 2..start + 4].copy_from_slice(&flags.to_le_bytes());
        out[start + 4] = kind;
        out[start + 8..start + 16].copy_from_slice(&(value.len() as u64).to_le_bytes());
        out[start + 16..start + 16 + value.len()].copy_from_slice(value);
    }

    fn required(out: &mut Vec<u8>) {
        record(15, 0, 1, b"WAV", out);
        record(13, 0, 5, b"{}", out);
    }

    #[test]
    fn skips_unknown_optional_but_rejects_unknown_mandatory() {
        let mut optional = Vec::new();
        required(&mut optional);
        record(60000, 0, 4, &[1, 2, 3], &mut optional);
        assert!(parse_records(&optional).is_ok());

        let mut mandatory = Vec::new();
        required(&mut mandatory);
        record(60000, 1, 4, &[1, 2, 3], &mut mandatory);
        assert!(parse_records(&mandatory).is_err());
    }

    #[test]
    fn rejects_duplicate_singleton_records() {
        let mut bytes = Vec::new();
        required(&mut bytes);
        record(1, 0, 1, b"First", &mut bytes);
        record(1, 0, 1, b"Second", &mut bytes);
        assert!(parse_records(&bytes).is_err());
    }

    #[test]
    fn rejects_invalid_utf8_and_truncated_record() {
        let mut invalid_utf8 = Vec::new();
        required(&mut invalid_utf8);
        record(1, 0, 1, &[0xff, 0xfe], &mut invalid_utf8);
        assert!(parse_records(&invalid_utf8).is_err());

        let mut truncated = Vec::new();
        required(&mut truncated);
        record(1, 0, 1, b"Title", &mut truncated);
        truncated.pop();
        assert!(parse_records(&truncated).is_err());
    }

    #[test]
    fn rejects_reserved_metadata_flags_and_bytes() {
        let mut bad_flags = Vec::new();
        required(&mut bad_flags);
        record(1, 2, 1, b"Title", &mut bad_flags);
        assert!(parse_records(&bad_flags).is_err());

        let mut bad_reserved = Vec::new();
        required(&mut bad_reserved);
        record(1, 0, 1, b"Title", &mut bad_reserved);
        let offset = bad_reserved.len() - 16 - 8;
        bad_reserved[offset + 5] = 1;
        assert!(parse_records(&bad_reserved).is_err());
    }
}
