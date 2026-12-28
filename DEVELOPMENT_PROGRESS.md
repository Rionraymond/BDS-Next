# BDS-Next Development Progress

Persistent implementation handoff log. Update after every completed roadmap step or meaningful milestone. Record verified facts only.

## Current milestone — Step 4: DSP architecture and executable baseline (in progress)

**Container direction:** established BDS1 v1 with `.bds` extension. The previous BDSN container implementation is superseded and removed; see the correction entry near the end of this log. BDS1 migration validation is pending.

### DSP baseline work (2026-12-28)
- Replaced arbitrary fixed-frequency stimuli with deterministic generators in `tools/reference_dsp.py`. Stationary tones use integer DFT bins derived from each record length and actual PCM rate, giving coherent records and known RMS; no stochastic noise is injected.
- Stimulus set: exact silence, ±0.25 FS DC, low/mid/upper coherent tones, three-tone composite with a documented peak bound, analytic-phase linear chirp, midpoint impulse, and 0.95 FS coherent tone. All generated samples are checked finite and bounded.
- Added `tools/test_reference_dsp.py` regression checks for determinism, signal bounds, tone RMS/zero-mean, invalid geometry, matrix coverage, and input validation.
- The matrix covers BDS4 at 44.1/48/88.2/96 kHz and BDS8 across low-rate, overlap, high-rate, and DSD-derived PCM target rates. The simulator reports symbol distribution, peak state, and overload count. CI runs a 256-frame smoke matrix; exploratory runs default to 4096 frames.
- Explicit limitation: this baseline has no interpolation/reconstruction filters and no FFT/spectral metrics. The short CI records are not suitable for noise-floor, THD+N, or passband claims. It is not a production encoder, does not validate BDS4/BDS8 fidelity, and must not be used for SNR or real-time claims. Next work is to add FIR/polyphase stages and spectral analysis, then independently evaluate candidate modulators.

### Added
- Strict JSON syntax parsing for metadata JSON-object records.
- Registry-level metadata ID/value-type enforcement.
- Non-empty text validation for title, artist, album, album artist, genre, date, and source format.
- Artwork v1 structure validation: version, MIME, dimensions, exact data length, and non-empty payload.
- BDLR v1 timed-lyrics validation: header/version/flags, cue bounds, UTF-8, timestamp ordering, padding, and exact end-of-record.
- Tests for malformed JSON, type mismatch, artwork length, BDLR timestamp order, non-zero padding, and trailing bytes.

### Additional work completed
- Added adversarial tests for unknown optional and mandatory records, duplicate singleton records, malformed UTF-8, truncated metadata, and reserved flags/bytes.
- Optimized stream-reader metadata ownership to avoid a second full metadata copy.
- Fixed undersized-buffer handling: the reader rewinds to the chunk start, allowing the caller to retry with a sufficiently large buffer.
- Added a regression test for the undersized-buffer retry path.
- Latest GitHub Actions run `52271200738` for commit `9a2399642d9ba719509ce1786a98fe8d3680f350` passed formatting, 9 metadata unit tests, 10 integration tests, and Clippy.

### Step 3 closure and limitations
- Added BDIX corruption tests proving that a damaged optional index disables seeking but does not invalidate otherwise readable sequential audio.
- Added a profile-range regression test: BDS8 accepts PCM below 96 kHz, while BDS4 rejects a rate outside 44.1–96 kHz.
- Metadata JSON records are syntax-checked as objects, but their application-specific key schemas remain intentionally unconstrained because the frozen registry does not define exact JSON keys. DSD conversion provenance still needs semantic validation once its exact schema is defined.
- Step 2 still has the previously documented seekable-only reader and in-memory writer index limitations.

## Superseded historical work — BDSN sequential reader (not part of current format)

**Validation:** commit `d5dfe434f3b5272fd85a860ad8c4c60bc626e868`, CI run `52270143552` — success. Formatting, 9 integration tests, and Clippy passed.

### Added
- Sequential `BdsnStreamReader<R: Read + Seek>` reads the fixed header and bounded metadata area, then processes one audio chunk at a time.
- Audio payloads are read into a caller-provided buffer; the reader does not allocate a payload-sized vector internally.
- Validates chunk header and payload CRCs, sequence, frame continuity, payload size, ternary byte range, and neutral trailing padding.
- Checks optional BDIX placement, magic, version, entry size, count, and total length.
- Tests cover successful chunk reading and truncated input.

### Limitations
- Reader requires a seekable input.
- Caller must provide a buffer large enough for the next chunk (maximum 16 MiB).
- Streaming reader skips BDIX entry CRC and per-entry cross-checks; indexed seeking is not exposed. The whole-buffer parser still validates BDIX entries.
- Writer retains index entries in memory, with a one-million-entry cap.
- Local Rust toolchain is unavailable in this hosted editing environment; GitHub Actions is the compilation authority.

## Superseded historical work — BDSN v1 writer (removed; do not use)

**Validation:** commit `4da0824ffe6d7aa9af9122216b765059f4786c60`, CI run `52269367377` — success. 7 tests passed and Clippy passed.

### Added
- Public MetadataInput, WriterConfig, and BdsnWriter<W: Write + Seek> API.
- Incremental chunk writes with frame tracking, payload validation, and chunk CRCs.
- Optional BDIX index generation.
- Finalization patches the fixed header and checksums.
- Round-trip tests for indexed and non-indexed output.

## Roadmap state and estimated completion

**Overall project estimate: approximately 30%.** This is a milestone-weighted engineering estimate, not a code-line or test-count percentage. It intentionally gives little completion credit to experimental DSP until end-to-end quality is measured and production Rust/WASM implementation exists.

1. [~] BDS1 v1 `.bds` parser/writer/reader implemented and CI-validated. Remaining: external legacy fixtures, broad compatibility tests, and adversarial cases.
2. [~] Metadata registry/JSON/artwork/BDLR support exists with unit/integration coverage. Remaining: full cross-field validation, interoperability, and parser/index corruption hardening.
3. [~] Experimental DSP reference now includes source-aware interpolation, BDS4/BDS8 candidate modulation, stereo orchestration, reconstruction, and coherent-tone measurement harness. Remaining: verified end-to-end response, noise/alias/transient characterization, stable modulator design, latency/tail handling, and production implementation.
4. [ ] WAV/FLAC/ALAC/DSF adapters and DSD-to-PCM conversion.
5. [ ] Rust/WASM integration and browser application.
6. [ ] Performance, memory, compatibility, independent audio-analysis validation, and release qualification.

Approximate phase weighting behind the 30% estimate:
- Container and legacy compatibility: 80% of this phase.
- Metadata and validation: 55%.
- DSP research/reference: 30%.
- Audio adapters and DSD conversion: 0%.
- Rust/WASM and browser app: 0%.
- Performance and release qualification: 5%.

The project is not 30% production-ready: much of the completed work is specification, container infrastructure, and experimental reference research. The core codec's fidelity and deployable browser implementation remain major unfinished milestones.

## Update protocol

After each completed roadmap step, update this file with date, commit, implementation scope, test results, limitations, and next step. Update README status only when verified. Inspect actual GitHub Actions results before claiming a commit passes. Never record planned work as completed.


### Spectral measurement foundation (2026-12-28)
- Added dependency-free radix-2 f64 FFT tooling in `tools/spectral_analysis.py`.
- Added documented one-sided peak-amplitude normalization, rectangular/Hann windows, coherent gain, ENBW, and one-sided PSD density normalization in FS²/Hz.
- Added coherent-tone THD+N helper with explicit fundamental bin, harmonic count, and guard-bin parameters. It excludes DC from residual noise and is explicitly not a complete standards-compliant audio analyzer.
- Added tests for coherent tone amplitude/RMS, PSD integration under rectangular and Hann windows, DC/impulse metrics, pure-tone residual floor, harmonic distortion detection, and invalid inputs.
- Measurement protocol is documented in `docs/SPECTRAL_MEASUREMENT.md`; no encoder fidelity claim is made. CI must validate this addition before it is considered complete.


### Spectral tooling CI validation (2026-12-28)
- GitHub Actions run `52274917014` for commit `690ea2f0935964fc62a67b2734d93aa5d88835f2` completed successfully.
- Verified: Rust formatting, Rust tests, Clippy, deterministic stimulus tests, and the reference baseline matrix all passed.
- The Python suite now includes 12 tests across stimulus generation and spectral analysis.
- This validates the measurement helper implementation and its regression tests only. It does not validate any BDS encoder/modulator or establish audio fidelity.


### Spectral audit and FIR candidate foundation (2026-12-28)
- Code review found a THD+N defect in the initial helper: it excluded the selected harmonic bins from residual power, so a caller using a multi-harmonic exclusion setting could suppress the distortion that THD+N is meant to include.
- Corrected the helper to exclude only the fundamental and optional adjacent guard bins. Harmonics now remain in the residual; DC is explicitly excluded and separately reported. Added a regression test that expects a 2nd harmonic at 5% of the fundamental to produce a 5% residual ratio.
- Added exploratory Kaiser-windowed sinc FIR candidate generation for OSR32 and OSR64, with explicit provisional passband/stopband edges, attenuation target, DC gain normalization, odd symmetric tap count, and sampled FFT response checks.
- FIR design is deliberately not frozen: the current 0.90/1.10 input-Nyquist edges are placeholders. Candidate tap counts, delay, and polyphase operation cost must be reviewed against actual audio requirements before production use.
- Added FIR symmetry, finite coefficient, DC gain, delay, and response regression tests.
- GitHub Actions run 52275461474 was queued at the time of this update; do not treat the new FIR code as validated until the run completes.
- Next: inspect CI, measure actual BDS4/BDS8 candidate tap counts and resource costs, then implement a polyphase reference path with impulse/constant/chunk-continuity tests before integrating any encoder.

### FIR/polyphase reference and resource-estimation progress (2026-12-28)
- Fixed a malformed escaped newline in `tools/fir_design.py` that prevented importing the FIR generator. GitHub Actions run `52276274363` passed Rust formatting/tests/Clippy and the Python reference suite after the fix.
- Increased the FIR response FFT zero-padding to at least 16× the tap count, improving numerical sampling density around passband/stopband edges. Run `52276431559` passed the Python suite with this denser sweep.
- The current exploratory 80 dB Kaiser candidates have 1,607 taps for OSR32 and 3,211 taps for OSR64; both are odd-length, symmetric, and normalized to DC gain equal to OSR. These counts are geometry-specific, not frozen production coefficients.
- Added polyphase tests for direct-convolution equivalence, irregular chunk continuity, reset, impulse phase order/alignment, constant-input per-phase convergence, and frame counters. The first impulse assertion had a list/tuple comparison error; it was corrected. Run `52276507963` then passed formatting, Rust tests, Clippy, and all Python tests (including the new impulse/DC tests and resource estimator).
- Added `tools/fir_cost.py` to estimate coefficient storage, per-channel history, MAC count/rate, output rate, group delay, and one-frame f64 output buffer size. Added `tools/test_fir_cost.py` to test rate scaling and profile geometry.
- For the provisional 80 dB candidates at stereo 48 kHz, arithmetic estimates are 0.1543 GMAC/s for BDS4 and 0.3083 GMAC/s for BDS8. At BDS8 1.536 MHz input, the estimate rises to 9.864 GMAC/s stereo. These are operation-count estimates, not measured throughput or real-time capability.
- Documented candidate resource estimates and limitations in `docs/FIR_CANDIDATE_DESIGN.md`. No filter has been approved or connected to a production encoder.
- Added a regression test requiring the default 80 dB candidates to measure at least 79.5 dB stopband attenuation and less than 0.01 dB passband ripple on the denser sweep. GitHub Actions run `52276611495` passed formatting, Rust tests, Clippy, and the complete Python test suite.

### 20 kHz passband requirement adopted (2026-12-28)
- User confirmed that the design must retain a 20 kHz response at 44.1 kHz PCM input.
- Updated the exploratory FIR generator defaults from 0.90/1.10 to 0.95/1.05 of input Nyquist, retaining the 80 dB design target.
- Added a direct complex-response regression test at 20 kHz for both OSR32 and OSR64. The current candidate calculation gives approximately -0.00041 dB at 20 kHz for both profiles; this is a filter-candidate calculation, not end-to-end BDS response validation.
- Updated cost tests and candidate documentation: OSR32 now has 3,211 taps; OSR64 has 6,421 taps. Estimated stereo arithmetic at 48 kHz is approximately 0.3083 and 0.6164 GMAC/s respectively. At BDS8 1.536 MHz input the estimate is approximately 19.725 GMAC/s stereo.
- Updated `docs/DSP_SPEC.md` with the 20 kHz requirement and explicitly required end-to-end verification before claiming it is preserved.
- GitHub Actions run `52277196439` (run #62) passed Rust formatting/tests/Clippy and the full Python test suite, including direct 20 kHz response checks and updated resource-estimator expectations. Two earlier intermediate runs failed only because their commits contained the new FIR geometry before the subsequent test-expectation update; the consolidated run passed.
- FIR remains exploratory and is not yet connected to the production encoder.


### Experimental second-order ternary modulator candidates (2026-12-28)
- Added `tools/modulator_candidate.py` with separate exploratory BDS4/OSR32 and BDS8/OSR64 parameter sets using a second-order ternary error-feedback quantizer.
- Added diagnostics for state peaks, overload events, input samples above 0.95 FS, and ternary symbol distribution. No state clamp is applied; overload remains observable.
- Added deterministic regression coverage for symbol alphabet, DC mean tracking, selected tones/composite/impulse stimuli, invalid inputs, and explicit full-scale overload reporting.
- Important boundary: this candidate receives already-high-rate samples. Its current test helper uses zero-order hold only as an isolated quantizer stimulus; it is not connected to the FIR interpolator, BDSN writer, or decoder. No end-to-end fidelity or noise-shaping claim is established.
- Candidate coefficients are exploratory and not approved. Further work must measure in-band PSD, idle tones, long-duration stability, amplitude/phase sweeps, and behavior driven by the actual profile-specific interpolators before any production port.

- Follow-up hardening: added a persistent `TernaryModulator` context so loop-filter state survives chunk boundaries; added a true contiguous-versus-three-chunk symbol and state-diagnostic equivalence test. This remains a single-stream reference context; stereo channel orchestration and reset/checkpoint semantics still need dedicated integration tests.

- Added an experimental one-channel pipeline joining the profile-specific polyphase FIR to the persistent ternary modulator. Tests exercise BDS4/BDS8 output counts and ternary alphabet, overload checks on coherent tones, irregular chunk equivalence, and reset reproducibility. This chain still lacks packing, stereo orchestration, reconstruction, and spectral-quality validation.

## Container direction correction — existing BDS1 v1 retained (2026-12-28)

- User explicitly instructed that BDS-Next must keep the established .bds file format rather than introduce .bdsn. This supersedes the earlier BDSN v1 container work in this log. BDSN is abandoned and must not be revived or used for output.
- Recovered the exact legacy BDS1 v1 layout from the user's prior BDS v5.2/v5.5 project artifact: 44-byte little-endian header; fields at offsets 0 magic BDS1, 4 version u16, 6 header size u16, 8 sample rate u32, 12 bit depth u8, 13 channels u8, 14 OSR u16, 16 reserved u32, 20 frame count u64, 28 payload size u64, 36 payload CRC32 u32, and 40 metadata size u32. UTF-8 JSON object metadata (maximum 1 MiB) follows, then one contiguous Radix-3 payload. CRC32 covers payload bytes only.
- Replaced the Rust BDSN parser/writer/reader with BDS1 v1 implementations. The existing 44-byte header, JSON metadata, five-trit-per-byte packing, neutral final padding, payload-only CRC32, and .bds extension are retained. OSR32 identifies BDS4; OSR64 identifies BDS8 using the existing header field.
- Internal DSP may continue to process bounded chunks, but those blocks do not become file-level chunks. The final .bds payload remains contiguous and has no BDCH chunk headers or BDIX seek index.
- Updated README, format specification, architecture, encoder requirements, DSP notes, and Rust crate naming to target BDS1 v1. Removed the BDSN specification and obsolete BDSN-only Rust modules.
- Compatibility caveat: older BDS readers that hard-code OSR32 may reject BDS8 files even though the file layout remains BDS1 v1. BDS8 requires an updated decoder that accepts OSR64. Legacy BDS4 files retain the original layout.
- Validation is pending GitHub Actions for this migration. Do not mark this migration complete until formatting, Rust tests, Clippy, and the Python DSP suite pass.


### Stereo reference orchestration (2026-12-28)
- Added `tools/stereo_pipeline_reference.py`: two independent mono FIR + ternary candidate contexts, one per channel.
- Added deterministic output ordering as frame → left channel phases → right channel phases, matching the BDS1 v1 frame/channel/phase contract. This is a symbol stream only; it does not add container chunks or alter .bds.
- Added regression coverage for BDS4/BDS8 symbol counts and ordering, independent channel state, reset determinism, mismatched input lengths, and contiguous-versus-irregular-chunk equivalence.
- This milestone validates stereo orchestration and ordering only. The modulator coefficients remain experimental; no reconstruction decoder, payload packing, spectral quality, or performance claim is established.
- Next: implement a matched reconstruction reference, then measure complete interpolation/modulation/reconstruction response and in-band noise before selecting any production topology.


### Source-bandwidth-aware interpolation (2026-12-28)
- Removed the fixed 20 kHz design assumption from the experimental FIR candidate path.
- Added a sample-rate-aware design entry point. With no explicit source cutoff, the declared passband extends to the source Nyquist limit; when a trusted source/mastering cutoff is supplied, that cutoff and configured transition width define the filter edges.
- The default transition width is 10% of source Nyquist. It is a filter transition, not a promise of content above the source Nyquist.
- Exposed sample rate and optional cutoff/transition settings through mono and stereo reference pipelines.
- Added deterministic tests for 44.1 kHz through 1.536 MHz source-rate Nyquist mapping, explicit cutoff handling, and invalid edge rejection.
- This is an experimental interpolation-design policy only. End-to-end reconstruction, spectral fidelity, alias rejection, modulator noise, and performance remain to be measured before production use. BDS1 v1 .bds and BDS4/BDS8 OSR assignments are unchanged.


### Experimental reconstruction/decimation reference (2026-12-28)
- Added `tools/reconstruction_reference.py`: a stateful, bounded-ring-buffer linear-phase FIR stage that accepts ternary symbols, applies a unity-DC low-pass response, and decimates by OSR to the source PCM rate.
- Added explicit anti-alias transition feasibility. A finite FIR cannot maintain a flat passband through PCM Nyquist and also transition to a stopband there. With no trusted source cutoff, the reference reserves 10% of Nyquist for transition (90% Nyquist passband, Nyquist stopband). Explicit cutoffs are accepted only when their transition ends at or below Nyquist; impossible configurations are rejected.
- Exposed FIR group delay, decimation phase, and residual delay rather than silently claiming perfect time alignment. The stage preserves state across arbitrary input chunks and can be reset deterministically.
- Added tests for unity DC gain, output count, explicit cutoff geometry, Nyquist-boundary rejection, chunk continuity, reset behavior, and invalid non-ternary inputs.
- Documented the reconstruction policy and limitations in `docs/RECONSTRUCTION_FILTER.md`. This stage is still a reference component: it does not parse BDS1 v1 payloads, and no end-to-end spectral, alias-rejection, in-band-noise, or real-time performance claim is established.
- Next: validate the new tests in CI, then add frequency-response/alias measurements and integrate the complete interpolation → modulator → reconstruction reference for coherent tone and swept-signal evaluation.


### FIR Nyquist-transition audit and correction (2026-12-28)
- A cross-check of the newly added reconstruction stage exposed a shared design constraint that also applies to interpolation: the first spectral image begins at source Nyquist. A finite anti-imaging FIR therefore cannot claim a flat passband through Nyquist and only begin its transition above Nyquist.
- Corrected the sample-rate-aware interpolation design so its passband ends below Nyquist and its stopband begins at Nyquist. A trusted source cutoff is used as the passband edge; its transition must fit before Nyquist.
- The no-metadata default reserves up to 10% of Nyquist for transition and retains a 20 kHz passband at 44.1 kHz and above when the available margin permits. At higher sample rates the passband expands with source bandwidth rather than remaining fixed at 20 kHz.
- Added regression coverage for 44.1 kHz / 20 kHz passband, the stop edge at Nyquist, and rejection of impossible transition geometry. Updated source-bandwidth documentation accordingly.
- This correction is a filter-geometry fix, not a measured end-to-end fidelity result. The current interpolation and reconstruction candidates still require dense frequency-response, alias, modulator-noise, and full-chain measurements.


### Full stereo interpolation/modulation/reconstruction orchestration (2026-12-28)
- Added `tools/end_to_end_reference.py`, connecting the existing independent stereo interpolation/modulator path to independent left/right reconstruction FIR decimators. It returns source-rate stereo PCM plus intermediate symbol diagnostics.
- The full reference preserves state across arbitrary processing chunks and resets all channel/filter/modulator state deterministically. It checks that both reconstructed channels emit exactly one frame per source PCM frame and rejects non-finite output.
- Added BDS4/BDS8 regression tests for output shape, symbol count, finite values, overload diagnostics, chunk equivalence, and reset reproducibility.
- Documented the chain in `docs/FULL_STEREO_REFERENCE_CHAIN.md`. This is orchestration validation only; the candidate modulator remains experimental and full-chain fidelity, alias rejection, in-band noise, THD+N, and real-time performance are not yet established.


### Full-chain latency audit (2026-12-28)
- Corrected the reconstruction timing field: the selected decimation phase does not remove the FIR's delay. The component now exposes its group delay in source-rate samples instead of mislabeling it as a residual fractional delay.
- The end-to-end reference now exposes combined interpolation plus reconstruction FIR latency in source-rate samples. The delay is not yet compensated, and the FIR tail is not flushed; the chain is a stateful measurement reference, not yet a delay-aligned offline renderer.


### Full-chain CI validation and chunk-accounting correction (2026-12-28)
- The first end-to-end test run exposed a real streaming-accounting defect: the orchestrator compared a chunk's reconstructed frame count against the encoder's cumulative frame counter. It now measures the current input chunk explicitly, validates equal stereo input lengths, and maintains a separate cumulative counter.
- GitHub Actions run #115 (`52283630924`, commit `959670812369bc61e70363610e7c4c374fd9e028`) passed formatting, Rust tests, Clippy, and the full Python DSP test suite, including end-to-end chunk continuity.
- Added explicit group-delay reporting for the reconstruction stage and combined interpolation/reconstruction FIR latency in source-rate samples. This is reported latency only; delay compensation and FIR-tail flushing remain unimplemented.
- GitHub Actions run #119 (`52283727235`, commit `303c83add695601717b6d870de24c29959cddc96`) passed formatting, Rust tests, Clippy, and the full Python DSP test suite after the latency changes.
- The full stereo reference chain is now validated for software orchestration, state continuity, reset behavior, output frame count, and finite output. It is still not validated for end-to-end fidelity, alias rejection, THD+N, SNR, in-band noise, or real-time operation.


### End-to-end coherent-tone measurement harness (2026-12-28)
- Added `tools/measure_end_to_end.py` to drive deterministic coherent stereo tones through the full experimental BDS4/BDS8 reference chain and report fundamental gain, THD+N, residual RMS, DC offset, output RMS/peak, overload counts, modulator state peaks, and reported FIR latency.
- The default measurement matrix tests BDS4 at 44.1 kHz and BDS8 at 48 kHz, with low-, mid-, and high-band coherent tones including a tone near the configured passband edge. Left/right phases differ to help expose channel-state asymmetry.
- Added `tools/test_end_to_end_spectral.py` for finite-output spectral measurement smoke coverage on both profiles. No THD+N pass threshold was invented for an unvalidated modulator.
- Documented methodology and interpretation limits in `docs/END_TO_END_MEASUREMENT.md`.
- Added the coherent-tone measurement matrix to GitHub Actions after the deterministic DSP baseline.
- Important: these measurements are characterization only. FIR latency is not compensated, startup settling is not proven by the default discard, and no independent analyzer or standardized THD+N bandwidth/weighting is used. Results must not be presented as production codec quality.


### End-to-end measurement harness added (2026-12-28)
- Added a coherent-tone measurement runner and smoke tests for both BDS4/44.1 kHz and BDS8/48 kHz. The runner reports gain, THD+N, residual RMS, DC offset, peak/RMS, overloads, state peaks, and estimated FIR latency for low-, mid-, and near-passband tones.
- Added the measurement stage to GitHub Actions. The first complete run, including the measurement command, subsequently passed as run #122.
- Updated the roadmap to an approximately 30% milestone-weighted overall estimate. This does not mean 30% production readiness; audio adapters, DSD conversion, Rust/WASM/browser delivery, and release qualification remain unimplemented.


### First full-chain coherent-tone baseline validated (2026-12-28)
- GitHub Actions run #122 (`52284455298`, commit `35071b53d42e19e1b1f23919efeb1d4760b80174`) passed Rust formatting/tests/Clippy, all Python tests, deterministic reference DSP baselines, and the new end-to-end coherent-tone matrix.
- Measured BDS4 at 44.1 kHz and BDS8 at 48 kHz using 0.25 FS peak tones, 512 warmup frames, and 1,024 analysis frames. Across six frequencies, fundamental gain deviation was approximately -0.00384 to +0.00427 dB; THD+N ranged approximately -59.0 to -65.7 dB; DC offset magnitude stayed below 2.1e-7 FS; no overloads were reported.
- FIR-only latency reported by the current chain was 106.96875 source samples for BDS4 and 100.15625 for BDS8. This excludes any independently modeled modulator latency.
- Results are recorded in `docs/END_TO_END_MEASUREMENT.md`. They are prototype diagnostics only. The residual level is not evidence of high-resolution performance; no standardized measurement bandwidth/weighting or independent analyzer cross-check is in place.
- Next: characterize in-band residual PSD and idle tones across input levels, then test intermodulation, alias rejection, transients, long-duration stability, and latency/tail handling before revising modulator coefficients.


### Residual-band characterization added (2026-12-28)
- Extended the spectral analyzer with coherent-tone residual partitioning: 20 Hz to source passband cutoff versus above cutoff to Nyquist. The fundamental bin is excluded while harmonics and other residual components remain included.
- Added regression tests using known in-band and upper-band harmonics to verify correct power partitioning and invalid-range rejection.
- Extended the end-to-end measurement report to include per-channel in-band and above-cutoff residual RMS and levels relative to the fundamental. This helps distinguish audio-band residual from high-frequency shaped energy; it is not a pure noise-only or standardized measurement.
- GitHub Actions run #127 (`52285114019`, commit `9c832ee92e8e82f73ed59f018a59e4cac3c63d66`) passed formatting, Rust tests, Clippy, all 68 Python tests, the deterministic DSP baseline, and the updated end-to-end measurement matrix. CI caught literal escaped-newline import syntax errors in the new test and runner; both were corrected before this successful run.


- The run #127 residual partition measured in-band residual from approximately -59.84 to -66.18 dB relative to the fundamental and above-cutoff residual from approximately -65.80 to -78.63 dB across both profiles, all test tones, and both channels. Above-cutoff figures include the reconstruction transition band and are not standalone evidence of modulator noise shaping. Results are recorded in `docs/END_TO_END_MEASUREMENT.md`.


### Modulator amplitude and idle-tone characterization added (2026-12-28)
- Added `tools/measure_modulator_stability.py` with deterministic 32,768-symbol amplitude sweeps for BDS4 and BDS8, plus exact-zero and near-zero DC probes.
- The report includes symbol mean/tracking error, ternary occupancy, loop-state peaks, overload and clipped-input counters, strongest non-DC spectral component, and exact repeating-period detection over the final 8,192 symbols.
- Added `tools/test_modulator_stability.py` regression coverage for exact-period detection, complete matrix shape, finite diagnostics, and overload reporting.
- Added `docs/MODULATOR_STABILITY.md` to define the method and prevent raw-symbol spur metrics from being mistaken for reconstructed audio quality or standardized noise measurements.
- Added the characterization runner to GitHub Actions after the end-to-end coherent-tone matrix. Validation is pending; do not treat the current candidate parameters as approved until CI and result interpretation are complete.
- Next: inspect the CI report for overloads, low-level idle patterns, and amplitude-dependent spectral changes; then decide whether the existing feedback coefficients need redesign or whether a more informative PSD/intermodulation test should come first.


### Two-tone intermodulation amplitude sweep (2026-12-28)
- Extended `tools/measure_modulator_intermod.py` from one fixed two-tone level to a four-point amplitude sweep (0.25×, 0.5×, 1.0×, 1.5×) for both BDS4/OSR32 and BDS8/OSR64, producing eight deterministic comparison cases.
- Preserved the coherent two-tone frequency geometry and phase relationship so changes across the sweep isolate amplitude dependence. The maximum algebraic input peak bound is 0.48 FS; each run reports its bound, state peaks, overload/clipping counters, fundamentals, IM2/IM3 products, and worst non-fundamental in-band spur.
- Added regression coverage for all sweep points, finite measurements, input bounds, no clipping/overload, and invalid amplitude scales. Updated `docs/MODULATOR_INTERMOD.md`.
- Validation pending GitHub Actions. The prior single-level characterization passed in run #138 (`52286816167`); its full run measured BDS4 IM3 upper at about -84.72 dB and worst non-fundamental in-band spur at -68.39 dB relative to the larger fundamental. BDS8 measured IM3 upper at about -95.26 dB and worst in-band spur at -71.48 dB. These are raw ternary-stream bins only, not reconstructed audio IMD or codec quality.
- Next: inspect amplitude-dependent behavior after CI, then design a frequency-position sweep and broadband PSD/alias measurements before any coefficient tuning.


### Raw-symbol frequency/amplitude PSD matrix (2026-12-28)
- Extended two-tone amplitude-sweep validation: CI run #140 (`52287749341`) passed the full Rust/Python test workflow. Run #141 exposed a test-only floating-point boundary issue: the exact mathematical bound 0.48 was represented as 0.48000000000000004. The assertion now includes a 1e-12 numerical tolerance; no DSP behavior was changed by this correction.
- Added `tools/measure_modulator_psd.py` and tests. The new deterministic matrix covers both profiles, five coherent tone positions (7%, 16%, 27%, 36%, 45% of source Nyquist), and six amplitudes (0.001 through 0.50 FS), for 60 raw-symbol cases.
- The runner integrates one-sided PSD separately below/above source Nyquist after excluding DC and the exact coherent fundamental. It reports residual RMS, relative levels, strongest non-fundamental bins, loop-state peaks, and overload/clipping counters.
- Added `docs/MODULATOR_PSD.md` and a CI step. Validation is pending; no PSD results or fidelity conclusions are recorded until the full run completes.
- This stage is still raw ternary-symbol analysis. It does not measure reconstructed PCM noise, standardized audio-band noise, or production codec quality. Next: validate CI, inspect whether the frequency/level matrix reveals instability or in-band weaknesses, and only then design controlled coefficient comparisons.


### Two-tone amplitude sweep baseline and validation correction (2026-12-28)
- GitHub Actions run #140 (`52287749341`) passed the full workflow with the new amplitude-sweep runner and emitted all eight BDS4/BDS8 cases.
- Run #141 failed only in a regression assertion because binary floating-point represented the declared 0.48 peak bound as 0.48000000000000004. The test now uses a 1e-12 tolerance. No DSP code or stimulus amplitude was changed.
- Run #142 (`52288409808`) passed after the tolerance correction, including Rust format/tests/Clippy and the full Python test suite.
- Recorded the eight measured IM3-upper and worst in-band spur values in `docs/MODULATOR_INTERMOD.md`. Across this fixed geometry, IM3 upper ranged from -76.998 to -98.571 dB relative to the larger fundamental for BDS8 and -78.199 to -90.175 dB for BDS4; the detailed per-level values are in the document. No overload or clipped-input events occurred.
- These are exact-bin raw ternary-stream diagnostics only. The IM3 response is non-monotonic across levels, reinforcing that a single amplitude cannot characterize the candidate.
- The 60-case raw-symbol PSD matrix has been added to CI; its validation remains pending.


### Raw-symbol PSD matrix CI validation and first interpretation (2026-12-28)
- GitHub Actions run #145 (`52288474614`) passed the complete workflow: Rust formatting, Rust tests, Clippy, deterministic DSP tests, reference baseline, full-chain coherent-tone measurement, amplitude/idle stability, two-tone intermodulation, and the new PSD matrix. The Python suite reported 76 tests passed.
- The PSD runner completed all 60 combinations (2 profiles × 5 tone positions × 6 input amplitudes). Across the matrix, no overload or clipped-input events occurred. The largest observed loop-state peak was approximately 0.9895 for BDS4 and 0.8687 for BDS8.
- Results are recorded in `docs/MODULATOR_PSD.md`. In-band residual relative to the fundamental fell with increasing input level. At 0.10 FS it ranged -51.66 to -49.72 dB for BDS4 and -55.44 to -53.74 dB for BDS8 across the five frequency positions. At 0.001 FS it ranged -7.15 to -0.49 dB for BDS4 and -8.17 to +1.20 dB for BDS8, showing that very-low-level residual can approach or exceed the wanted tone in some cases.
- The above-source-Nyquist raw-symbol band is much larger relative to small fundamentals; this is expected in a noise-shaped high-rate ternary stream and is not reconstructed-audio noise. Reconstruction behavior must be measured separately before drawing audible-quality conclusions.
- No coefficient changes were made. The results identify low-level behavior as a key research target; they do not justify a production quality claim. The next step is a matched reconstructed-PCM frequency/level matrix with explicit FIR delay alignment and tail flushing, followed by alias and transient checks.
- Overall project estimate remains approximately 30%: additional characterization improves confidence in the experimental research, but the production encoder, source adapters, DSD conversion, Rust/WASM integration, browser application, and release qualification remain unfinished.


### Reconstructed-PCM frequency/level matrix added (2026-12-28)
- After the raw-symbol PSD matrix passed in GitHub Actions run #145 (`52288474614`), added `tools/measure_end_to_end_matrix.py` to characterize the full experimental interpolation → modulation → reconstruction chain at the actual source PCM output.
- The new 40-case matrix covers BDS4/44.1 kHz and BDS8/48 kHz, five coherent tone positions from 5% to 90% of source Nyquist, and four amplitudes from 0.001 to 0.25 FS. Each case uses a 512-frame warmup and 1,024-frame analysis window by default.
- Reuses the existing coherent measurement functions to report gain, THD+N, residual RMS, DC, in-band and above-cutoff residual, output peak/RMS, modulator state peaks, and overload counters. Added matrix geometry and smoke tests plus `docs/END_TO_END_MATRIX.md`.
- Added the new 40-case measurement to GitHub Actions. Validation is pending. This measures steady-state reconstructed PCM, but the reference still does not compensate fractional FIR delay or flush a finite-program tail; these limitations are explicitly reported.
- Next: inspect the CI matrix for frequency/level weaknesses, then handle fractional-delay alignment and finite-input tail semantics before any attempt to tune modulator coefficients.


### Reconstructed-PCM matrix CI workload adjustment (2026-12-28)
- The first full 40-case CI run used 1,024 analysis frames and 512 warmup frames. Because each reconstructed output sample requires a long FIR convolution, this made the CI measurement step unnecessarily expensive.
- Kept the 40-case coverage but changed the CI smoke command to 256 analysis frames and 256 warmup frames. The standalone runner retains its 1,024/512 defaults for deeper manual measurements.
- The shorter CI record remains power-of-two and coherent; it reduces frequency resolution but still exercises all five relative frequency positions, four amplitudes, and both profiles. Validation of the compact CI configuration is pending.


### Reconstruction finite-stream tail handling (2026-12-28)
- Added `TernaryReconstructor.flush()`, which appends exactly FIR-length-minus-one neutral symbols and emits the remaining decimated convolution tail.
- Flush is idempotent; processing after flush is rejected until reset. The synthetic neutral symbols are included in the high-rate processed-symbol counter.
- Added regression coverage for tail length, final numerical zero, idempotence, post-flush rejection, and reset behavior.
- Scope is deliberately limited to the reconstruction stage. A coordinated end-to-end flush must still drain interpolation history, modulator state, and reconstruction history in the correct order; fractional-delay alignment is also not implemented.
- CI validation pending for this commit.
- Next: verify fractional-delay alignment and then add reconstruction alias/transient tests before treating any measured response as a quality gate.


### Reconstructed-PCM matrix CI validation (2026-12-28)
- GitHub Actions run #150 (`52289172090`), commit `c1d1b98a9a8ad4dc44b35cdfba0a8081183ac5b0`, completed successfully.
- CI executed all 40 reconstructed-PCM combinations across BDS4/BDS8, five source-Nyquist-relative tone positions, and four amplitudes using a 256-frame coherent analysis window and 256-frame warmup.
- This validates execution and regression coverage of the experimental matrix, not production audio quality. The compact CI record has lower frequency resolution than the standalone 1,024-frame default.


### Fractional FIR-delay accounting and offline alignment (2026-12-28)
- Full-chain reference now exposes interpolation delay, reconstruction/decimation delay, total FIR delay, and integer/fractional decomposition in source-rate samples.
- Added `tools/fractional_delay.py`, a bounded-support Blackman-windowed-sinc offline advance helper. It trims edges rather than padding/wrapping; integer shifts remain exact.
- Added regression tests for fractional-tone phase alignment, zero-delay identity, invalid/short input, and delay-component recomposition for BDS4/BDS8.
- This is measurement infrastructure only. The production signal path is unchanged; current matrix THD+N results remain unaligned and should not be compared as phase-aligned residuals.
- CI validation pending.
- Next: validate the alignment helper against the actual full-chain coherent-tone output, then test alias rejection and transient response.


### Fractional-delay helper CI validation (2026-12-28)
- GitHub Actions run #159 (`52290613543`), commit `3714c05e2f94ae17b493ff3bca1ade200b12b9cd`, completed successfully.
- Rust formatting, Rust tests, Clippy, all 84 Python tests, the deterministic reference matrix, coherent-tone measurements, modulator stability/intermodulation/PSD matrices, and the 40-case reconstructed-PCM matrix passed.
- The new fractional-delay helper passed its coherent-tone compensation test and exact integer/zero-delay path tests in this run. A separate follow-up run #160 adds explicit BDS4/BDS8 end-to-end delay-component recomposition coverage and is still running.
- Run #158 had caught a test-only exact-float-equality issue in the zero-delay path; the helper was corrected to use a direct bit-exact sample shift for integer delays. No codec DSP coefficients or BDS1 container behavior changed.


### Reconstruction decimation alias-rejection characterization added (2026-12-28)
- Added `tools/measure_alias_rejection.py` to evaluate the actual reconstruction FIR response at all distinct high-rate image frequencies that fold onto selected output-band tones after OSR 32/64 decimation.
- The matrix covers five output-Nyquist-relative tone positions for BDS4/44.1 kHz and BDS8/48 kHz. It reports first-image and worst-image rejection relative to the desired baseband response.
- Added unit tests for the frequency-response calculation, image-frequency enumeration, invalid inputs, and finite measurements for both profiles.
- Added `docs/ALIAS_REJECTION.md` and a GitHub Actions measurement step. This is a filter-only linear-response characterization; it does not include modulator noise or establish end-to-end audible quality. No arbitrary acceptance threshold was introduced.
- GitHub Actions run #160 (`52290620116`, commit `ef514bb8684d96dca83f77d6691f67969262e6c1`) completed successfully before this stage began. It validated the explicit BDS4/BDS8 delay-component recomposition test and the existing 84-test suite.
- Next: inspect measured alias rejection, then add transient/impulse and chirp-response checks. Long-duration stability and coordinated finite-stream end-to-end draining/alignment remain later validation items.


### Six-stage validation campaign implemented (2026-12-28)
- **1 Alias rejection:** reconstruction FIR image-folding audit covers BDS4/BDS8 at five output-Nyquist positions.
- **2 Transients:** deterministic reconstruction impulse and full-chain swept chirp diagnostics added.
- **3 Long-run stability:** deterministic 131,072-symbol stress sequence per profile covers idle, low-level composite and DC-biased input; reports state peaks and overload/clipping.
- **4 Streaming/latency:** coordinated `StereoEndToEndReference.flush()` drains interpolation history with zero PCM, clocks the tail through modulation/reconstruction, then drains reconstruction FIR. Added idempotence, reset, chunk-equivalence, explicit-zero-extension and tail-count tests.
- **5 Source compatibility:** centralized BDS4 44.1–96 kHz validation, BDS8 positive-rate support, 16/24-bit precision checks, and DSD64/128/256/512 → PCM 192/384/768/1536 kHz mapping at 10/147. This is policy only; production DSD decimation remains unimplemented.
- **6 Performance:** synthetic stereo multi-tone/silence/transient benchmark reports throughput, real-time factor and Python traced peak memory. It is not Rust/WASM performance or real-file validation.
- Added combined regression tests and `docs/SIX_STAGE_VALIDATION.md`; all six diagnostics are included in CI. No arbitrary threshold is presented as quality certification.


### Low-level feedback pole exploration (2026-12-28)
- Added `tools/measure_low_level_candidates.py` to compare the existing BDS4/BDS8 baselines with four experimental second-order feedback pole pairs per profile.
- Candidate coefficients are derived from conjugate homogeneous poles (r e^{\\pm j\\theta}): (a=2r\\cos(\\theta)), (b=-r^2), with radii 0.85/0.92 and angles 0.08/0.16 radians. The derivation characterizes the linear homogeneous recurrence only; it does not prove nonlinear quantizer-loop stability.
- The 120-case matrix covers 0.0003/0.001/0.003/0.01 FS at 10%/30%/45% of source Nyquist, using coherent 8,192-symbol records. It reports in-band/upper-band raw-symbol residual, symbol-mean error, state peaks, and overload/clipping.
- Existing baseline coefficients remain unchanged; no candidate is automatically promoted. The new CI step is an exploratory screening gate only. Reconstructed-PCM validation, broader stress, independent analysis, and listening remain mandatory.


### Low-level sweep result review and metric hardening
- Full CI run #166 completed successfully: Rust formatting/tests/Clippy, all existing DSP measurement stages, the 120-case low-level pole sweep, and Python reference benchmark all passed.
- Review of raw results found that some exploratory pole candidates produce no measurable fundamental output at low levels. The prior dB helper could encode a zero fundamental as negative infinity, which risks misranking a silent candidate as excellent.
- Hardened the report to expose `tracking_valid`, nonzero-symbol fraction, and fundamental gain; no-tone cases are counted separately and excluded from residual ranking. Relative residual fields become JSON `null` when no fundamental is measurable.
- Added regression coverage for this failure mode. No candidate coefficients or production DSP behavior were changed.

 
### First-order feedback topology comparison added (2026-12-28)
- Added explicit BDS4/BDS8 first-order error-feedback candidates (a=1, b=0) as a controlled topology contrast. Existing second-order baseline coefficients remain unchanged.
- Added optional config injection to the stereo and end-to-end experimental reference chain so candidate topologies can be evaluated without modifying profile defaults or the BDS1 container.
- Added a 48-case reconstructed-PCM comparison: two profiles × two topologies × four low-level amplitudes × three coherent frequency positions. Reports both-channel fundamental tracking, gain, THD+N, residual bands, state peaks, and overload counters.
- Added regression coverage for profile matching, low-level DC tracking, stereo isolation, matrix geometry, finite measurements, and overload-free test cases. Added a CI workflow step and docs/FEEDBACK_TOPOLOGY_COMPARISON.md.
- This is a diagnostic candidate, not a production improvement claim. The short CI analysis window and unaligned phase/residual measurement are screening-only; wider phase/frequency/amplitude, delay-aligned measurements, long-run and independent verification are still required. CI validation is pending.
