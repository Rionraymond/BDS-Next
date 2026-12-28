import "./style.css";

const fileInput = document.querySelector("#file");
const profileInput = document.querySelector("#profile");
const encodeButton = document.querySelector("#encode");
const cancelButton = document.querySelector("#cancel");
const statusText = document.querySelector("#status");
const detailsText = document.querySelector("#details");
const progressBar = document.querySelector("#progress-bar");
const downloadLink = document.querySelector("#download");

let selectedFile = null;
let worker = null;
let running = false;
let outputUrl = null;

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
  encodeButton.disabled = value || !selectedFile;
  cancelButton.disabled = !value;
  fileInput.disabled = value;
  profileInput.disabled = value || isDsfFile(selectedFile) || isBdsFile(selectedFile);
  encodeButton.textContent = isDecodeOperation(selectedFile) ? "Decode to WAV" : "Encode .bds";
}
function clearDownload() {
  if (outputUrl) URL.revokeObjectURL(outputUrl);
  outputUrl = null;
  downloadLink.hidden = true;
  downloadLink.removeAttribute("href");
}

fileInput.addEventListener("change", () => {
  selectedFile = fileInput.files?.[0] ?? null;
  clearDownload();
  progressBar.style.width = "0%";
  encodeButton.disabled = !selectedFile || running;
  profileInput.disabled = running || isDsfFile(selectedFile) || isBdsFile(selectedFile);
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

encodeButton.addEventListener("click", async () => {
  if (!selectedFile || running) return;
  clearDownload();
  progressBar.style.width = "0%";

  let outputHandle = null;
  if (typeof window.showSaveFilePicker === "function") {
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
          setStatus("Decoding complete.", message.detail);
        }
        progressBar.style.width = "100%";
        setRunning(false);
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
      worker.terminate();
      worker = null;
    } else if (message.type === "error") {
      setStatus("Processing failed.", message.message);
      setRunning(false);
      worker.terminate();
      worker = null;
    }
  };
  worker.onerror = (event) => {
    setStatus("Worker error.", event.message || "Unknown worker error");
    setRunning(false);
    worker?.terminate();
    worker = null;
  };
  worker.postMessage({
    type: "encode",
    file: selectedFile,
    requestedProfile: profileInput.value,
    outputHandle,
  });
});

cancelButton.addEventListener("click", () => {
  if (worker && running) worker.postMessage({ type: "cancel" });
});
