use bds_core::dsp::StereoDsp;
use bds_core::Profile;
use std::hint::black_box;
use std::time::Instant;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<String> = std::env::args().collect();
    if args.len() != 4 {
        return Err("usage: benchmark_dsp <BDS4|BDS8> <sample_rate_hz> <frames>".into());
    }
    let profile = match args[1].as_str() {
        "BDS4" => Profile::Bds4,
        "BDS8" => Profile::Bds8,
        _ => return Err("profile must be BDS4 or BDS8".into()),
    };
    let rate: u32 = args[2].parse()?;
    let frames: usize = args[3].parse()?;
    let mut dsp = StereoDsp::new(profile, rate, None, None)?;
    let left: Vec<f64> = (0..frames).map(|i| {
        0.12 * (2.0 * std::f64::consts::PI * 997.0 * i as f64 / rate as f64).sin()
    }).collect();
    let right: Vec<f64> = (0..frames).map(|i| {
        0.08 * (2.0 * std::f64::consts::PI * 613.0 * i as f64 / rate as f64 + 0.37).sin()
    }).collect();

    let start = Instant::now();
    let mut processed = 0usize;
    const chunk_frames: usize = 2048;
    for first in (0..frames).step_by(chunk_frames) {
        let end = (first + chunk_frames).min(frames);
        let block = dsp.process(&left[first..end], &right[first..end])?;
        processed += block.interleaved_symbols.len();
        black_box(block.left_pcm);
        black_box(block.right_pcm);
    }
    let tail = dsp.flush()?;
    black_box(tail.left_pcm);
    black_box(tail.right_pcm);
    let elapsed = start.elapsed().as_secs_f64();
    let throughput = frames as f64 / elapsed;
    let real_time_factor = throughput / rate as f64;
    println!(
        "{{\"profile\":\"{}\",\"sample_rate_hz\":{},\"source_frames\":{},\"chunk_frames\":{},\"elapsed_seconds\":{:.6},\"source_frames_per_second\":{:.2},\"real_time_factor\":{:.6},\"stereo_symbols_processed\":{}}}",
        args[1], rate, frames, chunk_frames, elapsed, throughput, real_time_factor, processed
    );
    Ok(())
}
