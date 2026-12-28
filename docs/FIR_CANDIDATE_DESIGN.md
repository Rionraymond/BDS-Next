# FIR Interpolator Candidate Design

**Status:** exploratory coefficient generator; no filter is approved or frozen.

## Current candidate geometry
- OSR32 and OSR64 are designed independently.
- Kaiser-windowed sinc low-pass prototype, odd tap count, symmetric linear phase.
- Target attenuation defaults to 80 dB.
- Provisional passband edge is 0.90 of input Nyquist; stopband edge is 1.10 of input Nyquist. These are engineering placeholders, not an approved audio-quality specification.
- Coefficients are scaled to DC gain=OSR for zero-stuffing interpolation.
- The generator reports passband ripple, stopband attenuation, DC gain, symmetry error, and linear-phase group delay.

## Important interpretation
The edge frequencies are mapped to the high-rate output normalized frequency by dividing the input-Nyquist fraction by 2*OSR. The transition width therefore becomes narrower as OSR increases. The estimated Kaiser order can become very large; report coefficient count, memory, multiply count, and delay before considering real-time use.

## Not approved for production
The Kaiser estimate is an initial design approximation. The sampled FFT response is a numerical candidate check, not a formal worst-case proof. Before freezing:
1. agree the passband/transition/stopband targets from the actual audio requirements;
2. verify dense response including edge extrema and passband ripple;
3. measure image rejection and alias rejection in a complete polyphase implementation;
4. compare direct and polyphase outputs against a high-precision reference;
5. test chunk boundaries, impulse alignment, phase, DC, full-scale headroom, and all supported sample rates;
6. profile CPU and memory for BDS4 and BDS8 separately.

The generated taps are not yet connected to the encoder and do not establish BDS fidelity.
