import init, { WasmBdsEncoder } from "../pkg/bds_core.js";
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

async function encode({ file, requestedProfile }) {
  cancelRequested = false;
  await init();
  const wav = await inspectWav(file);
  const profile = requestedProfile === "auto"
    ? (wav.sampleRate >= 44_100 && wav.sampleRate <= 96_000 ? "BDS4" : "BDS8")
    : requestedProfile;
  if (profile === "BDS4" && (wav.sampleRate < 44_100 || wav.sampleRate > 96_000)) {
    throw new Error("BDS4 requires PCM rates from 44.1 kHz through 96 kHz.");
  }
  const osr = profile === "BDS4" ? 32 : 64;
  const estimated = 44 + 256 + Math.ceil(wav.frameCount * 2 * osr / 5);
  const memoryLimit = 256 * 1024 * 1024;
  if (estimated > memoryLimit) {
    throw new Error(`Estimated BDS output is ${formatBytes(estimated)}; this in-memory build is limited to 256 MiB.`);
  }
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
  const encoder = new WasmBdsEncoder(
    profile, wav.sampleRate, wav.bitDepth, BigInt(wav.frameCount), JSON.stringify(metadata),
  );
  const chunkFrames = 2048;
  for (let first = 0; first < wav.frameCount; first += chunkFrames) {
    if (cancelRequested) {
      encoder.abort();
      self.postMessage({ type: "cancelled" });
      return;
    }
    const frames = Math.min(chunkFrames, wav.frameCount - first);
    const start = wav.offset + first * wav.blockAlign;
    const end = start + frames * wav.blockAlign;
    const buffer = await file.slice(start, end).arrayBuffer();
    const channels = decodePcmChunk(buffer, wav.bitDepth, frames);
    encoder.process(channels.left, channels.right);
    const percent = ((first + frames) / wav.frameCount) * 100;
    self.postMessage({
      type: "progress", percent,
      detail: `${profile} · ${wav.sampleRate.toLocaleString()} Hz · PCM ${wav.bitDepth}-bit · ${first + frames}/${wav.frameCount} frames`,
    });
  }
  if (cancelRequested) {
    encoder.abort();
    self.postMessage({ type: "cancelled" });
    return;
  }
  const stats = JSON.parse(encoder.stats_json());
  const bytes = encoder.finalize();
  const output = bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength);
  self.postMessage({
    type: "done",
    bytes: output,
    sizeLabel: formatBytes(output.byteLength),
    stats,
    detail: `${profile} · ${wav.sampleRate.toLocaleString()} Hz · ${wav.bitDepth}-bit · ${wav.frameCount.toLocaleString()} frames · BDS1 v1`,
  }, [output]);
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
