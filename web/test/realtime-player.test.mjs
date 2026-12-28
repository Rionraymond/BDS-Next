import test from "node:test";
import assert from "node:assert/strict";
import { BdsRealtimePlayer } from "../src/realtime-player.js";

test("realtime playback cannot bypass the two-second prebuffer", () => {
  const messages = [];
  const statuses = [];
  const player = new BdsRealtimePlayer({
    onStatus: (message) => statuses.push(message),
  });
  player.active = true;
  player.loading = true;
  player.playRequested = true;
  player.info = { sampleRate: 48_000, frameCount: 300_000 };
  player.node = { port: { postMessage: (message) => messages.push(message) } };

  player.queuedFrames = 48_000 * 1.99;
  player._maybeStart();
  assert.equal(player.playing, false);
  assert.equal(player.loading, true);
  assert.equal(messages.length, 0);

  player.queuedFrames = 48_000 * 2;
  player._maybeStart();
  assert.equal(player.playing, true);
  assert.equal(player.loading, false);
  assert.equal(player.playRequested, false);
  assert.deepEqual(messages, [{ type: "play" }]);
  assert.equal(statuses.at(-1), "Playing BDS1 · CRC32 verified · adaptive buffer active.");
});
