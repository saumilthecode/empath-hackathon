const status = document.getElementById("partner-status");
const messageText = document.getElementById("partner-message");
const guidanceText = document.getElementById("partner-guidance");
const replies = document.getElementById("partner-replies");
const replyStatus = document.getElementById("partner-reply-status");
const understood = document.getElementById("partner-understood");
const clarify = document.getElementById("partner-clarify");
const speechActions = document.getElementById("partner-actions");
const readButton = document.getElementById("partner-read");
const speechStatus = document.getElementById("partner-speech-status");
const synth = window.speechSynthesis;
const terminalStatuses = new Set([400, 401, 403, 404, 410]);
let connection = null;
let message = null;
let utterance = null;
let responding = false;

function updateStatus(text, state = "ready") {
  if (status.textContent !== text) status.textContent = text;
  status.dataset.state = state;
}

function localVoice() {
  const voices = synth?.getVoices().filter((voice) => voice.localService) || [];
  const language = document.documentElement.lang.toLowerCase();
  return voices.find((voice) => voice.lang.toLowerCase().split("-")[0] === language);
}

function updateReadButton() {
  speechActions.hidden = !message || !window.SpeechSynthesisUtterance || !localVoice();
}

function stopReading() {
  if (!utterance) return;
  utterance = null;
  synth.cancel();
  readButton.textContent = "Read aloud";
}

function showMessage(nextMessage) {
  if (message?.id === nextMessage?.id && message?.text === nextMessage?.text) return;
  stopReading();
  speechStatus.textContent = "";
  message = nextMessage;
  messageText.textContent = message?.text || "";
  guidanceText.textContent = message?.guidance ? `What would help: ${message.guidance}` : "";
  guidanceText.hidden = !message?.guidance;
  replies.hidden = !message;
  replyStatus.textContent = "";
  updateReadButton();
}

async function respond(response) {
  if (responding || !connection || !message) return;
  responding = true;
  understood.disabled = clarify.disabled = true;
  const messageId = message.id;
  try {
    const result = await fetch("/api/express/respond", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ viewer: connection.token, message_id: messageId, response }),
      signal: AbortSignal.timeout(5000),
    });
    if (!result.ok) throw new Error();
    if (message?.id === messageId) replyStatus.textContent = "Reply sent.";
  } catch {
    if (message?.id === messageId) replyStatus.textContent = "Could not send the reply. Try again if the message is still visible.";
  } finally {
    responding = false;
    understood.disabled = clarify.disabled = false;
  }
}

understood.addEventListener("click", () => respond("understood"));
clarify.addEventListener("click", () => respond("clarify"));

readButton.addEventListener("click", () => {
  if (utterance) {
    stopReading();
    return;
  }
  const voice = localVoice();
  if (!message || !voice) return;
  const attempt = new SpeechSynthesisUtterance(message.guidance ? `${message.text} What would help: ${message.guidance}` : message.text);
  attempt.voice = voice;
  utterance = attempt;
  readButton.textContent = "Stop reading";
  speechStatus.textContent = "";
  function finish(failed) {
    if (utterance !== attempt) return;
    utterance = null;
    readButton.textContent = "Read aloud";
    if (failed) speechStatus.textContent = "Could not read the message aloud.";
  }
  attempt.onend = () => finish(false);
  attempt.onerror = () => finish(true);
  try {
    synth.speak(attempt);
  } catch {
    finish(true);
  }
});
synth?.addEventListener("voiceschanged", updateReadButton);

function disconnect() {
  const previous = connection;
  connection = null;
  clearTimeout(previous?.timer);
  previous?.request?.abort();
  showMessage(null);
}

function expire() {
  disconnect();
  updateStatus("This link has expired. Ask for a new companion link.");
}

async function poll(session) {
  const request = new AbortController();
  session.request = request;
  const deadline = setTimeout(() => request.abort(), 5000);
  try {
    const response = await fetch(`/api/express/partner?token=${session.token}`, {
      cache: "no-store", credentials: "omit", redirect: "error", referrerPolicy: "no-referrer", signal: request.signal,
    });
    if (connection !== session) return;
    if (terminalStatuses.has(response.status)) {
      expire();
      return;
    }
    if (!response.ok) throw new Error("Companion request failed");
    const update = await response.json();
    if (connection !== session) return;
    if (update?.active === false) {
      expire();
      return;
    }
    const next = update?.message;
    if (update?.active !== true || (next !== null &&
        (typeof next?.id !== "string" || typeof next.text !== "string" || typeof next.shared_at !== "string"))) {
      throw new Error("Invalid companion response");
    }
    updateStatus(next ? "Message shared" : "Waiting for a message", "live");
    showMessage(next);
  } catch {
    if (connection === session) {
      showMessage(null);
      updateStatus("Connection interrupted. Reconnecting…", "processing");
    }
  } finally {
    clearTimeout(deadline);
    if (connection === session) {
      session.request = null;
      session.timer = setTimeout(() => poll(session), 800);
    }
  }
}

function connect() {
  disconnect();
  const token = location.hash.slice(1);
  if (!/^[0-9a-f]{48}$/i.test(token)) {
    updateStatus("Open a valid companion link from the EMexpress sender.");
    return;
  }
  updateStatus("Connecting…", "processing");
  connection = { token };
  void poll(connection);
}

window.addEventListener("hashchange", connect);
window.addEventListener("pagehide", disconnect);
window.addEventListener("pageshow", (event) => { if (event.persisted) connect(); });
document.addEventListener("visibilitychange", () => { if (document.hidden) stopReading(); });
connect();
