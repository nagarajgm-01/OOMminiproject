document.addEventListener("DOMContentLoaded", () => {
  const input = document.getElementById("imageInput");
  const browse = document.getElementById("browseBtn");
  const area = document.getElementById("uploadArea");
  const empty = document.getElementById("uploadEmpty");
  const preview = document.getElementById("imagePreview");
  const previewImg = document.getElementById("previewImg");
  const cameraPreview = document.getElementById("cameraPreview");
  const video = document.getElementById("cameraVideo");
  const barcodeInput = document.getElementById("barcodeInput");
  const message = document.getElementById("scanMessage");
  const clearButtons = [document.getElementById("clearImage"), document.getElementById("clearImageBottom")];
  const form = document.getElementById("scanForm");
  const loading = document.getElementById("scanLoading");
  const allowed = ["image/jpeg", "image/png"];
  let cameraStream = null;
  let barcodeDetector = null;
  let barcodeLoop = false;
  let previewUrl = null;

  function showMessage(text, isError = false) {
    message.textContent = text;
    message.classList.toggle("error", isError);
    message.hidden = !text;
  }

  async function createBarcodeDetector() {
    if (!("BarcodeDetector" in window)) return null;
    try {
      const supported = await window.BarcodeDetector.getSupportedFormats();
      const formats = ["qr_code", "ean_13", "ean_8", "upc_a", "upc_e", "code_128", "code_39"]
        .filter(format => supported.includes(format));
      return formats.length ? new window.BarcodeDetector({ formats }) : null;
    } catch (error) {
      return null;
    }
  }

  async function readBarcode(source) {
    if (!barcodeDetector) barcodeDetector = await createBarcodeDetector();
    if (!barcodeDetector) return;
    try {
      const codes = await barcodeDetector.detect(source);
      if (codes.length && codes[0].rawValue) {
        barcodeInput.value = codes[0].rawValue.slice(0, 100);
        showMessage("Barcode detected. The product database will be checked when you scan.");
      }
    } catch (error) {
      // Some browsers reject image formats that their file picker accepts.
    }
  }

  async function stopCamera() {
    barcodeLoop = false;
    if (cameraStream) {
      cameraStream.getTracks().forEach(track => track.stop());
      cameraStream = null;
    }
    video.srcObject = null;
    cameraPreview.hidden = true;
    empty.hidden = false;
  }

  async function showFile(file) {
    if (!file) return;
    if (!allowed.includes(file.type) && !/\.(jpg|jpeg|png)$/i.test(file.name)) {
      showMessage("Unsupported format. Please use JPG, JPEG or PNG.", true);
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      showMessage("The selected image is too large. Maximum size is 10 MB.", true);
      return;
    }
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = URL.createObjectURL(file);
    const imageLoaded = new Promise(resolve => {
      previewImg.onload = resolve;
      previewImg.onerror = resolve;
    });
    previewImg.src = previewUrl;
    empty.hidden = true;
    cameraPreview.hidden = true;
    preview.hidden = false;
    await imageLoaded;
    await readBarcode(previewImg);
  }

  async function startCamera() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      showMessage("Camera access is not available in this browser. Choose an image instead.", true);
      return;
    }
    try {
      cameraStream = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: { facingMode: { ideal: "environment" } },
      });
      video.srcObject = cameraStream;
      empty.hidden = true;
      preview.hidden = true;
      cameraPreview.hidden = false;
      showMessage("");
      barcodeLoop = true;
      scanVideoForBarcode();
    } catch (error) {
      const denied = error.name === "NotAllowedError" || error.name === "PermissionDeniedError";
      showMessage(
        denied
          ? "Camera permission was denied. Allow camera access or choose an image from your device."
          : "Could not open a camera. Choose an image from your device and try again.",
        true,
      );
    }
  }

  async function scanVideoForBarcode() {
    if (!barcodeLoop) return;
    await readBarcode(video);
    window.setTimeout(scanVideoForBarcode, 500);
  }

  async function capturePhoto() {
    if (!video.videoWidth || !video.videoHeight) {
      showMessage("The camera is not ready yet. Please wait a moment and try again.", true);
      return;
    }
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext("2d").drawImage(video, 0, 0);
    const blob = await new Promise(resolve => canvas.toBlob(resolve, "image/jpeg", 0.92));
    if (!blob) {
      showMessage("Could not capture the image. Please try again.", true);
      return;
    }
    const file = new File([blob], `camera-capture-${Date.now()}.jpg`, { type: "image/jpeg" });
    const transfer = new DataTransfer();
    transfer.items.add(file);
    input.files = transfer.files;
    await stopCamera();
    await showFile(file);
  }

  if (browse) browse.addEventListener("click", () => input.click());
  document.getElementById("startCamera").addEventListener("click", startCamera);
  document.getElementById("capturePhoto").addEventListener("click", capturePhoto);
  document.getElementById("stopCamera").addEventListener("click", stopCamera);
  if (area) {
    area.addEventListener("click", event => {
      if (event.target === area || (
        event.target.closest(".upload-empty") && !event.target.closest("button")
      )) input.click();
    });
    ["dragenter", "dragover"].forEach(name => area.addEventListener(name, event => {
      event.preventDefault();
      area.classList.add("dragover");
    }));
    ["dragleave", "drop"].forEach(name => area.addEventListener(name, event => {
      event.preventDefault();
      area.classList.remove("dragover");
    }));
    area.addEventListener("drop", async event => {
      const file = event.dataTransfer.files[0];
      if (!file) return;
      const transfer = new DataTransfer();
      transfer.items.add(file);
      input.files = transfer.files;
      await showFile(file);
    });
  }
  if (input) input.addEventListener("change", () => showFile(input.files[0]));

  clearButtons.forEach(button => {
    if (button) button.addEventListener("click", async () => {
      await stopCamera();
      input.value = "";
      barcodeInput.value = "";
      if (previewUrl) URL.revokeObjectURL(previewUrl);
      previewUrl = null;
      preview.hidden = true;
      empty.hidden = false;
      showMessage("");
    });
  });

  if (form) form.addEventListener("submit", event => {
    if (!input.files || !input.files.length) {
      event.preventDefault();
      showMessage("Choose an image or capture a product photo before scanning.", true);
      return;
    }
    if (loading) loading.hidden = false;
  });

  window.addEventListener("pagehide", stopCamera);
});
