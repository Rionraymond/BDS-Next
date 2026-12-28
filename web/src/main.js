import "./style.css";
import { BdsRealtimePlayer } from "./realtime-player.js";

const fileInput = document.querySelector("#file");
const profileInput = document.querySelector("#profile");
const encodeButton = document.querySelector("#encode");
const previewButton = document.querySelector("#preview");
const realtimePlayButton = document.querySelector("#realtime-play");
const realtimeStopButton = document.querySelector("#realtime-stop");
const audioPreview = document.querySelector("#audio-preview");
const cancelButton = document.querySelector("#cancel");
const statusText = document.querySelector("#status");
const detailsText = document.querySelector("#details");
const progressBar = document.querySelector("#progress-bar");
const downloadLink = document.querySelector("#download");

let selectedFile = null;
let worker = null;
let running = false;
let outputUrl = null;
let previewRequested = false;

function setStatus(message, details = "") {
  statusText.textContent = message;
  detailsText.textContent = details;
}
function isDsfFile(file) {
  return Boolean(file?.name?.toLowerCase().endsWith(".dsf"));
}
function isBdsFile(file) {
  return Boolean(file?.name?.toLowerCase().endsWith(".bds"));
}
function isDecodeOperation(file) {
  return isBdsFile(file);
}
function setRunning(value) {
  running = value;
  const playbackActive = realtimePlayer?.active ?? false;
  encodeButton.disabled = value || !selectedFile || playbackActive;
  previewButton.disabled = value || !isBdsFile(selectedFile) || playbackActive;
  realtimePlayButton.disabled = value || !realtimePlayer?.supported || realtimePlayer?.loading;
  realtimeStopButton.disabled = value || !playbackActive;
  cancelButton.disabled = !value;
  fileInput.disabled = value;
  profileInput.disabled = value || isDsfFile(selectedFile) || isBdsFile(selectedFile);
  encodeButton.textContent = isDecodeOperation(selectedFile) ? "Decode to WAV" : "Encode .bds";
}
function clearDownload() {
  audioPreview.pause();
  audioPreview.removeAttribute("src");
  audioPreview.load();
  audioPreview.hidden = true;
  if (outputUrl) URL.revokeObjectURL(outputUrl);
  outputUrl = null;
  downloadLink.hidden = true;
  downloadLink.removeAttribute("href");
}

const realtimePlayer = new BdsRealtimePlayer({
  onStatus: (message) => setStatus(message),
  onBuffer: (queuedSeconds, playedSeconds, underruns) => {
    if (!realtimePlayer.active) return;
    detailsText.textContent =
      `Playback ${playedSeconds.toFixed(1)} s · Buffer ${queuedSeconds.toFixed(1)} s · Underruns ${underruns}`;
  },
  onState: (state) => {
    realtimePlayButton.hidden = !state.supported;
    realtimeStopButton.hidden = !state.supported;
    realtimePlayButton.disabled = running || !state.supported || state.loading;
    realtimeStopButton.disabled = running || !state.active;
    realtimePlayButton.textContent = state.loading
      ? "Preparing…"
      : state.active
        ? (state.playing ? "Pause playback" : "Resume playback")
        : "Direct play .bds";
    previewButton.disabled = running || !isBdsFile(selectedFile) || state.active;
    encodeButton.disabled = running || !selectedFile || state.active;
  },
});

audioPreview.addEventListener("error", () => {
  setStatus(
    "Browser could not play this preview.",
    "The decoded WAV is still available to download; browser audio support can vary with PCM format and sample rate.",
  );
});

fileInput.addEventListener("change", () => {
  selectedFile = fileInput.files?.[0] ?? null;
  clearDownload();
  void realtimePlayer.setFile(selectedFile);
  progressBar.style.width = "0%";
  encodeButton.disabled = !selectedFile || running;
  profileInput.disabled = running || isDsfFile(selectedFile) || isBdsFile(selectedFile);
  previewButton.hidden = !isBdsFile(selectedFile);
  previewButton.disabled = !isBdsFile(selectedFile) || running;
  encodeButton.textContent = isDecodeOperation(selectedFile) ? "Decode to WAV" : "Encode .bds";
  if (selectedFile) {
    if (isBdsFile(selectedFile)) {
      setStatus("Ready to validate BDS1 and decode to WAV.", selectedFile.name);
    } else if (isDsfFile(selectedFile)) {
      setStatus("Ready to inspect DSF header.", `${selectedFile.name} · BDS8 OSR64`);
    } else {
      setStatus("Ready to inspect WAV header.", selectedFile.name);
    }
  } else {
    setStatus("Select WAV, stereo DSF, or BDS1 audio to begin.");
  }
});

async function startProcessing(saveToDisk) {
  if (!selectedFile || running) return;
  await realtimePlayer.stop("", { silent: true });
  clearDownload();
  progressBar.style.width = "0%";

  previewRequested = !saveToDisk;
  let outputHandle = null;
  if (saveToDisk && typeof window.showSaveFilePicker === "function") {
    try {
      const decoding = isDecodeOperation(selectedFile);
      const base = selectedFile.name.replace(/\.(wav|dsf|bds)$/i, "") || "audio";
      const extension = decoding ? "wav" : "bds";
      outputHandle = await window.showSaveFilePicker({
        suggestedName: `${base}.${extension}`,
        types: [{
          description: decoding ? "PCM WAV audio" : "BDS audio",
          accept: decoding
            ? { "audio/wav": [".wav"] }
            : { "application/octet-stream": [".bds"] },
        }],
      });
    } catch (error) {
      if (error?.name === "AbortError") return;
      setStatus("Could not open the save dialog.", error?.message || String(error));
      return;
    }
  }

  worker = new Worker(new URL("./encoder.worker.js", import.meta.url), { type: "module" });
  setRunning(true);
  const decoding = isDecodeOperation(selectedFile);
  setStatus(
    outputHandle
      ? (decoding ? "Starting streaming WebAssembly decoder…" : "Starting streaming WebAssembly encoder…")
      : (decoding ? "Starting WebAssembly decoder…" : "Starting WebAssembly encoder…"),
  );
  worker.onmessage = (event) => {
    const message = event.data;
    if (message.type === "progress") {
      progressBar.style.width = `${message.percent.toFixed(1)}%`;
      setStatus(`${message.operation === "decode" ? "Decoding" : "Encoding"}… ${message.percent.toFixed(1)}%`, message.detail);
    } else if (message.type === "done") {
      if (message.operation === "decode") {
        if (message.savedDirectly) {
          setStatus("Decoding complete and saved directly to disk.", `${message.fileName} · ${message.sizeLabel} · ${message.detail}`);
        } else {
          const base = selectedFile.name.replace(/\.(wav|dsf|bds)$/i, "");
          outputUrl = URL.createObjectURL(message.blob);
          downloadLink.href = outputUrl;
          downloadLink.download = `${base}.wav`;
          downloadLink.textContent = `Download ${base}.wav (${message.sizeLabel})`;
          downloadLink.hidden = false;
          audioPreview.src = outputUrl;
          audioPreview.hidden = false;
          audioPreview.load();
          setStatus(previewRequested ? "Preview ready. Press play to listen." : "Decoding complete.", message.detail);
        }
        progressBar.style.width = "100%";
        setRunning(false);
        previewRequested = false;
        worker.terminate();
        worker = null;
        return;
      }
      const leftOverloads = message.stats.left.overload_count;
      const rightOverloads = message.stats.right.overload_count;
      const overloadSummary = `Overload count L/R: ${leftOverloads}/${rightOverloads}`;
      if (message.savedDirectly) {
        setStatus(
          leftOverloads + rightOverloads > 0
            ? "Encoding saved with a DSP overload warning."
            : "Encoding complete and saved directly to disk.",
          `${message.fileName} · ${message.sizeLabel} · ${message.detail} · ${overloadSummary}`,
        );
      } else {
        outputUrl = URL.createObjectURL(message.blob);
        const base = selectedFile.name.replace(/\.(wav|dsf|bds)$/i, "");
        downloadLink.href = outputUrl;
        downloadLink.download = `${base}.bds`;
        downloadLink.textContent = `Download ${base}.bds (${message.sizeLabel})`;
        downloadLink.hidden = false;
        setStatus(
          leftOverloads + rightOverloads > 0
            ? "Encoding finished with a DSP overload warning."
            : "Encoding complete.",
          `${message.detail} · ${overloadSummary}`,
        );
      }
      progressBar.style.width = "100%";
      setRunning(false);
      worker.terminate();
      worker = null;
    } else if (message.type === "cancelled") {
      setStatus("Processing cancelled.");
      setRunning(false);
      previewRequested = false;
      worker.terminate();
      worker = null;
    } else if (message.type === "error") {
      setStatus("Processing failed.", message.message);
      setRunning(false);
      previewRequested = false;
      worker.terminate();
      worker = null;
    }
  };
  worker.onerror = (event) => {
    setStatus("Worker error.", event.message || "Unknown worker error");
    setRunning(false);
    previewRequested = false;
    worker?.terminate();
    worker = null;
  };
  worker.postMessage({
    type: "encode",
    file: selectedFile,
    requestedProfile: profileInput.value,
    outputHandle,
  });
}

encodeButton.addEventListener("click", () => startProcessing(true));
previewButton.addEventListener("click", () => startProcessing(false));
realtimePlayButton.addEventListener("click", async () => {
  if (realtimePlayer.active) await realtimePlayer.togglePause();
  else await realtimePlayer.start();
});
realtimeStopButton.addEventListener("click", () => realtimePlayer.stop());
window.addEventListener("pagehide", () => { void realtimePlayer.stop("", { silent: true }); });

cancelButton.addEventListener("click", () => {
  if (worker && running) worker.postMessage({ type: "cancel" });
});
