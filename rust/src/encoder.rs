//! Stateful end-to-end BDS1 v1 encoder orchestration.
//!
//! The API writes the existing .bds container. DSP coefficients are still
//! experimental; callers must not interpret successful encoding as quality
//! certification.

use crate::dsp::{DspError, StereoEncoder};
use crate::dsd::{dsd_rate_mapping, DsdError, DsfToPcm};
use crate::modulator::{ModulatorStats, TernaryPacker};
use crate::{BdsWriter, Error as ContainerError, Profile, WriterConfig};
use serde_json::Value;
use std::io::{Cursor, Read};

#[derive(Debug, Clone, PartialEq)]
pub enum EncoderError {
    Dsp(DspError),
    Dsd(DsdError),
    Container(ContainerError),
    InvalidMetadata,
    FrameCountMismatch,
    TooManyFrames,
    AlreadyFinalized,
}
impl std::fmt::Display for EncoderError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::Dsp(e) => write!(f, "DSP error: {e}"),
            Self::Dsd(e) => write!(f, "DSD error: {e}"),
            Self::Container(e) => write!(f, "container error: {e}"),
            Self::InvalidMetadata => write!(f, "metadata must be an object with matching BDS identity"),
            Self::FrameCountMismatch => write!(f, "processed frame count does not match declared frame count"),
            Self::TooManyFrames => write!(f, "input exceeds declared frame count"),
            Self::AlreadyFinalized => write!(f, "encoder has already been finalized"),
        }
    }
}
impl std::error::Error for EncoderError {}
impl From<DspError> for EncoderError {
    fn from(value: DspError) -> Self { Self::Dsp(value) }
}
impl From<DsdError> for EncoderError {
    fn from(value: DsdError) -> Self { Self::Dsd(value) }
}
impl From<ContainerError> for EncoderError {
    fn from(value: ContainerError) -> Self { Self::Container(value) }
}

fn prepare_metadata(profile: Profile, mut metadata: Value, dsp: &StereoEncoder) -> Result<Value, EncoderError> {
    let profile_name = match profile { Profile::Bds4 => "BDS4", Profile::Bds8 => "BDS8" };
    let object = metadata.as_object_mut().ok_or(EncoderError::InvalidMetadata)?;
    for (key, expected) in [
        ("codec", Value::String("BDS".to_owned())),
        ("profile", Value::String(profile_name.to_owned())),
        ("osr", Value::from(profile.osr())),
    ] {
        if let Some(existing) = object.get(key) {
            if existing != &expected { return Err(EncoderError::InvalidMetadata); }
        } else {
            object.insert(key.to_owned(), expected);
        }
    }
    let latency = serde_json::json!({
        "interpolator_group_delay_input_samples": dsp.interpolation_delay_input_samples(),
        "interpolator_advance_frames": dsp.interpolation_drop_frames(),
        "interpolator_residual_delay_input_samples": dsp.interpolation_residual_delay_samples(),
    });
    if let Some(existing) = object.get("latency") {
        if existing != &latency { return Err(EncoderError::InvalidMetadata); }
    } else {
        object.insert("latency".to_owned(), latency);
    }
    Ok(metadata)
}

pub struct BdsEncoder {
    dsp: StereoEncoder,
    packer: TernaryPacker,
    writer: Option<BdsWriter<Cursor<Vec<u8>>>>,
    declared_frames: u64,
    processed_frames: u64,
    profile: Profile,
}
impl BdsEncoder {
    pub fn new(
        profile: Profile,
        sample_rate: u32,
        bit_depth: u8,
        frame_count: u64,
        mut metadata: Value,
    ) -> Result<Self, EncoderError> {
        if frame_count == 0 || !metadata.is_object() {
            return Err(EncoderError::InvalidMetadata);
        }
        // Validate the selected DSP profile/rate before opening the output writer.
        let dsp = StereoEncoder::new(profile, sample_rate, None, None)?;
        metadata = prepare_metadata(profile, metadata, &dsp)?;
        let writer = BdsWriter::new(
            Cursor::new(Vec::new()),
            WriterConfig {
                sample_rate, bit_depth, channels: 2, profile, frame_count,
            },
            &metadata,
        )?;
        Ok(Self {
            dsp, packer: TernaryPacker::new(), writer: Some(writer),
            declared_frames: frame_count, processed_frames: 0, profile,
        })
    }

    pub fn profile(&self) -> Profile { self.profile }
    pub fn processed_frames(&self) -> u64 { self.processed_frames }
    pub fn declared_frames(&self) -> u64 { self.declared_frames }
    pub fn left_stats(&self) -> &ModulatorStats { self.dsp.left_stats() }
    pub fn right_stats(&self) -> &ModulatorStats { self.dsp.right_stats() }

    /// Process one stereo PCM block and append complete radix-3 payload bytes.
    pub fn process(&mut self, left: &[f64], right: &[f64]) -> Result<(), EncoderError> {
        if self.writer.is_none() { return Err(EncoderError::AlreadyFinalized); }
        if left.len() != right.len() { return Err(EncoderError::Dsp(DspError::StereoLengthMismatch)); }
        let next = self.processed_frames.checked_add(left.len() as u64)
            .ok_or(EncoderError::TooManyFrames)?;
        if next > self.declared_frames { return Err(EncoderError::TooManyFrames); }
        let symbols = self.dsp.process(left, right)?;
        let bytes = self.packer.push(&symbols)
            .map_err(|e| EncoderError::Dsp(DspError::Modulator(e)))?;
        self.writer.as_mut().ok_or(EncoderError::AlreadyFinalized)?.write_payload(&bytes)?;
        self.processed_frames = next;
        Ok(())
    }

    /// Finalize the single contiguous BDS1 payload and patch its 44-byte header.
    pub fn finalize(mut self) -> Result<Vec<u8>, EncoderError> {
        if self.processed_frames != self.declared_frames {
            return Err(EncoderError::FrameCountMismatch);
        }
        let drain_symbols = self.dsp.flush()?;
        let drain_bytes = self.packer.push(&drain_symbols)
            .map_err(|e| EncoderError::Dsp(DspError::Modulator(e)))?;
        let writer = self.writer.as_mut().ok_or(EncoderError::AlreadyFinalized)?;
        writer.write_payload(&drain_bytes)?;
        let tail = self.packer.finish()
            .map_err(|e| EncoderError::Dsp(DspError::Modulator(e)))?;
        writer.write_payload(&tail.bytes)?;
        let writer = self.writer.take().ok_or(EncoderError::AlreadyFinalized)?;
        Ok(writer.finalize()?.into_inner())
    }
}

/// Encoder variant for browser/file-system streaming. It returns bounded payload
/// blocks and a final header instead of retaining the complete .bds file in RAM.
pub struct BdsStreamEncoder {
    dsp: StereoEncoder,
    packer: TernaryPacker,
    writer: crate::BdsStreamWriter,
    declared_frames: u64,
    processed_frames: u64,
    profile: Profile,
    dsp_flushed: bool,
}
impl BdsStreamEncoder {
    pub fn new(
        profile: Profile,
        sample_rate: u32,
        bit_depth: u8,
        frame_count: u64,
        metadata: Value,
    ) -> Result<Self, EncoderError> {
        if frame_count == 0 || !metadata.is_object() {
            return Err(EncoderError::InvalidMetadata);
        }
        let dsp = StereoEncoder::new(profile, sample_rate, None, None)?;
        let metadata = prepare_metadata(profile, metadata, &dsp)?;
        let writer = crate::BdsStreamWriter::new(
            WriterConfig { sample_rate, bit_depth, channels: 2, profile, frame_count },
            &metadata,
        )?;
        Ok(Self {
            dsp, packer: TernaryPacker::new(), writer,
            declared_frames: frame_count, processed_frames: 0,
            profile, dsp_flushed: false,
        })
    }

    pub fn profile(&self) -> Profile { self.profile }
    pub fn processed_frames(&self) -> u64 { self.processed_frames }
    pub fn declared_frames(&self) -> u64 { self.declared_frames }
    pub fn prefix(&self) -> Vec<u8> { self.writer.prefix() }
    pub fn left_stats(&self) -> &ModulatorStats { self.dsp.left_stats() }
    pub fn right_stats(&self) -> &ModulatorStats { self.dsp.right_stats() }

    /// Process a stereo PCM block and return only newly completed payload bytes.
    pub fn process(&mut self, left: &[f64], right: &[f64]) -> Result<Vec<u8>, EncoderError> {
        if left.len() != right.len() {
            return Err(EncoderError::Dsp(DspError::StereoLengthMismatch));
        }
        let next = self.processed_frames.checked_add(left.len() as u64)
            .ok_or(EncoderError::TooManyFrames)?;
        if next > self.declared_frames { return Err(EncoderError::TooManyFrames); }
        let symbols = self.dsp.process(left, right)?;
        let bytes = self.packer.push(&symbols)
            .map_err(|e| EncoderError::Dsp(DspError::Modulator(e)))?;
        self.writer.write_payload(&bytes)?;
        self.processed_frames = next;
        Ok(bytes)
    }

    /// Drain interpolation latency and append the matching FIR tail. Call before
    /// stats_json() in browser workflows so telemetry includes the final symbols.
    pub fn flush_dsp(&mut self) -> Result<Vec<u8>, EncoderError> {
        if self.processed_frames != self.declared_frames {
            return Err(EncoderError::FrameCountMismatch);
        }
        if self.dsp_flushed { return Ok(Vec::new()); }
        let symbols = self.dsp.flush()?;
        let bytes = self.packer.push(&symbols)
            .map_err(|e| EncoderError::Dsp(DspError::Modulator(e)))?;
        self.writer.write_payload(&bytes)?;
        self.dsp_flushed = true;
        Ok(bytes)
    }

    /// Return the final header followed by any not-yet-emitted drain/padding bytes.
    /// The caller appends these bytes and patches the header at offset zero.
    pub fn finalize(mut self) -> Result<Vec<u8>, EncoderError> {
        if self.processed_frames != self.declared_frames {
            return Err(EncoderError::FrameCountMismatch);
        }
        let drain_bytes = if self.dsp_flushed { Vec::new() } else { self.flush_dsp()? };
        let tail = self.packer.finish()
            .map_err(|e| EncoderError::Dsp(DspError::Modulator(e)))?;
        self.writer.write_payload(&tail.bytes)?;
        let header = self.writer.finalize()?;
        let mut result = Vec::with_capacity(header.len() + drain_bytes.len() + tail.bytes.len());
        result.extend_from_slice(&header);
        result.extend_from_slice(&drain_bytes);
        result.extend_from_slice(&tail.bytes);
        Ok(result)
    }
}


/// High-level bounded-memory DSF → PCM → BDS8 stream encoder.
/// It preserves the existing BDS1 v1 container and emits source/conversion
/// provenance in JSON metadata. The caller reads all DSF blocks, flushes the
/// DSD aligner, then optionally drains BDS interpolation before finalization.
pub struct DsfBdsStreamEncoder<R: Read> {
    dsf: DsfToPcm<R>,
    bds: BdsStreamEncoder,
    dsd_flushed: bool,
}
impl<R: Read> DsfBdsStreamEncoder<R> {
    pub fn new(input: R, bit_depth: u8, mut metadata: Value) -> Result<Self, EncoderError> {
        let dsf = DsfToPcm::new(input)?;
        let info = dsf.reader.info;
        let mapping = dsd_rate_mapping(info.sample_rate_hz)?;
        let dsd_metadata = dsf.conversion_metadata()?;
        let object = metadata.as_object_mut().ok_or(EncoderError::InvalidMetadata)?;
        for key in ["source", "conversion"] {
            let value = dsd_metadata.get(key).cloned().ok_or(EncoderError::InvalidMetadata)?;
            if let Some(existing) = object.get(key) {
                if existing != &value { return Err(EncoderError::InvalidMetadata); }
            } else {
                object.insert(key.to_owned(), value);
            }
        }
        let bds = BdsStreamEncoder::new(
            Profile::Bds8, mapping.pcm_rate_hz, bit_depth,
            info.nominal_pcm_frames, metadata,
        )?;
        Ok(Self { dsf, bds, dsd_flushed: false })
    }

    pub fn prefix(&self) -> Vec<u8> { self.bds.prefix() }
    pub fn source_dsd_rate_hz(&self) -> u32 { self.dsf.reader.info.sample_rate_hz }
    pub fn target_pcm_rate_hz(&self) -> Result<u32, EncoderError> {
        Ok(dsd_rate_mapping(self.source_dsd_rate_hz())?.pcm_rate_hz)
    }
    pub fn declared_frames(&self) -> u64 { self.bds.declared_frames() }
    pub fn processed_frames(&self) -> u64 { self.bds.processed_frames() }
    pub fn left_stats(&self) -> &ModulatorStats { self.bds.left_stats() }
    pub fn right_stats(&self) -> &ModulatorStats { self.bds.right_stats() }

    /// Read and encode one DSF channel-block pair. Some blocks legitimately
    /// produce no aligned PCM until the finite-stream look-ahead is available.
    pub fn process_next_block(&mut self) -> Result<Option<Vec<u8>>, EncoderError> {
        if self.dsd_flushed { return Err(EncoderError::Dsd(DsdError::ProcessAfterFlush)); }
        match self.dsf.process_next_aligned_block()? {
            Some(block) => Ok(Some(self.bds.process(&block.left, &block.right)?)),
            None => Ok(None),
        }
    }

    /// Complete DSD FIR delay compensation and feed the remaining nominal PCM.
    /// All DSF channel blocks must have been consumed before this call.
    pub fn flush_dsd(&mut self) -> Result<Vec<u8>, EncoderError> {
        if self.dsd_flushed { return Ok(Vec::new()); }
        let block = self.dsf.flush_aligned()?;
        let bytes = self.bds.process(&block.left, &block.right)?;
        self.dsd_flushed = true;
        Ok(bytes)
    }

    /// Drain BDS interpolation after all aligned DSD-derived PCM has been fed.
    pub fn flush_dsp(&mut self) -> Result<Vec<u8>, EncoderError> {
        if !self.dsd_flushed { return Err(EncoderError::Dsd(DsdError::InputNotExhausted)); }
        self.bds.flush_dsp()
    }

    pub fn finalize(self) -> Result<Vec<u8>, EncoderError> {
        if !self.dsd_flushed { return Err(EncoderError::Dsd(DsdError::InputNotExhausted)); }
        self.bds.finalize()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{parse_bds, BdsStreamReader};
    use std::io::Cursor;

    fn tone(frames: usize, amplitude: f64, bin: usize) -> Vec<f64> {
        (0..frames).map(|n| amplitude * (2.0 * std::f64::consts::PI
            * bin as f64 * n as f64 / frames as f64).sin()).collect()
    }

    #[test]
    fn chunked_stereo_encode_writes_parseable_legacy_bds() {
        let frames = 256;
        let left = tone(frames, 0.12, 7);
        let right = tone(frames, 0.08, 5);
        let metadata = serde_json::json!({"source":{"kind":"pcm","sample_rate":44_100}});
        let mut encoder = BdsEncoder::new(Profile::Bds4, 44_100, 24, frames as u64, metadata).unwrap();
        encoder.process(&left[..1], &right[..1]).unwrap();
        encoder.process(&left[1..79], &right[1..79]).unwrap();
        encoder.process(&left[79..], &right[79..]).unwrap();
        assert_eq!(encoder.processed_frames(), frames as u64);
        let bytes = encoder.finalize().unwrap();
        let parsed = parse_bds(&bytes).unwrap();
        assert_eq!(parsed.header.sample_rate, 44_100);
        assert_eq!(parsed.header.bit_depth, 24);
        assert_eq!(parsed.header.channels, 2);
        assert_eq!(parsed.header.osr, 32);
        assert_eq!(parsed.header.frame_count, frames as u64);
        assert_eq!(parsed.metadata["codec"], "BDS");
        assert_eq!(parsed.metadata["profile"], "BDS4");
        assert_eq!(parsed.metadata["osr"], 32);
        assert_eq!(parsed.payload.len() as u64, parsed.header.payload_size);

        let mut whole_encoder = BdsEncoder::new(
            Profile::Bds4, 44_100, 24, frames as u64,
            serde_json::json!({"source":{"kind":"pcm","sample_rate":44_100}}),
        ).unwrap();
        whole_encoder.process(&left, &right).unwrap();
        assert_eq!(whole_encoder.finalize().unwrap(), bytes);

        let mut reader = BdsStreamReader::new(Cursor::new(bytes)).unwrap();
        let mut chunk = [0u8; 257];
        while reader.read_payload_chunk(&mut chunk).unwrap() > 0 {}
        reader.finish().unwrap();
    }

    #[test]
    fn streaming_encoder_matches_in_memory_bds_byte_for_byte() {
        let frames = 257;
        let left = tone(frames, 0.19, 11);
        let right = tone(frames, 0.13, 7);
        let metadata = serde_json::json!({"source":{"kind":"pcm","sample_rate":44_100}});
        let mut buffered = BdsEncoder::new(
            Profile::Bds4, 44_100, 24, frames as u64, metadata.clone(),
        ).unwrap();
        let mut streaming = BdsStreamEncoder::new(
            Profile::Bds4, 44_100, 24, frames as u64, metadata,
        ).unwrap();
        let mut assembled = streaming.prefix();
        for (start, end) in [(0, 1), (1, 73), (73, 129), (129, 256), (256, 257)] {
            buffered.process(&left[start..end], &right[start..end]).unwrap();
            assembled.extend(streaming.process(&left[start..end], &right[start..end]).unwrap());
        }
        let final_parts = streaming.finalize().unwrap();
        assembled[..44].copy_from_slice(&final_parts[..44]);
        assembled.extend_from_slice(&final_parts[44..]);
        assert_eq!(assembled, buffered.finalize().unwrap());
    }

    #[test]
    fn encoder_rejects_excess_frames_and_incomplete_finalize() {
        let metadata = serde_json::json!({});
        let mut encoder = BdsEncoder::new(Profile::Bds8, 32_000, 16, 2, metadata.clone()).unwrap();
        assert_eq!(encoder.process(&[0.0, 0.0, 0.0], &[0.0, 0.0, 0.0]), Err(EncoderError::TooManyFrames));
        assert_eq!(encoder.process(&[0.0], &[0.0]), Ok(()));
        assert_eq!(encoder.finalize(), Err(EncoderError::FrameCountMismatch));
        assert!(matches!(
            BdsEncoder::new(Profile::Bds4, 32_000, 16, 2, metadata),
            Err(EncoderError::Dsp(DspError::InvalidProfileRate))
        ));
    }
    #[test]
    fn short_finite_files_keep_exact_bds1_payload_geometry_for_both_profiles() {
        for (profile, rate) in [(Profile::Bds4, 44_100), (Profile::Bds8, 48_000)] {
            let frames = 3usize;
            let left = tone(frames, 0.12, 1);
            let right = tone(frames, 0.08, 1);
            let metadata = serde_json::json!({"source":{"kind":"pcm","sample_rate":rate}});
            let mut buffered = BdsEncoder::new(profile, rate, 24, frames as u64, metadata.clone()).unwrap();
            buffered.process(&left, &right).unwrap();
            let expected = buffered.finalize().unwrap();
            let parsed = parse_bds(&expected).unwrap();
            assert_eq!(parsed.header.frame_count, frames as u64);
            assert_eq!(parsed.header.payload_size, (frames as u64 * 2 * profile.osr() as u64).div_ceil(5));

            let mut stream = BdsStreamEncoder::new(profile, rate, 24, frames as u64, metadata).unwrap();
            let mut assembled = stream.prefix();
            assembled.extend(stream.process(&left, &right).unwrap());
            let drain = stream.flush_dsp().unwrap();
            assembled.extend(drain);
            let final_parts = stream.finalize().unwrap();
            assembled[..44].copy_from_slice(&final_parts[..44]);
            assembled.extend_from_slice(&final_parts[44..]);
            assert_eq!(assembled, expected);
        }
    }

    fn push_u32le(out: &mut Vec<u8>, value: u32) { out.extend_from_slice(&value.to_le_bytes()); }
    fn push_u64le(out: &mut Vec<u8>, value: u64) { out.extend_from_slice(&value.to_le_bytes()); }

    fn tiny_stereo_dsf() -> Vec<u8> {
        let block_size = 4u32;
        let sample_count = 65u64;
        let blocks = sample_count.div_ceil((block_size * 8) as u64);
        let data_bytes = blocks * block_size as u64 * 2;
        let data_chunk_size = 12 + data_bytes;
        let file_size = 28 + 52 + data_chunk_size;
        let mut out = Vec::new();
        out.extend_from_slice(b"DSD ");
        push_u64le(&mut out, 28);
        push_u64le(&mut out, file_size);
        push_u64le(&mut out, 0);
        out.extend_from_slice(b"fmt ");
        push_u64le(&mut out, 52);
        push_u32le(&mut out, 1);
        push_u32le(&mut out, 0);
        push_u32le(&mut out, 2);
        push_u32le(&mut out, 2);
        push_u32le(&mut out, 2_822_400);
        push_u32le(&mut out, 1);
        push_u64le(&mut out, sample_count);
        push_u32le(&mut out, block_size);
        push_u32le(&mut out, 0);
        out.extend_from_slice(b"data");
        push_u64le(&mut out, data_chunk_size);
        for block in 0..blocks {
            out.extend_from_slice(&[0x55 ^ block as u8, 0xaa, 0x0f, 0xf0]);
            out.extend_from_slice(&[0xaa ^ block as u8, 0x55, 0xf0, 0x0f]);
        }
        out
    }

    #[test]
    fn dsf_stream_encoder_converts_to_bds8_without_whole_pcm_buffering() {
        let mut encoder = DsfBdsStreamEncoder::new(
            Cursor::new(tiny_stereo_dsf()), 24, serde_json::json!({"tag":"dsf-stream-test"}),
        ).unwrap();
        assert_eq!(encoder.source_dsd_rate_hz(), 2_822_400);
        assert_eq!(encoder.target_pcm_rate_hz().unwrap(), 192_000);
        let mut assembled = encoder.prefix();
        while let Some(bytes) = encoder.process_next_block().unwrap() {
            assembled.extend(bytes);
        }
        assembled.extend(encoder.flush_dsd().unwrap());
        assembled.extend(encoder.flush_dsp().unwrap());
        let final_parts = encoder.finalize().unwrap();
        assembled[..44].copy_from_slice(&final_parts[..44]);
        assembled.extend_from_slice(&final_parts[44..]);
        let parsed = parse_bds(&assembled).unwrap();
        assert_eq!(parsed.header.sample_rate, 192_000);
        assert_eq!(parsed.header.bit_depth, 24);
        assert_eq!(parsed.header.channels, 2);
        assert_eq!(parsed.header.osr, 64);
        assert_eq!(parsed.header.frame_count, 5);
        assert_eq!(parsed.metadata["source"]["container"], "DSF");
        assert_eq!(parsed.metadata["conversion"]["ratio_up"], 10);
        assert_eq!(parsed.metadata["conversion"]["ratio_down"], 147);
        assert_eq!(parsed.metadata["latency"]["interpolator_advance_frames"], 51);
    }

}
