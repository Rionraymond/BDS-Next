# Adaptive BDS8 amplitude-transition validation

The adaptive BDS8 feedback candidate uses the leaky pole 0.990 for small interpolated samples and smoothly transitions to the original BDS8 pole 0.875 as input magnitude rises from 0.01 to 0.10 FS. The transition uses a cubic smoothstep to avoid an abrupt coefficient switch.

The 24-case matrix compares the original BDS8 baseline, fixed 0.990 leak, and adaptive candidate at eight input amplitudes from 0.01 to 0.50 FS. A coherent mid-band tone is used to isolate coefficient-transition behavior. It reports tracking validity, gain, THD+N, residual metrics, and overload state.

This is a targeted screening matrix only. A candidate must also pass broadband, multitone/IMD, high-level step, silence/DC, long-run, stereo-independence, and listening checks. No profile default is changed by this experiment.
