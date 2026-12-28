# BDS-Next DSP Requirements

**Status:** design and validation checklist. Filter coefficients and modulator topology are intentionally not frozen here.

## 1. Rate model

The encoder operates on PCM frames. For a given profile:

`symbol_rate = pcm_sample_rate × OSR`

- BDS4 uses OSR32 for ordinary PCM below 192 kHz.
- BDS8 uses OSR64 for ordinary PCM at or above 192 kHz and for all DSD-derived PCM.

All rate calculations must use checked wide-integer arithmetic. The implementation must reject values that exceed validated DSP, container, or runtime limits rather than overflow.

## 2. DSD-to-PCM conversion

Required targets:
- DSD64 → 192 kHz
- DSD128 → 384 kHz
- DSD256 → 768 kHz
- DSD512 → 1.536 MHz

The nominal conversion ratio for each standard pair is 10/147. A rational resampler must be designed around that ratio and the actual input clock.

Required measurements:
- passband edge and ripple;
- transition-band width;
- stopband attenuation;
- alias rejection;
- ultrasonic DSD noise attenuation;
- impulse response and pre/post-ringing;
- DC offset and drift;
- peak level, headroom, and clipping;
- behavior across silence, tones, sweeps, and full-scale material.

DSD noise shaping can place substantial energy above the audible band. The converter must attenuate this safely before it reaches later stages; simply reinterpreting DSD bits as PCM is invalid.

## 3. OSR32 and OSR64 are separate validation targets

OSR64 is not assumed to be a simple multiplier change to an OSR32 implementation. Each profile needs a validated combination of:
- interpolation/oversampling filter;
- modulator topology and coefficients;
- quantizer and state scaling;
- overload handling;
- reconstruction/decoder filter.

Stability and spectral behavior must be checked over the full supported input-rate range. Coefficients designed for 48 kHz must not be reused at other rates without a documented normalized-frequency analysis.

## 4. Quality metrics

Report at minimum:
- peak and true-peak estimate where applicable;
- RMS level and DC offset;
- clipping/overload count;
- frequency response;
- passband ripple;
- noise floor and in-band noise;
- THD+N for suitable test signals;
- channel crosstalk and stereo balance;
- null/residual analysis against a reference path.

Measurements must state signal bandwidth, weighting, window, FFT size, sample rate, and test conditions. Listening tests complement objective measurements; neither substitutes for the other.

## 5. Playback considerations

Codec sample-rate support is separate from browser/device output support. Browser AudioContext and output hardware may resample or reject high rates. The application must report the actual playback path and must not imply bit-perfect output without verifying it.

For high symbol rates, use bounded worker queues, chunking, and performance profiling. Real-time performance is a measured capability, not a design assumption.
