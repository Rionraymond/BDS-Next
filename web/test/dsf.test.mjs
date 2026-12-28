import test from "node:test";
import assert from "node:assert/strict";
import { parseDsfHeader, readDsfChannelBlockPair } from "../src/dsf.js";

function u32(out, value) { out.push(...new Uint8Array(new Uint32Array([value]).buffer)); }
function u64(out, value) {
  const bytes = new Uint8Array(8);
  new DataView(bytes.buffer).setBigUint64(0, BigInt(value), true);
  out.push(...bytes);
}
function fixture({ sampleRate = 2_822_400, sampleCount = 65, blockSize = 4,
                   channels = 2, dataBytesOverride = null } = {}) {
  const blocks = Math.ceil(Math.ceil(sampleCount / 8) / blockSize);
  const dataBytes = dataBytesOverride ?? blocks * blockSize * 2;
  const dataChunkSize = 12 + dataBytes;
  const fileSize = 28 + 52 + dataChunkSize;
  const out = [];
  out.push(...new TextEncoder().encode("DSD "));
  u64(out, 28); u64(out, fileSize); u64(out, 0);
  out.push(...new TextEncoder().encode("fmt "));
  u64(out, 52);
  u32(out, 1); u32(out, 0); u32(out, 2); u32(out, channels);
  u32(out, sampleRate); u32(out, 1); u64(out, sampleCount);
  u32(out, blockSize); u32(out, 0);
  out.push(...new TextEncoder().encode("data"));
  u64(out, dataChunkSize);
  for (let block = 0; block < blocks; block++) {
    out.push(...new Uint8Array(blockSize).fill(block + 1));
    out.push(...new Uint8Array(blockSize).fill(0xa0 + block));
  }
  return new Uint8Array(out);
}

test("parses stereo DSF block geometry and nominal 10/147 PCM duration", () => {
  const bytes = fixture();
  const info = parseDsfHeader(bytes.buffer, bytes.byteLength);
  assert.equal(info.sampleRate, 2_822_400);
  assert.equal(info.sampleCount, 65);
  assert.equal(info.blockSize, 4);
  assert.equal(info.blockCount, 3);
  assert.equal(info.nominalPcmFrames, 5);
  assert.equal(info.dataOffset, 92);
});

test("accepts all supported DSD rates", () => {
  for (const sampleRate of [2_822_400, 5_644_800, 11_289_600, 22_579_200]) {
    const bytes = fixture({ sampleRate });
    assert.equal(parseDsfHeader(bytes.buffer, bytes.byteLength).sampleRate, sampleRate);
  }
});

test("rejects malformed, unsupported, and truncated DSF headers", () => {
  const valid = fixture();
  assert.throws(() => parseDsfHeader(valid.buffer.slice(0, 80), 80), /truncated/i);
  assert.throws(() => parseDsfHeader(fixture({ channels: 1 }).buffer, fixture({ channels: 1 }).byteLength), /Unsupported DSF/);
  assert.throws(() => parseDsfHeader(fixture({ sampleRate: 2_400_000 }).buffer,
    fixture({ sampleRate: 2_400_000 }).byteLength), /Unsupported DSF/);
  const wrongData = fixture({ dataBytesOverride: 20 });
  assert.throws(() => parseDsfHeader(wrongData.buffer, wrongData.byteLength), /geometry/);
});

test("reads DSF channel blocks in left/right order and excludes final padding", async () => {
  const bytes = fixture();
  const file = new Blob([bytes]);
  const info = parseDsfHeader(bytes.buffer, bytes.byteLength);
  const first = await readDsfChannelBlockPair(file, info, 0);
  const last = await readDsfChannelBlockPair(file, info, 2);
  assert.equal(first.validBits, 32);
  assert.equal(last.validBits, 1);
  assert.equal(first.left.byteLength, 4);
  assert.equal(first.right.byteLength, 4);
  assert.deepEqual(Array.from(first.left), [1, 1, 1, 1]);
  assert.deepEqual(Array.from(first.right), [0xa0, 0xa0, 0xa0, 0xa0]);
  await assert.rejects(() => readDsfChannelBlockPair(file, info, 3), /out of range/i);
});
