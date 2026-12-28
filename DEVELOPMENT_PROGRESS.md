name: Rust CI # BDS1 v1 .bds compatibility checks

on:
  push:
    paths:
      - "rust/**"
      - "tools/**"
      - ".github/workflows/rust.yml"
  pull_request:
    paths:
      - "rust/**"
      - ".github/workflows/rust.yml"
  workflow_dispatch:

jobs:
  test:
    name: Format, lint, and test
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: rust
    steps:
      - uses: actions/checkout@v4
      - uses: dtolnay/rust-toolchain@stable
        with:
          components: rustfmt, clippy
      - name: Format sources in CI workspace
        run: cargo fmt --all
      - name: Run tests
        run: cargo test --all-targets
      - name: Run Clippy
        run: cargo clippy --all-targets -- -D warnings
      - name: Test deterministic DSP stimulus generators
        run: python3 -m unittest discover -s ../tools -p 'test_*.py' -v
      - name: Run reference DSP baseline matrix
        run: python3 ../tools/reference_dsp.py --frames 256
      - name: Measure experimental end-to-end coherent-tone matrix
        run: python3 ../tools/measure_end_to_end.py --frames 1024 --warmup 512
      - name: Measure experimental modulator amplitude and idle stability
        run: python3 ../tools/measure_modulator_stability.py
      - name: Measure experimental two-tone modulator intermodulation
        run: python3 ../tools/measure_modulator_intermod.py
      - name: Measure experimental raw-symbol frequency and PSD matrix
        run: python3 ../tools/measure_modulator_psd.py
      - name: Measure experimental reconstructed-PCM frequency and level matrix
        run: python3 ../tools/measure_end_to_end_matrix.py --frames 256 --warmup 256
      - name: Measure reconstruction decimation alias rejection
        run: python3 ../tools/measure_alias_rejection.py
      - name: Measure impulse and chirp transient response
        run: python3 ../tools/measure_transient_response.py
      - name: Measure long-record modulator stability
        run: python3 ../tools/measure_long_run_stability.py
      - name: Sweep experimental low-level feedback pole candidates
        run: python3 ../tools/measure_low_level_candidates.py --record-symbols 8192
      - name: Compare first- and second-order feedback topologies through reconstructed PCM
        run: python3 ../tools/measure_topology_comparison.py --frames 256 --warmup 256
      - name: Benchmark chunked Python reference pipeline
        run: python3 ../tools/benchmark_reference.py --frames 512 --chunk-frames 128

 
### Phase-expanded feedback topology screening (2026-12-28)
- Extended the end-to-end coherent-tone runner to accept explicit per-channel phase offsets and record them in its measurement output.
- Expanded the feedback topology comparison from 48 to 96 reconstructed-PCM cases by repeating each point at 0 and π/2 left-channel phase, with a fixed right-channel offset.
- Added a regression assertion for the phase dimension and updated the experimental documentation. No coefficients or BDS1 container fields changed.
- CI validation for this expanded matrix is pending; these remain short-window screening measurements only.
