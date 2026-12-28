//! Stateful end-to-end BDS1 v1 encoder orchestration.
//!
//! The API writes the existing .bds container. DSP coefficients are still
//! experimental; callers must not interpret successful encoding as quality
//! certification.

use crate::dsp::{DspError, StereoEncoder};
use crate::modulator::{ModulatorStats, TernaryPacker};
use crate::{BdsWriter, Error as ContainerError, Profile, WriterConfig};
use serde_json::Value;
use std::io::Cursor;

#[derive(Debug, Clone, PartialEq)]
pub enum EncoderError {
    Dsp(DspError),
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
    expected_symbols: u64,
    symbols_written: u64,
    skip_symbols_remaining: u64,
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
        let expected_symbols = frame_count.checked_mul(2)
            .and_then(|value| value.checked_mul(profile.osr() as u64))
            .ok_or(EncoderError::TooManyFrames)?;
        let skip_symbols_remaining = (dsp.interpolation_drop_frames() as u64)
            .checked_mul(2)
            .and_then(|value| value.checked_mul(profile.osr() as u64))
            .ok_or(EncoderError::TooManyFrames)?;
        let writer = BdsWriter::new(
            Cursor::new(Vec::new()),
            WriterConfig {
                sample_rate, bit_depth, channels: 2, profile, frame_count,
            },
            &metadata,
        )?;
        Ok(Self {
            dsp, packer: TernaryPacker::new(), writer: Some(writer),
            declared_frames: frame_count, processed_frames: 0,
            expected_symbols, symbols_written: 0, skip_symbols_remaining, profile,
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
        let skip = self.skip_symbols_remaining.min(symbols.len() as u64) as usize;
        self.skip_symbols_remaining -= skip as u64;
        let selected = &symbols[skip..];
        let next_symbols_written = self.symbols_written.checked_add(selected.len() as u64)
            .ok_or(EncoderError::TooManyFrames)?;
        if next_symbols_written > self.expected_symbols {
            return Err(EncoderError::FrameCountMismatch);
        }
        let bytes = self.packer.push(selected)
            .map_err(|e| EncoderError::Dsp(DspError::Modulator(e)))?;
        self.writer.as_mut().ok_or(EncoderError::AlreadyFinalized)?.write_payload(&bytes)?;
        self.symbols_written = next_symbols_written;
        self.processed_frames = next;
        Ok(())
    }

    /// Finalize the single contiguous BDS1 payload and patch its 44-byte header.
    pub fn finalize(mut self) -> Result<Vec<u8>, EncoderError> {
        if self.processed_frames != self.declared_frames {
            return Err(EncoderError::FrameCountMismatch);
        }
        let drain_symbols = self.dsp.flush()?;
        let skip = usize::try_from(self.skip_symbols_remaining)
            .map_err(|_| EncoderError::FrameCountMismatch)?;
        let needed = self.expected_symbols.checked_sub(self.symbols_written)
            .ok_or(EncoderError::FrameCountMismatch)?;
        let needed_usize = usize::try_from(needed).map_err(|_| EncoderError::FrameCountMismatch)?;
        let end = skip.checked_add(needed_usize).ok_or(EncoderError::FrameCountMismatch)?;
        if end > drain_symbols.len() { return Err(EncoderError::FrameCountMismatch); }
        let drain_bytes = self.packer.push(&drain_symbols[skip..end])
            .map_err(|e| EncoderError::Dsp(DspError::Modulator(e)))?;
        let writer = self.writer.as_mut().ok_or(EncoderError::AlreadyFinalized)?;
        writer.write_payload(&drain_bytes)?;
        self.symbols_written = self.expected_symbols;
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
    expected_symbols: u64,
    symbols_written: u64,
    skip_symbols_remaining: u64,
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
        let expected_symbols = frame_count.checked_mul(2)
            .and_then(|value| value.checked_mul(profile.osr() as u64))
            .ok_or(EncoderError::TooManyFrames)?;
        let skip_symbols_remaining = (dsp.interpolation_drop_frames() as u64)
            .checked_mul(2)
            .and_then(|value| value.checked_mul(profile.osr() as u64))
            .ok_or(EncoderError::TooManyFrames)?;
        let writer = crate::BdsStreamWriter::new(
            WriterConfig { sample_rate, bit_depth, channels: 2, profile, frame_count },
            &metadata,
        )?;
        Ok(Self {
            dsp, packer: TernaryPacker::new(), writer,
            declared_frames: frame_count, processed_frames: 0,
            expected_symbols, symbols_written: 0, skip_symbols_remaining,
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
        let skip = self.skip_symbols_remaining.min(symbols.len() as u64) as usize;
        self.skip_symbols_remaining -= skip as u64;
        let selected = &symbols[skip..];
        let next_symbols_written = self.symbols_written.checked_add(selected.len() as u64)
            .ok_or(EncoderError::TooManyFrames)?;
        if next_symbols_written > self.expected_symbols {
            return Err(EncoderError::FrameCountMismatch);
        }
        let bytes = self.packer.push(selected)
            .map_err(|e| EncoderError::Dsp(DspError::Modulator(e)))?;
        self.writer.write_payload(&bytes)?;
        self.symbols_written = next_symbols_written;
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
        let skip = usize::try_from(self.skip_symbols_remaining)
            .map_err(|_| EncoderError::FrameCountMismatch)?;
        let needed = self.expected_symbols.checked_sub(self.symbols_written)
            .ok_or(EncoderError::FrameCountMismatch)?;
        let needed_usize = usize::try_from(needed).map_err(|_| EncoderError::FrameCountMismatch)?;
        let end = skip.checked_add(needed_usize).ok_or(EncoderError::FrameCountMismatch)?;
        if end > symbols.len() { return Err(EncoderError::FrameCountMismatch); }
        let bytes = self.packer.push(&symbols[skip..end])
            .map_err(|e| EncoderError::Dsp(DspError::Modulator(e)))?;
        self.writer.write_payload(&bytes)?;
        self.symbols_written = self.expected_symbols;
        self.skip_symbols_remaining = 0;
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
}
