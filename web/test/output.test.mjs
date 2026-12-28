import assert from "node:assert/strict";
import test from "node:test";
import { finalizeBdsFile } from "../src/output.js";

class MemoryWritable {
  constructor() {
    this.bytes = new Uint8Array();
    this.position = 0;
    this.closed = false;
  }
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

test("finalization appends tail and patches only the 44-byte BDS1 header", async () => {
  const writable = new MemoryWritable();
  const metadata = new TextEncoder().encode('{"codec":"BDS"}');
  const prefix = new Uint8Array(44 + metadata.length);
  prefix.set(metadata, 44);
  await writable.write(prefix);
  const payload = Uint8Array.from([121, 46, 202, 121, 242]);
  await writable.write(payload.subarray(0, 2));
  await writable.write(payload.subarray(2));

  const finalParts = new Uint8Array(44 + 1);
  finalParts.set(new TextEncoder().encode("BDS1"), 0);
  finalParts[4] = 1;
  finalParts[6] = 44;
  finalParts[44] = 121;
  await finalizeBdsFile(writable, finalParts);

  assert.equal(writable.closed, true);
  assert.equal(writable.bytes.length, 44 + metadata.length + payload.length + 1);
  assert.deepEqual(writable.bytes.subarray(0, 4), new TextEncoder().encode("BDS1"));
  assert.deepEqual(writable.bytes.subarray(44, 44 + metadata.length), metadata);
  assert.deepEqual(writable.bytes.subarray(44 + metadata.length), Uint8Array.from([...payload, 121]));
});

test("finalization rejects a truncated header", async () => {
  const writable = new MemoryWritable();
  await assert.rejects(() => finalizeBdsFile(writable, new Uint8Array(43)), /44-byte header/);
  assert.equal(writable.closed, false);
});
