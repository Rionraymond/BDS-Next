# Stereo Reference Pipeline

**Status:** experimental orchestration layer; not a production encoder.

`tools/stereo_pipeline_reference.py` runs two independent instances of the profile-specific interpolation + ternary reference pipeline. Left and right FIR history and modulator loop state are separate. The returned symbol stream is not byte-packed: it is ordered exactly as required by BDS1 v1, frame → channel (L then R) → phase.

Validation covers both OSR32 and OSR64, exact ordering against each mono stream, channel-state independence, reset reproducibility, and whole-block versus irregular-chunk equivalence. The tests use short deterministic signals and do not establish spectral fidelity, long-run stability, or production performance.

The next DSP gate remains a matched reconstruction/decimation reference and full end-to-end spectral measurement. No candidate coefficients are approved by this orchestration milestone.
