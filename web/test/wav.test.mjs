import test from "node:test";
import assert from "node:assert/strict";
import { parseWavHeader, decodePcmChunk } from "../src/wav.js";

function fourCC(view, offset, value) {
  for (let i = 0; i < 4; i++) view.setUint8(offset + i, value.charCodeAt(i));
}
function makeWav(bitDepth, samples, options = {}) {
  const bytesPerSample = bitDepth / 8;
  const blockAlign = options.blockAlign ?? bytesPerSample * 2;
  const dataBytes = samples.length * bytesPerSample;
  const buffer = new ArrayBuffer(44 + dataBytes);
  const view = new DataView(buffer);
  fourCC(view, 0, "RIFF");
  view.setUint32(4, buffer.byteLength - 8, true);
  fourCC(view, 8, "WAVE");
  fourCC(view, 12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, options.tag ?? 1, true);
  view.setUint16(22, 2, true);
  view.setUint32(24, 48_000, true);
  view.setUint32(28, 48_000 * blockAlign, true);
  view.setUint16(32, blockAlign, true);
  view.setUint16(34, bitDepth, true);
  fourCC(view, 36, "data");
  view.setUint32(40, dataBytes, true);
  let p = 44;
  if (bitDepth === 16) {
    for (const sample of samples) { view.setInt16(p, sample, true); p += 2; }
  } else {
    for (const sample of samples) {
      const value = sample & 0xffffff;
      view.setUint8(p, value & 255);
      view.setUint8(p + 1, (value >>> 8) & 255);
      view.setUint8(p + 2, (value >>> 16) & 255);
      p += 3;
    }
  }
  return buffer;
}

test("parses stereo 16-bit PCM WAV header", () => {
  const wav = makeWav(16, [-32768, 32767, 16384, -16384]);
  const info = parseWavHeader(wav, wav.byteLength);
  assert.equal(info.sampleRate, 48_000);
  assert.equal(info.channels, 2);
  assert.equal(info.bitDepth, 16);
  assert.equal(info.frameCount, 2);
  assert.equal(info.offset, 44);
});

test("decodes signed 16-bit stereo samples", () => {
  const data = new ArrayBuffer(8);
  const view = new DataView(data);
  view.setInt16(0, -32768, true);
  view.setInt16(2, 32767, true);
  view.setInt16(4, 16384, true);
  view.setInt16(6, -16384, true);
  const pcm = decodePcmChunk(data, 16, 2);
  assert.deepEqual(Array.from(pcm.left), [-1, 0.5]);
  assert.deepEqual(Array.from(pcm.right), [32767 / 32768, -0.5]);
});

test("decodes signed 24-bit stereo samples", () => {
  const data = new ArrayBuffer(6);
  const view = new DataView(data);
  const values = [-8388608, 8388607];
  values.forEach((sample, i) => {
    const value = sample & 0xffffff;
    view.setUint8(i * 3, value & 255);
    view.setUint8(i * 3 + 1, (value >>> 8) & 255);
    view.setUint8(i * 3 + 2, (value >>> 16) & 255);
  });
  const pcm = decodePcmChunk(data, 24, 1);
  assert.equal(pcm.left[0], -1);
  assert.equal(pcm.right[0], 8388607 / 8388608);
});

test("rejects unsupported WAV format and invalid block alignment", () => {
  const extensible = makeWav(16, [0, 0], { tag: 0xfffe });
  assert.throws(() => parseWavHeader(extensible, extensible.byteLength), /integer PCM/);
  const invalid = makeWav(16, [0, 0], { blockAlign: 2 });
  assert.throws(() => parseWavHeader(invalid, invalid.byteLength), /block alignment/);
});

test("rejects empty or truncated WAV data", () => {
  const empty = makeWav(16, []);
  assert.throws(() => parseWavHeader(empty, empty.byteLength), /empty/);
  const valid = makeWav(16, [0, 0]);
  assert.throws(() => parseWavHeader(valid, valid.byteLength - 1), /extends beyond/);
});
