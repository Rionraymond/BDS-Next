import { readFileSync, writeFileSync } from "node:fs";
import { initSync, WasmBdsEncoder, WasmBdsStreamEncoder, WasmDsdBdsBlockEncoder, WasmBdsBlockDecoder } from "../pkg/bds_core.js";

const wasm = readFileSync(new URL("../pkg/bds_core_bg.wasm", import.meta.url));
initSync({ module: wasm });

const frames = 256;
const left = new Float32Array(frames);
const right = new Float32Array(frames);
for (let i = 0; i < frames; i++) {
  left[i] = 0.12 * Math.sin(2 * Math.PI * 7 * i / frames);
  right[i] = 0.08 * Math.sin(2 * Math.PI * 5 * i / frames + 0.37);
}
const encoder = new WasmBdsEncoder(
  "BDS4", 44_100, 16, BigInt(frames),
  JSON.stringify({ source: { kind: "wasm-smoke-test" } }),
);
encoder.process(left.subarray(0, 1), right.subarray(0, 1));
encoder.process(left.subarray(1, 127), right.subarray(1, 127));
encoder.process(left.subarray(127), right.subarray(127));
const stats = JSON.parse(encoder.stats_json());
if (stats.processed_frames !== frames || stats.declared_frames !== frames) {
  throw new Error("WASM encoder frame statistics mismatch");
}
if (stats.left.symbols_processed !== frames * 32 || stats.right.symbols_processed !== frames * 32) {
  throw new Error("WASM encoder symbol statistics mismatch");
}
const bytes = encoder.finalize();
const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
const magic = String.fromCharCode(...bytes.subarray(0, 4));
if (magic !== "BDS1") throw new Error("WASM output is not BDS1");
if (view.getUint32(8, true) !== 44_100) throw new Error("sample-rate header mismatch");
if (view.getUint8(12) !== 16 || view.getUint8(13) !== 2) throw new Error("PCM format header mismatch");
if (view.getUint16(14, true) !== 32) throw new Error("BDS4 OSR mismatch");
if (view.getBigUint64(20, true) !== BigInt(frames)) throw new Error("frame-count mismatch");
const payloadSize = Number(view.getBigUint64(28, true));
const storedCrc = view.getUint32(36, true);
const metadataSize = view.getUint32(40, true);
const payloadOffset = 44 + metadataSize;
if (payloadSize !== Math.ceil(frames * 2 * 32 / 5)) throw new Error("payload geometry mismatch");
if (bytes.byteLength !== payloadOffset + payloadSize) throw new Error("file length mismatch");
let crc = 0xffffffff;
for (const byte of bytes.subarray(payloadOffset)) {
  crc ^= byte;
  for (let bit = 0; bit < 8; bit++) {
    crc = (crc >>> 1) ^ ((crc & 1) ? 0xedb88320 : 0);
  }
}
crc = (crc ^ 0xffffffff) >>> 0;
if (crc !== storedCrc) throw new Error("payload CRC32 mismatch");
writeFileSync("/tmp/bds1-wasm-smoke.bds", bytes);
const metadata = JSON.parse(new TextDecoder().decode(bytes.subarray(44, payloadOffset)));
if (metadata.codec !== "BDS" || metadata.profile !== "BDS4" || metadata.osr !== 32) {
  throw new Error("metadata identity mismatch");
}
const stream = new WasmBdsStreamEncoder(
  "BDS4", 44_100, 16, BigInt(frames),
  JSON.stringify({ source: { kind: "wasm-smoke-test" } }),
);
const streamParts = [stream.prefix()];
for (const [start, end] of [[0, 1], [1, 127], [127, frames]]) {
  const payload = stream.process(left.subarray(start, end), right.subarray(start, end));
  if (payload.byteLength) streamParts.push(payload);
}
const streamTail = stream.flush_dsp();
if (streamTail.byteLength) streamParts.push(streamTail);
const streamStats = JSON.parse(stream.stats_json());
if (streamStats.processed_frames !== frames) throw new Error("stream frame statistics mismatch");
const streamFinalParts = stream.finalize();
const streamMetadataSize = new DataView(streamFinalParts.buffer, streamFinalParts.byteOffset, 44).getUint32(40, true);
streamParts[0].set(streamFinalParts.subarray(0, 44), 0);
streamParts[0].set(streamFinalParts.subarray(44, 44 + streamMetadataSize), 44);
streamParts.push(streamFinalParts.subarray(44 + streamMetadataSize));
const streamLength = streamParts.reduce((sum, part) => sum + part.byteLength, 0);
const streamedBytes = new Uint8Array(streamLength);
let streamOffset = 0;
for (const part of streamParts) {
  streamedBytes.set(part, streamOffset);
  streamOffset += part.byteLength;
}
streamedBytes.set(streamFinalParts.subarray(0, 44), 0);
if (streamedBytes.byteLength !== bytes.byteLength) throw new Error("streamed BDS length mismatch");
for (let i = 0; i < bytes.byteLength; i++) {
  if (streamedBytes[i] !== bytes[i]) throw new Error(`streamed BDS differs at byte ${i}`);
}
console.log(`WASM buffered/streaming BDS1 smoke test passed: ${bytes.byteLength} bytes, CRC32 valid.`);

const dsd = new WasmDsdBdsBlockEncoder(
  2_822_400, 65n, 24, JSON.stringify({ source_name: "fixture.dsf" }),
);
const dsdParts = [dsd.prefix()];
const leftBlocks = [
  new Uint8Array([0x55, 0xaa, 0x0f, 0xf0]),
  new Uint8Array([0x54, 0xaa, 0x0f, 0xf0]),
  new Uint8Array([0x57, 0xaa, 0x0f, 0xf0]),
];
const rightBlocks = [
  new Uint8Array([0xaa, 0x55, 0xf0, 0x0f]),
  new Uint8Array([0xab, 0x55, 0xf0, 0x0f]),
  new Uint8Array([0xa8, 0x55, 0xf0, 0x0f]),
];
for (let i = 0; i < 3; i++) {
  const block = dsd.process_dsf_block(leftBlocks[i], rightBlocks[i], i === 2 ? 1 : 32);
  if (block.byteLength) dsdParts.push(block);
}
const dsdTail = dsd.flush_dsd();
if (dsdTail.byteLength) dsdParts.push(dsdTail);
const dsdDspTail = dsd.flush_dsp();
if (dsdDspTail.byteLength) dsdParts.push(dsdDspTail);
const dsdStats = JSON.parse(dsd.stats_json());
if (dsdStats.processed_bits !== 65 || dsdStats.expected_bits !== 65
    || dsdStats.processed_frames !== 5 || dsdStats.declared_frames !== 5) {
  throw new Error("WASM DSD frame/bit statistics mismatch");
}
const dsdFinalParts = dsd.finalize();
const dsdFinalMetadataSize = new DataView(dsdFinalParts.buffer, dsdFinalParts.byteOffset, 44).getUint32(40, true);
dsdParts[0].set(dsdFinalParts.subarray(0, 44), 0);
dsdParts[0].set(dsdFinalParts.subarray(44, 44 + dsdFinalMetadataSize), 44);
if (dsdFinalParts.byteLength > 44 + dsdFinalMetadataSize) {
  dsdParts.push(dsdFinalParts.subarray(44 + dsdFinalMetadataSize));
}
const dsdLength = dsdParts.reduce((sum, part) => sum + part.byteLength, 0);
const dsdBytes = new Uint8Array(dsdLength);
let dsdOffset = 0;
for (const part of dsdParts) {
  dsdBytes.set(part, dsdOffset);
  dsdOffset += part.byteLength;
}
const dsdView = new DataView(dsdBytes.buffer, dsdBytes.byteOffset, dsdBytes.byteLength);
if (String.fromCharCode(...dsdBytes.subarray(0, 4)) !== "BDS1") throw new Error("WASM DSD output is not BDS1");
if (dsdView.getUint32(8, true) !== 192_000 || dsdView.getUint16(14, true) !== 64) {
  throw new Error("WASM DSD BDS8 profile/rate mismatch");
}
if (dsdView.getBigUint64(20, true) !== 5n) throw new Error("WASM DSD frame count mismatch");
const dsdMetadataSize = dsdView.getUint32(40, true);
const dsdMetadata = JSON.parse(new TextDecoder().decode(dsdBytes.subarray(44, 44 + dsdMetadataSize)));
if (dsdMetadata.source.container !== "DSF" || dsdMetadata.conversion.ratio_up !== 10
    || dsdMetadata.conversion.ratio_down !== 147 || dsdMetadata.profile !== "BDS8") {
  throw new Error("WASM DSD conversion metadata mismatch");
}
writeFileSync("/tmp/bds1-wasm-dsf-smoke.bds", dsdBytes);
console.log(`WASM DSF block-to-BDS8 smoke test passed: ${dsdBytes.byteLength} bytes.`);

function decodeBdsBlockwise(bdsBytes, chunkSize) {
  const view = new DataView(bdsBytes.buffer, bdsBytes.byteOffset, bdsBytes.byteLength);
  const metadataSize = view.getUint32(40, true);
  const payloadStart = 44 + metadataSize;
  const decoder = new WasmBdsBlockDecoder(
    bdsBytes.subarray(0, 44), bdsBytes.subarray(44, payloadStart),
  );
  const chunks = [];
  for (let offset = payloadStart; offset < bdsBytes.byteLength; offset += chunkSize) {
    const decoded = decoder.process_payload_chunk(
      bdsBytes.subarray(offset, Math.min(offset + chunkSize, bdsBytes.byteLength)),
    );
    if (decoded.length) chunks.push(decoded);
  }
  const tail = decoder.finish();
  if (tail.length) chunks.push(tail);
  if (decoder.frames_emitted() !== decoder.declared_frames()) {
    throw new Error("WASM BDS decoder did not emit its declared frame count");
  }
  const length = chunks.reduce((sum, chunk) => sum + chunk.length, 0);
  const output = new Float64Array(length);
  let offset = 0;
  for (const chunk of chunks) {
    output.set(chunk, offset);
    offset += chunk.length;
  }
  return output;
}

const decodedPcm = decodeBdsBlockwise(bytes, 13);
if (decodedPcm.length !== frames * 2 || !decodedPcm.every(Number.isFinite)) {
  throw new Error("WASM BDS4 block decoder output geometry/finite check failed");
}
const decodedDsdPcm = decodeBdsBlockwise(dsdBytes, 7);
if (decodedDsdPcm.length !== 10 || !decodedDsdPcm.every(Number.isFinite)) {
  throw new Error("WASM BDS8/DSF block decoder output geometry/finite check failed");
}
console.log("WASM BDS4/BDS8 incremental decoder smoke tests passed.");
