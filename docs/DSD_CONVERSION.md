# DSD-to-PCM Conversion — Experimental Status

## Required rate mapping

The implementation recognizes the four standard native DSD rates and uses the exact rational ratio 10/147:

| Source | Native rate | PCM target | Profile after conversion |
|---|---:|---:|---|
| DSD64 | 2,822,400 Hz | 192,000 Hz | BDS8 / OSR64 |
| DSD128 | 5,644,800 Hz | 384,000 Hz | BDS8 / OSR64 |
| DSD256 | 11,289,600 Hz | 768,000 Hz | BDS8 / OSR64 |
| DSD512 | 22,579,200 Hz | 1,536,000 Hz | BDS8 / OSR64 |

All ratios are exact: native_rate × 10 = pcm_rate × 147.

## Implemented research primitive

- Unpacked DSD symbols are represented as -1/+1.
- DSF-style bytes can be unpacked LSB-first, with bit 1 mapped to +1 and bit 0 to -1.
- A Kaiser-windowed-sinc low-pass is designed at the 10× intermediate rate.
- The default passband edge is 0.40× PCM rate (80% of PCM Nyquist); the stopband begins at PCM Nyquist.
- Default attenuation design target is 80 dB.
- Rational decimation emits one output every 147 intermediate samples.
- Left/right channels use independent filter histories.
- State persists across blocks and finite-stream flush drains the FIR tail.

For DSD64 at the default 192 kHz target, the current default filter has approximately 7,373 taps and a causal group delay of about 25.075 PCM frames. This is a research design value, not an optimized production filter.

## Important alignment limitation

The current API is causal and reports its FIR group delay. It does not yet remove the leading delay or trim the final tail to a nominal duration. The samples returned by process_bits() plus flush() therefore include filter startup/tail behavior. Do not pass this output directly to the BDS encoder as if it were already duration-aligned PCM.

The current DsfReader parses the DSF header, fmt/data chunk geometry, stereo channel blocks, and declared per-channel sample count. It deinterleaves channel blocks, unpacks LSB-first bits, and discards final block padding. DsfToPcm connects this reader to independent left/right 10/147 resamplers. Its whole-file convert_aligned() path compensates the measured fractional FIR delay and trims to the nominal target PCM frame count. This convenience path buffers the full PCM output; large-file bounded spooling and metadata provenance remain.

## Not implemented / not qualified

- DFF/DSDIFF input.
- Bounded-memory delay-compensated finite-file conversion; the current whole-file convenience API buffers PCM in memory.
- Full-scale, ultrasonic-noise, alias, passband ripple and long-record certification across all four rates.
- Listening validation and comparison against a trusted DSD decoder.
- Browser DSD/DSF input.

The aligned result is float64 PCM in memory. It is not automatically quantized to the BDS container's supported 16/24-bit PCM source depth. A production DSD-to-BDS path still needs an explicit 24-bit quantization/dither policy and inter-sample peak/headroom policy; silently clipping or scaling the converted signal is not acceptable.

The converter is a building block only. Successful unit tests establish rate mapping, filter invariants, state continuity, fractional-delay interpolation and finite output; they do not establish DSD audio quality.
