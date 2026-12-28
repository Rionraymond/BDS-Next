import test from "node:test";
import assert from "node:assert/strict";
import { parseBdsHeader } from "../src/bds.js";

function makeBds({ sampleRate = 44_100, bitDepth = 24, osr = 32, frames = 3,
                   metadata = { codec: "BDS", profile: osr === 32 ? "BDS4" : "BDS8", osr } } = {}) {
  const metadataBytes = new TextEncoder().encode(JSON.stringify(metadata));
  const payloadSize = Math.ceil(frames * 2 * osr / 5);
  const bytes = new Uint8Array(44 + metadataBytes.length + payloadSize);
  const view = new DataView(bytes.buffer);
  bytes.set(new TextEncoder().encode("BDS1"), 0);
  view.setUint16(4, 1, true); view.setUint16(6, 44, true);
  view.setUint32(8, sampleRate, true); view.setUint8(12, bitDepth);
  view.setUint8(13, 2); view.setUint16(14, osr, true);
  view.setUint32(16, 0, true); view.setBigUint64(20, BigInt(frames), true);
  view.setBigUint64(28, BigInt(payloadSize), true); view.setUint32(36, 0, true);
  view.setUint32(40, metadataBytes.length, true);
  bytes.set(metadataBytes, 44);
  return { bytes, metadataBytes };
}

test("parses BDS4 and BDS8 BDS1 v1 geometry", () => {
  for (const spec of [{}, { sampleRate: 192_000, osr: 64 }]) {
    const { bytes, metadataBytes } = makeBds(spec);
    const info = parseBdsHeader(bytes.subarray(0, 44), metadataBytes, bytes.byteLength);
    assert.equal(info.frameCount, 3);
    assert.equal(info.payloadOffset, 44 + metadataBytes.length);
    assert.equal(info.osr, spec.osr ?? 32);
  }
});

test("rejects invalid profile, payload geometry, metadata, and file length", () => {
  const valid = makeBds();
  const badMagic = valid.bytes.slice();
  badMagic[0] = 0;
  assert.throws(() => parseBdsHeader(badMagic.subarray(0, 44), valid.metadataBytes, badMagic.byteLength), /BDS1/);
  const badSize = valid.bytes.slice();
  new DataView(badSize.buffer).setBigUint64(28, 1n, true);
  assert.throws(() => parseBdsHeader(badSize.subarray(0, 44), valid.metadataBytes, badSize.byteLength), /payload size/);
  const badMetadata = new TextEncoder().encode(JSON.stringify({ codec: "BDS", profile: "BDS8", osr: 64 }));
  assert.throws(() => parseBdsHeader(valid.bytes.subarray(0, 44), badMetadata, valid.bytes.byteLength), /metadata profile/);
  assert.throws(() => parseBdsHeader(valid.bytes.subarray(0, 44), valid.metadataBytes, valid.bytes.byteLength - 1), /declared size/);
});
