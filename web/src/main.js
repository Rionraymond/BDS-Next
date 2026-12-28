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
function setRunning(value) {
  running = value;
  encodeButton.disabled = value || !selectedFile;
  cancelButton.disabled = !value;
  fileInput.disabled = value;
  profileInput.disabled = value;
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
  if (selectedFile) {
    setStatus("Ready to inspect WAV header.", selectedFile.name);
  } else {
    setStatus("Select a WAV file to begin.");
  }
});

encodeButton.addEventListener("click", () => {
  if (!selectedFile || running) return;
  clearDownload();
  progressBar.style.width = "0%";
  worker = new Worker(new URL("./encoder.worker.js", import.meta.url), { type: "module" });
  setRunning(true);
  setStatus("Starting WebAssembly encoder…");
  worker.onmessage = (event) => {
    const message = event.data;
    if (message.type === "progress") {
      progressBar.style.width = `${message.percent.toFixed(1)}%`;
      setStatus(`Encoding… ${message.percent.toFixed(1)}%`, message.detail);
    } else if (message.type === "done") {
      const blob = new Blob([message.bytes], { type: "application/octet-stream" });
      outputUrl = URL.createObjectURL(blob);
      const base = selectedFile.name.replace(/\.wav$/i, "");
      downloadLink.href = outputUrl;
      downloadLink.download = `${base}.bds`;
      downloadLink.textContent = `Download ${base}.bds (${message.sizeLabel})`;
      downloadLink.hidden = false;
      progressBar.style.width = "100%";
      const leftOverloads = message.stats.left.overload_count;
      const rightOverloads = message.stats.right.overload_count;
      const overloadSummary = `Overload count L/R: ${leftOverloads}/${rightOverloads}`;
      setStatus(
        leftOverloads + rightOverloads > 0
          ? "Encoding finished with a DSP overload warning."
          : "Encoding complete; no DSP overload was reported.",
        `${message.detail} · ${overloadSummary}`,
      );
      setRunning(false);
      worker.terminate();
      worker = null;
    } else if (message.type === "cancelled") {
      setStatus("Encoding cancelled.");
      setRunning(false);
      worker.terminate();
      worker = null;
    } else if (message.type === "error") {
      setStatus("Encoding failed.", message.message);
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
  worker.postMessage({ type: "encode", file: selectedFile, requestedProfile: profileInput.value });
});

cancelButton.addEventListener("click", () => {
  if (worker && running) worker.postMessage({ type: "cancel" });
});
