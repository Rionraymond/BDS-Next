# Polyphase Reference Interpolator

This module is a slow, transparent reference implementation of a streaming
zero-stuffing FIR interpolator. It emits phase 0 through OSR-1 for each input
frame and preserves input history across calls.

## Contract
- OSR32 and OSR64 only.
- Odd-length finite high-rate FIR coefficients.
- Startup history is zero.
- Each input frame produces exactly OSR output samples.
- Chunking must not change output values.
- Reset restores startup state.

## Validation
The tests compare the polyphase output with direct zero-stuffing plus causal FIR
convolution, test irregular chunk boundaries, reset behavior, invalid input,
and both OSR configurations.

This is a correctness oracle, not an optimized implementation. It does not
implement a production WASM encoder, modulation, clipping management, or
reconstruction. Its initial transient and FIR group delay must be accounted
for when measuring complete encode/decode paths.
