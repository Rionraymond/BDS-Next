# Low-level feedback pole sweep

**Status:** experimental raw-symbol exploration; no candidate is approved or substituted for the existing BDS4/BDS8 references.

## Purpose

The prior low-level matrix showed that the existing second-order error-feedback candidates have comparatively poor in-band residual at very small input levels. This sweep explores a deliberately bounded family of alternative linear feedback poles without modifying the established candidates.

For a recurrence with feedback coefficients (a) and (b), the homogeneous state polynomial is \\(z^2-az-b=0\\). The exploratory family chooses conjugate poles (r e^{\\pm j\\theta}), giving (a=2r\\cos(\\theta)) and (b=-r^2). All tested radii are below one. This establishes the poles of the unquantized homogeneous state recurrence only; it does not prove nonlinear quantizer-loop stability.

## Matrix

Run `python3 tools/measure_low_level_candidates.py`. The matrix compares each existing baseline against four exploratory pole pairs (radii 0.85 and 0.92; angles 0.08 and 0.16 radians), for both OSR32 and OSR64. Each candidate is tested at four low amplitudes (0.0003, 0.001, 0.003, 0.01 FS) and three coherent positions (10%, 30%, 45% of source Nyquist), using 8,192-symbol records. Total: 120 cases.

The report includes in-band and upper-band residual RMS relative to the measured fundamental, symbol-mean error, state peaks, and overload/clipping counters. The in-band residual includes all non-DC bins in the source band except the exact fundamental. The measurement is not standardized and remains a raw ternary-symbol diagnostic.

## Decision policy and limitations

- Existing baseline coefficients are unchanged.
- No automatic “winner” is promoted. A lower raw-symbol residual is only a screening result.
- A candidate must next pass a wider frequency/level/phase sweep, long-run and transient stress, and the complete interpolator → modulator → reconstruction path with delay alignment and tail handling.
- Reconstructed PCM residual, independent analyzer measurements, and listening tests are required before any quality claim.
- A pole radius below one does not guarantee bounded behavior for a nonlinear quantizer loop under all inputs.
- No dither is added; deterministic comparisons remain reproducible.

The CI run validates that the sweep and its regression tests execute. It does not certify audio fidelity or production readiness.


## Full CI sweep findings and metric correction

The complete workflow run #166 executed all 120 low-level cases and all pre-existing validation stages successfully. Reviewing the emitted matrix exposed a measurement-classification issue: several exploratory stable-pole cases produced no fundamental output (an all-zero or effectively inactive ternary stream). The earlier residual helper represented a zero fundamental as negative infinity dB, which could misleadingly look like an ideal residual.

The sweep now explicitly reports `tracking_valid`, nonzero-symbol fraction, and fundamental gain. Cases without a measurable fundamental are counted as `no_tone_tracking_case_count` and excluded from residual ranking; their relative residual fields are `null`, not negative infinity. This is a diagnostic correction, not a DSP improvement. The experimental pole candidates remain unapproved, and the existing baseline remains unchanged.
