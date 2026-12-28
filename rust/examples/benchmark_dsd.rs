use bds_core::dsd::DsdToPcm;
use serde_json::json;
use std::time::Instant;

const INPUT_BITS: usize = 1_048_576;
const CHUNK_BITS: usize = 4_096;

fn run_rate(native_rate_hz: u32) -> Result<serde_json::Value, Box<dyn std::error::Error>> {
    let bits: Vec<i8> = (0..INPUT_BITS)
        .map(|index| {
            let value = (index as u64)
                .wrapping_mul(1_103_515_245)
                .wrapping_add(12_345);
            if (value >> 16) & 1 == 0 { -1 } else { 1 }
        })
        .collect();
    let mut converter = DsdToPcm::default_for_rate(native_rate_hz)?;
    let nominal_frames = ((INPUT_BITS as u64 * 10) + 146) / 147;
    let group_delay = converter.group_delay_output_frames();
    let started = Instant::now();
    let mut output = Vec::new();
    for block in bits.chunks(CHUNK_BITS) {
        output.extend(converter.process_bits(block)?.samples);
    }
    output.extend(converter.flush()?.samples);
    let elapsed = started.elapsed().as_secs_f64();
    let output_finite = output.iter().all(|sample| sample.is_finite());
    let peak = output.iter().fold(0.0f64, |current, sample| current.max(sample.abs()));
    let rms = if output.is_empty() {
        0.0
    } else {
        (output.iter().map(|sample| sample * sample).sum::<f64>() / output.len() as f64).sqrt()
    };
    let bits_per_second = INPUT_BITS as f64 / elapsed;
    let real_time_factor = bits_per_second / native_rate_hz as f64;
    Ok(json!({
        "native_dsd_rate_hz": native_rate_hz,
        "pcm_rate_hz": converter.rate.pcm_rate_hz,
        "input_bits": INPUT_BITS,
        "chunk_bits": CHUNK_BITS,
        "filter_taps": converter.filter.taps.len(),
        "nominal_pcm_frames": nominal_frames,
        "output_frames_including_fir_tail": output.len(),
        "group_delay_output_frames": group_delay,
        "elapsed_seconds": elapsed,
        "input_bits_per_second": bits_per_second,
        "real_time_factor": real_time_factor,
        "output_finite": output_finite,
        "output_peak": peak,
        "output_rms": rms
    }))
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut cases = Vec::new();
    for rate in [2_822_400, 5_644_800, 11_289_600, 22_579_200] {
        cases.push(run_rate(rate)?);
    }
    println!("{}", json!({
        "status": "experimental_dsd_resampler_benchmark",
        "warning": "Synthetic deterministic bitstream; throughput only, not DSD audio-quality certification.",
        "cases": cases
    }));
    Ok(())
}
