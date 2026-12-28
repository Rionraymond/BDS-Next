import test from "node:test";
import assert from "node:assert/strict";
import { crc32Bytes, validateBdsPayload } from "../src/bds-integrity.js";

test("CRC32 uses the standard ISO-HDLC check vector", () => {
  assert.equal(crc32Bytes(new TextEncoder().encode("123456789")), 0xcbf43926);
});

test("BDS payload validation accepts legal radix-3 bytes and neutral padding", async () => {
  const payload = new Uint8Array([4]);
  const file = new Blob([payload]);
  const info = {
    payloadOffset: 0, payloadSize: 1, payloadCrc32: crc32Bytes(payload),
    frameCount: 1, channels: 1, osr: 3,
  };
  const result = await validateBdsPayload(file, info, { chunkSize: 1 });
  assert.equal(result.crc32, info.payloadCrc32);
  assert.equal(result.payloadBytes, 1);
});

test("BDS payload validation rejects CRC mismatch, invalid bytes, and non-neutral padding", async () => {
  const valid = new Uint8Array([4]);
  const file = new Blob([valid]);
  const base = {
    payloadOffset: 0, payloadSize: 1, payloadCrc32: crc32Bytes(valid),
    frameCount: 1, channels: 1, osr: 3,
  };
  await assert.rejects(
    validateBdsPayload(file, { ...base, payloadCrc32: 0 }),
    /CRC32 mismatch/,
  );
  const invalidByte = new Blob([new Uint8Array([243])]);
  await assert.rejects(
    validateBdsPayload(invalidByte, { ...base, payloadCrc32: crc32Bytes(new Uint8Array([243])) }),
    /invalid radix-3 byte/,
  );
  const invalidPadding = new Blob([new Uint8Array([3])]);
  await assert.rejects(
    validateBdsPayload(invalidPadding, { ...base, payloadCrc32: crc32Bytes(new Uint8Array([3])) }),
    /non-neutral radix-3 padding/,
  );
});

test("BDS payload validation can be cancelled between bounded reads", async () => {
  const payload = new Uint8Array([4, 4, 4, 4]);
  const file = new Blob([payload]);
  const info = {
    payloadOffset: 0, payloadSize: payload.length, payloadCrc32: crc32Bytes(payload),
    frameCount: 1, channels: 1, osr: 3,
  };
  await assert.rejects(
    validateBdsPayload(file, info, { chunkSize: 1, shouldCancel: () => true }),
    (error) => error.name === "AbortError",
  );
});
