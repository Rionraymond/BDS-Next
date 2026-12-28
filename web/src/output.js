/** Patch the final BDS1 header after payload streaming has completed. */
export async function finalizeBdsFile(writable, finalParts) {
  if (!(finalParts instanceof Uint8Array) || finalParts.byteLength < 44) {
    throw new Error("BDS1 finalization must contain a 44-byte header.");
  }
  const header = finalParts.subarray(0, 44);
  const metadataSize = new DataView(header.buffer, header.byteOffset, 44).getUint32(40, true);
  const metadataEnd = 44 + metadataSize;
  if (finalParts.byteLength < metadataEnd) throw new Error("BDS1 metadata patch is truncated.");
  const metadata = finalParts.subarray(44, metadataEnd);
  const tail = finalParts.subarray(metadataEnd);
  if (tail.byteLength) await writable.write(tail);
  await writable.seek(0);
  await writable.write(header);
  await writable.seek(44);
  await writable.write(metadata);
  await writable.close();
}
