import test from "node:test";
import assert from "node:assert/strict";
import { makePcmWavHeader, encodePcmBlock } from "../src/wav-output.js";

test("builds valid stereo PCM WAV headers for 16/24-bit output", () => {
  for (const bitDepth of [16, 24]) {
    const header = makePcmWavHeader(48_000, bitDepth, 10);
    const view = new DataView(header.buffer);
    assert.equal(new TextDecoder().decode(header.subarray(0, 4)), "RIFF");
    assert.equal(view.getUint32(24, true), 48_000);
    assert.equal(view.getUint16(22, true), 2);
    assert.equal(view.getUint16(34, true), bitDepth);
    assert.equal(view.getUint32(40, true), 10 * 2 * (bitDepth / 8));
  }
});

test("quantizes and clamps interleaved stereo samples to signed PCM", () => {
  const pcm16 = encodePcmBlock(new Float64Array([-1, 1, 0, 0.5]), 16);
  const view16 = new DataView(pcm16.buffer);
  assert.equal(view16.getInt16(0, true), -32768);
  assert.equal(view16.getInt16(2, true), 32767);
  assert.equal(view16.getInt16(4, true), 0);
  assert.equal(view16.getInt16(6, true), 16384);
  const pcm24 = encodePcmBlock(new Float64Array([-1, 1]), 24);
  assert.deepEqual(Array.from(pcm24), [0, 0, 128, 255, 255, 127]);
});

test("rejects non-finite decoded samples instead of silently writing zeros", () => {
  assert.throws(() => encodePcmBlock(new Float64Array([Number.NaN, 0]), 16), /non-finite/i);
});
