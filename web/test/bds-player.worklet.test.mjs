import test from "node:test";
import assert from "node:assert/strict";

let RegisteredProcessor = null;
const sent = [];
globalThis.sampleRate = 48_000;
globalThis.AudioWorkletProcessor = class {
  constructor() {
    this.port = {
      onmessage: null,
      postMessage(message) { sent.push(message); },
    };
  }
};
globalThis.registerProcessor = (name, processor) => {
  assert.equal(name, "bds-realtime-buffer");
  RegisteredProcessor = processor;
};
await import("../src/bds-player.worklet.js");

test("AudioWorklet buffer preserves stereo order and reports playback completion", () => {
  sent.length = 0;
  const player = new RegisteredProcessor({ processorOptions: { totalFrames: 4 } });
  player.port.onmessage({ data: {
    type: "chunk", id: 1, frames: 4,
    pcm: new Float32Array([0.1, -0.1, 0.2, -0.2, 0.3, -0.3, 0.4, -0.4]),
  } });
  player.port.onmessage({ data: { type: "play" } });
  const left = new Float32Array(128);
  const right = new Float32Array(128);
  const keepAlive = player.process([], [[left, right]]);
  // AudioWorklet outputs Float32 samples; compare with a small representation tolerance.
  assert.ok(Math.abs(left[0] - 0.1) < 1e-6);
  assert.ok(Math.abs(right[0] + 0.1) < 1e-6);
  assert.ok(Math.abs(left[3] - 0.4) < 1e-6);
  assert.ok(Math.abs(right[3] + 0.4) < 1e-6);
  assert.equal(player.playedFrames, 4);
  player.port.onmessage({ data: { type: "end", totalFrames: 4 } });
  assert.equal(player.process([], [[new Float32Array(128), new Float32Array(128)]]), false);
  assert.equal(keepAlive, true);
  assert.equal(sent.at(-1).type, "ended");
});

test("AudioWorklet pause holds queue position and stop clears buffered audio", () => {
  const player = new RegisteredProcessor({ processorOptions: { totalFrames: 8 } });
  player.port.onmessage({ data: {
    type: "chunk", id: 1, frames: 2, pcm: new Float32Array([0.5, 0.5, 0.6, 0.6]),
  } });
  const left = new Float32Array(128);
  const right = new Float32Array(128);
  player.process([], [[left, right]]);
  assert.equal(player.playedFrames, 0);
  player.port.onmessage({ data: { type: "play" } });
  player.process([], [[left, right]]);
  assert.equal(player.playedFrames, 2);
  player.port.onmessage({ data: { type: "stop" } });
  assert.equal(player.queuedFrames, 0);
  assert.equal(player.playedFrames, 0);
});
