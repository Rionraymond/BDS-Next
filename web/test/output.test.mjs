import test from "node:test";
import assert from "node:assert/strict";
import { finalizeBdsFile, patchBdsPrefix } from "../src/output.js";

test("patches header and reserved metadata in memory and returns only the payload tail", () => {
  const prefix = new Uint8Array(48).fill(0xaa);
  const finalParts = new Uint8Array(50);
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

class MemoryWritable {
  constructor() { this.bytes = new Uint8Array(); this.position = 0; this.closed = false; }
  async write(input) {
    const data = Uint8Array.from(input);
    const end = this.position + data.length;
    if (end > this.bytes.length) {
      const grown = new Uint8Array(end);
      grown.set(this.bytes);
      this.bytes = grown;
    }
    this.bytes.set(data, this.position);
    this.position = end;
  }
  async seek(position) { this.position = position; }
  async close() { this.closed = true; }
}

test("file finalization patches the header and reserved metadata, then appends only payload tail", async () => {
  const writable = new MemoryWritable();
  const placeholder = new TextEncoder().encode('{"codec":"BDS","x":0}');
  const finalMetadata = new TextEncoder().encode('{"codec":"BDS","x":1}');
  const prefix = new Uint8Array(44 + placeholder.length);
  prefix.set(placeholder, 44);
  await writable.write(prefix);
  const payload = Uint8Array.from([121, 46, 202, 121, 242]);
  await writable.write(payload);

  const finalParts = new Uint8Array(44 + finalMetadata.length + 1);
  finalParts.set(new TextEncoder().encode("BDS1"), 0);
  new DataView(finalParts.buffer).setUint16(4, 1, true);
  new DataView(finalParts.buffer).setUint16(6, 44, true);
  new DataView(finalParts.buffer).setUint32(40, finalMetadata.length, true);
  finalParts.set(finalMetadata, 44);
  finalParts[44 + finalMetadata.length] = 121;
  await finalizeBdsFile(writable, finalParts);

  assert.equal(writable.closed, true);
  assert.deepEqual(writable.bytes.subarray(44, 44 + finalMetadata.length), finalMetadata);
  assert.deepEqual(writable.bytes.subarray(44 + finalMetadata.length), Uint8Array.from([...payload, 121]));
});
