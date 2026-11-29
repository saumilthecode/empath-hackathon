import { localVoice } from "/conversation-mic.js";
import { captionCount, clearSession, downloadSession, recordCaption } from "/session-export.js";

const field = (id) => document.getElementById(id);
const listen = field("listen");
const microphone = field("input");
const status = field("status");
const error = field("error");
const turns = field("turns");
const pause = field("pulse-support");
const pauseNotice = field("pulse-notice");
const askAloud = field("ask-aloud");
const synth = window.speechSynthesis;

pause.addEventListener("click", () => {
  pauseNotice.hidden = false;
});
field("pulse-dismiss").addEventListener("click", () => {
  pauseNotice.hidden = true;
  pause.focus();
});

const sampleRate = 16_000;
const history = [];
let recording = null;
let starting = false;
let pending = 0;
let queue = Promise.resolve();
let latestClip;
let captureRevision = 0;
let listenRevision = 0;
let refused = false;
let spokenQuestion;

function updateStatus() {
  listen.disabled = starting;
  listen.dataset.active = Boolean(recording);
  field("listen-label").textContent = recording ? "Stop listening" : "Start listening";
  microphone.disabled = Boolean(recording) || starting;
  field("clear").disabled = !captionCount() || Boolean(recording) || starting || pending > 0;
  field("export").disabled = !captionCount();
  const calibrating = recording && !recording.detector.ready;
  const message = refused ? "Listening stopped at the speaker’s request." : starting ? "Connecting microphone…" :
    calibrating ? "Checking room noise…" : pending ? "Analyzing speech…" : recording ? "Listening" : "Ready";
  if (message !== status.textContent) status.textContent = message;
  status.dataset.state = refused ? "ready" : starting || calibrating || pending ? "processing" : recording ? "live" : "ready";
  updateVoice();
}

function showError(message) {
  error.textContent = message;
  error.hidden = !message;
}

function updateVoice() {
  const available = Boolean(localVoice() && window.SpeechSynthesisUtterance);
  askAloud.disabled = starting || !available;
  field("ask-aloud-unavailable").hidden = available;
}

function setQuestion(question = "") {
  field("clarification").hidden = !question;
  field("clarification-text").textContent = question;
}

function finishSpeaking() {
  spokenQuestion = undefined;
  askAloud.textContent = "Ask aloud";
}

function stopSpeaking() {
  if (!spokenQuestion) return;
  finishSpeaking();
  synth.cancel();
}

askAloud.addEventListener("click", () => {
  if (spokenQuestion) {
    stopSpeaking();
    return;
  }
  const voice = localVoice();
  const question = field("clarification-text").textContent;
  if (!voice || !question) return;
  listenRevision++;
  stop({ flush: false });
  const speech = new SpeechSynthesisUtterance(question);
  speech.voice = voice;
  speech.lang = voice.lang;
  speech.addEventListener("end", () => {
    if (spokenQuestion === speech) finishSpeaking();
  }, { once: true });
  speech.addEventListener("error", () => {
    if (spokenQuestion !== speech) return;
    finishSpeaking();
    showError("The Mac could not speak this question. The words are still on screen.");
  }, { once: true });
  spokenQuestion = speech;
  askAloud.textContent = "Stop speaking";
  synth.speak(speech);
});
synth?.addEventListener("voiceschanged", updateVoice);

async function refreshMicrophones() {
  if (!navigator.mediaDevices?.enumerateDevices) return;
  try {
    const previous = microphone.value;
    const devices = await navigator.mediaDevices.enumerateDevices();
    const choices = devices.filter((device) => device.kind === "audioinput" && device.deviceId && device.deviceId !== "default");
    microphone.replaceChildren(new Option("System default", ""));
    for (const [index, device] of choices.entries()) {
      microphone.add(new Option(device.label || `Microphone ${index + 1}`, device.deviceId));
    }
    if (choices.some((device) => device.deviceId === previous)) microphone.value = previous;
  } catch {
    // The default microphone is still available through getUserMedia.
  }
}

function renderCaption(cue, lastVoicedFrameAt) {
  const captionDelay = Math.round(performance.now() - lastVoicedFrameAt);
  recordCaption(cue, captionDelay);
  field("empty").hidden = true;
  const now = new Date();
  const row = document.createElement("article");
  row.className = "turn";
  const timestamp = document.createElement("time");
  timestamp.dateTime = now.toISOString();
  timestamp.textContent = now.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  const quote = document.createElement("p");
  quote.textContent = cue.transcript;
  row.append(timestamp, quote);
  const following = turns.scrollHeight - turns.clientHeight - turns.scrollTop < 45;
  turns.append(row);
  if (turns.childElementCount > 80) turns.firstElementChild.remove();
  if (following) turns.scrollTop = turns.scrollHeight;

  field("operator-analysis").hidden = !cue.features;
  if (!cue.features) {
    setQuestion();
    field("cue-content").hidden = true;
    field("cue-empty").textContent = "Cues are unavailable for this phrase.";
    field("cue-empty").hidden = false;
    return;
  }

  field("cue-empty").hidden = true;
  field("cue-content").hidden = false;
  field("interpretation").textContent = cue.interpretation;
  field("literal").textContent = cue.literal_sentiment;
  field("tone").textContent = cue.vocal_tone;
  field("explanation").textContent = cue.explanation;
  setQuestion(cue.clarification || "");
  field("text-interpretation").textContent = cue.text_only.interpretation;
  field("text-explanation").textContent = cue.text_only.explanation;
  field("pitch-range").textContent = cue.features.pitch_span === null ? "Unavailable" : `${cue.features.pitch_span} semitones`;
  field("volume").textContent = `${cue.features.level_dbfs} dBFS`;
  field("pace").textContent = cue.features.words_per_second === null ? "Unavailable" : `${cue.features.words_per_second} words/s`;
  field("caption-delay").textContent = `${captionDelay} ms`;
}

function pcmBytes(frames) {
  const sampleCount = frames.reduce((total, frame) => total + frame.length, 0);
  const buffer = new ArrayBuffer(sampleCount * 2);
  const view = new DataView(buffer);
  let offset = 0;
  for (const frame of frames) {
    for (const sample of frame) {
      const clamped = Math.max(-1, Math.min(1, sample));
      view.setInt16(offset, Math.round(clamped * (clamped < 0 ? 32768 : 32767)), true);
      offset += 2;
    }
  }
  return new Uint8Array(buffer);
}

function encodePcm(bytes) {
  const chunks = [];
  for (let start = 0; start < bytes.length; start += 8192) {
    chunks.push(String.fromCharCode(...bytes.subarray(start, start + 8192)));
  }
  return btoa(chunks.join(""));
}

function saveClip() {
  if (!latestClip) return;
  const header = new DataView(new ArrayBuffer(44));
  header.setUint32(0, 0x52494646); // RIFF
  header.setUint32(4, 36 + latestClip.length, true);
  header.setUint32(8, 0x57415645); // WAVE
  header.setUint32(12, 0x666d7420); // fmt
  header.setUint32(16, 16, true);
  header.setUint16(20, 1, true); // PCM
  header.setUint16(22, 1, true); // Mono
  header.setUint32(24, sampleRate, true);
  header.setUint32(28, sampleRate * 2, true);
  header.setUint16(32, 2, true);
  header.setUint16(34, 16, true);
  header.setUint32(36, 0x64617461); // data
  header.setUint32(40, latestClip.length, true);
  const href = URL.createObjectURL(new Blob([header.buffer, latestClip], { type: "audio/wav" }));
  const link = document.createElement("a");
  link.href = href;
  link.download = `empath-clip-${new Date().toISOString().replace(/[:.]/g, "-")}.wav`;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(href), 1000);
}

function submitPhrase(frames, lastVoicedFrameAt) {
  if (pending >= 6) {
    showError("Processing fell behind. Pause briefly before speaking again.");
    return;
  }
  const revision = field("keep-clip").checked ? captureRevision : null;
  const listening = listenRevision;
  pending++;
  updateStatus();
  queue = queue.then(async () => {
    if (listening !== listenRevision) return;
    const pcm = pcmBytes(frames);
    const response = await fetch("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pcm: encodePcm(pcm), history }),
      signal: AbortSignal.timeout(30_000),
    });
    const cue = await response.json();
    if (listening !== listenRevision) return;
    if (!response.ok) throw new Error(cue.error);
    if (cue.recording_refused) {
      listenRevision++;
      refused = true;
      stop({ flush: false });
      stopSpeaking();
      history.length = 0;
      discardClip();
      setQuestion();
      field("cue-content").hidden = true;
      field("cue-empty").hidden = true;
      field("operator-analysis").hidden = true;
      showError("");
      return;
    }
    if (cue.transcript) {
      renderCaption(cue, lastVoicedFrameAt);
      if (revision === captureRevision && field("keep-clip").checked) {
        latestClip = pcm;
        field("save-clip").disabled = false;
      }
      history.push(cue.transcript);
      if (history.length > 3) history.shift();
      showError("");
    }
  }).catch((failure) => {
    if (listening === listenRevision) {
      showError(failure.message === "Failed to fetch" ? "Could not reach the local transcription server." : failure.message);
    }
  }).finally(() => {
    pending--;
    updateStatus();
  });
}

class PhraseDetector {
  constructor() {
    this.lead = [];
    this.clip = null;
    this.voiceFrames = 0;
    this.silenceFrames = 0;
    this.noiseFloor = 0.0025;
    this.lastVoicedFrameAt = 0;
    this.calibration = [];
    this.ready = false;
  }

  push(frame) {
    const rms = Math.sqrt(frame.reduce((sum, sample) => sum + sample * sample, 0) / frame.length);
    if (!this.ready) {
      this.calibration.push(rms);
      if (this.calibration.length === 15) {
        this.calibration.sort((a, b) => a - b);
        this.noiseFloor = Math.max(0.0025, this.calibration[3]);
        this.ready = true;
        updateStatus();
      }
      return;
    }
    const voiced = rms >= Math.max(0.0065, this.noiseFloor * 3);
    if (voiced) this.lastVoicedFrameAt = performance.now();
    if (!this.clip) {
      this.lead.push(frame);
      if (this.lead.length > 10) this.lead.shift();
      if (voiced) this.voiceFrames++;
      else {
        this.voiceFrames = 0;
        this.noiseFloor = 0.97 * this.noiseFloor + 0.03 * rms;
      }
      if (this.voiceFrames === 3) {
        this.clip = this.lead;
        this.lead = [];
      }
      return;
    }
    this.clip.push(frame);
    this.voiceFrames += Number(voiced);
    this.silenceFrames = voiced ? 0 : this.silenceFrames + 1;
    if (this.silenceFrames >= 28 || this.clip.length >= 375) this.flush();
  }

  flush() {
    if (this.clip && this.voiceFrames >= 8) {
      const end = this.clip.length - Math.max(0, this.silenceFrames - 6);
      submitPhrase(this.clip.slice(0, end), this.lastVoicedFrameAt);
    }
    this.clip = null;
    this.voiceFrames = 0;
    this.silenceFrames = 0;
    this.lead = [];
  }
}

async function start() {
  if (!navigator.mediaDevices?.getUserMedia || !window.AudioContext) {
    showError("Open this local page in a browser with microphone support.");
    return;
  }
  const listening = listenRevision;
  refused = false;
  stopSpeaking();
  starting = true;
  showError("");
  updateStatus();
  let context;
  let stream;
  try {
    context = new AudioContext({ sampleRate });
    if (context.sampleRate !== sampleRate) throw new Error("This browser could not capture audio at 16 kHz.");
    await context.resume();
    await context.audioWorklet.addModule("/microphone.js");
    const inputId = microphone.value;
    stream = await navigator.mediaDevices.getUserMedia({
      audio: { channelCount: 1, echoCancellation: false, noiseSuppression: false, autoGainControl: false,
        ...(inputId ? { deviceId: { exact: inputId } } : {}) },
    });
    if (listening !== listenRevision) {
      stream.getTracks().forEach((track) => track.stop());
      context.close();
      return;
    }
    const source = context.createMediaStreamSource(stream);
    const tap = new AudioWorkletNode(context, "pcm-frames", { channelCount: 1 });
    const detector = new PhraseDetector();
    const session = { context, stream, tap, detector, source };
    recording = session;
    tap.port.onmessage = (event) => {
      if (recording === session) detector.push(event.data);
    };
    source.connect(tap).connect(context.destination);
    stream.getAudioTracks()[0].addEventListener("ended", () => {
      if (recording === session) {
        stop();
        showError("The microphone disconnected. Choose an input and start again.");
      }
    });
    refreshMicrophones();
  } catch (failure) {
    recording = null;
    stream?.getTracks().forEach((track) => track.stop());
    if (context && context.state !== "closed") context.close();
    const message = failure.name === "NotAllowedError" ? "Allow microphone access in your browser, then retry." :
      failure.name === "NotFoundError" ? "Connect or select a microphone, then retry." : failure.message;
    showError(message);
  } finally {
    starting = false;
    updateStatus();
  }
}

function stop({ flush = true } = {}) {
  if (!recording) return;
  const { context, stream, tap, source, detector } = recording;
  recording = null;
  if (flush) detector.flush();
  tap.port.close();
  source.disconnect();
  tap.disconnect();
  stream.getTracks().forEach((track) => track.stop());
  context.close();
  updateStatus();
}

listen.addEventListener("click", () => recording ? stop() : start());
field("show-cues").addEventListener("change", (event) => {
  field("cue").hidden = !event.target.checked;
});
field("large-captions").addEventListener("click", (event) => {
  const pressed = event.currentTarget.getAttribute("aria-pressed") !== "true";
  event.currentTarget.setAttribute("aria-pressed", String(pressed));
  event.currentTarget.textContent = pressed ? "Reduce Listen" : "Expand Listen";
  document.body.classList.toggle("large-captions", pressed);
  turns.scrollTop = turns.scrollHeight;
});
field("clear").addEventListener("click", () => {
  stopSpeaking();
  setQuestion();
  history.length = 0;
  clearSession();
  discardClip();
  turns.replaceChildren();
  field("empty").hidden = false;
  field("cue-empty").hidden = false;
  field("cue-empty").textContent = "A suggestion may appear when the words are unclear.";
  field("operator-analysis").hidden = true;
  field("cue-content").hidden = true;
  updateStatus();
});
field("export").addEventListener("click", downloadSession);
function discardClip() {
  captureRevision++;
  latestClip = undefined;
  field("save-clip").disabled = true;
}
field("keep-clip").addEventListener("change", discardClip);
field("save-clip").addEventListener("click", saveClip);
navigator.mediaDevices?.addEventListener("devicechange", refreshMicrophones);
refreshMicrophones();
