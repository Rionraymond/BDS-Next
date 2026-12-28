# Source-Bandwidth-Aware Interpolation

**Status:** experimental design policy; not a production filter approval.

There is no fixed 20 kHz output ceiling. The interpolation FIR design accepts the actual PCM sample rate and an optional declared source cutoff.

- If source cutoff metadata/specification is available, use that cutoff in Hz.
- If no cutoff is supplied, preserve the complete declared source Nyquist band (sample_rate / 2).
- The default transition width is 10% of source Nyquist and begins at the declared cutoff.
- The stop edge is cutoff + transition and is checked against output Nyquist.
- BDS4/BDS8 OSR and BDS1 v1 container layout are unchanged.

Examples of the default declared bandwidth: 44.1 kHz PCM → 22.05 kHz; 96 kHz → 48 kHz; 192 kHz → 96 kHz; 384 kHz → 192 kHz; 768 kHz → 384 kHz; 1.536 MHz → 768 kHz. These are Nyquist limits, not guarantees that the original recording contains useful energy to those frequencies.

An explicit mastering/source cutoff can narrow the passband. No upsampling creates information beyond the source bandwidth. Spectrum analysis can reveal a roll-off, but cannot reliably prove the original intended cutoff; trusted source metadata or documentation takes precedence.

The 80 dB Kaiser target remains a design target. The complete interpolation → modulation → reconstruction path still requires end-to-end passband, stopband, alias, noise, and stability measurements before production approval.
