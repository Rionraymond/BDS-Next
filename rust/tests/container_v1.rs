use bdsn_core::{crc32, pack_five_symbols, parse_container};

fn put_u16(b: &mut [u8], o: usize, v: u16) { b[o..o+2].copy_from_slice(&v.to_le_bytes()); }
fn put_u32(b: &mut [u8], o: usize, v: u32) { b[o..o+4].copy_from_slice(&v.to_le_bytes()); }
fn put_u64(b: &mut [u8], o: usize, v: u64) { b[o..o+8].copy_from_slice(&v.to_le_bytes()); }

fn metadata_record(id: u16, kind: u8, value: &[u8], out: &mut Vec<u8>) {
    let padded = (value.len() + 7) & !7;
    let start = out.len();
    out.resize(start + 16 + padded, 0);
    put_u16(out, start, id);
    out[start + 4] = kind;
    put_u64(out, start + 8, value.len() as u64);
    out[start + 16..start + 16 + value.len()].copy_from_slice(value);
}

fn minimal_valid_bdsn() -> Vec<u8> {
    let mut metadata = Vec::new();
    metadata_record(15, 1, b"WAV", &mut metadata);
    metadata_record(13, 5, b"{}", &mut metadata);
    let metadata_bytes = metadata.len() as u64;
    let data_offset = 160 + metadata_bytes;
    let payload = vec![121u8; 13]; // 64 neutral ternary symbols, plus one neutral pad trit
    let chunk_offset = data_offset as usize;
    let file_size = chunk_offset + 48 + payload.len();
    let mut file = vec![0u8; file_size];

    file[0..4].copy_from_slice(b"BDSN");
    put_u16(&mut file, 4, 1);
    put_u16(&mut file, 6, 0);
    put_u32(&mut file, 8, 160);
    put_u32(&mut file, 12, 0);
    file[16] = 4;
    file[17] = 1;
    file[18] = 1;
    file[19] = 2;
    put_u16(&mut file, 20, 16);
    put_u16(&mut file, 22, 16);
    put_u64(&mut file, 28, 48_000);
    put_u64(&mut file, 36, 48_000);
    put_u64(&mut file, 44, 1);
    put_u64(&mut file, 52, metadata_bytes);
    put_u64(&mut file, 60, 1);
    put_u64(&mut file, 76, data_offset);
    put_u64(&mut file, 84, file_size as u64);
    put_u64(&mut file, 92, 3);
    file[160..chunk_offset].copy_from_slice(&metadata);
    put_u32(&mut file, 100, crc32(&metadata));

    let ch = chunk_offset;
    file[ch..ch+4].copy_from_slice(b"BDCH");
    put_u16(&mut file, ch+4, 48);
    put_u64(&mut file, ch+8, 0);
    put_u64(&mut file, ch+16, 0);
    put_u32(&mut file, ch+24, 1);
    put_u64(&mut file, ch+32, payload.len() as u64);
    put_u32(&mut file, ch+40, crc32(&payload));
    file[ch+48..].copy_from_slice(&payload);
    let mut chunk_header = file[ch..ch+48].to_vec();
    chunk_header[44..48].fill(0);
    put_u32(&mut file, ch+44, crc32(&chunk_header));

    let mut header = file[..160].to_vec();
    header[104..108].fill(0);
    put_u32(&mut file, 104, crc32(&header));
    file
}

#[test]
fn crc32_iso_hdlc_check_vector() {
    assert_eq!(crc32(b"123456789"), 0xCBF4_3926);
}

#[test]
fn packs_five_ternary_symbols() {
    assert_eq!(pack_five_symbols(&[-1, 0, 1, -1, 0]), Some(46));
    assert_eq!(pack_five_symbols(&[0, 0, 0, 0, 0]), Some(121));
    assert_eq!(pack_five_symbols(&[1, 1, 1, 1, 1]), Some(242));
    assert_eq!(pack_five_symbols(&[2, 0, 0, 0, 0]), None);
    assert_eq!(pack_five_symbols(&[0, 0]), None);
}

#[test]
fn parses_minimal_finalized_bdsn_v1_file() {
    let bytes = minimal_valid_bdsn();
    let parsed = parse_container(&bytes).expect("valid fixture must parse");
    assert_eq!(parsed.header.total_frames, 1);
    assert_eq!(parsed.header.channel_count, 2);
    assert_eq!(parsed.chunks.len(), 1);
    assert_eq!(parsed.chunks[0].payload.len(), 13);
    assert_eq!(parsed.metadata.len(), 2);
    assert!(parsed.seek_index.is_none());
}

#[test]
fn rejects_corrupted_payload_crc() {
    let mut bytes = minimal_valid_bdsn();
    let payload_offset = 160 + 48 + 48;
    bytes[payload_offset] ^= 1;
    assert!(parse_container(&bytes).is_err());
}


use bdsn_core::{BdsnWriter, MetadataInput, Profile, SourceKind, WriterConfig};
use std::io::Cursor;

fn writer_config(include_index: bool) -> WriterConfig {
    WriterConfig {
        profile: Profile::Bds4, source_kind: SourceKind::Pcm, pcm_encoding: 1,
        channel_count: 2, source_bit_depth: 16, encoded_bit_depth: 16,
        source_rate: 48_000, encoded_pcm_rate: 48_000, total_frames: 1,
        channel_mask: 3, stream_id: [0; 16], include_index,
    }
}

fn writer_metadata() -> Vec<MetadataInput> {
    vec![
        MetadataInput { id: 15, flags: 0, value_type: 1, value: b"WAV".to_vec() },
        MetadataInput { id: 13, flags: 0, value_type: 5, value: b"{}".to_vec() },
    ]
}

#[test]
fn writer_round_trips_without_index() {
    let payload = vec![121u8; 13];
    let mut writer = BdsnWriter::new(Cursor::new(Vec::new()), writer_config(false), &writer_metadata()).unwrap();
    writer.write_chunk(1, &payload).unwrap();
    let output = writer.finalize().unwrap().into_inner();
    let parsed = parse_container(&output).unwrap();
    assert_eq!(parsed.header.total_frames, 1);
    assert_eq!(parsed.chunks[0].payload, payload);
    assert!(parsed.seek_index.is_none());
}

#[test]
fn writer_round_trips_with_seek_index() {
    let payload = vec![121u8; 13];
    let mut writer = BdsnWriter::new(Cursor::new(Vec::new()), writer_config(true), &writer_metadata()).unwrap();
    writer.write_chunk(1, &payload).unwrap();
    let output = writer.finalize().unwrap().into_inner();
    let parsed = parse_container(&output).unwrap();
    let index = parsed.seek_index.unwrap();
    assert_eq!(index.entries.len(), 1);
    assert_eq!(index.entries[0].first_frame, 0);
    assert_eq!(index.entries[0].frame_count, 1);
    assert_eq!(index.entries[0].absolute_chunk_offset, parsed.chunks[0].file_offset);
}

#[test]
fn writer_rejects_non_neutral_padding_and_wrong_frame_total() {
    let mut writer = BdsnWriter::new(Cursor::new(Vec::new()), writer_config(false), &writer_metadata()).unwrap();
    assert!(writer.write_chunk(1, &[120u8; 13]).is_err());
    assert!(writer.finalize().is_err());
}

#[test]
fn streaming_reader_reads_chunk_into_caller_buffer() {
    use bdsn_core::BdsnStreamReader;
    use std::io::Cursor;

    let bytes = minimal_valid_bdsn();
    let mut reader = BdsnStreamReader::new(Cursor::new(bytes)).unwrap();
    assert_eq!(reader.metadata_bytes().len(), 48);
    let mut payload = [0u8; 13];
    let chunk = reader.read_next_chunk(&mut payload).unwrap().unwrap();
    assert_eq!(chunk.sequence, 0);
    assert_eq!(chunk.first_frame, 0);
    assert_eq!(chunk.frame_count, 1);
    assert_eq!(chunk.payload_length, 13);
    assert_eq!(payload, [121u8; 13]);
    assert!(reader.read_next_chunk(&mut payload).unwrap().is_none());
    reader.finish().unwrap();
}

#[test]
fn streaming_reader_rejects_truncated_payload() {
    use bdsn_core::BdsnStreamReader;
    use std::io::Cursor;

    let mut bytes = minimal_valid_bdsn();
    bytes.pop();
    let actual_size = bytes.len() as u64;
    put_u64(&mut bytes, 84, actual_size);
    let mut header = bytes[..160].to_vec();
    header[104..108].fill(0);
    put_u32(&mut bytes, 104, crc32(&header));
    let mut reader = BdsnStreamReader::new(Cursor::new(bytes)).unwrap();
    let mut payload = [0u8; 13];
    assert!(reader.read_next_chunk(&mut payload).is_err());
}


#[test]
fn streaming_reader_allows_retry_after_undersized_buffer() {
    use bdsn_core::BdsnStreamReader;
    use std::io::Cursor;

    let bytes = minimal_valid_bdsn();
    let mut reader = BdsnStreamReader::new(Cursor::new(bytes)).unwrap();
    let mut too_small = [0u8; 12];
    assert!(reader.read_next_chunk(&mut too_small).is_err());

    let mut adequate = [0u8; 13];
    let chunk = reader.read_next_chunk(&mut adequate).unwrap().unwrap();
    assert_eq!(chunk.sequence, 0);
    assert_eq!(adequate, [121u8; 13]);
    reader.finish().unwrap();
}


#[test]
fn bds8_accepts_pcm_below_96khz_while_bds4_is_rate_limited() {
    let mut bds8 = minimal_valid_bdsn();
    bds8[16] = 8;
    bds8.extend_from_slice(&[121u8; 13]);
    let file_size = bds8.len() as u64;
    put_u64(&mut bds8, 84, file_size);
    let chunk = 160 + 48;
    put_u64(&mut bds8, chunk + 32, 26);
    let payload_crc = crc32(&bds8[chunk + 48..]);
    put_u32(&mut bds8, chunk + 40, payload_crc);
    let mut chunk_header = bds8[chunk..chunk + 48].to_vec();
    chunk_header[44..48].fill(0);
    put_u32(&mut bds8, chunk + 44, crc32(&chunk_header));
    let mut header = bds8[..160].to_vec();
    header[104..108].fill(0);
    put_u32(&mut bds8, 104, crc32(&header));
    assert!(parse_container(&bds8).is_ok());

    let mut invalid_bds4 = minimal_valid_bdsn();
    put_u64(&mut invalid_bds4, 36, 32_000);
    let mut header = invalid_bds4[..160].to_vec();
    header[104..108].fill(0);
    put_u32(&mut invalid_bds4, 104, crc32(&header));
    assert!(parse_container(&invalid_bds4).is_err());
}

#[test]
fn parser_ignores_corrupted_seek_index_entries_but_keeps_audio_readable() {
    let payload = vec![121u8; 13];
    let mut writer = BdsnWriter::new(Cursor::new(Vec::new()), writer_config(true), &writer_metadata()).unwrap();
    writer.write_chunk(1, &payload).unwrap();
    let mut output = writer.finalize().unwrap().into_inner();
    let index_offset = u64::from_le_bytes(output[68..76].try_into().unwrap()) as usize;
    output[index_offset + 32] ^= 1;
    let parsed = parse_container(&output).expect("audio remains sequentially readable");
    assert!(parsed.seek_index.is_none());
    assert_eq!(parsed.chunks.len(), 1);
}

#[test]
fn parser_ignores_corrupted_seek_index_header_crc_but_keeps_audio_readable() {
    let payload = vec![121u8; 13];
    let mut writer = BdsnWriter::new(Cursor::new(Vec::new()), writer_config(true), &writer_metadata()).unwrap();
    writer.write_chunk(1, &payload).unwrap();
    let mut output = writer.finalize().unwrap().into_inner();
    let index_offset = u64::from_le_bytes(output[68..76].try_into().unwrap()) as usize;
    output[index_offset + 28] ^= 1;
    let parsed = parse_container(&output).expect("audio remains sequentially readable");
    assert!(parsed.seek_index.is_none());
    assert_eq!(parsed.chunks.len(), 1);
}
