# BDS-Next DSP Design Notes

**Status:** architecture proposal; not a frozen coefficient or quality specification.
**Scope:** BDS4 (OSR32) and BDS8 (OSR64) ternary-symbol encoder and matching reconstruction path.

## 1. Non-negotiable constraints

- Preserve the established BDS1 v1 ternary mapping and frame/channel/phase ordering. Internal DSP chunks do not create file-level container chunks.
- Keep BDS1 v1 as the target container and decoder compatibility baseline.
- BDS4 and BDS8 are independent DSP configurations, not an OSR constant toggle.
- BDS4 supports ordinary PCM from 44.1 through 96 kHz. BDS8 supports all non-zero PCM rates, including the low-rate range, and is mandatory for DSD-derived PCM and ordinary PCM above 96 kHz.
- Ordinary PCM is not resampled by default. DSD conversion is a separate stage before encoding.
- No lossless, bit-perfect, or real-time claims without reproducible tests.

## 2. Proposed processing pipeline

1. **Input adapter:** parse PCM format, rate, bit depth, channel count, and layout; reject unsupported/invalid input before DSP starts.
2. **Normalization:** convert integer or float samples to a documented internal floating-point range. Handle non-finite float values deterministically. Apply explicit headroom policy; never hide clipping with silent normalization.
3. **Interpolation:** use a profile-specific, linear-phase or otherwise justified polyphase FIR to generate OSR phases. Keep filter state across chunks. Coefficients must be generated/designed for the selected normalized passband and validated at every supported rate.
4. **Ternary modulator:** independent per-channel state, deterministic update order, ternary quantizer {-1, 0, +1}, bounded state diagnostics, and explicit overload detection. Candidate topology is not selected until stability and spectral sweeps pass.
5. **Packing:** pack five symbols per byte using the frozen existing BDS1 Radix-3 mapping. The final contiguous payload is packed in five-trit groups; only the final group is padded with neutral trits.
6. **Container writer:** stream packed payload blocks incrementally to the BDS1 writer. Keep DSP state and five-trit packing continuity across internal block boundaries.
7. **Decoder/reconstruction:** develop and validate a matching profile-specific reconstruction filter independently from the encoder. Verify amplitude, phase, passband, stopband, and latency.

## 3. Profile matrix

| Property | BDS4 | BDS8 |
|---|---:|---:|
| OSR | 32 | 64 |
| Ordinary PCM range | 44.1–96 kHz | Any non-zero rate, implementation limits measured |
| DSD-derived PCM | Not permitted | Required |
| Interpolation design | Independent | Independent |
| Modulator coefficients | To be designed/validated | To be designed/validated |
| Decoder filter | To be designed/validated | To be designed/validated |

Do not freeze the BDS8 coefficients by copying BDS4 coefficients or doubling a loop constant. For BDS8 at low PCM rates, validate normalized passband, modulator stability, idle tones, and output noise separately.

## 4. Numerical and state design

- Use f64 for initial reference simulation and coefficient verification; later optimize only after equivalence tests.
- Keep FIR delay state and modulator state in a persistent encoder context across calls.
- No per-sample heap allocation.
- Use explicit finite-value checks and documented state limits.
- Diagnostics should include peak state magnitude, overload count, clipping count, input peak, and output symbol distribution.
- A state clamp is a safety mechanism, not proof of stability. Any clamp activation must be reported and treated as a failed quality gate unless a documented operating envelope says otherwise.
- Keep left/right state independent; test channel isolation and anti-phase signals.
- Make output deterministic for identical input, profile, and configuration.

## 5. Reference simulator before optimized Rust/WASM

The executable baseline lives at `tools/reference_dsp.py`; run `python3 tools/reference_dsp.py --frames 4096` for the default exploratory matrix. CI runs a short 256-frame smoke matrix and `python3 -m unittest discover -s ../tools -p 'test_*.py' -v`. Stimuli are deterministic and contain no random noise. Stationary tones use integer DFT bins derived from the actual record length, so they are coherent with a rectangular FFT and have analytically known RMS. The set includes exact zero, ±0.25 FS DC, low/mid/upper coherent tones, a bounded three-tone composite, a linear-frequency chirp with analytically integrated phase, a midpoint impulse, and a 0.95 FS tone. Tone bins are kept below Nyquist at every tested rate. The generator records the intended test description in each `Case`.\n\nThe current simulator still uses only a first-order ternary error-feedback quantizer. It has no interpolation FIR, reconstruction filter, FFT metrics, or decoder. Therefore it is a stimulus and state smoke test, not a candidate production encoder and not evidence that either profile is validated. The short CI record length is only for regression coverage; it is not adequate for noise-floor, THD+N, or passband claims.\n\nThe complete reference model still needs to add: 
- deterministic synthetic input generation;
- coefficient inspection and stability sweeps;
- long-duration silence, DC, low-level tone, multitone, sweep, impulse, and near-full-scale tests;
- spectral analysis of in-band noise and shaped out-of-band noise;
- comparison of chunked and contiguous processing;
- decoder reconstruction and residual/null measurements.

Only move a candidate topology into the production Rust implementation after it passes its numerical and stability gates. Avoid tuning solely by subjective listening.

## 6. Initial test matrix

For BDS4: 44.1, 48, 88.2, and 96 kHz.
For BDS8: 8, 11.025, 16, 22.05, 32, 44.1, 48, 88.2, 96, 176.4, and 192 kHz, plus DSD-derived targets at 192, 384, 768, and 1,536 kHz.

At each practical rate, test mono and stereo, silence, DC, low-level tones, swept sine, multitone, impulse, and high-level/near-full-scale material. The 1.536 MHz BDS8 input is an extreme-throughput test; do not assume browser real-time operation.

## 7. Exit criteria

A profile is not validated until it has:
- documented topology and coefficients with reproducible generation;
- stable long-duration operation across its supported rate matrix;
- no unexplained state clamps or overloads;
- spectral and reconstruction metrics with stated test conditions;
- chunked/contiguous equivalence;
- deterministic golden vectors;
- successful BDS1 .bds round-trip and decoder interoperability tests;
- measured throughput and memory use.

This document deliberately does not select coefficients or claim a target SNR. Those decisions require simulation and measurements.
