//! Experimental DSD 1-bit to PCM rational resampler.
//!
//! The converter uses the required 10/147 ratio and a Kaiser-windowed low-pass
//! FIR at the upsampled intermediate rate. It accepts unpacked +/-1 symbols or
//! DSF-style bytes (least-significant bit first). DSF container parsing,
//! channel-block deinterleaving and quality qualification remain separate work.

use std::f64::consts::PI;

pub const DSD_RATIO_UP: u64 = 10;
pub const DSD_RATIO_DOWN: u64 = 147;

#[derive(Debug, Clone, PartialEq)]
pub enum DsdError {
    UnsupportedNativeRate,
    InvalidFilterEdges,
    InvalidAttenuation,
    InvalidBits,
    CounterOverflow,
    ProcessAfterFlush,
}
impl std::fmt::Display for DsdError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::UnsupportedNativeRate => write!(f, "unsupported DSD rate; expected DSD64/128/256/512"),
            Self::InvalidFilterEdges => write!(f, "DSD filter edges must satisfy 0 < passband < stopband <= PCM Nyquist"),
            Self::InvalidAttenuation => write!(f, "DSD filter attenuation must be in [21, 140] dB"),
            Self::InvalidBits => write!(f, "DSD input symbols must be -1 or +1"),
            Self::CounterOverflow => write!(f, "DSD resampler counter overflow"),
            Self::ProcessAfterFlush => write!(f, "cannot process DSD after flush; reset first"),
        }
    }
}
impl std::error::Error for DsdError {}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct DsdRate {
    pub native_rate_hz: u32,
    pub pcm_rate_hz: u32,
}
pub fn dsd_rate_mapping(native_rate_hz: u32) -> Result<DsdRate, DsdError> {
    let pcm = match native_rate_hz {
        2_822_400 => 192_000,
        5_644_800 => 384_000,
        11_289_600 => 768_000,
        22_579_200 => 1_536_000,
        _ => return Err(DsdError::UnsupportedNativeRate),
    };
    Ok(DsdRate { native_rate_hz, pcm_rate_hz: pcm })
}

fn bessel_i0(x: f64) -> f64 {
    let mut total = 1.0;
    let mut term = 1.0;
    let y = x * x / 4.0;
    for k in 1..256 {
        let kf = k as f64;
        term *= y / (kf * kf);
        total += term;
        if term <= total * 1e-16 { break; }
    }
    total
}
fn kaiser_beta(a: f64) -> f64 {
    if a > 50.0 { 0.1102 * (a - 8.7) }
    else if a >= 21.0 { 0.5842 * (a - 21.0).powf(0.4) + 0.07886 * (a - 21.0) }
    else { 0.0 }
}
fn sinc(x: f64) -> f64 {
    if x.abs() < 1e-14 { 1.0 } else { (PI * x).sin() / (PI * x) }
}

#[derive(Debug, Clone)]
pub struct DsdFir {
    pub intermediate_rate_hz: u64,
    pub passband_edge_hz: f64,
    pub stopband_edge_hz: f64,
    pub attenuation_target_db: f64,
    /// Symmetric low-pass taps with DC gain equal to the interpolation factor 10.
    pub taps: Vec<f64>,
    pub group_delay_intermediate_samples: f64,
}
impl DsdFir {
    pub fn design(
        native_rate_hz: u32,
        passband_edge_hz: f64,
        stopband_edge_hz: f64,
        attenuation_db: f64,
    ) -> Result<Self, DsdError> {
        let _mapping = dsd_rate_mapping(native_rate_hz)?;
        if !attenuation_db.is_finite() || !(21.0..=140.0).contains(&attenuation_db) {
            return Err(DsdError::InvalidAttenuation);
        }
        let pcm_rate = native_rate_hz as f64 * DSD_RATIO_UP as f64 / DSD_RATIO_DOWN as f64;
        if !passband_edge_hz.is_finite() || !stopband_edge_hz.is_finite()
            || passband_edge_hz <= 0.0 || passband_edge_hz >= stopband_edge_hz
            || stopband_edge_hz > pcm_rate / 2.0 {
            return Err(DsdError::InvalidFilterEdges);
        }
        let intermediate_rate = (native_rate_hz as u64)
            .checked_mul(DSD_RATIO_UP).ok_or(DsdError::CounterOverflow)?;
        let fp = passband_edge_hz / intermediate_rate as f64;
        let fs = stopband_edge_hz / intermediate_rate as f64;
        let dw = 2.0 * PI * (fs - fp);
        let order_f = ((attenuation_db - 8.0) / (2.285 * dw)).ceil();
        if !order_f.is_finite() || order_f > (usize::MAX - 1) as f64 {
            return Err(DsdError::InvalidFilterEdges);
        }
        let mut order = order_f as usize;
        if order % 2 != 0 { order += 1; }
        let count = order.checked_add(1).ok_or(DsdError::CounterOverflow)?;
        let mid = order as f64 / 2.0;
        let cutoff = (fp + fs) / 2.0;
        let beta = kaiser_beta(attenuation_db);
        let denom = bessel_i0(beta);
        let mut taps = Vec::with_capacity(count);
        for n in 0..count {
            let m = n as f64 - mid;
            let ideal = 2.0 * cutoff * sinc(2.0 * cutoff * m);
            let normalized = m / mid;
            let window = bessel_i0(beta * (1.0 - normalized * normalized).max(0.0).sqrt()) / denom;
            taps.push(ideal * window);
        }
        let sum: f64 = taps.iter().sum();
        if !sum.is_finite() || sum.abs() < 1e-300 { return Err(DsdError::InvalidFilterEdges); }
        let scale = DSD_RATIO_UP as f64 / sum;
        for tap in &mut taps { *tap *= scale; }
        Ok(Self {
            intermediate_rate_hz: intermediate_rate,
            passband_edge_hz, stopband_edge_hz, attenuation_target_db: attenuation_db,
            group_delay_intermediate_samples: mid, taps,
        })
    }

    /// Magnitude response normalized to unity DC gain, useful for filter QA.
    pub fn response_magnitude(&self, frequency_hz: f64) -> f64 {
        let mid = self.group_delay_intermediate_samples;
        let sum: f64 = self.taps.iter().enumerate().map(|(i, tap)| {
            tap * (2.0 * PI * frequency_hz * (i as f64 - mid)
                / self.intermediate_rate_hz as f64).cos()
        }).sum();
        sum.abs() / DSD_RATIO_UP as f64
    }
}

#[derive(Debug, Clone)]
pub struct DsdPcmBlock {
    pub samples: Vec<f64>,
    pub input_bits_processed: u64,
    pub output_samples_emitted: u64,
}

#[derive(Debug, Clone)]
pub struct DsdToPcm {
    pub rate: DsdRate,
    pub filter: DsdFir,
    history: Vec<i8>,
    write_index: usize,
    input_count: u64,
    next_output_index: u64,
    flushed: bool,
}
impl DsdToPcm {
    pub fn new(
        native_rate_hz: u32,
        passband_edge_hz: f64,
        stopband_edge_hz: f64,
        attenuation_db: f64,
    ) -> Result<Self, DsdError> {
        let rate = dsd_rate_mapping(native_rate_hz)?;
        let filter = DsdFir::design(native_rate_hz, passband_edge_hz, stopband_edge_hz, attenuation_db)?;
        let history_len = filter.taps.len().div_ceil(DSD_RATIO_UP as usize) + 1;
        Ok(Self {
            rate, filter, history: vec![0; history_len], write_index: 0,
            input_count: 0, next_output_index: 0, flushed: false,
        })
    }

    pub fn default_for_rate(native_rate_hz: u32) -> Result<Self, DsdError> {
        let rate = dsd_rate_mapping(native_rate_hz)?;
        let passband = rate.pcm_rate_hz as f64 * 0.40;
        let stopband = rate.pcm_rate_hz as f64 * 0.50;
        Self::new(native_rate_hz, passband, stopband, 80.0)
    }

    pub fn reset(&mut self) {
        self.history.fill(0);
        self.write_index = 0;
        self.input_count = 0;
        self.next_output_index = 0;
        self.flushed = false;
    }

    /// Causal FIR group delay expressed in output PCM frames. The current
    /// stream API reports this latency; it does not yet compensate it.
    pub fn group_delay_output_frames(&self) -> f64 {
        self.filter.group_delay_intermediate_samples / DSD_RATIO_DOWN as f64
    }

    /// Number of PCM samples emitted before finite-stream FIR tail flushing.
    pub fn output_samples_emitted(&self) -> u64 { self.next_output_index }


    pub fn process_bits(&mut self, bits: &[i8]) -> Result<DsdPcmBlock, DsdError> {
        if self.flushed { return Err(DsdError::ProcessAfterFlush); }
        if bits.iter().any(|v| !matches!(v, -1 | 1)) { return Err(DsdError::InvalidBits); }
        self.input_count.checked_add(bits.len() as u64).ok_or(DsdError::CounterOverflow)?;
        let mut output = Vec::new();
        for &bit in bits {
            self.history[self.write_index] = bit;
            self.input_count += 1;
            let available = self.input_count.checked_mul(DSD_RATIO_UP)
                .ok_or(DsdError::CounterOverflow)?;
            self.emit_until(available, &mut output)?;
            self.write_index = (self.write_index + 1) % self.history.len();
        }
        Ok(DsdPcmBlock {
            samples: output, input_bits_processed: self.input_count,
            output_samples_emitted: self.next_output_index,
        })
    }

    /// Unpack DSF channel bytes in LSB-first order: bit 1 maps to +1, bit 0 to -1.
    pub fn process_dsf_bytes_lsb_first(&mut self, bytes: &[u8]) -> Result<DsdPcmBlock, DsdError> {
        let mut bits = Vec::with_capacity(bytes.len() * 8);
        for &byte in bytes {
            for shift in 0..8 { bits.push(if (byte >> shift) & 1 == 1 { 1 } else { -1 }); }
        }
        self.process_bits(&bits)
    }

    fn emit_until(&mut self, available_intermediate: u64, output: &mut Vec<f64>) -> Result<(), DsdError> {
        let last_input = self.input_count.saturating_sub(1);
        while self.next_output_index.checked_mul(DSD_RATIO_DOWN)
            .ok_or(DsdError::CounterOverflow)? < available_intermediate {
            let t = self.next_output_index * DSD_RATIO_DOWN;
            let max_n = (t / DSD_RATIO_UP).min(last_input);
            let oldest_intermediate = t.saturating_sub((self.filter.taps.len() - 1) as u64);
            let min_n = oldest_intermediate.div_ceil(DSD_RATIO_UP);
            let mut acc = 0.0;
            if self.input_count > 0 && min_n <= max_n {
                for n in min_n..=max_n {
                    let tap_index = (t - n * DSD_RATIO_UP) as usize;
                    if tap_index >= self.filter.taps.len() { continue; }
                    let age = (last_input - n) as usize;
                    let history_index = (self.write_index + self.history.len()
                        - (age % self.history.len())) % self.history.len();
                    acc += self.filter.taps[tap_index] * self.history[history_index] as f64;
                }
            }
            output.push(acc);
            self.next_output_index = self.next_output_index.checked_add(1)
                .ok_or(DsdError::CounterOverflow)?;
        }
        Ok(())
    }

    pub fn flush(&mut self) -> Result<DsdPcmBlock, DsdError> {
        if self.flushed {
            return Ok(DsdPcmBlock {
                samples: Vec::new(), input_bits_processed: self.input_count,
                output_samples_emitted: self.next_output_index,
            });
        }
        if self.input_count == 0 {
            self.flushed = true;
            return Ok(DsdPcmBlock {
                samples: Vec::new(), input_bits_processed: 0, output_samples_emitted: 0,
            });
        }
        let available = self.input_count.checked_mul(DSD_RATIO_UP)
            .and_then(|v| v.checked_add((self.filter.taps.len() - 1) as u64))
            .ok_or(DsdError::CounterOverflow)?;
        let mut output = Vec::new();
        // During process_bits(), write_index advances to the next free slot.
        // The convolution history accessor needs the last actual input as its
        // age-zero reference while draining the FIR tail.
        let next_write_index = self.write_index;
        self.write_index = (self.write_index + self.history.len() - 1) % self.history.len();
        let result = self.emit_until(available, &mut output);
        self.write_index = next_write_index;
        result?;
        self.flushed = true;
        Ok(DsdPcmBlock {
            samples: output, input_bits_processed: self.input_count,
            output_samples_emitted: self.next_output_index,
        })
    }
}

#[derive(Debug, Clone)]
pub struct StereoDsdPcmBlock {
    pub left: Vec<f64>,
    pub right: Vec<f64>,
    pub input_bits_processed_per_channel: u64,
}

#[derive(Debug, Clone)]
pub struct StereoDsdToPcm {
    pub left: DsdToPcm,
    pub right: DsdToPcm,
}
impl StereoDsdToPcm {
    pub fn new(
        native_rate_hz: u32,
        passband_edge_hz: f64,
        stopband_edge_hz: f64,
        attenuation_db: f64,
    ) -> Result<Self, DsdError> {
        Ok(Self {
            left: DsdToPcm::new(native_rate_hz, passband_edge_hz, stopband_edge_hz, attenuation_db)?,
            right: DsdToPcm::new(native_rate_hz, passband_edge_hz, stopband_edge_hz, attenuation_db)?,
        })
    }
    pub fn default_for_rate(native_rate_hz: u32) -> Result<Self, DsdError> {
        let rate = dsd_rate_mapping(native_rate_hz)?;
        Self::new(native_rate_hz, rate.pcm_rate_hz as f64 * 0.40,
            rate.pcm_rate_hz as f64 * 0.50, 80.0)
    }
    pub fn process_bits(&mut self, left: &[i8], right: &[i8]) -> Result<StereoDsdPcmBlock, DsdError> {
        if left.len() != right.len() { return Err(DsdError::InvalidBits); }
        if left.iter().chain(right).any(|v| !matches!(v, -1 | 1)) {
            return Err(DsdError::InvalidBits);
        }
        let l = self.left.process_bits(left)?;
        let r = self.right.process_bits(right)?;
        if l.samples.len() != r.samples.len() { return Err(DsdError::CounterOverflow); }
        Ok(StereoDsdPcmBlock {
            left: l.samples, right: r.samples,
            input_bits_processed_per_channel: l.input_bits_processed,
        })
    }
    pub fn process_dsf_bytes_lsb_first(
        &mut self, left: &[u8], right: &[u8],
    ) -> Result<StereoDsdPcmBlock, DsdError> {
        if left.len() != right.len() { return Err(DsdError::InvalidBits); }
        let l = self.left.process_dsf_bytes_lsb_first(left)?;
        let r = self.right.process_dsf_bytes_lsb_first(right)?;
        if l.samples.len() != r.samples.len() { return Err(DsdError::CounterOverflow); }
        Ok(StereoDsdPcmBlock {
            left: l.samples, right: r.samples,
            input_bits_processed_per_channel: l.input_bits_processed,
        })
    }
    pub fn flush(&mut self) -> Result<StereoDsdPcmBlock, DsdError> {
        let l = self.left.flush()?;
        let r = self.right.flush()?;
        if l.samples.len() != r.samples.len() { return Err(DsdError::CounterOverflow); }
        Ok(StereoDsdPcmBlock {
            left: l.samples, right: r.samples,
            input_bits_processed_per_channel: l.input_bits_processed,
        })
    }
}

pub fn unpack_dsf_byte_lsb_first(byte: u8) -> [i8; 8] {
    let mut output = [0i8; 8];
    for (shift, value) in output.iter_mut().enumerate() {
        *value = if (byte >> shift) & 1 == 1 { 1 } else { -1 };
    }
    output
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn dsd_rates_follow_exact_10_over_147_mapping() {
        for (native, pcm) in [
            (2_822_400, 192_000), (5_644_800, 384_000),
            (11_289_600, 768_000), (22_579_200, 1_536_000),
        ] {
            let mapping = dsd_rate_mapping(native).unwrap();
            assert_eq!(mapping.pcm_rate_hz, pcm);
            assert_eq!(native as u64 * 10, pcm as u64 * 147);
        }
        assert_eq!(dsd_rate_mapping(2_400_000), Err(DsdError::UnsupportedNativeRate));
    }

    #[test]
    fn dsf_byte_unpacking_is_lsb_first() {
        assert_eq!(unpack_dsf_byte_lsb_first(0b0000_0001), [1, -1, -1, -1, -1, -1, -1, -1]);
        assert_eq!(unpack_dsf_byte_lsb_first(0b1000_0000), [-1, -1, -1, -1, -1, -1, -1, 1]);
    }

    #[test]
    fn dsd_filter_is_symmetric_and_has_gain_ten() {
        let filter = DsdFir::design(2_822_400, 76_800.0, 96_000.0, 80.0).unwrap();
        assert_eq!(filter.taps.len() % 2, 1);
        assert!((filter.taps.iter().sum::<f64>() - 10.0).abs() < 1e-10);
        assert!(filter.taps.iter().zip(filter.taps.iter().rev())
            .all(|(a, b)| (a - b).abs() < 1e-14));
        assert!(filter.response_magnitude(0.0) > 0.999999);
        assert!(filter.response_magnitude(96_000.0) < 0.001);
    }

    #[test]
    fn rational_resampler_is_chunk_invariant_and_flushes_once() {
        let bits: Vec<i8> = (0..6000).map(|i| if (i * 17 + i / 11) % 5 < 2 { 1 } else { -1 }).collect();
        let mut whole = DsdToPcm::default_for_rate(2_822_400).unwrap();
        let mut whole_output = whole.process_bits(&bits).unwrap().samples;
        whole_output.extend(whole.flush().unwrap().samples);

        let mut chunked = DsdToPcm::default_for_rate(2_822_400).unwrap();
        let mut chunked_output = Vec::new();
        for chunk in [&bits[..13], &bits[13..1024], &bits[1024..4097], &bits[4097..]] {
            chunked_output.extend(chunked.process_bits(chunk).unwrap().samples);
        }
        chunked_output.extend(chunked.flush().unwrap().samples);
        assert_eq!(chunked_output, whole_output);
        assert!(chunked.flush().unwrap().samples.is_empty());
        assert!(chunked_output.iter().all(|v| v.is_finite()));
    }

    #[test]
    fn stereo_dsd_channels_have_independent_stream_state() {
        let mut stereo = StereoDsdToPcm::default_for_rate(2_822_400).unwrap();
        let left = vec![1; 4096];
        let right = vec![-1; 4096];
        let block = stereo.process_bits(&left, &right).unwrap();
        assert_eq!(block.left.len(), block.right.len());
        assert!(block.left.iter().all(|v| v.is_finite()));
        assert!(block.right.iter().all(|v| v.is_finite()));
        assert!(block.left.iter().zip(&block.right).any(|(l, r)| (l + r).abs() < 1e-12));
        let tail = stereo.flush().unwrap();
        assert_eq!(tail.left.len(), tail.right.len());
    }

    #[test]
    fn constant_dsd_stream_converges_to_unity_pcm() {
        let mut converter = DsdToPcm::default_for_rate(2_822_400).unwrap();
        let result = converter.process_bits(&vec![1; 20_000]).unwrap();
        assert!(result.samples.len() > 1000);
        let tail = &result.samples[result.samples.len() - 16..];
        for sample in tail { assert!((*sample - 1.0).abs() < 1e-5); }
    }
}
