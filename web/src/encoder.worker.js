import init, { WasmBdsEncoder } from "../pkg/bds_core.js";

let cancelRequested = false;

function fourCC(view, offset) {
  return String.fromCharCode(
    view.getUint8(offset), view.getUint8(offset + 1),
    view.getUint8(offset + 2), view.getUint8(offset + 3),
  );
}

async function inspectWav(file) {
  const headerBytes = await file.slice(0, Math.min(file.size, 1024 * 1024)).arrayBuffer();
  const view = new DataView(headerBytes);
  if (file.size < 44 || fourCC(view, 0) !== "RIFF" || fourCC(view, 8) !== "WAVE") {
    throw new Error("Only standard RIFF/WAVE files are supported (RF64 is not supported).");
  }
  let offset = 12;
  let format = null;
  let data = null;
  while (offset + 8 <= view.byteLength) {
    const id = fourCC(view, offset);
    const size = view.getUint32(offset + 4, true);
    const body = offset + 8;
    if (body + size > file.size) throw new Error("WAV chunk extends beyond file size.");
    if (id === "fmt ") {
      if (size < 16 || body + 16 > view.byteLength) throw new Error("Invalid or unusually large WAV fmt chunk.");
      format = {
        tag: view.getUint16(body, true),
        channels: view.getUint16(body + 2, true),
        sampleRate: view.getUint32(body + 4, true),
        blockAlign: view.getUint16(body + 12, true),
        bitDepth: view.getUint16(body + 14, true),
      };
    } else if (id === "data") {
      data = { offset: body, size };
      break;
    }
    offset = body + size + (size & 1);
  }
  if (!format || !data) throw new Error("WAV fmt or data chunk was not found in the first 1 MiB.");
  if (format.tag !== 1) throw new Error("Only integer PCM WAV (format tag 1) is supported.");
  if (format.channels !== 2) throw new Error("Input must be stereo (2 channels).");
  if (![16, 24].includes(format.bitDepth)) throw new Error("Only 16-bit and 24-bit PCM are supported.");
  if (format.sampleRate < 1) throw new Error("Invalid WAV sample rate.");
  const bytesPerSample = format.bitDepth / 8;
  if (format.blockAlign !== bytesPerSample * 2) throw new Error("Unexpected WAV block alignment.");
  if (data.size % format.blockAlign !== 0) throw new Error("WAV data size is not frame-aligned.");
  const frameCount = data.size / format.blockAlign;
  if (frameCount < 1) throw new Error("WAV data chunk is empty.");
  return { ...format, ...data, frameCount };
}

function decodePcmChunk(buffer, bitDepth, frames) {
  const view = new DataView(buffer);
  const left = new Float32Array(frames);
  const right = new Float32Array(frames);
  if (bitDepth === 16) {
    for (let i = 0; i < frames; i++) {
      left[i] = view.getInt16(i * 4, true) / 32768;
      right[i] = view.getInt16(i * 4 + 2, true) / 32768;
    }
  } else {
    for (let i = 0; i < frames; i++) {
      const p = i * 6;
      let l = view.getUint8(p) | (view.getUint8(p + 1) << 8) | (view.getUint8(p + 2) << 16);
      let r = view.getUint8(p + 3) | (view.getUint8(p + 4) << 8) | (view.getUint8(p + 5) << 16);
      if (l & 0x800000) l -= 0x1000000;
      if (r & 0x800000) r -= 0x1000000;
      left[i] = l / 8388608;
      right[i] = r / 8388608;
    }
  }
  return { left, right };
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
  const bytes = encoder.finalize();
  const output = bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength);
  self.postMessage({
    type: "done",
    bytes: output,
    sizeLabel: formatBytes(output.byteLength),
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
