# FIR Interpolator Candidate Design

**Status:** exploratory coefficient generator; no filter is approved or frozen.

## Current candidate geometry
- OSR32 and OSR64 are designed independently.
- Kaiser-windowed sinc low-pass prototype, odd tap count, symmetric linear phase.
- Target attenuation defaults to 80 dB.
- The current user-approved candidate target is passband edge 0.95 of input Nyquist and stopband edge 1.05 of input Nyquist, with at least 20 kHz retained at 44.1 kHz input. This remains a candidate target pending full system validation.
- Coefficients are scaled to DC gain=OSR for zero-stuffing interpolation.
- The generator reports passband ripple, stopband attenuation, DC gain, symmetry error, and linear-phase group delay.

## Important interpretation
The edge frequencies are mapped to the high-rate output normalized frequency by dividing the input-Nyquist fraction by 2*OSR. The transition width therefore becomes narrower as OSR increases. The estimated Kaiser order can become very large; report coefficient count, memory, multiply count, and delay before considering real-time use.

## Not approved for production
The Kaiser estimate is an initial design approximation. The sampled FFT response is a numerical candidate check, not a formal worst-case proof. Before freezing:
1. preserve at least 20 kHz at 44.1 kHz input and agree the remaining passband/transition/stopband targets;
2. verify dense response including edge extrema and passband ripple;
3. measure image rejection and alias rejection in a complete polyphase implementation;
4. compare direct and polyphase outputs against a high-precision reference;
5. test chunk boundaries, impulse alignment, phase, DC, full-scale headroom, and all supported sample rates;
6. profile CPU and memory for BDS4 and BDS8 separately.

The generated taps are not yet connected to the encoder and do not establish BDS fidelity.

## Candidate resource estimate (default 80 dB geometry)

The deterministic estimator in `tools/fir_cost.py` reports the arithmetic implied by the current candidate taps. For stereo f64 processing:

| Profile | Taps | Coefficient storage | FIR history / channel | Stereo MAC/s at 48 kHz | Group delay at 48 kHz |
|---|---:|---:|---:|---:|---:|
| BDS4 / OSR32 | 3,211 | 25.09 KiB | 100 input samples | 0.3083 GMAC/s | 1.0449 ms |
| BDS8 / OSR64 | 6,421 | 50.16 KiB | 100 input samples | 0.6164 GMAC/s | 1.0449 ms |

BDS8 DSD-derived extreme-rate costs are substantial: at 1.536 MHz PCM, the current candidate implies about **19.725 GMAC/s stereo** and 0.0327 ms linear-phase group delay. At 768 kHz it implies about 9.863 GMAC/s stereo and 0.0653 ms linear-phase group delay. These are arithmetic estimates, not measured CPU throughput; they exclude modulator, packing, memory traffic, decoder, and browser overhead. They indicate that high-rate real-time encoding cannot be assumed.

Run `python3 tools/fir_cost.py` to print the supported-rate estimate matrix. Coefficient memory assumes f64 storage; an optimized implementation may store other precisions only after numerical equivalence and spectral validation. The cost estimator does not make the current filter production-approved.
