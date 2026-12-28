# Experimental ternary modulator candidates

**Status: exploratory only. Not production-ready; no coefficient set is approved.**

## Scope and signal boundary

`tools/modulator_candidate.py` evaluates a second-order ternary error-feedback
quantizer after an upstream interpolation stage. Its input is already a
high-rate normalized stream. The current test helper repeats PCM samples
(zero-order hold) solely to exercise the quantizer; this is not the intended
production interpolation path and cannot validate audio-band fidelity.

The output alphabet is exactly {-1, 0, +1}. Each channel must eventually own
independent state. The Python prototype exposes a persistent per-channel context. Its loop-filter
state survives calls/chunk boundaries; peak-state and overload diagnostics are
cumulative, while symbol distributions describe each returned chunk. It does not pack symbols, write BDS1 .bds, or
reconstruct audio.

## Candidate topologies

Both candidates use the same second-order error-feedback structure:

`v[n] = x[n] + a e_1[n-1] + b e_2[n-1]`
`q[n] = ternary_quantize(v[n])`
`e[n] = v[n] - q[n]`
`e_2[n] = e_1[n-1]`; `e_1[n] = e[n]`

Quantizer thresholds are ±0.5 and output levels are -1, 0, +1.

| Candidate | OSR | a | b | State limit |
|---|---:|---:|---:|---:|
| BDS4-EF2-A | 32 | 2.000 | -1.000 | 16 |
| BDS8-EF2-B | 64 | 1.875 | -0.875 | 16 |

The parameter sets are deliberately separate experimental candidates, not
claimed optimal coefficients. The state limit is diagnostic only: the model
does not clamp state or conceal instability. Any excursion beyond it is an
overload event. Inputs above 0.95 FS are counted as outside the preferred
headroom test region, but are still processed.

## What has and has not been established

The regression suite checks deterministic output, ternary alphabet, DC mean
tracking, bounded state for selected deterministic stimuli, invalid-input
rejection, and explicit overload reporting on a full-scale stress case.
These tests are necessary software checks, not a stability proof.

The current model does **not** yet establish:
- shaped-noise order or in-band noise advantage against a controlled baseline;
- idle-tone behavior or limit-cycle severity over long durations;
- stability for every amplitude, phase, frequency, PCM rate, or channel interaction;
- behavior when driven by the actual OSR32/OSR64 polyphase interpolator;
- reconstruction response, 20 kHz end-to-end response, THD+N, or SNR;
- fixed-point safety, Rust/WASM equivalence, or real-time throughput.

## Required next validation gates

1. Feed each candidate with the matching independently designed polyphase
   interpolator, not a sample-and-hold surrogate.
2. Run long coherent frequency/amplitude/phase sweeps and silence/idle-tone
   searches at the lowest, overlap, and highest supported rates.
3. Measure in-band quantization-noise PSD and out-of-band noise with explicit
   bandwidth and window normalization; compare against first-order and
   alternative second-order candidates.
4. Validate overload recovery, stereo isolation, anti-phase input, and chunk
   continuity with persistent per-channel state (basic chunk/contiguous equality
   is now covered by regression tests).
5. Add a matching reconstruction/decimation path and measure the complete
   encoder-decoder response, including 20 kHz at 44.1 kHz.
6. Only then consider porting a selected design to Rust. Do not freeze these
   experimental coefficients or advertise fidelity based on these tests.

### FIR-to-modulator reference pipeline (2026-12-28)
- Added `tools/modulator_pipeline_reference.py` to connect the independently designed OSR32/OSR64 polyphase FIR candidates to the persistent ternary modulator context.
- Added tests for both-profile symbol counts/alphabet, selected coherent-tone overload behavior, exact contiguous-versus-irregular-chunk equivalence, and reset reproducibility.
- This is the first executable interpolation-to-modulation chain in the repository, but it remains an experimental one-channel Python reference. It does not yet pack BDS1 .bds, implement stereo orchestration, decode/reconstruct, or establish in-band noise/frequency-response performance.
