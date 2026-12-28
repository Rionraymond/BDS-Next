import { readFileSync } from "node:fs";
import { initSync, WasmBdsEncoder, WasmBdsStreamEncoder } from "../pkg/bds_core.js";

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
const metadata = JSON.parse(new TextDecoder().decode(bytes.subarray(44, payloadOffset)));
if (metadata.codec !== "BDS" || metadata.profile !== "BDS4" || metadata.osr !== 32) {
  throw new Error("metadata identity mismatch");
}
// The streaming API must produce byte-identical BDS1 output while retaining
// only a bounded payload block in WASM memory at a time.
const streamEncoder = new WasmBdsStreamEncoder(
  "BDS4", 44_100, 16, BigInt(frames),
  JSON.stringify({ source: { kind: "wasm-smoke-test" } }),
);
const prefix = streamEncoder.prefix();
const streamed = [prefix];
streamed.push(streamEncoder.process(left.subarray(0, 1), right.subarray(0, 1)));
streamed.push(streamEncoder.process(left.subarray(1, 127), right.subarray(1, 127)));
streamed.push(streamEncoder.process(left.subarray(127), right.subarray(127)));
const finalParts = streamEncoder.finalize();
prefix.set(finalParts.subarray(0, 44), 0);
streamed.push(finalParts.subarray(44));
const streamedLength = streamed.reduce((sum, part) => sum + part.byteLength, 0);
const streamedBytes = new Uint8Array(streamedLength);
let streamedOffset = 0;
for (const part of streamed) {
  streamedBytes.set(part, streamedOffset);
  streamedOffset += part.byteLength;
}
if (streamedBytes.byteLength !== bytes.byteLength
    || streamedBytes.some((value, index) => value !== bytes[index])) {
  throw new Error("streaming WASM output differs from buffered BDS1 output");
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
const streamStats = JSON.parse(stream.stats_json());
if (streamStats.processed_frames !== frames) throw new Error("stream frame statistics mismatch");
const finalParts = stream.finalize();
streamParts.push(finalParts.subarray(44));
const streamLength = streamParts.reduce((sum, part) => sum + part.byteLength, 0);
const streamedBytes = new Uint8Array(streamLength);
let streamOffset = 0;
for (const part of streamParts) {
  streamedBytes.set(part, streamOffset);
  streamOffset += part.byteLength;
}
streamedBytes.set(finalParts.subarray(0, 44), 0);
if (streamedBytes.byteLength !== bytes.byteLength) throw new Error("streamed BDS length mismatch");
for (let i = 0; i < bytes.byteLength; i++) {
  if (streamedBytes[i] !== bytes[i]) throw new Error(`streamed BDS differs at byte ${i}`);
}
console.log(`WASM buffered/streaming BDS1 smoke test passed: ${bytes.byteLength} bytes, CRC32 valid.`);
