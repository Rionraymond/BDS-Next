use bds_core::dsp::Profile;
use bds_core::encoder::BdsStreamEncoder;
use serde_json::json;
use std::time::Instant;

const SOURCE_FRAMES: usize = 4_096;
const CHUNK_FRAMES: usize = 2_048;

fn run_case(profile: Profile, sample_rate_hz: u32) -> Result<serde_json::Value, Box<dyn std::error::Error>> {
    let left: Vec<f64> = (0..SOURCE_FRAMES)
        .map(|i| 0.1 * (2.0 * std::f64::consts::PI * 997.0 * i as f64 / sample_rate_hz as f64).sin())
        .collect();
    let right: Vec<f64> = (0..SOURCE_FRAMES)
        .map(|i| 0.08 * (2.0 * std::f64::consts::PI * 1499.0 * i as f64 / sample_rate_hz as f64 + 0.37).sin())
        .collect();
    let profile_name = match profile { Profile::Bds4 => "BDS4", Profile::Bds8 => "BDS8" };
    let metadata = json!({"source":{"kind":"synthetic-benchmark","sample_rate_hz":sample_rate_hz}});
    let mut encoder = BdsStreamEncoder::new(
        profile, sample_rate_hz, 24, SOURCE_FRAMES as u64, metadata,
    )?;
    let prefix_bytes = encoder.prefix().len();
    let started = Instant::now();
    let mut payload_bytes = 0usize;
    for first in (0..SOURCE_FRAMES).step_by(CHUNK_FRAMES) {
        let end = (first + CHUNK_FRAMES).min(SOURCE_FRAMES);
        payload_bytes += encoder.process(&left[first..end], &right[first..end])?.len();
    }
    let left_overload_count = encoder.left_stats().overload_count;
    let right_overload_count = encoder.right_stats().overload_count;
    let final_parts = encoder.finalize()?;
    let final_tail_bytes = final_parts.len().saturating_sub(44);
    let elapsed = started.elapsed().as_secs_f64();
    let total_file_bytes = prefix_bytes + payload_bytes + final_tail_bytes;
    let frames_per_second = SOURCE_FRAMES as f64 / elapsed;
    let real_time_factor = frames_per_second / sample_rate_hz as f64;
    Ok(json!({
        "profile": profile_name,
        "sample_rate_hz": sample_rate_hz,
        "source_frames": SOURCE_FRAMES,
        "chunk_frames": CHUNK_FRAMES,
        "elapsed_seconds": elapsed,
        "source_frames_per_second": frames_per_second,
        "real_time_factor": real_time_factor,
        "prefix_bytes": prefix_bytes,
        "payload_bytes": payload_bytes + final_tail_bytes,
        "output_file_bytes": total_file_bytes,
        "left_overload_count": left_overload_count,
        "right_overload_count": right_overload_count
    }))
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let cases = vec![
        run_case(Profile::Bds4, 44_100)?,
        run_case(Profile::Bds8, 48_000)?,
        run_case(Profile::Bds8, 192_000)?,
        run_case(Profile::Bds8, 1_536_000)?,
    ];
    println!("{}", json!({
        "status": "production_bds_stream_encoder_benchmark",
        "warning": "Synthetic PCM throughput only; does not certify audio quality or finite-file latency semantics.",
        "cases": cases
    }));
    Ok(())
}
