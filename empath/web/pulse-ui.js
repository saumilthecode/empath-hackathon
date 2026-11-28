const connectButton = document.getElementById("pulse-button");
const pulseStatus = document.getElementById("pulse-status");
const device = document.getElementById("pulse-device");
const scan = document.getElementById("pulse-scan");
const pulseError = document.getElementById("pulse-error");
const detail = document.getElementById("pulse-detail");
const value = document.getElementById("pulse-value");
const baseline = document.getElementById("pulse-baseline");
const calibrate = document.getElementById("pulse-calibrate");
const support = document.getElementById("pulse-support");
const notice = document.getElementById("pulse-notice");
const noticeText = document.getElementById("pulse-notice-text");
const express = document.getElementById("pulse-express");
const dismiss = document.getElementById("pulse-dismiss");
const graph = document.getElementById("pulse-graph");
const stateLabels = {
  idle: "Ready to connect over USB.",
  connecting: "Connecting to the pulse sensor…",
  disconnecting: "Disconnecting…",
};
let reading = { state: "idle", samples: [] };
let timer;
let requestNumber = 0;
let wirelessDevices = [];
let usbDevices = [];
let scanning = false;

function renderDevices() {
  const selected = device.value || reading.port;
  const choices = [...usbDevices, ...wirelessDevices];
  device.replaceChildren(new Option("Auto-detect USB", ""));
  for (const entry of choices) {
    const label = entry.path.startsWith("ble:") ? entry.label : `${entry.label} (${entry.path.split("/").pop()})`;
    device.add(new Option(label, entry.path));
  }
  if (choices.some((entry) => entry.path === selected)) device.value = selected;
}

async function refreshDevices() {
  try {
    const response = await fetch("/api/pulse/devices", { signal: AbortSignal.timeout(2500) });
    if (!response.ok) return;
    usbDevices = (await response.json()).devices;
    renderDevices();
  } catch {
    // Auto-detect remains available if enumeration fails.
  }
}

async function scanBluetooth() {
  scanning = true;
  scan.disabled = true;
  scan.textContent = "Scanning…";
  showPulseError("");
  try {
    const response = await fetch("/api/pulse/bluetooth", { signal: AbortSignal.timeout(6500) });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error);
    wirelessDevices = result.devices;
    renderDevices();
    if (wirelessDevices.length === 1) device.value = wirelessDevices[0].path;
    if (!wirelessDevices.length) showPulseError("No Bluetooth EMband found. Check its power and the Bluetooth setup.");
  } catch (error) {
    showPulseError(error.message || "Bluetooth search failed.");
  } finally {
    scanning = false;
    scan.textContent = "Find Bluetooth";
    render();
  }
}

function drawPulse() {
  if (graph.hidden || !graph.clientWidth) return;
  const pixelRatio = window.devicePixelRatio || 1;
  const width = graph.clientWidth;
  const height = graph.clientHeight;
  graph.width = Math.round(width * pixelRatio);
  graph.height = Math.round(height * pixelRatio);
  const ctx = graph.getContext("2d");
  ctx.scale(pixelRatio, pixelRatio);
  ctx.fillStyle = "#edf5ee";
  ctx.fillRect(0, 0, width, height);
  ctx.strokeStyle = "#d5dfd8";
  ctx.beginPath();
  for (let row = 1; row < 4; row++) {
    const y = row * height / 4;
    ctx.moveTo(0, y);
    ctx.lineTo(width, y);
  }
  ctx.stroke();

  const samples = reading.samples;
  if (samples.length < 2) return;
  const lowest = Math.min(...samples);
  const highest = Math.max(...samples);
  const padding = Math.max(6, (60 - highest + lowest) / 2);
  const range = highest - lowest + 2 * padding;
  ctx.strokeStyle = "#164b38";
  ctx.lineWidth = 1.6;
  ctx.beginPath();
  for (const [index, sample] of samples.entries()) {
    const x = (360 - samples.length + index) * (width - 1) / 359;
    const y = height - 3 - (sample - lowest + padding) * (height - 6) / range;
    if (index) ctx.lineTo(x, y);
    else ctx.moveTo(x, y);
  }
  ctx.stroke();
}

function render() {
  const streaming = reading.state === "streaming";
  const pairing = reading.state === "connecting" && device.value.startsWith("ble:");
  const message = streaming ? (reading.simulated ? "Rehearsal mode. Synthetic pulse is streaming." :
    `${reading.source} connected. Live optical waveform.`) :
    pairing ? "Connecting over Bluetooth. Enter the pairing code if macOS asks." :
    reading.simulated && reading.state === "idle" ? "Rehearsal mode. Connect to a synthetic pulse." :
    reading.error || stateLabels[reading.state];
  if (message !== pulseStatus.textContent) pulseStatus.textContent = message;
  connectButton.disabled = ["connecting", "disconnecting"].includes(reading.state);
  connectButton.textContent = streaming ? "Disconnect" : "Connect";
  device.disabled = streaming || connectButton.disabled;
  scan.disabled = scanning || streaming || connectButton.disabled;
  scan.hidden = Boolean(reading.simulated);
  graph.hidden = !streaming;
  detail.hidden = !streaming;
  value.textContent = reading.pulse_bpm ? `${reading.pulse_bpm} bpm` :
    reading.quality === "adjust" ? "Adjust fingertip and hold still" : "Hold fingertip still to measure";
  baseline.textContent = reading.baseline_bpm ? `${reading.baseline_bpm} bpm` : "Unset";
  calibrate.disabled = !reading.pulse_bpm;
  calibrate.textContent = reading.baseline_bpm ? "Set new baseline" : "Set baseline";
  notice.hidden = !reading.support_reason;
  const prompt = reading.support_reason === "baseline" ?
    (reading.simulated ? "The rehearsal signal stayed above baseline. Open a private draft to continue the rehearsal." :
      "Your pulse has stayed above your baseline. Would you like help communicating?") : "Pause whenever you're ready.";
  if (reading.support_reason && noticeText.textContent !== prompt) noticeText.textContent = prompt;
  if (reading.support_reason) {
    const reason = reading.support_reason === "baseline" ? (reading.simulated ? "rehearsal" : "baseline") : "manual";
    express.href = `/express#${reason}`;
  }
  drawPulse();
}

function showPulseError(message) {
  pulseError.textContent = message;
  pulseError.hidden = !message;
}

async function refreshPulse(action) {
  const request = ++requestNumber;
  clearTimeout(timer);
  if (action) {
    connectButton.disabled = true;
    showPulseError("");
  }
  try {
    const response = await fetch(action ? `/api/pulse/${action}` : "/api/pulse", {
      ...(action ? {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(action === "connect" ? { port: device.value || null } : {}),
      } : {}),
      signal: AbortSignal.timeout(3000),
    });
    const snapshot = await response.json();
    if (request !== requestNumber) return;
    if (!response.ok) {
      showPulseError(snapshot.error || "The sensor action could not be completed.");
      timer = setTimeout(refreshPulse, 250);
      return;
    }
    reading = snapshot;
    render();
    if (reading.support_reason || ["connecting", "streaming", "disconnecting"].includes(reading.state)) {
      timer = setTimeout(refreshPulse, 250);
    }
  } catch {
    if (request !== requestNumber) return;
    reading = { state: "error", samples: [], error: "Could not reach the local pulse reader. Try connecting again." };
    render();
  }
}

connectButton.addEventListener("click", () => refreshPulse(reading.state === "streaming" ? "disconnect" : "connect"));
device.addEventListener("focus", refreshDevices);
scan.addEventListener("click", scanBluetooth);
calibrate.addEventListener("click", () => refreshPulse("baseline"));
support.addEventListener("click", () => refreshPulse("support"));
dismiss.addEventListener("click", () => refreshPulse("dismiss"));
window.addEventListener("resize", drawPulse);
refreshPulse();
refreshDevices();
