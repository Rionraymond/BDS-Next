# Experimental Reconstruction and Decimation

**Status:** research reference only; not a production decoder or validated audio-quality claim.

## Purpose

The encoder interpolation FIR suppresses spectral images while raising PCM to the BDS modulator rate. The complementary decoder stage must low-pass the recovered ternary stream and decimate by the profile OSR to the original PCM rate. These are different filter jobs and must not share an assumed 20 kHz edge.

## Frequency policy

A finite anti-alias FIR needs a transition band that ends no later than output PCM Nyquist. It is therefore impossible to promise a flat passband all the way to Nyquist and also have a nonzero anti-alias transition below Nyquist.

- A trusted source/mastering cutoff is used as the reconstruction passband edge.
- An explicit transition width must fit between that cutoff and PCM Nyquist.
- Without an explicit cutoff, the reference reserves up to 10% of Nyquist for transition, while retaining a 20 kHz passband at 44.1 kHz and higher rates whenever the available Nyquist margin permits it. At lower rates, the passband is constrained by Nyquist. The stopband edge is Nyquist.
- A cutoff at or above Nyquist, or a transition extending beyond Nyquist, is rejected.
- DC gain is normalized to one. Linear-phase group delay in source-rate samples and the selected decimation phase are exposed. The decimation phase aligns the filter delay to the output sample grid; it does not remove the filter's latency.

Examples: 44.1 kHz PCM defaults to a 20 kHz passband edge and 22.05 kHz stopband edge; 48 kHz defaults to 21.6 kHz and 24 kHz; 96 kHz defaults to 43.2 kHz and 48 kHz. A trusted 40 kHz cutoff at 96 kHz PCM can use an 8 kHz transition ending at 48 kHz.

## Implementation boundary

TernaryReconstructor accepts only ternary symbols (-1, 0, +1), maintains bounded ring-buffer state across calls, applies the FIR, and emits one output sample per OSR input symbols. It does not parse .bds, unpack Radix-3 bytes, or claim to be a complete decoder. BDS1 v1 and its contiguous payload are unchanged.

## Validation

Tests cover unity DC gain, output count, chunk continuity, reset determinism, input validation, and transition feasibility. These are software invariants, not full spectral qualification. Next validation must measure passband ripple, stopband attenuation, alias rejection, group-delay alignment, in-band modulator noise, and the complete interpolation → modulation → reconstruction chain. The candidate modulator remains exploratory; no production or real-time performance claim is made.
