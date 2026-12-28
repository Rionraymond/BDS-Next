import test from "node:test";
import assert from "node:assert/strict";
import { patchBdsPrefix } from "../src/output.js";

test("patches header and reserved metadata in memory and returns only the payload tail", () => {
  const prefix = new Uint8Array(48).fill(0xaa);
  const finalParts = new Uint8Array(54);
  const view = new DataView(finalParts.buffer);
  finalParts.set(new TextEncoder().encode("BDS1"), 0);
  view.setUint16(4, 1, true);
  view.setUint16(6, 44, true);
  view.setUint32(40, 4, true);
  finalParts.set([1, 2, 3, 4], 44);
  finalParts.set([9, 8], 48);
  const tail = patchBdsPrefix(prefix, finalParts);
  assert.deepEqual(Array.from(prefix.subarray(0, 4)), [66, 68, 83, 49]);
  assert.deepEqual(Array.from(prefix.subarray(44)), [1, 2, 3, 4]);
  assert.deepEqual(Array.from(tail), [9, 8]);
});

test("rejects a prefix with a mismatched reserved metadata size", () => {
  const prefix = new Uint8Array(47);
  const finalParts = new Uint8Array(48);
  new DataView(finalParts.buffer).setUint32(40, 4, true);
  assert.throws(() => patchBdsPrefix(prefix, finalParts), /prefix length/i);
});
