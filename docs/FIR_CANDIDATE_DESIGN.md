# FIR Interpolator Candidate Design

**Status:** active experimental coefficient design; no profile is production-approved.

## Current design geometry

- OSR32 and OSR64 are designed independently with a Kaiser-windowed sinc low-pass prototype.
- The default source-rate-aware design places the passband edge at the declared source cutoff (the source Nyquist limit when no explicit cutoff is supplied) and begins the stopband at 1.1× that cutoff.
- An explicit source cutoff and transition width can be supplied; there is no universal 20 kHz ceiling.
- The Kaiser attenuation design target defaults to 80 dB.
- The even filter order is rounded upward to a multiple of 2 × OSR. This makes the linear-phase group delay an integer number of PCM frames, allowing the finite-file encoder to discard startup delay and append the matching FIR tail without changing BDS frame/channel/phase alignment.
- Coefficients are scaled to DC gain = OSR for zero-stuffing interpolation.
- The same order rule is implemented in the Python reference and Rust encoder and checked with golden-tap fixtures.

## Resource estimate

The deterministic estimator in tools/fir_cost.py reports the arithmetic implied by the current default FIR geometry. For stereo f64 processing:

| Profile | Taps | Coefficient storage | FIR history / channel | Stereo MAC/s at 48 kHz | Group delay at 48 kHz |
|---|---:|---:|---:|---:|---:|
| BDS4 / OSR32 | 3,265 | 25.51 KiB | 102 input samples | 0.3134 GMAC/s | 1.0625 ms |
| BDS8 / OSR64 | 6,529 | 51.01 KiB | 102 input samples | 0.6268 GMAC/s | 1.0625 ms |

BDS8 DSD-derived extreme-rate costs remain substantial: at 1.536 MHz PCM, the current geometry implies about **20.057 GMAC/s stereo** and 0.0332 ms linear-phase group delay. At 768 kHz it implies about **10.029 GMAC/s stereo** and 0.0664 ms delay. These are arithmetic estimates, not measured CPU throughput; they exclude modulator, packing, memory traffic, decoder, and browser overhead.

## Validation still required

The sampled FFT response and existing deterministic matrices are numerical candidate checks, not formal worst-case proofs. Before a production release:
1. verify dense response including edge extrema and passband ripple across all supported PCM rates;
2. measure image rejection and alias rejection in the complete polyphase implementation;
3. compare direct and polyphase outputs against a high-precision reference;
4. test impulse alignment, chunk boundaries, phase, DC, full-scale headroom, and all supported rates;
5. profile CPU and memory for BDS4 and BDS8 separately, including DSD-derived rates;
6. qualify reconstructed PCM fidelity and listening transparency.

The FIR is connected to the experimental Rust encoder, but these estimates and passing tests do not establish transparent, lossless, or production-quality audio.
