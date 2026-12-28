# BDS-Next DSP Requirements

**Status:** design and validation checklist. No encoder profile is yet validated.

## 1. Profile and rate model

The encoder operates on PCM frames. For a given profile:

`symbol_rate = pcm_sample_rate × OSR`

| Profile | OSR | Ordinary PCM support |
|---|---:|---|
| BDS4 | 32× | 44,100–96,000 Hz inclusive |
| BDS8 | 64× | Any non-zero PCM sample rate, subject to separately measured implementation limits |

The profiles intentionally overlap from 44.1 to 96 kHz. Both must be selectable in that range. BDS8 is also mandatory for all DSD/DSF-derived PCM and ordinary PCM above 96 kHz. Do not infer profile solely from sample rate inside the overlap.

Examples, per channel:
- 44.1 kHz × 32 = 1.4112 MHz (BDS4)
- 48 kHz × 32 = 1.536 MHz (BDS4)
- 48 kHz × 64 = 3.072 MHz (BDS8)
- 96 kHz × 32 = 3.072 MHz (BDS4)
- 96 kHz × 64 = 6.144 MHz (BDS8)
- 192 kHz × 64 = 12.288 MHz (BDS8)
- 1.536 MHz × 64 = 98.304 MHz (BDS8, DSD512-derived)

All rate calculations must use checked wide-integer arithmetic. The format has no universal 192 kHz ceiling, but implementations must report measured DSP/runtime limits and reject unsupported workloads rather than overflow or silently resample.

## 2. PCM input and numerical handling

- Preserve ordinary PCM's native sample rate and source bit depth.
- Keep source rate/depth distinct from encoded PCM rate/depth.
- Do not silently upsample ordinary PCM.
- Convert integer and IEEE-float PCM to a documented normalized internal representation. The current Rust PCM block API accepts finite normalized source samples in [-1, 1].
- Reject NaN/Infinity and out-of-range source PCM before mutating either channel state.
- FIR interpolation can produce legitimate inter-sample overshoot. The current modulator accepts finite internal samples up to magnitude 2.0 without clamping; larger values are rejected. This is a transient tolerance, not a validated headroom policy.
- The legacy clipped_input_count statistic is a near-full-scale counter (magnitude >0.95); it does not mean samples were clipped. overload_count reports modulator state beyond its configured limit. The browser surfaces these counts but does not automatically reject an overloaded file.
- A complete headroom/DC/overload policy still requires full-scale transient and long-record qualification.
- Maintain independent channel state and deterministic channel/frame/phase ordering.
- Use checked arithmetic for frame counts, symbol counts, payload sizes, and offsets.

## 3. DSD-to-PCM conversion

Required targets:
- DSD64 → 192 kHz
- DSD128 → 384 kHz
- DSD256 → 768 kHz
- DSD512 → 1.536 MHz

The nominal conversion ratio for each standard pair is 10/147. A rational resampler must be designed around that ratio and the actual input clock. DSD must never be reinterpreted directly as PCM.

Required measurements:
- passband edge and ripple;
- transition-band width;
- stopband attenuation and alias rejection;
- ultrasonic DSD-noise attenuation;
- impulse response and pre/post-ringing;
- DC offset and drift;
- peak level, headroom, and clipping;
- behavior across silence, tones, sweeps, impulses, and full-scale material.

## 4. Audio-band response requirement

- Preserve a usable 20 kHz response for 44.1 kHz PCM input in both BDS4 and BDS8.
- The exploratory interpolation candidate uses a passband edge of 0.95× input Nyquist and stopband edge of 1.05× input Nyquist, with an 80 dB design target.
- At 44.1 kHz, 20 kHz is approximately 0.90703× input Nyquist, so it lies inside the specified passband edge.
- This edge choice is a minimum response requirement, not proof of end-to-end fidelity. Validate the complete interpolation, modulation, quantization, reconstruction and playback path at 20 kHz and across the audio band.
- Do not describe a profile as preserving 20 kHz until measured end-to-end response confirms the required amplitude tolerance, image rejection, and noise performance.

## 5. Independent profile validation

OSR64 is not assumed to be a simple multiplier change to an OSR32 implementation. Each profile needs a validated combination of:
- interpolation/oversampling filter;
- modulator topology and coefficients;
- quantizer and state scaling;
- overload handling;
- reconstruction/decoder filter.

Coefficients designed for one PCM rate must not be reused at another rate without normalized-frequency analysis and evidence. Check stability and spectral behavior at the profile's lowest, highest, and intermediate supported rates. BDS8 low-rate support is a real separate target, not merely a header acceptance rule.

## 6. Quality metrics

Report at minimum:
- peak and true-peak estimate where applicable;
- RMS level and DC offset;
- clipping/overload count;
- frequency response and passband ripple;
- noise floor and in-band noise;
- THD+N for suitable test signals;
- channel crosstalk and stereo balance;
- null/residual analysis against the reference path.

Measurements must state bandwidth, weighting, window, FFT size, sample rate, and test conditions. Listening tests complement objective measurements; neither substitutes for the other.

## 7. Playback and performance

Codec sample-rate support is separate from browser/device output support. Browser AudioContext and output hardware may resample or reject high rates. Report the actual playback path; do not imply bit-perfect output without verification.

Use bounded worker queues and chunking. Benchmark encode/decode throughput, peak memory, and latency per profile/rate/channel count. Real-time performance is a measured capability, not a design assumption.
