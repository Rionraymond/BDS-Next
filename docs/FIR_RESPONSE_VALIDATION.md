# Source-rate-aware FIR response validation

`tools/measure_fir_response.py` evaluates the interpolation prototype at BDS4/BDS8 source rates from 32 kHz through 1.536 MHz, plus explicit 30 kHz and 80 kHz source-bandwidth requests. It records tap count, passband ripple, stopband attenuation, DC gain error, and symmetry.

This is a filter-only measurement using the same Kaiser design routine as the reference pipeline. It does not establish end-to-end codec passband response, modulator noise, or audible transparency. The test thresholds are engineering regression guards, not final product specifications.
