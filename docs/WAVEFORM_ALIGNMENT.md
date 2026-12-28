# Delay-aligned broadband waveform measurement

**Status:** experimental characterization only. This is not a codec acceptance test.

## Method

`tools/measure_waveform_alignment.py` sends deterministic stereo multi-tone and swept-chirp signals through the current interpolation → ternary modulation → reconstruction reference chain. It uses the chain's analytically reported linear-phase FIR delay (interpolation plus reconstruction) and the existing Blackman-windowed-sinc offline compensator to advance the reconstructed output. Only interior samples with complete interpolation support are retained; startup and end boundaries are excluded.

The measured window begins after the configured warm-up interval. For each channel the report includes compared frame count, reference/output/error RMS, error relative to reference, SNR, RMS gain, normalized correlation, maximum absolute error, finite-value status, FIR delay components, and modulator overload counters.

## Why this matters

Stationary coherent-tone amplitude/THD+N measurements do not reveal all timing and transient errors. Delay-aligned broadband comparison exercises multiple frequencies simultaneously and includes a chirp that sweeps through most of the configured source passband. The declared delay is used directly; the procedure does not search for a best-fit delay that could conceal a timing-model error.

## Limitations

- The delay value is derived from the current linear-phase FIR design and decimation phase; the experiment does not independently certify the delay model.
- The finite Blackman-windowed-sinc alignment has its own interpolation error.
- The modulator and filters remain experimental Python reference components.
- The test signals are deterministic synthetic signals, not music or analog captures.
- No listening panel, independent analyzer, perceptual weighting, or production threshold is applied.
- A successful run means the diagnostic completed and remained finite, not that BDS meets a high-resolution or transparent-audio target.

Run from the repository root:

```sh
python3 tools/measure_waveform_alignment.py --frames 1024 --warmup 512
```
