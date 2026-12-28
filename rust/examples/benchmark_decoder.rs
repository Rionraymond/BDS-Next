use bds_core::decoder::BdsStreamDecoder;
use bds_core::encoder::BdsEncoder;
use bds_core::Profile;
use serde_json::json;
use std::io::Cursor;
use std::time::Instant;

const SOURCE_FRAMES: usize = 8_192;
const PAYLOAD_CHUNK_BYTES: usize = 64 * 1024;

fn run_case(profile: Profile, sample_rate_hz: u32) -> Result<serde_json::Value, Box<dyn std::error::Error>> {
    let left: Vec<f64> = (0..SOURCE_FRAMES)
        .map(|i| 0.12 * (2.0 * std::f64::consts::PI * 997.0 * i as f64 / sample_rate_hz as f64).sin())
        .collect();
    let right: Vec<f64> = (0..SOURCE_FRAMES)
        .map(|i| 0.09 * (2.0 * std::f64::consts::PI * 1499.0 * i as f64 / sample_rate_hz as f64 + 0.37).sin())
        .collect();
    let mut encoder = BdsEncoder::new(
        profile, sample_rate_hz, 24, SOURCE_FRAMES as u64,
        json!({"source":{"kind":"synthetic-decoder-benchmark","sample_rate_hz":sample_rate_hz}}),
    )?;
    encoder.process(&left, &right)?;
    let bds = encoder.finalize()?;

    let started = Instant::now();
    let mut decoder = BdsStreamDecoder::new(Cursor::new(&bds))?;
    let mut decoded_frames = 0usize;
    let mut max_block_frames = 0usize;
    while let Some(block) = decoder.read_next_block(PAYLOAD_CHUNK_BYTES)? {
        if block.left.len() != block.right.len()
            || block.left.iter().chain(&block.right).any(|sample| !sample.is_finite()) {
            return Err("decoder emitted invalid stereo PCM".into());
        }
        max_block_frames = max_block_frames.max(block.left.len());
        decoded_frames += block.left.len();
    }
    let elapsed = started.elapsed().as_secs_f64();
    if decoded_frames != SOURCE_FRAMES || decoder.frames_emitted() != SOURCE_FRAMES as u64 {
        return Err("decoder frame count differs from the BDS1 header".into());
    }
    let frames_per_second = decoded_frames as f64 / elapsed;
    Ok(json!({
        "profile": match profile { Profile::Bds4 => "BDS4", Profile::Bds8 => "BDS8" },
        "sample_rate_hz": sample_rate_hz,
        "source_frames": SOURCE_FRAMES,
        "payload_chunk_bytes": PAYLOAD_CHUNK_BYTES,
        "decoded_frames": decoded_frames,
        "max_returned_block_frames": max_block_frames,
        "elapsed_seconds": elapsed,
        "decoded_frames_per_second": frames_per_second,
        "real_time_factor": frames_per_second / sample_rate_hz as f64,
        "bds_file_bytes": bds.len()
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
        "status": "bounded_memory_bds1_decoder_benchmark",
        "warning": "Synthetic reconstruction throughput only; does not certify PCM transparency or real-time browser playback.",
        "cases": cases
    }));
    Ok(())
}
