# Headroom, DC, and silence diagnostics

The synthetic full-chain diagnostic is implemented in `tools/measure_headroom_dc.py`.

It measures three profiles/candidates (BDS4 baseline, BDS8 baseline, and the experimental BDS8 leaky-pole candidate) with four stimuli: digital silence, positive/negative DC, near-full-scale sine waves, and near-full-scale steps. Each channel reports aligned RMS error, mean, ripple, sample peak, an estimated 4x intersample peak, and overload/near-full-scale telemetry.

The 4x peak estimator uses normalized Blackman-windowed sinc interpolation. It is a useful internal overshoot diagnostic, but it is **not** an ITU-R BS.1770 true-peak certification. A standards-conformant meter and independent test signals are still required before publishing true-peak claims.

The test intentionally checks metric validity and matrix completeness, not arbitrary pass/fail quality thresholds. The current algorithm is experimental; measurement should reveal regressions rather than hide them behind premature acceptance criteria.
