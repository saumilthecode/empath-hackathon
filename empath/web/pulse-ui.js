import { drawPulseWaveform } from "/pulse-waveform.js";

const connectButton = document.getElementById("pulse-button");
const pulseStatus = document.getElementById("pulse-status");
const deviceTools = document.getElementById("pulse-device-tools");
const pulseHelp = document.getElementById("pulse-help");
const device = document.getElementById("pulse-device");
const scan = document.getElementById("pulse-scan");
const pulseError = document.getElementById("pulse-error");
const detail = document.getElementById("pulse-detail");
const value = document.getElementById("pulse-value");
const baseline = document.getElementById("pulse-baseline");
const calibrate = document.getElementById("pulse-calibrate");
const support = document.getElementById("pulse-support");
const listen = document.getElementById("listen");
const notice = document.getElementById("pulse-notice");
const noticeText = document.getElementById("pulse-notice-text");
const express = document.getElementById("pulse-express");
const dismiss = document.getElementById("pulse-dismiss");
const graph = document.getElementById("pulse-graph");
const stateLabels = {
  idle: "Sensor disconnected",
  connecting: "Connecting to sensor…",
  disconnecting: "Disconnecting…",
};
let reading = { state: "idle", samples: [] };
let timer;
let requestNumber = 0;
let wirelessDevices = [];
let usbDevices = [];
let scanning = false;
let manualPause = false;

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

function render() {
  const streaming = reading.state === "streaming";
  const reserved = reading.state === "reserved";
  const integrated = Boolean(reading.box_integrated);
  const pairing = reading.state === "connecting" && device.value.startsWith("ble:");
  const recent = reading.samples.slice(-80);
  const pinned = streaming && !reading.simulated && recent.length === 80 &&
    (recent.every(sample => sample === 4095) || recent.every(sample => sample === 0));
  const flat = streaming && !reading.simulated && reading.samples.length === 360 &&
    Math.max(...reading.samples) - Math.min(...reading.samples) < 8 && reading.quality === "adjust";
  const message = reserved ? "Pulse check-ins are active in another Quick Words tab." :
    streaming ? (reading.simulated ? "Synthetic pulse replay" : `Live pulse from ${reading.source}`) :
    pairing ? "Connecting over Bluetooth. Enter the pairing code if macOS asks." :
    reading.simulated && reading.state === "idle" ? "Synthetic pulse ready to connect" :
    reading.error || stateLabels[reading.state];
  if (message !== pulseStatus.textContent) pulseStatus.textContent = message;
  connectButton.hidden = integrated || reserved;
  deviceTools.hidden = integrated || reserved;
  pulseHelp.hidden = reserved;
  connectButton.disabled = ["connecting", "disconnecting"].includes(reading.state);
  connectButton.textContent = streaming ? "Disconnect" : "Connect";
  device.disabled = streaming || connectButton.disabled;
  scan.disabled = scanning || streaming || connectButton.disabled;
  scan.hidden = Boolean(reading.simulated);
  graph.hidden = !streaming;
  detail.hidden = !streaming;
  value.textContent = pinned ? "Pulse input is at its limit. Check the signal wire and 3.3 V power." :
    reading.pulse_bpm ? `${reading.pulse_bpm} bpm` :
    flat ? "Pulse signal is nearly flat. Check fingertip contact and the signal wire." :
    reading.quality === "adjust" ? "Adjust fingertip and hold still" : "Hold fingertip still to measure";
  baseline.textContent = reading.baseline_bpm ? `${reading.baseline_bpm} bpm` : "Unset";
  calibrate.hidden = integrated;
  calibrate.disabled = !reading.pulse_bpm;
  calibrate.textContent = reading.baseline_bpm ? "Set new baseline" : "Set baseline";
  const reason = manualPause ? "manual" : listen.dataset.handlingAudio === "true" ? null : reading.support_reason;
  notice.hidden = !reason;
  const prompt = reason === "baseline" ?
    (reading.simulated ? "The rehearsal signal stayed above baseline. Open a private draft to continue the rehearsal." :
      "Your pulse has stayed above your baseline. Would you like help communicating?") : "Pause whenever you're ready.";
  if (reason && noticeText.textContent !== prompt) noticeText.textContent = prompt;
  if (reason) {
    const draftContext = reason === "baseline" ? (reading.simulated ? "rehearsal" : "baseline") : "manual";
    express.href = `/express#${draftContext}`;
  }
  drawPulseWaveform(graph, reading.samples);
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
    const active = reading.support_reason || ["connecting", "streaming", "disconnecting"].includes(reading.state);
    if (active || !document.hidden) timer = setTimeout(refreshPulse, active ? 250 : 1200);
  } catch {
    if (request !== requestNumber) return;
    reading = { state: "error", samples: [], error: "Could not reach the local pulse reader. Try connecting again." };
    render();
    if (!document.hidden) timer = setTimeout(refreshPulse, 1200);
  }
}

connectButton.addEventListener("click", () => {
  if (!reading.box_integrated) refreshPulse(reading.state === "streaming" ? "disconnect" : "connect");
});
device.addEventListener("focus", refreshDevices);
scan.addEventListener("click", scanBluetooth);
calibrate.addEventListener("click", () => refreshPulse("baseline"));
listen.addEventListener("listenactivitychange", render);
support.addEventListener("click", () => {
  manualPause = true;
  render();
});
dismiss.addEventListener("click", () => {
  if (manualPause) {
    manualPause = false;
    render();
  } else {
    refreshPulse("dismiss");
  }
});
window.addEventListener("resize", () => drawPulseWaveform(graph, reading.samples));
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) refreshPulse();
});
refreshPulse();
document.getElementById("listen-operator").addEventListener("toggle", (event) => {
  if (event.target.open) refreshDevices();
});
