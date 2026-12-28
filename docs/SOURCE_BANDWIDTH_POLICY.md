# Source-Bandwidth-Aware Interpolation

**Status:** experimental anti-imaging policy; not a production filter approval.

There is no fixed 20 kHz output ceiling. The interpolation FIR accepts the actual PCM sample rate and an optional declared source/mastering passband cutoff.

- A trusted source cutoff is used as the passband edge.
- The finite anti-imaging transition must end no later than source Nyquist, where the first interpolation image begins.
- With no declared cutoff, the default reserves up to 10% of Nyquist for transition. At 44.1 kHz and above it retains a 20 kHz passband whenever the available Nyquist margin permits; at higher rates the passband expands with sample rate.
- An explicit transition is accepted only when it fits between the passband edge and source Nyquist. Impossible geometry is rejected.
- BDS4/BDS8 OSR and the BDS1 v1 .bds container are unchanged.

Default passband examples: 44.1 kHz PCM → 20 kHz; 96 kHz → 43.2 kHz; 192 kHz → 86.4 kHz; 384 kHz → 172.8 kHz; 768 kHz → 345.6 kHz; 1.536 MHz → 691.2 kHz. The stopband edge is source Nyquist in each case. These are filter design edges, not guarantees that the recording contains useful energy throughout that band.

A source cutoff must come from trustworthy mastering metadata or documentation when available. Spectrum analysis can reveal roll-off but cannot reliably prove the intended source cutoff. Upsampling never creates information beyond the source bandwidth.

The 80 dB Kaiser target remains a design target. The complete interpolation → modulation → reconstruction path still requires end-to-end passband, stopband, alias, noise, and stability measurements before production approval.
