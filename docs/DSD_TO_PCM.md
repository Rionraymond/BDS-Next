# DSD/DSF to PCM conversion

## Streaming conversion

The Rust DSF path reads stereo channel blocks incrementally, unpacks DSD bits LSB-first, and converts them with the rational 10/147 polyphase resampler. A bounded 48-tap fractional-delay queue compensates the FIR group delay and emits exactly the nominal PCM frame count. Raw causal and aligned block APIs are mutually exclusive; aligned flush is idempotent.

DsfBdsStreamEncoder connects the aligned DSF reader directly to the BDS8 writer. DsdBdsBlockEncoder exposes the same conversion to WebAssembly for browser workers that read DSF channel-block pairs from the File API. Both paths preserve the existing BDS1 v1 .bds container and record source/filter provenance in JSON metadata.

The browser worker validates the DSF header and block geometry, then streams one left/right channel-block pair at a time. It does not buffer the full DSF file or the full intermediate PCM signal. The caller processes all blocks, calls flush_dsd(), then optionally flush_dsp() before finalizing.
