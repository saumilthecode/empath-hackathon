import { createConversationRecorder, localVoice } from "/conversation-mic.js";
import { createPulseTrace, describePulseSamples, drawPulseWaveform } from "/pulse-waveform.js";

const field = (id) => document.getElementById(id);
const child = document.body.dataset.careRole === "child";
const profileKey = "empath-communication-preference-1";
const caregiverKey = "empath-caregiver-link";
const navigationDraftKey = "empath-quick-words-navigation-draft";
const pulsePreferenceKey = "empath-pulse-check-ins";
const viewToken = child ? null : caregiverToken();
const synth = window.speechSynthesis;
const refreshInterval = 400;
let options;
let connection;
let caregiverSharing = false;
let state;
let selected;
let shownMessage;
let preference = "";
let manualCheckin = false;
let reachable = true;
let pulseAvailable = false;
let pulseByDefault = true;
let pulseStartAttempted = false;
let editedContext = false;
let utterance;
let busy = false;
let generation = 0;
let box;
let turtleFrameId = "";
let turtleFrameConnection;
let turtleView = 0;
let turtleFrameTimer;
let shownListenSettings = "";
let micAvailable = false;
let clipPhase = "idle";
let clip;
let recordingRevision = 0;
const recorder = createConversationRecorder(finishClip);
const pulseTrace = createPulseTrace();

function caregiverToken() {
  const token = location.hash.slice(1);
  if (token) history.replaceState(null, "", "/caregiver");
  try {
    if (/^[0-9a-f]{48}$/.test(token)) sessionStorage.setItem(caregiverKey, token);
    else if (token) sessionStorage.removeItem(caregiverKey);
    return token || sessionStorage.getItem(caregiverKey) || "";
  } catch {
    return token;
  }
}

function write(id, text = "") {
  const element = field(id);
  if (element.textContent !== text) element.textContent = text;
}

function error(message = "") {
  write("care-error", message);
  field("care-error").hidden = !message;
}

async function api(action, body) {
  const route = action === "view" ? `view?token=${viewToken}` : action;
  const response = await fetch(`/api/care/${route}`, {
    ...(body === undefined ? {} : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    }),
    cache: "no-store", signal: AbortSignal.timeout(5000),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Please try again.");
  return data;
}

function actionButton(text, callback, className = "secondary-button") {
  const button = document.createElement("button");
  button.type = "button";
  button.className = className;
  button.textContent = text;
  button.addEventListener("click", callback);
  return button;
}

function choiceButton(key, need) {
  const button = actionButton(need.label, () => {
    if (clipPhase !== "idle") error();
    clearClip();
    if (selected !== key) {
      field("include-preference").checked = field("include-observation").checked = false;
      stopSpeaking();
    }
    selected = key;
    write("choice-status", `Private draft selected: ${need.label}.`);
    renderChild();
    if (key === "other") field("custom-message").focus();
  });
  button.dataset.need = key;
  const icon = document.createElement("img");
  icon.className = "choice-symbol";
  icon.alt = "";
  icon.src = `/care-icons/${key}.png`;
  const check = document.createElement("span");
  check.className = "choice-selected";
  check.setAttribute("aria-hidden", "true");
  check.textContent = "✓";
  button.prepend(icon);
  button.append(check);
  return button;
}

function observationText() {
  return "The child shared that a pulse reading met a check-in threshold.";
}

function preferenceText(key) {
  return `Communication preference: ${options.preferences[key]}`;
}

function responseText() {
  const response = state?.response;
  return response?.text || options.actions[response?.action] || "";
}

function draftText() {
  if (!selected) return "";
  const custom = selected === "other" ? field("custom-message").value.trim() : "";
  return custom || options.needs[selected].label;
}

function restoreNavigationDraft() {
  try {
    const saved = JSON.parse(sessionStorage.getItem(navigationDraftKey));
    sessionStorage.removeItem(navigationDraftKey);
    if (saved && Object.hasOwn(options.needs, saved.need) && typeof saved.text === "string") {
      selected = saved.need;
      field("custom-message").value = saved.text.slice(0, 160);
    }
  } catch {
    // The board remains available when the browser blocks tab storage.
  }
}

function privateInteraction() {
  const editing = selected === "other" && document.activeElement === field("custom-message");
  const pendingChoice = selected && (state?.message?.need !== selected || state.message.text !== draftText());
  return editing || pendingChoice || clipPhase !== "idle" || Boolean(utterance);
}

function hasPulseObservation() {
  return state?.pulse_observation_available === true;
}

function sameAsShared(text, message) {
  if (!message || !selected || message.need !== selected || message.text !== text) return false;
  const included = field("include-preference").checked ? preference : null;
  const includeObservation = hasPulseObservation() ? field("include-observation").checked : Boolean(message.observation);
  return included === message.preference && includeObservation === Boolean(message.observation);
}

function stopSpeaking() {
  if (!utterance) return;
  utterance = undefined;
  synth.cancel();
  write("hear-draft", "Hear my draft");
}

function speakDraft() {
  if (utterance) {
    stopSpeaking();
    renderChild();
    return;
  }
  const voice = localVoice();
  const text = draftText();
  if (!text || !voice || !window.SpeechSynthesisUtterance) return;
  const spoken = new SpeechSynthesisUtterance(text);
  spoken.voice = voice;
  spoken.lang = voice.lang;
  const done = () => {
    if (utterance !== spoken) return;
    utterance = undefined;
    renderChild();
  };
  spoken.addEventListener("end", done, { once: true });
  spoken.addEventListener("error", done, { once: true });
  utterance = spoken;
  renderChild();
  synth.speak(spoken);
}

function clearClip() {
  recordingRevision++;
  recorder.cancel();
  clip = undefined;
  clipPhase = "idle";
}

function finishClip() {
  if (clipPhase !== "recording") return;
  clip = recorder.stop();
  if (!clip || clip.byteLength < 8000) {
    clearClip();
    error("The clip was too short. Record again or choose a message.");
  } else {
    clipPhase = "ready";
  }
  renderChild();
  if (document.activeElement === document.body) field("care-record").focus();
}

async function startClip() {
  const revision = ++recordingRevision;
  clipPhase = "starting";
  error();
  stopSpeaking();
  renderChild();
  try {
    await recorder.start();
    if (revision !== recordingRevision) return;
    clipPhase = "recording";
  } catch {
    if (revision !== recordingRevision) return;
    clearClip();
    error("Couldn’t open the microphone. Choose or type a message instead.");
  }
  renderChild();
  if (document.activeElement === document.body) field("care-record").focus();
}

async function useClip() {
  const revision = recordingRevision;
  clipPhase = "transcribing";
  error();
  renderChild();
  try {
    const response = await fetch("/api/conversation/transcribe", {
      method: "POST", headers: { "Content-Type": "application/octet-stream" },
      body: clip, signal: AbortSignal.timeout(12000),
    });
    const { transcript, error: message } = await response.json();
    if (!response.ok || !transcript) throw new Error(message || "No words were captured.");
    if (revision !== recordingRevision) return;
    selected = "other";
    field("custom-message").value = transcript.trim().slice(0, 160);
    field("include-preference").checked = field("include-observation").checked = false;
    clearClip();
    write("choice-status", "Words transcribed into a private draft. Review before sharing.");
    renderChild();
    field("custom-message").focus();
  } catch (failure) {
    if (revision !== recordingRevision) return;
    clipPhase = "ready";
    error(failure.message || "The clip could not be transcribed. Try again.");
    renderChild();
    if (document.activeElement === document.body) field("care-record").focus();
  }
}

function renderChild() {
  const notice = privateInteraction() ? null : state?.pulse_notice;
  const pulseCheckin = Boolean(notice);
  const observationAvailable = hasPulseObservation();
  const activePrompt = manualCheckin || pulseCheckin;
  field("checkin").hidden = !activePrompt;
  field("request-checkin").dataset.invited = String(activePrompt);
  field("request-checkin").setAttribute("aria-expanded", String(activePrompt));
  const soundCheckin = notice === "sound" ||
    (Boolean(notice) && state.emsense?.offered && state.emsense.action === "sound");
  const prompt = soundCheckin ? "Would a quieter place help?" : "What would help?";
  write("checkin-text", prompt);
  const reason = soundCheckin ? "The turtle picked up more room sound." :
    notice === "pulse" ? "The turtle picked up a higher pulse reading." : "";
  field("checkin-reason").hidden = !reason;
  write("checkin-reason", reason);
  write("checkin-narration", activePrompt ? `Private check-in. ${prompt}` : "");
  if (!observationAvailable) field("include-observation").checked = false;
  if (!preference) field("include-preference").checked = false;
  field("share-extras").hidden = !selected || (!preference && !observationAvailable);
  field("observation-share-label").hidden = !observationAvailable;
  field("preference-share-label").hidden = !preference;

  for (const button of field("choices").children) {
    button.setAttribute("aria-pressed", String(button.dataset.need === selected));
  }
  field("custom-entry").hidden = selected !== "other";
  const clipPending = clipPhase !== "idle";
  field("care-mic").hidden = !micAvailable;
  field("care-discard-clip").hidden = !clipPending;
  const record = field("care-record");
  record.disabled = busy || clipPhase === "starting" || clipPhase === "transcribing";
  write("care-record", {
    idle: "Record my words", starting: "Opening microphone…", recording: "Stop recording",
    ready: "Use clip", transcribing: "Transcribing…",
  }[clipPhase]);
  write("care-clip-status", {
    recording: "Recording for up to eight seconds.",
    ready: "The clip stays private.",
    transcribing: "Transcribing on this Mac.",
  }[clipPhase] || "");
  const input = draftText();
  const current = state?.message;
  const unchanged = sameAsShared(input, current);
  write("draft-title", unchanged ? "Next message" : "Private draft");
  field("selection").hidden = unchanged;
  field("selection").dataset.empty = String(!input);
  write("selection", input || "Choose a message to start.");
  field("hear-draft").hidden = !input || !localVoice() || !window.SpeechSynthesisUtterance;
  field("hear-draft").disabled = clipPhase === "starting" || clipPhase === "recording";
  write("hear-draft", utterance ? "Stop reading" : unchanged ? "Hear my choice" : "Hear my draft");
  field("clear-draft").hidden = !selected;
  field("clear-draft").disabled = busy;
  write("clear-draft", unchanged ? "Clear choice" : "Clear draft");
  write("activity", state?.context && state.context !== "unknown" ? `Activity: ${options.contexts[state.context].label}` : "");

  const share = field("share");
  share.disabled = busy || !caregiverSharing || !reachable || !selected || unchanged || clipPending;
  write("share", unchanged ? "Message shared" : current ? "Share revised message" : "Share my message");
  write("share-hint", !caregiverSharing ? "Set up the caregiver view to share." : !reachable ?
    "Reconnecting. You can keep working on your draft." : "");

  field("start").hidden = caregiverSharing;
  field("open-caregiver").hidden = !caregiverSharing;
  field("end").hidden = !caregiverSharing;
  field("hide").disabled = busy || !reachable;
  for (const id of ["start", "end"]) field(id).disabled = busy;
  if (caregiverSharing) field("open-caregiver").href = `/caregiver#${connection.viewer}`;
  else field("open-caregiver").removeAttribute("href");
  write("connection-status", !caregiverSharing ? "" : !reachable ? "Caregiver connection interrupted." :
    "Caregiver link is ready on this Mac.");
  renderBox();
  renderListen();
  renderTurtleDisplay();
  renderPulse();
  renderRoomSensors();
  renderDiagnostics();

  field("published").hidden = !current;
  write("shared-message", current?.text || "");
  field("shared-preference").hidden = !current?.preference;
  write("shared-preference", current?.preference ? preferenceText(current.preference) : "");
  field("shared-observation").hidden = !current?.observation;
  write("shared-observation", current?.observation ? observationText() : "");
  field("caregiver-reply").hidden = !state?.response;
  write("reply", state?.response?.text ? `Your caregiver says: ${responseText()}` :
    state?.response ? `Your caregiver chose: ${responseText()}.` : "");
  write("feedback-result", state?.feedback ? `You shared: ${options.feedback[state.feedback]}.` : "");
  for (const button of field("feedback-options").children) {
    button.disabled = busy || !reachable;
    button.setAttribute("aria-pressed", String(button.dataset.feedback === state?.feedback));
  }
}

function renderBox() {
  const controls = field("care-box");
  controls.hidden = !pulseAvailable;
  if (controls.hidden) return;
  const device = reachable && box ? box : {};
  const port = field("care-box-port");
  port.disabled = busy || !reachable || Boolean(device.connected || device.reconnecting);
  field("care-box-scan").disabled = port.disabled;
  field("care-box-connect").disabled = port.disabled || !port.value;
  field("care-box-disconnect").hidden = !device.attached;
  field("care-box-disconnect").disabled = busy || !reachable;
  write("care-box-status", !reachable ? "Mac connection interrupted." : device.reconnecting ? "Reconnecting to the same turtle…" :
    device.error ? `${device.error} Close any other EMpath view using the BOX-3 and retry.` :
    device.ready ? "BOX-3 connected." :
    device.attached ? "Waiting for the BOX-3…" : "Plug in the BOX-3 and select its USB port.");
  write("care-box-motion", Number.isInteger(device.motion_mg) ? `Last movement reading ${device.motion_mg} mg` : "");
  const environment = device.environment;
  write("care-box-climate", !device.ready || !device.hardware?.environment ? "" :
    Number.isFinite(environment?.temperature_c) ?
      `HW-507 readings: ${environment.temperature_c} °C and ${environment.humidity_pct}% RH` :
      "Waiting for HW-507 temperature and humidity.");
  const edges = environment?.sound_threshold_edges;
  const sound = environment?.sound_adc;
  const bias = environment?.sound_bias_adc;
  const externalSound = sound === 0 && (bias >= 4090 || bias <= 5) ? "HW-485 sound · No usable reading." :
    Number.isInteger(sound) ? `HW-485 sound activity ${sound} ADC counts.` :
    device.ready && device.hardware?.environment && device.room_enabled ? "Waiting for HW-485 sound." : "";
  write("care-box-external-sound", Number.isInteger(edges) && edges > 0 ?
    `${externalSound} D0 threshold transitions detected.` : externalSound);
}

function renderListen() {
  const settings = box?.listen_settings;
  const draft = reachable && connection && box?.ready && box.draft?.listen ? box.draft : null;
  field("listen-latest").hidden = !draft;
  const captureStatus = draft && !draft.source ? draft.feedback : "";
  field("listen-capture-status").hidden = !captureStatus;
  write("listen-capture-status", captureStatus);
  field("listen-tone").parentElement.hidden = !draft?.tone_label;
  write("listen-tone", draft?.tone_label || "");
  write("listen-feedback", draft?.feedback || "");
  field("listen-clarification").hidden = !draft?.text;
  write("listen-clarification", draft?.text || "");
  field("listen-transcript-review").hidden = !draft?.source;
  write("listen-transcript", draft?.source || "");
  field("listen-meaning-review").hidden = !draft?.source || !draft.feedback;
  const controls = field("listen-settings");
  controls.hidden = !reachable || !connection || !box?.ready || !settings;
  if (controls.hidden) {
    field("listen-api-key").value = "";
    shownListenSettings = "";
    return;
  }
  const signature = JSON.stringify(settings);
  if (signature !== shownListenSettings) {
    if (!shownListenSettings && location.hash === "#listen-settings") controls.open = true;
    shownListenSettings = signature;
    field("listen-ai-enabled").checked = settings.enabled;
    field("listen-endpoint").value = settings.endpoint;
    field("listen-model").value = settings.model;
    write("listen-key-hint", settings.configured ? "Leave blank to keep your saved key." : "");
  }
  field("listen-settings-save").disabled = busy || !reachable;
  write("listen-settings-status", settings.enabled ? "AI suggestions on" : "Listen uses local feedback.");
  const source = {ai: "Latest review used the AI provider.", local: "Latest review used rules on this Mac.",
    fallback: "Latest review fell back to rules on this Mac.", scripted: "Scripted rehearsal."}[draft?.feedback_source] || "";
  field("listen-feedback-source").hidden = !source;
  write("listen-feedback-source", source);
}

function paintTurtleFrame(canvas, encoded) {
  let runs;
  try {
    runs = atob(encoded);
  } catch {
    return false;
  }
  if (!runs.length || runs.length % 3) return false;
  const context = canvas.getContext("2d");
  if (!context) return false;
  const frame = context.createImageData(canvas.width, canvas.height);
  let pixel = 0;
  for (let offset = 0; offset < runs.length; offset += 3) {
    const count = runs.charCodeAt(offset);
    const color = runs.charCodeAt(offset + 1) | (runs.charCodeAt(offset + 2) << 8);
    const end = pixel + count * 4;
    if (!count || end > frame.data.length) return false;
    const red = ((color >> 11) * 255) / 31;
    const green = (((color >> 5) & 63) * 255) / 63;
    const blue = ((color & 31) * 255) / 31;
    while (pixel < end) {
      frame.data[pixel++] = red;
      frame.data[pixel++] = green;
      frame.data[pixel++] = blue;
      frame.data[pixel++] = 255;
    }
  }
  if (pixel !== frame.data.length) return false;
  context.putImageData(frame, 0, 0);
  return true;
}

function showTurtleFrame() {
  const hasFrame = Boolean(turtleFrameId);
  const textView = field("turtle-text-toggle").getAttribute("aria-pressed") === "true";
  field("turtle-display-waiting").hidden = hasFrame;
  field("turtle-display-live").hidden = !hasFrame || textView;
  const readable = field("turtle-display-readable");
  readable.hidden = !hasFrame;
  readable.classList.toggle("sr-only", !textView);
  readable.tabIndex = textView ? 0 : -1;
}

function clearTurtleFrame() {
  clearTimeout(turtleFrameTimer);
  if (turtleFrameId) {
    const canvas = field("turtle-display-live");
    canvas.getContext("2d")?.clearRect(0, 0, canvas.width, canvas.height);
    write("turtle-current-title");
    field("turtle-current-words").replaceChildren();
    field("turtle-current-controls").replaceChildren();
  }
  turtleFrameId = "";
  showTurtleFrame();
}

function renderTurtleDisplay() {
  const ready = Boolean(reachable && connection && box?.ready && box.hardware?.screen_text);
  field("open-turtle-display").hidden = !ready;
  if (!field("turtle-display").open) return;
  write("turtle-display-waiting", ready ? "Waiting for the current screen." : "Waiting for the turtle to reconnect.");
  if (!ready || turtleFrameConnection !== box.connection_generation) {
    turtleFrameConnection = ready ? box.connection_generation : undefined;
    clearTurtleFrame();
  }
  renderTurtleSensors(ready ? box : {});
}

function renderTurtleSensors(device) {
  const {hardware = {}, environment} = device;
  const climateMissing = hardware.environment ? "No reading" : "Unavailable";
  write("turtle-display-temperature", Number.isFinite(environment?.temperature_c) ?
    `${environment.temperature_c} °C` : climateMissing);
  write("turtle-display-humidity", Number.isFinite(environment?.humidity_pct) ?
    `${environment.humidity_pct}% RH` : climateMissing);
  write("turtle-display-motion", device.motion_status === "fresh" && Number.isFinite(device.motion_mg) ?
    `${device.motion_mg} mg` : device.motion_status === "stale" ? "No recent reading" :
    hardware.motion ? "No reading" : "Unavailable");

  const room = device.room_enabled ? device.room : null;
  const roomStatus = {paused: "Paused", muted: "Muted", stale: "No recent reading", unavailable: "Unavailable"}[room?.status];
  const missingSound = device.room_enabled ? "No reading" : "Off";
  write("turtle-display-room-sound", room?.status === "live" && Number.isFinite(room.sound_dbfs) ?
    `${room.sound_dbfs} dBFS` : hardware.room_monitor ? roomStatus || missingSound : "Unavailable");
}

function acceptTurtleFrame(frame, requestedAt, view) {
  if (!field("turtle-display").open || turtleView !== view) return;
  const remaining = frame?.fresh_ms - (performance.now() - requestedAt);
  if (!box?.ready || frame?.view !== view || !Number.isFinite(remaining) || remaining <= 0) {
    clearTurtleFrame();
    return;
  }
  if (frame.id !== turtleFrameId) {
    const canvas = field("turtle-display-live");
    if (!Array.isArray(frame.words) || !Array.isArray(frame.controls) || !paintTurtleFrame(canvas, frame.runs)) {
      clearTurtleFrame();
      return;
    }
    write("turtle-current-title", frame.words[0]);
    field("turtle-current-words").replaceChildren(...frame.words.slice(1).map(text => {
      const paragraph = document.createElement("p");
      paragraph.dir = "auto";
      paragraph.textContent = text;
      return paragraph;
    }));
    const controls = field("turtle-current-controls");
    controls.hidden = !frame.controls.length;
    controls.replaceChildren(...frame.controls.map(([label, enabled]) => {
      const control = document.createElement("li");
      control.textContent = label;
      if (!enabled) control.setAttribute("aria-disabled", "true");
      return control;
    }));
    turtleFrameId = frame.id;
  }
  clearTimeout(turtleFrameTimer);
  turtleFrameTimer = setTimeout(clearTurtleFrame, remaining);
  showTurtleFrame();
}

function renderPulse() {
  const panel = field("turtle-pulse");
  panel.hidden = !pulseAvailable;
  field("sensor-control-settings").hidden = !pulseAvailable;
  if (panel.hidden) return;

  const enabled = state?.pulse_enabled === true;
  const pulse = enabled ? state.pulse_reading : null;
  const toggle = field("pulse-toggle");
  toggle.disabled = busy || !reachable;
  write("pulse-toggle", enabled ? "Turn off pulse check-ins" : "Enable pulse check-ins");

  const streaming = reachable && pulse?.state === "streaming";
  const reconnecting = box?.reconnecting && !streaming;
  const stable = streaming && pulse.quality === "stable" && Number.isFinite(pulse.pulse_bpm);
  const samples = streaming ? pulse.samples ?? [] : [];
  const paired = reachable && box?.ready && box.hardware?.pulse;
  const live = paired && streaming && pulse.box_integrated;
  const waveform = pulseTrace(live ? box.connection_generation : null, samples);
  const holding = live && !samples.length && waveform.length >= 2;
  const calibrate = field("turtle-pulse-baseline");
  const switching = ["connecting", "disconnecting"].includes(pulse?.state);
  const hasBaseline = streaming && Number.isFinite(pulse.baseline_bpm);
  const bpm = stable ? `${pulse.pulse_bpm} BPM` : "";
  field("pulse-setup-link").hidden = !enabled || hasBaseline;
  field("pulse-opt-in-hint").hidden = enabled;
  const connect = field("turtle-pulse-connect");
  connect.hidden = !enabled || streaming || Boolean(box?.attached);
  connect.disabled = busy || !reachable;
  calibrate.hidden = !streaming;
  calibrate.disabled = busy || !stable;
  write("turtle-pulse-baseline", hasBaseline ? "Update resting baseline" : "Set resting baseline");
  field("turtle-pulse-help").hidden = calibrate.hidden;
  write("turtle-pulse-help", calibrate.hidden ? "" :
    "Hold your fingertip still while resting, then use the steady reading as your baseline.");

  const sourceLabel = streaming && !holding ? "Live heartrate" : "";
  field("pulse-source-label").hidden = !sourceLabel;
  write("pulse-source-label", sourceLabel);
  field("turtle-pulse-reference").hidden = !hasBaseline;
  write("turtle-pulse-reference", hasBaseline ? `Baseline ${pulse.baseline_bpm} BPM` : "");
  field("turtle-pulse-value").hidden = !stable;
  write("turtle-pulse-value", bpm);
  let status = "Connect a pulse sensor to start.";
  if (!reachable) status = "Mac connection interrupted.";
  else if (!enabled) status = "Pulse check-ins are off.";
  else if (reconnecting) status = "Reconnecting to the turtle…";
  else if (!streaming && (pulse?.state === "error" || box?.error)) status = "Pulse connection failed. Check the sensor connection.";
  else if (switching || (box?.attached && !box.ready && !streaming)) status = "Connecting…";
  else if (holding) status = "Showing the last pulse trace.";
  else if (stable) status = "Steady reading";
  else if (streaming && pulse.quality === "adjust") status = "Waiting for steady fingertip contact.";
  else if (streaming && samples.length) status = "Collecting a steady pulse…";
  else if (streaming) status = "Place your fingertip on the sensor and hold still.";
  write("turtle-pulse-status", status);
  const timing = field("turtle-pulse-timing");
  const gathering = streaming && pulse.quality === "gathering" && samples.length > 0;
  const adjusting = streaming && pulse.quality === "adjust";
  const wait = gathering ? pulse.bpm_wait_seconds : null;
  const timingText = Number.isInteger(wait) ? `About ${wait} s left with steady contact.` :
    "Allow about 10 seconds with steady fingertip contact.";
  timing.hidden = !gathering && !adjusting;
  write("turtle-pulse-timing", timingText);
  const graph = field("turtle-pulse-graph");
  graph.hidden = waveform.length < 2;
  field("turtle-pulse-adc").hidden = !samples.length;
  write("turtle-pulse-adc", describePulseSamples(samples));
  drawPulseWaveform(graph, waveform, {faint: !stable});

  if (field("turtle-display").open) {
    field("turtle-display-bpm").hidden = !live || !stable;
    write("turtle-display-bpm", live ? bpm : "");
    write("turtle-display-pulse-status", !paired ? "Unavailable" : enabled && !live ? "Waiting for pulse samples." : status);
    field("turtle-display-pulse-timing").hidden = !live || timing.hidden;
    write("turtle-display-pulse-timing", timingText);
    field("turtle-display-waveform").hidden = !live || graph.hidden;
    drawPulseWaveform(field("turtle-display-pulse-graph"), waveform, {faint: !stable});
  }
}

function renderRoomSensors() {
  const controls = field("room-sensors");
  controls.hidden = !connection || !box?.attached;
  if (controls.hidden) return;
  const live = box.room_enabled === true;
  const available = box.ready && box.hardware?.motion && box.hardware.room_monitor;
  field("room-monitor").disabled = busy || !reachable || !available;
  write("room-monitor", live ? "Stop room sound monitoring" : "Use room sound monitoring");
  field("room-calibrate").hidden = !live;
  field("room-calibrate").disabled = busy || !reachable || !available;
}

function inputDescription(kind, input) {
  if (!input) return "Unavailable";
  const source = {live: "Live", manual: "Manual", unavailable: "Unavailable"}[input.source] || "Unavailable";
  const details = [source];
  if (input.status && input.status !== input.source && input.status !== "unavailable") details.push(input.status.replaceAll("_", " "));
  if (kind === "pulse") {
    if (Number.isFinite(input.bpm)) details.push(`${input.bpm} BPM`);
    if (Number.isFinite(input.baseline_bpm)) details.push(`baseline ${input.baseline_bpm} BPM`);
  } else if (kind === "activity") {
    const name = options.contexts[input.value]?.label;
    if (name && input.value !== "unknown") details.push(name);
  } else {
    if (Number.isFinite(input.dbfs)) details.push(`${input.dbfs} dBFS`);
    if (Number.isFinite(input.delta_db)) details.push(`${input.delta_db > 0 ? "+" : ""}${input.delta_db} dB from quiet`);
    if (Number.isFinite(input.baseline_dbfs)) details.push(`quiet baseline ${input.baseline_dbfs} dBFS`);
    if (Number.isFinite(input.mg)) details.push(`${input.mg} mg`);
  }
  return details.join(" · ");
}

function renderDiagnostics() {
  const panel = field("checkin-diagnostics");
  panel.hidden = !pulseAvailable;
  if (panel.hidden) return;
  const result = reachable && connection ? state?.emsense : null;
  write("diagnostic-model", result?.model || "");
  const action = {sound: "offer quieter words", general: "offer a general check-in", none: "no check-in", waiting: "waiting for inputs"};
  write("diagnostic-result", !result ? "Waiting for a current decision" :
    result.offered ? "Private check-in offered" : "No automatic invitation");
  write("diagnostic-reason", result?.reason || "");
  const paused = Boolean(result?.offered && privateInteraction() && !manualCheckin);
  field("diagnostic-local").hidden = !paused;
  write("diagnostic-local", paused ? "The wearer is using a private draft. The automatic invitation is paused in this tab." : "");
  for (const kind of ["pulse", "sound", "motion", "activity"]) {
    write(`diagnostic-${kind}`, inputDescription(kind, result?.inputs?.[kind]));
  }
  const words = result?.quick_words?.join(" · ");
  write("diagnostic-options", result ? `Decision: ${action[result.action] || result.action}.${words ? " Quick Words: " + words : ""}` : "");
}

function renderCaregiver() {
  const panel = field("caregiver-session");
  const actions = field("response-options");
  const custom = field("reply-custom");
  const current = state?.message;
  const focusedInSession = panel.contains(document.activeElement);
  const focusedResponse = actions.contains(document.activeElement) || custom.contains(document.activeElement);
  const messageChanged = state && shownMessage !== current?.id;
  if (messageChanged) {
    actions.replaceChildren();
    field("response-draft").value = "";
    custom.open = false;
    if (current) {
      const preferred = options.needs[current.need].action;
      for (const action of new Set([preferred, "ask"])) {
        const style = action === preferred ? "primary" : "secondary-button";
        actions.append(actionButton(options.actions[action], () => mutation("respond", {
          message_id: current.id, response: action,
        }), style));
      }
    }
    shownMessage = current?.id;
  }
  panel.hidden = !state?.active;
  write("message", current?.text || "");
  field("shared-preference").hidden = !current?.preference;
  write("shared-preference", current?.preference ? preferenceText(current.preference) : "");
  write("incoming-message", current ? `Message from the child: ${current.text}. ${current.preference ? preferenceText(current.preference) : ""}`.trim() : "");
  field("observation").hidden = !current?.observation;
  write("observation", current?.observation ? observationText() : "");
  field("waiting").hidden = Boolean(current);
  field("confirmed").hidden = !current;
  write("response-result", state?.response ? `You sent: ${responseText()}` : "");
  field("child-feedback").hidden = !state?.feedback;
  write("child-feedback", state?.feedback ? `Feedback: ${options.feedback[state.feedback]}.` : "");
  if (!state?.active) {
    if (focusedInSession) field("connection-status").focus();
    return;
  }
  if (messageChanged && focusedResponse) field("confirmed-title").focus();

  const context = options.contexts[state.context];
  const select = field("context");
  const observation = field("caregiver-observation");
  const canObserve = typeof state.caregiver_observation === "string";
  const noticed = options.observations[state.caregiver_observation];
  field("notice-entry").hidden = !canObserve;
  if (!editedContext) {
    select.value = state.context;
    observation.value = state.caregiver_observation ?? "";
  }
  write("connection-status", "Caregiver view connected");
  write("activity", state.context === "unknown" ? "" : `Shared activity: ${context.label}`);
  write("saved-observation", noticed?.prompt ? `Observed by caregiver: ${noticed.label}.` : "");
  const preferredPrompt = options.preference_prompts[current?.preference];
  write("checkin-suggestion", noticed?.prompt || context.prompt);
  write("preference-suggestion", preferredPrompt);
  field("preference-suggestion").hidden = !preferredPrompt;
  const activityChanged = select.value !== state.context;
  const observationChanged = canObserve && observation.value !== state.caregiver_observation;
  write("save-context", observationChanged && !activityChanged ? "Save observation" : "Share activity");
  field("save-context").disabled = busy || (!activityChanged && !observationChanged);
  for (const button of actions.children) button.disabled = busy;
  field("send-custom").disabled = busy || !current || !field("response-draft").value.trim();
}

async function mutation(action, data = {}) {
  if (busy) return;
  generation++;
  busy = true;
  const render = child ? renderChild : renderCaregiver;
  const trigger = document.activeElement;
  let success = false;
  error();
  render();
  try {
    if (child && !connection && ["start", "status", "pulse", "box-ports", "box-connect"].includes(action)) {
      connection = await api("start", {});
      reachable = true;
    }
    const identity = child ? (connection ? { owner: connection.owner } : {}) : { viewer: viewToken };
    if (action === "start") {
      caregiverSharing = true;
    } else if (action === "box-ports") {
      const { ports } = await api(action, identity);
      const port = field("care-box-port");
      const selectedPort = port.value;
      port.replaceChildren(new Option("Choose USB port", ""));
      for (const device of ports) port.add(new Option(`${device.label} (${device.path.split("/").at(-1)})`, device.path));
      if (ports.some((device) => device.path === selectedPort)) port.value = selectedPort;
      if (!ports.length) error("No USB ports found. Check the BOX-3 cable.");
    } else {
      const result = await api(action, { ...identity, ...data });
      state = result;
      if (child && Object.hasOwn(result, "box")) box = result.box;
      if (child && !state.active) clearConnection();
      if (action === "box-connect") pulseStartAttempted = false;
      if (action === "pulse" && state.active) {
        pulseByDefault = state.pulse_enabled === true;
        try {
          localStorage.setItem(pulsePreferenceKey, pulseByDefault ? "on" : "off");
        } catch {
          // The preference still applies in this tab.
        }
      }
      if (action === "share" && state.active) manualCheckin = false;
      if (action === "context") editedContext = false;
      if (action === "respond" && data.response === "custom") field("response-draft").value = "";
    }
    success = true;
  } catch (failure) {
    error(failure.message);
  } finally {
    busy = false;
    render();
  }
  if (document.activeElement !== document.body) return;
  if (success && action === "start" && connection) field("open-caregiver").focus();
  else if (success && action === "close") field("start").focus();
  else if (success && action === "clear") field("draft-title").focus();
  else if (success && action === "share") field("shared-title").focus();
  else if (success && action === "respond" && data.response === "custom") field("response-result").focus();
  else if (trigger instanceof HTMLElement && !trigger.hidden && !trigger.disabled) trigger.focus();
  else if (success && action === "pulse-baseline") field("turtle-pulse-status").focus();
}

function clearConnection() {
  connection = null;
  caregiverSharing = false;
  box = undefined;
  pulseStartAttempted = false;
}

async function refreshChild() {
  if (!connection) return;
  const current = generation;
  const view = field("turtle-display").open ? turtleView : 0;
  const requestedAt = performance.now();
  try {
    const request = { owner: connection.owner };
    if (view) {
      request.screen_view = view;
      request.screen_after = turtleFrameId;
    }
    const result = await api("status", request);
    if (generation !== current || busy) return;
    reachable = true;
    state = result;
    box = result.box;
    if (!state.active) clearConnection();
  } catch {
    if (generation !== current || busy) return;
    reachable = false;
    if (state?.pulse_notice) state = { ...state, pulse_notice: null };
  }
  renderChild();
  if (view) acceptTurtleFrame(reachable ? box?.screen : null, requestedAt, view);
  if (!reachable || !box?.ready) pulseStartAttempted = false;
  else if (pulseAvailable && box.hardware?.pulse && pulseByDefault && !state.pulse_enabled && !pulseStartAttempted) {
    pulseStartAttempted = true;
    await mutation("pulse", { enabled: true });
  }
}

async function refreshCaregiver() {
  const current = generation;
  try {
    const result = await api("view");
    if (generation !== current || busy) return;
    state = result;
    if (!state.active) {
      write("connection-status", "This caregiver link has ended. Ask for a new link.");
      try {
        sessionStorage.removeItem(caregiverKey);
      } catch {
        // In-memory links are already unusable after the server ends the session.
      }
    }
  } catch {
    if (generation !== current || busy) return;
    state = null;
    write("connection-status", "Caregiver connection interrupted. Reconnecting…");
  }
  renderCaregiver();
  return state?.active !== false;
}

async function refresh() {
  if (!busy) {
    if (child) await refreshChild();
    else if (await refreshCaregiver() === false) return;
  }
  setTimeout(refresh, refreshInterval);
}

function initChild() {
  for (const [key, choice] of Object.entries(options.needs)) field("choices").append(choiceButton(key, choice));
  restoreNavigationDraft();
  document.addEventListener("click", (event) => {
    const link = event.target.closest("a");
    if (!link || link.origin !== location.origin || (link.target && link.target !== "_self") ||
        link.pathname === location.pathname || event.defaultPrevented || event.button !== 0 ||
        event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || !selected ||
        (state?.message?.need === selected && state.message.text === draftText())) return;
    try {
      const text = selected === "other" ? field("custom-message").value : "";
      sessionStorage.setItem(navigationDraftKey, JSON.stringify({ need: selected, text }));
    } catch {
      // Navigation still works when tab storage is unavailable.
    }
  });
  const board = field("choices");
  board.addEventListener("keydown", (event) => {
    const buttons = [...board.children];
    const current = buttons.indexOf(event.target);
    if (current < 0) return;
    const columns = getComputedStyle(board).gridTemplateColumns.split(/\s+/).length;
    const moves = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -columns, ArrowDown: columns };
    if (!Object.hasOwn(moves, event.key)) return;
    event.preventDefault();
    buttons[current + moves[event.key]]?.focus();
  });
  for (const [key, label] of Object.entries(options.preferences)) field("preference").add(new Option(label, key));
  try {
    pulseByDefault = localStorage.getItem(pulsePreferenceKey) !== "off";
    const saved = localStorage.getItem(profileKey);
    if (Object.hasOwn(options.preferences, saved)) preference = saved;
  } catch {
    // Private browsing may restrict storage.
  }
  field("preference").value = preference;
  field("save-preference").addEventListener("click", () => {
    try {
      localStorage.setItem(profileKey, field("preference").value);
      preference = field("preference").value;
      field("include-preference").checked = false;
      write("preference-result", preference ? "Preference saved on this browser." : "Preference cleared.");
      renderChild();
      if (box?.attached) mutation("box-listen", { preference });
    } catch {
      error("This browser could not save your preference.");
    }
  });
  field("request-checkin").addEventListener("click", () => {
    if (!manualCheckin && (!state?.pulse_notice || privateInteraction())) {
      manualCheckin = true;
      renderChild();
    }
    field("checkin-text").focus();
  });
  field("answer-checkin").addEventListener("click", () => {
    (board.querySelector('[aria-pressed="true"]') || board.firstElementChild).focus();
  });
  field("dismiss-checkin").addEventListener("click", () => {
    const automatic = !privateInteraction() && Boolean(state?.pulse_notice);
    manualCheckin = false;
    renderChild();
    field("request-checkin").focus();
    if (automatic) mutation("dismiss-pulse");
  });
  field("custom-message").addEventListener("focus", renderChild);
  field("custom-message").addEventListener("blur", renderChild);
  field("custom-message").addEventListener("input", () => {
    clearClip();
    stopSpeaking();
    renderChild();
  });
  field("care-record").addEventListener("click", () => {
    if (clipPhase === "recording") finishClip();
    else if (clipPhase === "ready") void useClip();
    else if (clipPhase === "idle") void startClip();
  });
  field("care-discard-clip").addEventListener("click", () => {
    clearClip();
    error();
    renderChild();
    field("care-record").focus();
  });
  for (const id of ["include-observation", "include-preference"]) field(id).addEventListener("change", renderChild);
  field("hear-draft").addEventListener("click", speakDraft);
  field("clear-draft").addEventListener("click", () => {
    clearClip();
    const previous = selected;
    selected = undefined;
    field("custom-message").value = "";
    field("include-preference").checked = field("include-observation").checked = false;
    stopSpeaking();
    write("choice-status", "Private draft cleared.");
    renderChild();
    [...board.children].find((button) => button.dataset.need === previous)?.focus();
  });
  synth?.addEventListener("voiceschanged", renderChild);
  field("open-turtle-display").addEventListener("click", () => {
    turtleView = turtleView === 0xffffffff ? 1 : turtleView + 1;
    clearTurtleFrame();
    field("turtle-display").showModal();
    renderTurtleDisplay();
    renderPulse();
  });
  field("turtle-display").addEventListener("close", () => {
    if (!field("turtle-display").open) clearTurtleFrame();
  });
  field("turtle-text-toggle").addEventListener("click", event => {
    const pressed = event.currentTarget.getAttribute("aria-pressed") === "true";
    event.currentTarget.setAttribute("aria-pressed", String(!pressed));
    showTurtleFrame();
  });
  field("start").addEventListener("click", () => mutation("start"));
  const operator = field("operator-tools");
  operator.addEventListener("toggle", () => {
    if (operator.open && pulseAvailable && !connection) void mutation("status");
  });
  const openSettingsLink = () => {
    if (["#operator", "#listen-settings", "#sensor-setup"].includes(location.hash)) operator.open = true;
    if (location.hash === "#sensor-setup") field("sensor-control-settings").open = true;
    if (location.hash === "#turtle-pulse") field("turtle-pulse").open = true;
  };
  window.addEventListener("hashchange", openSettingsLink);
  openSettingsLink();
  field("room-monitor").addEventListener("click", () => mutation("room-monitor", { enabled: !box?.room_enabled }));
  field("room-calibrate").addEventListener("click", () => mutation("room-monitor", { enabled: true, recalibrate: true }));
  field("turtle-pulse-baseline").addEventListener("click", () => mutation("pulse-baseline"));
  field("turtle-pulse-connect").addEventListener("click", () => {
    field("care-box").open = true;
    field("care-box-scan").focus();
  });
  const port = field("care-box-port");
  port.addEventListener("change", renderBox);
  field("care-box-scan").addEventListener("click", () => mutation("box-ports"));
  field("care-box-connect").addEventListener("click", () => mutation("box-connect", { port: port.value, preference }));
  field("care-box-disconnect").addEventListener("click", () => mutation("box-disconnect"));
  field("listen-settings-form").addEventListener("submit", (event) => {
    event.preventDefault();
    const key = field("listen-api-key");
    const apiKey = key.value;
    key.value = "";
    mutation("box-listen", { enabled: field("listen-ai-enabled").checked, endpoint: field("listen-endpoint").value,
      model: field("listen-model").value, api_key: apiKey, preference });
  });
  field("pulse-toggle").addEventListener("click", () => mutation("pulse", { enabled: !state?.pulse_enabled }));
  field("share").addEventListener("click", () => {
    if (!caregiverSharing || !selected || sameAsShared(draftText(), state?.message)) return;
    stopSpeaking();
    mutation("share", {
      need: selected,
      text: selected === "other" ? field("custom-message").value : undefined,
      preference: field("include-preference").checked ? preference : undefined,
      include_checkin: hasPulseObservation() && field("include-observation").checked,
    });
  });
  field("hide").addEventListener("click", () => mutation("clear"));
  field("end").addEventListener("click", () => mutation("close"));
  for (const [key, label] of Object.entries(options.feedback)) {
    const button = actionButton(label, () => {
      if (state?.message && state.response) mutation("feedback", {
        message_id: state.message.id, response_id: state.response.id, feedback: key,
      });
    });
    button.dataset.feedback = key;
    field("feedback-options").append(button);
  }
  window.addEventListener("pagehide", () => {
    clearClip();
    stopSpeaking();
    selected = undefined;
    field("custom-message").value = "";
    field("include-preference").checked = field("include-observation").checked = false;
    if (connection) fetch("/api/care/close", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ owner: connection.owner }), keepalive: true,
    }).catch(() => {});
  });
  window.addEventListener("pageshow", (event) => {
    if (!event.persisted) return;
    restoreNavigationDraft();
    renderChild();
  });
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) return;
    stopSpeaking();
    if (clipPhase === "starting" || clipPhase === "recording") {
      clearClip();
      renderChild();
    }
  });
  renderChild();
}

function initCaregiver() {
  if (!/^[0-9a-f]{48}$/.test(viewToken)) {
    write("connection-status", "Open the link from the child’s communication screen.");
    return false;
  }
  for (const [key, choice] of Object.entries(options.contexts)) field("context").add(new Option(choice.label, key));
  const observation = field("caregiver-observation");
  for (const [key, choice] of Object.entries(options.observations)) observation.add(new Option(choice.label, key));
  for (const input of [field("context"), observation]) {
    input.addEventListener("change", () => {
      if (input !== observation && state?.context !== input.value &&
          observation.value === state?.caregiver_observation) observation.value = "";
      editedContext = true;
      renderCaregiver();
    });
  }
  field("save-context").addEventListener("click", () => mutation("context", {
    context: field("context").value,
    observation: typeof state?.caregiver_observation === "string" ? observation.value : undefined,
  }));
  const custom = field("response-draft");
  custom.addEventListener("input", renderCaregiver);
  field("send-custom").addEventListener("click", () => {
    if (state?.message && custom.value.trim()) mutation("respond", {
      message_id: state.message.id, response: "custom", text: custom.value,
    });
  });
  return true;
}

async function init() {
  try {
    options = await fetch("/care-options.json", { signal: AbortSignal.timeout(5000) }).then((response) => response.json());
    if (child) {
      initChild();
      fetch("/api/health", { cache: "no-store", signal: AbortSignal.timeout(5000) })
        .then((response) => response.json())
        .then((health) => {
          pulseAvailable = typeof health.model === "string";
          micAvailable = pulseAvailable && !!navigator.mediaDevices?.getUserMedia &&
            !!window.AudioContext && !!window.AudioWorkletNode;
          field("bench-link").hidden = !pulseAvailable;
          if (!pulseAvailable) document.querySelector(".wordmark").href = "#quick-words-title";
          renderChild();
          if (field("operator-tools").open && pulseAvailable && !connection) void mutation("status");
          if (pulseAvailable && location.hash === "#turtle-pulse" && document.activeElement === document.body) {
            field("turtle-pulse-title").focus();
          }
        }).catch(() => {});
    } else if (!initCaregiver()) return;
    refresh();
  } catch {
    error("EMpath could not open this view. Reload to try again.");
  }
}

if (!child) {
  window.addEventListener("hashchange", () => {
    if (location.hash) location.reload();
  });
}

init();
