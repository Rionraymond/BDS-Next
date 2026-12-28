# Full Stereo DSP Reference Chain

**Status:** experimental offline reference. This is not a production encoder/decoder and does not establish audio fidelity.

The reference chain is now orchestrated as:

1. Independent left/right source-bandwidth-aware interpolation FIRs.
2. Independent stateful ternary modulation contexts.
3. Existing BDS frame/channel/phase symbol ordering.
4. Independent left/right FIR reconstruction and OSR decimation to the source PCM rate.

The new StereoEndToEndReference class connects the existing reference components without changing the BDS1 v1 .bds container. It returns reconstructed PCM samples and the intermediate symbol result for diagnostics. State is preserved across arbitrary process() chunk boundaries; reset() returns all encoder and reconstruction state to its initial condition. The pipeline exposes the combined interpolation/reconstruction FIR latency in source-rate samples. The current reference does not compensate that latency or flush the FIR tail; output frame count is preserved, but the first/last samples are not a delay-compensated offline render.

The reconstruction filter's passband and anti-alias transition follow the shared source-bandwidth policy. A finite FIR cannot provide a flat passband through Nyquist while also providing a finite transition before Nyquist. The no-metadata default retains 20 kHz at 44.1 kHz and higher rates when possible; lower input rates use a relative Nyquist margin. Trusted explicit source cutoffs override the default if a feasible transition remains.

## Test coverage

- BDS4 and BDS8 stereo output-frame counts and symbol counts.
- Finite reconstructed output and modulator overload diagnostics.
- Contiguous versus irregular-chunk output equality.
- Reset reproducibility.
- Component-level FIR tests cover DC gain, passband ripple, stopband attenuation, and transition feasibility.

## Limitations and next measurements

The modulator coefficients remain experimental. The tests establish orchestration and deterministic state continuity only. They do not establish THD+N, SNR, in-band noise, alias rejection of the complete chain, transient behavior, or real-time throughput. Next work is to add coherent-tone and swept-frequency full-chain measurements, quantify delay and response, then tune/compare modulator candidates using those measurements. No production or lossless claim is appropriate yet.
