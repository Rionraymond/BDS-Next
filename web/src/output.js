/** Patch the final BDS1 header after payload streaming has completed. */
export async function finalizeBdsFile(writable, finalParts) {
  if (!(finalParts instanceof Uint8Array) || finalParts.byteLength < 44) {
    throw new Error("BDS1 finalization must contain a 44-byte header.");
  }
  const header = finalParts.subarray(0, 44);
  const tail = finalParts.subarray(44);
  if (tail.byteLength) await writable.write(tail);
  await writable.seek(0);
  await writable.write(header);
  await writable.close();
}
