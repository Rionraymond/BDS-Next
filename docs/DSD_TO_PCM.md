# DSD/DSF to PCM conversion


## Bounded-memory aligned streaming

The Rust DSF path now offers a delay-aligned block API. It applies the 10/147 polyphase converter, then a bounded 48-tap fractional-delay queue that retains only a short look-ahead window and emits exactly the nominal PCM frame count. Raw causal and aligned block APIs are mutually exclusive. `DsfBdsStreamEncoder` connects the aligned DSF stream directly to the BDS8 writer, preserving the existing BDS1 v1 `.bds` container and recording DSF source/filter provenance in JSON metadata. The caller must read all DSF blocks, call `flush_dsd()`, then optionally `flush_dsp()` before finalizing.
