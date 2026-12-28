import init, { WasmBdsStreamEncoder } from "../pkg/bds_core.js";
import { parseWavHeader, decodePcmChunk } from "./wav.js";

let cancelRequested = false;

async function inspectWav(file) {
  const headerBytes = await file.slice(0, Math.min(file.size, 1024 * 1024)).arrayBuffer();
  return parseWavHeader(headerBytes, file.size);
}

function formatBytes(bytes) {
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KiB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MiB`;
}

async function encode({ file, requestedProfile, outputHandle }) {
  cancelRequested = false;
  let encoder = null;
  let writable = null;
  try {
    await init();
    const wav = await inspectWav(file);
    const profile = requestedProfile === "auto"
      ? (wav.sampleRate >= 44_100 && wav.sampleRate <= 96_000 ? "BDS4" : "BDS8")
      : requestedProfile;
    if (profile === "BDS4" && (wav.sampleRate < 44_100 || wav.sampleRate > 96_000)) {
      throw new Error("BDS4 requires PCM rates from 44.1 kHz through 96 kHz.");
    }
    const osr = profile === "BDS4" ? 32 : 64;
    const metadata = {
      codec: "BDS",
      profile,
      osr,
      source: {
        container: "WAV",
        filename: file.name,
        sample_rate: wav.sampleRate,
        bit_depth: wav.bitDepth,
        channels: 2,
      },
      encoder: { name: "BDS-Next experimental Rust/WASM", version: "0.1.0" },
    };
    encoder = new WasmBdsStreamEncoder(
      profile, wav.sampleRate, wav.bitDepth, BigInt(wav.frameCount), JSON.stringify(metadata),
    );
    const prefix = encoder.prefix();
    const payloadSize = Math.ceil(wav.frameCount * 2 * osr / 5);
    const estimatedSize = prefix.byteLength + payloadSize;
    const memoryLimit = 256 * 1024 * 1024;
    const chunks = [];
    if (outputHandle) {
      writable = await outputHandle.createWritable();
      await writable.write(prefix);
    } else {
      if (estimatedSize > memoryLimit) {
        throw new Error(
          `Estimated BDS output is ${formatBytes(estimatedSize)}. This browser has no direct file-save API; memory fallback is limited to 256 MiB.`,
        );
      }
      chunks.push(prefix);
    }

    const chunkFrames = 2048;
    for (let first = 0; first < wav.frameCount; first += chunkFrames) {
      if (cancelRequested) {
        encoder.abort();
        if (writable) await writable.abort();
        self.postMessage({ type: "cancelled" });
        return;
      }
      const frames = Math.min(chunkFrames, wav.frameCount - first);
      const startByte = wav.offset + first * wav.blockAlign;
      const endByte = startByte + frames * wav.blockAlign;
      const buffer = await file.slice(startByte, endByte).arrayBuffer();
      const channels = decodePcmChunk(buffer, wav.bitDepth, frames);
      const payloadChunk = encoder.process(channels.left, channels.right);
      if (writable) {
        if (payloadChunk.byteLength) await writable.write(payloadChunk);
      } else if (payloadChunk.byteLength) {
        chunks.push(payloadChunk);
      }
      const percent = ((first + frames) / wav.frameCount) * 100;
      self.postMessage({
        type: "progress", percent,
        detail: `${profile} · ${wav.sampleRate.toLocaleString()} Hz · PCM ${wav.bitDepth}-bit · ${first + frames}/${wav.frameCount} frames`,
      });
    }
    if (cancelRequested) {
      encoder.abort();
      if (writable) await writable.abort();
      self.postMessage({ type: "cancelled" });
      return;
    }

    const stats = JSON.parse(encoder.stats_json());
    const finalParts = encoder.finalize();
    const finalHeader = finalParts.subarray(0, 44);
    const finalPayloadTail = finalParts.subarray(44);
    if (writable) {
      if (finalPayloadTail.byteLength) await writable.write(finalPayloadTail);
      await writable.seek(0);
      await writable.write(finalHeader);
      await writable.close();
      writable = null;
      self.postMessage({
        type: "done",
        savedDirectly: true,
        fileName: outputHandle.name,
        sizeLabel: formatBytes(estimatedSize),
        stats,
        detail: `${profile} · ${wav.sampleRate.toLocaleString()} Hz · ${wav.bitDepth}-bit · ${wav.frameCount.toLocaleString()} frames · BDS1 v1 · streamed to disk`,
      });
    } else {
      chunks[0].set(finalHeader, 0);
      if (finalPayloadTail.byteLength) chunks.push(finalPayloadTail);
      const blob = new Blob(chunks, { type: "application/octet-stream" });
      self.postMessage({
        type: "done",
        blob,
        sizeLabel: formatBytes(blob.size),
        stats,
        detail: `${profile} · ${wav.sampleRate.toLocaleString()} Hz · ${wav.bitDepth}-bit · ${wav.frameCount.toLocaleString()} frames · BDS1 v1`,
      });
    }
  } catch (error) {
    encoder?.abort();
    if (writable) {
      try { await writable.abort(); } catch (_) { /* preserve original error */ }
    }
    throw error;
  }
}

self.addEventListener("message", (event) => {
  if (event.data?.type === "cancel") {
    cancelRequested = true;
  } else if (event.data?.type === "encode") {
    encode(event.data).catch((error) => {
      self.postMessage({ type: "error", message: error?.message || String(error) });
    });
  }
});
