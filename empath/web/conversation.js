import { createConversationRecorder } from "/conversation-mic.js";

const field = (id) => document.getElementById(id);
const tokenPattern = /^[0-9a-f]{48}$/;
const companion = location.pathname === "/companion";
const storageKey = companion ? "empath-companion" : "empath-conversation";
const modeButtons = [...document.querySelectorAll("[data-mode]")];
const source = field("source");
const draft = field("draft");
const port = field("box-ports");
const voiceChoice = field("voice-choice");
const voiceKey = "empath-read-aloud-voice";
const player = field("read-player");
let companionInvite;
let session = readSession();
let room;
let mode = "express";
let sourceContext = "";
let sourceMessageId;
let busy = false;
let polling = false;
let revision = 0;
let shownMessages = "";
let latestIncomingId;
let acknowledged = new Set();
let reconnecting = false;
let status = "";
let micAvailable = false;
let micState = "idle";
let micRevision = 0;
let clip;
let reading;
let review;
let pendingIncoming;
let currentInvite;
const parked = new Map();
const recorder = createConversationRecorder(() => { void stopMic(); });

function readSession() {
  const invite = location.hash.slice(1);
  if (invite) history.replaceState(null, "", location.pathname);
  if (invite && companion) {
    if (tokenPattern.test(invite)) companionInvite = invite;
    return null;
  }
  try {
    if (tokenPattern.test(invite)) return { token: invite };
    if (invite) return null;
    const saved = JSON.parse(sessionStorage.getItem(storageKey));
    return tokenPattern.test(saved?.token) ? saved : null;
  } catch {
    return tokenPattern.test(invite) ? { token: invite } : null;
  }
}

function saveSession(value) {
  session = value;
  try {
    if (value) sessionStorage.setItem(storageKey, JSON.stringify(value));
    else sessionStorage.removeItem(storageKey);
  } catch {
    // The current tab can keep its capability in memory.
  }
}

async function api(action, body = {}) {
  const response = await fetch(`/api/conversation/${action}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(companion ? { token: session?.token, ...body } : body),
    cache: "no-store",
    signal: AbortSignal.timeout(8000),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Try again.");
  return data;
}

function setText(id, text) {
  const element = field(id);
  if (element.textContent !== text) element.textContent = text;
}

function showError(message = "") {
  setText("error", message);
  field("error").hidden = !message;
}

function clearInvite() {
  if (currentInvite) clearTimeout(currentInvite.timer);
  currentInvite = undefined;
  field("invite-panel").hidden = true;
  field("invite-link").value = "";
  field("invite-qr").removeAttribute("src");
  field("invite-qr").hidden = true;
  setText("invite-note", "");
}

function showInvite(invite) {
  clearInvite();
  field("invite-panel").hidden = false;
  field("invite-link").value = invite.url;
  if (invite.qr) {
    field("invite-qr").src = invite.qr;
    field("invite-qr").hidden = false;
  }
  const code = new URL(invite.url).hash.slice(1);
  currentInvite = { code, timer: setTimeout(() => {
    const wasFocused = field("invite-panel").contains(document.activeElement);
    clearInvite();
    showError("That link expired. Invite the partner device again.");
    if (wasFocused) field("invite-companion").focus();
  }, invite.expires_in * 1000) };
  field("invite-title").focus();
}

function button(label, callback) {
  const element = document.createElement("button");
  element.type = "button";
  element.textContent = label;
  element.addEventListener("click", callback);
  return element;
}

function clearDraft() {
  stopRead();
  review = undefined;
  syncReview();
}

function syncReview() {
  field("edit-input").hidden = !review;
  field("compose").open = !review;
  field("draft-panel").hidden = !review;
  field("draft-controls").hidden = !review?.shareable;
  field("clear-review").hidden = !review || review.shareable;
  setText("draft-title", review?.shareable ? "Review before sharing" : "Private review");
  field("review-source").hidden = !review?.original;
  setText("review-source-label", review?.recorded ? "Recorded words · check transcription" : "Original words");
  setText("review-source-words", review?.original ?? "");
  setText("explanation", review?.explanation ?? "");
  field("explanation").hidden = !review?.explanation;
  draft.value = review?.text ?? "";
}

function preview(text, explanation = "", { original = "", recorded = false, boxId, replyTo } = {}) {
  stopRead();
  review = { text: text.slice(0, 400), shareable: !!text, original, explanation, recorded, boxId, replyTo };
  syncReview();
  render();
  (text ? draft : field("draft-title")).focus();
}

function setMode(next) {
  if (next !== mode) {
    discardMic();
    stopRead();
    parked.set(mode, { text: source.value, context: sourceContext, messageId: sourceMessageId, review });
    mode = next;
    const saved = parked.get(mode);
    parked.delete(mode);
    source.value = saved?.text ?? "";
    sourceContext = saved?.context ?? "";
    sourceMessageId = saved?.messageId;
    review = saved?.review;
    syncReview();
  }
  render();
}

function useIncoming({ text, context, messageId }) {
  pendingIncoming = undefined;
  discardMic();
  source.value = text;
  sourceContext = context;
  sourceMessageId = messageId;
  clearDraft();
  render();
  field("assist").focus();
}

function openIncoming(text, context, messageId) {
  if (busy) return;
  setMode("clarify");
  if (source.value === text && sourceContext === context && sourceMessageId === messageId) {
    pendingIncoming = undefined;
    render();
    (review?.shareable ? draft : review ? field("draft-title") : field("assist")).focus();
  } else if (source.value.trim() || review || micState !== "idle") {
    pendingIncoming = { text, context, messageId };
    render();
    field("keep-source").focus();
  } else {
    useIncoming({ text, context, messageId });
  }
}

function renderMessages() {
  const messages = room?.messages || [];
  const serialized = JSON.stringify(messages);
  if (serialized === shownMessages) return;
  shownMessages = serialized;
  const incoming = messages.findLast((item) => !item.mine);
  if (incoming?.id !== latestIncomingId) {
    latestIncomingId = incoming?.id;
    setText("message-notice", incoming ? `New message. ${incoming.text}` : "");
    field("latest-reply").hidden = !incoming;
  }
  const receipts = messages.filter((item) => item.mine && item.confirmed);
  const newReceipt = receipts.findLast((item) => !acknowledged.has(item.id));
  acknowledged = new Set(receipts.map((item) => item.id));
  if (newReceipt || !messages.length) {
    setText("receipt-notice", newReceipt ? `The other person understood. ${newReceipt.text}` : "");
  }
  field("empty").hidden = !!messages.length;
  const list = field("messages");
  const current = list.contains(document.activeElement) ? document.activeElement : null;
  const target = current?.id;
  const nearBottom = list.scrollHeight - list.scrollTop - list.clientHeight < 60;
  const previousScroll = list.scrollTop;
  list.replaceChildren();
  for (const [index, item] of messages.entries()) {
    const row = document.createElement("li");
    const by = document.createElement("span");
    const text = document.createElement("p");
    row.className = "message";
    row.dataset.mine = item.mine;
    by.className = "speaker";
    by.textContent = item.mine ? "You" : "Other person";
    text.dir = "auto";
    if (!item.mine) {
      text.id = `message-${item.id}`;
      text.tabIndex = -1;
    }
    text.textContent = item.text;
    row.append(by);
    if (item.reply) {
      const quote = document.createElement("blockquote");
      quote.className = "linked-quote";
      const label = document.createElement("span");
      label.textContent = "In reply to";
      const words = document.createElement("p");
      words.dir = "auto";
      words.textContent = item.reply.text;
      quote.append(label, words);
      row.append(quote);
    }
    row.append(text);
    if (!item.mine) {
      const actions = document.createElement("div");
      actions.className = "actions";
      const clarify = button("Make this clearer", () => {
        const previous = messages[index - 1];
        openIncoming(item.text, previous?.mine ? previous.text : "", item.id);
      });
      clarify.id = `clarify-${item.id}`;
      actions.append(clarify);
      if (!item.confirmed) {
        const confirm = button("I got it", () => run(async () => {
          applyState(await api("confirm", { token: session.token, message_id: item.id }));
          field(clarify.id)?.focus({ preventScroll: true });
        }));
        confirm.id = `confirm-${item.id}`;
        actions.append(confirm);
      }
      row.append(actions);
    }
    if (item.confirmed) {
      const receipt = document.createElement("p");
      receipt.className = "received";
      receipt.textContent = item.mine ? "Other person confirmed they understood." : "You confirmed you understood.";
      row.append(receipt);
    }
    list.append(row);
  }
  if (target) field(target)?.focus({ preventScroll: true });
  list.scrollTop = nearBottom ? list.scrollHeight : previousScroll;
}

function stopRead() {
  if (!reading) return;
  const request = reading;
  reading = undefined;
  request.controller.abort();
  player.pause();
  player.hidden = true;
  player.removeAttribute("src");
  player.load();
  if (request.url) URL.revokeObjectURL(request.url);
}

async function startRead() {
  const request = { controller: new AbortController() };
  reading = request;
  showError();
  render();
  try {
    const response = await fetch("/api/conversation/listen", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: draft.value, voice: voiceChoice.value }), cache: "no-store",
      signal: AbortSignal.any([request.controller.signal, AbortSignal.timeout(12000)]),
    });
    if (!response.ok) throw new Error((await response.json()).error);
    const audio = await response.blob();
    if (reading !== request) return;
    request.url = URL.createObjectURL(audio);
    player.src = request.url;
    try {
      await player.play();
    } catch (error) {
      if (error.name !== "NotAllowedError") throw error;
      player.hidden = false;
      player.focus();
    }
  } catch (error) {
    if (reading !== request) return;
    stopRead();
    showError(error.name === "TimeoutError" ? "The local voice took too long. Try again." : error.message);
    render();
  }
}

function discardMic() {
  micRevision += 1;
  micState = "idle";
  clip = undefined;
  recorder.cancel();
}

async function startMic() {
  const revision = ++micRevision;
  showError();
  stopRead();
  micState = "starting";
  render();
  try {
    await recorder.start();
    if (revision === micRevision) micState = "recording";
  } catch (error) {
    if (revision !== micRevision) return;
    discardMic();
    showError(error.name === "NotAllowedError" ? "Allow microphone access or type the words." : error.message);
  } finally {
    render();
  }
}

async function stopMic() {
  if (micState !== "recording") return;
  const revision = micRevision;
  micState = "stopping";
  render();
  try {
    const pcm = await recorder.stop();
    if (revision !== micRevision) return;
    if (!pcm || pcm.byteLength < 8000) throw new Error("Record at least a quarter second.");
    clip = pcm;
    micState = "ready";
  } catch (error) {
    if (revision !== micRevision) return;
    discardMic();
    showError(error.message);
  } finally {
    render();
  }
}

async function useMic() {
  const revision = micRevision;
  const response = await fetch("/api/conversation/transcribe", {
    method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: clip,
    cache: "no-store", signal: AbortSignal.timeout(12000),
  });
  const data = await response.json();
  if (revision !== micRevision) return;
  if (!response.ok) throw new Error(data.error);
  discardMic();
  clearDraft();
  sourceContext = "";
  sourceMessageId = undefined;
  source.value = data.transcript;
  source.focus();
}

function render() {
  const active = room?.active === true;
  field("start").hidden = companion || active;
  field("start").disabled = busy || !!session;
  field("end").hidden = !active;
  field("end").disabled = busy;
  const localPartner = active && session?.partner && !room?.companion_joined;
  field("partner").hidden = !localPartner;
  if (localPartner) field("partner").href = `/conversation#${session.partner}`;
  else field("partner").removeAttribute("href");
  const canInvite = !companion && active && room.companion_enabled && room.can_invite;
  field("invite-companion").hidden = !canInvite;
  field("invite-companion").disabled = busy || reconnecting;
  if (!canInvite && currentInvite) {
    const wasFocused = field("invite-panel").contains(document.activeElement);
    clearInvite();
    if (wasFocused) field("conversation-title").focus();
  }
  field("close-invite").disabled = busy;
  field("status").hidden = !status;
  field("status").dataset.active = String(active && !reconnecting);
  setText("status", status);
  setText("empty-hint", active ? "Share a message when you’re ready."
    : companion ? "Ask the host for a partner link." : "Start a conversation when you’re ready to share.");
  modeButtons.forEach((element) => {
    element.setAttribute("aria-pressed", String(element.dataset.mode === mode));
    element.disabled = busy;
  });
  field("source-replacement").hidden = mode !== "clarify" || !pendingIncoming;
  setText("replacement-words", pendingIncoming?.text ?? "");
  field("keep-source").disabled = busy;
  field("replace-source").disabled = busy;
  source.readOnly = busy;
  draft.readOnly = busy;
  setText("source-label", mode === "express" ? "Your words or ideas" : "What the other person said");
  source.placeholder = mode === "express" ? "Type or add ideas below" : "Paste or type their exact words";
  field("symbols").hidden = mode !== "express";
  field("mic-controls").hidden = !micAvailable;
  setText("record-clip", { idle: "Record on Mac", starting: "Opening microphone", recording: "Stop", stopping: "Stopping", ready: "Use clip" }[micState]);
  field("record-clip").disabled = busy || micState === "starting" || micState === "stopping";
  field("discard-clip").hidden = micState === "idle";
  field("discard-clip").disabled = busy;
  setText("clip-status", micState === "recording" ? "Recording · up to 8 seconds" :
    micState === "ready" ? (busy ? "Transcribing on this Mac…" : "Clip ready to transcribe.") : "");
  setText("assist", mode === "express" ? "Suggest a draft" : "Suggest a question");
  field("assist").disabled = busy || (companion && (!active || reconnecting)) || !source.value.trim();
  field("use-original").hidden = mode !== "express";
  field("use-original").disabled = busy || !source.value.trim();
  field("send").disabled = busy || reconnecting || !active || !draft.value.trim();
  field("draft-reply").hidden = !review?.shareable || !review.replyTo;
  field("unlink-reply").disabled = busy;
  field("send-note").hidden = active;
  setText("read", reading ? "Stop reading" : "Hear draft");
  field("read").hidden = companion;
  field("read").disabled = !draft.value.trim() || micState === "recording" || micState === "starting";
  voiceChoice.disabled = busy;
  const box = room?.box;
  field("box-scan").disabled = !active || busy || !!box?.connected;
  port.disabled = !active || busy || !!box?.connected;
  field("box-connect").disabled = port.disabled || !port.value;
  field("box-disconnect").hidden = !box?.attached;
  field("box-disconnect").disabled = busy;
  field("box-review").hidden = !box?.draft;
  setText("box-review", box?.draft?.text ? "Review BOX draft" : "Review BOX words");
  field("box-audio").hidden = !active || room.box_audio !== false;
  setText("box-status", box?.error || (box?.ready ? (box.status || "BOX-3 ready.")
    : box?.attached ? "Waiting for the BOX-3 firmware."
    : active ? "Plug in the BOX-3 and select its USB port." : "Start a conversation to pair the BOX-3."));
  renderMessages();
}

function applyState(value) {
  reconnecting = false;
  room = value;
  if (!value.active) {
    saveSession(null);
    status = "The conversation ended.";
    discardMic();
    parked.clear();
    pendingIncoming = undefined;
    clearDraft();
    source.value = "";
    sourceContext = "";
    sourceMessageId = undefined;
  } else {
    if (value.companion_joined && session?.partner) saveSession({ token: session.token });
    status = value.companion_joined ? "You’re in a shared conversation on this network." : "You’re in a local conversation.";
  }
  render();
}

async function run(operation) {
  if (busy) return;
  busy = true;
  revision += 1;
  showError();
  render();
  try {
    await operation();
  } catch (error) {
    showError(error.name === "TimeoutError" ? "EMpath is taking longer than expected. Try again." : error.message);
  } finally {
    busy = false;
    render();
  }
}

async function refresh() {
  if (!session?.token || busy || polling) return;
  const before = revision;
  polling = true;
  try {
    const next = await api("status", { token: session.token });
    if (before === revision) applyState(next);
  } catch {
    if (before === revision) {
      reconnecting = true;
      status = "Reconnecting to EMpath.";
      render();
    }
  } finally {
    polling = false;
  }
}

modeButtons.forEach((element) => element.addEventListener("click", () => setMode(element.dataset.mode)));
field("latest-reply").addEventListener("click", () => {
  field(`message-${latestIncomingId}`)?.focus({ focusVisible: true });
});
field("keep-source").addEventListener("click", () => {
  pendingIncoming = undefined;
  render();
  (review?.shareable ? draft : review ? field("draft-title") : source).focus();
});
field("replace-source").addEventListener("click", () => {
  if (pendingIncoming) useIncoming(pendingIncoming);
});
field("start").addEventListener("click", () => run(async () => {
  const result = await api("start");
  saveSession({ token: result.token, partner: result.partner });
  applyState(result);
  field("partner").focus();
}));
field("invite-companion").addEventListener("click", () => run(async () => {
  showInvite(await api("companion-invite", { token: session.token }));
}));
field("close-invite").addEventListener("click", () => run(async () => {
  if (currentInvite) await api("companion-revoke", { token: session.token, invite: currentInvite.code });
  clearInvite();
  field("invite-companion").focus();
}));
field("copy-invite").addEventListener("click", async () => {
  const link = field("invite-link");
  try {
    await navigator.clipboard.writeText(link.value);
    setText("invite-note", "Partner link copied.");
  } catch {
    link.focus();
    link.select();
    setText("invite-note", "The link is selected. Copy it with your keyboard.");
  }
});
field("end").addEventListener("click", () => run(async () => {
  applyState(await api("end", { token: session.token }));
  port.replaceChildren(new Option("Choose USB port", ""));
  field(companion ? "conversation-title" : "start").focus();
}));

source.addEventListener("input", () => {
  sourceContext = "";
  sourceMessageId = undefined;
  render();
});
draft.addEventListener("input", () => {
  if (review) {
    review.text = draft.value;
    review.requestId = undefined;
  }
  stopRead();
  render();
});
port.addEventListener("change", render);
try {
  const savedVoice = sessionStorage.getItem(voiceKey);
  if ([...voiceChoice.options].some((option) => option.value === savedVoice)) voiceChoice.value = savedVoice;
} catch {
  // The current page can use the chosen voice without storage.
}
voiceChoice.addEventListener("change", () => {
  stopRead();
  const voice = voiceChoice.value;
  try { sessionStorage.setItem(voiceKey, voice); } catch { /* The selection remains active on this page. */ }
  if (room?.box?.attached) {
    void run(async () => { room.box = await api("box-voice", { token: session.token, voice }); });
  } else render();
});
field("record-clip").addEventListener("click", () => {
  if (micState === "idle") void startMic();
  else if (micState === "recording") void stopMic();
  else if (micState === "ready") void run(useMic);
});
field("discard-clip").addEventListener("click", () => {
  discardMic();
  showError();
  render();
  field("record-clip").focus();
});
window.addEventListener("pagehide", () => { discardMic(); stopRead(); });
field("assist").addEventListener("click", () => run(async () => {
  const words = source.value.trim();
  const selected = mode;
  const replyTo = room?.supports_replies ? sourceMessageId : undefined;
  const result = await api("assist", { mode: selected, text: words, context: sourceContext });
  if (selected === mode && words === source.value.trim()) {
    preview(result.draft, result.explanation, { original: selected === "clarify" ? result.source : "", replyTo });
  }
}));
field("use-original").addEventListener("click", () => preview(source.value.trim()));
for (const control of ["discard", "clear-review"]) {
  field(control).addEventListener("click", () => {
    if (busy) return;
    const boxDraftId = review?.boxId;
    if (boxDraftId && session && room?.box?.attached) {
      void run(async () => {
        room.box = await api("box-discard", { token: session.token, draft_id: boxDraftId });
        clearDraft();
        source.focus();
      });
    } else {
      clearDraft();
      source.focus();
    }
  });
}
field("read").addEventListener("click", () => {
  if (reading) {
    stopRead();
    render();
  } else if (draft.value.trim()) void startRead();
});
player.addEventListener("ended", () => { stopRead(); render(); });
field("unlink-reply").addEventListener("click", () => {
  if (!review) return;
  review.replyTo = undefined;
  review.requestId = undefined;
  render();
  field("send").focus();
});
field("send").addEventListener("click", () => run(async () => {
  review.requestId ??= Array.from(crypto.getRandomValues(new Uint8Array(16)),
    (byte) => byte.toString(16).padStart(2, "0")).join("");
  const value = await api("send", {
    token: session.token, text: draft.value, box_draft_id: review.boxId, request_id: review.requestId,
    reply_to: review.replyTo,
  });
  applyState(value);
  if (value.active) {
    clearDraft();
    source.value = "";
    sourceContext = "";
    sourceMessageId = undefined;
    source.focus();
  }
}));
field("box-scan").addEventListener("click", () => run(async () => {
  const result = await api("box-ports", { token: session.token });
  port.replaceChildren(new Option("Choose USB port", ""), ...result.ports.map(({ path, label }) =>
    new Option(`${label} · ${path.split("/").at(-1)}`, path)));
  if (!result.ports.length) showError("No USB serial port found. Try a data-capable cable.");
  else port.focus();
}));
field("box-connect").addEventListener("click", () => run(async () => {
  room.box = await api("box-connect", { token: session.token, port: port.value, voice: voiceChoice.value });
}));
field("box-disconnect").addEventListener("click", () => run(async () => {
  room.box = await api("box-disconnect", { token: session.token });
}));
field("box-review").addEventListener("click", () => {
  if (busy) return;
  const current = room?.box?.draft;
  if (current) preview(current.text, current.explanation, {
    original: current.source, recorded: current.recorded, boxId: current.id,
  });
});

async function initSymbols() {
  const { needs } = await (await fetch("/care-options.json")).json();
  const symbols = field("symbols");
  const choices = { too_loud: "Too loud", more_time: "More time", break: "Break", water: "Water", help: "Help", okay: "I'm okay" };
  for (const [key, label] of Object.entries(choices)) {
    if (!needs[key]) continue;
    const item = button(label, () => {
      if (busy) return;
      const prior = source.value.trimEnd();
      const next = `${prior}${prior ? "\n" : ""}${label}`;
      if (next.length <= source.maxLength) source.value = next;
      render();
    });
    const icon = document.createElement("img");
    icon.src = `/care-icons/${key}.png`;
    icon.alt = "";
    item.prepend(icon);
    symbols.append(item);
  }
}

for (const group of [field("symbols"), modeButtons[0].parentElement]) {
  group.addEventListener("keydown", (event) => {
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    const choices = [...group.querySelectorAll("button:not(:disabled)")];
    const index = choices.indexOf(document.activeElement);
    if (index < 0) return;
    event.preventDefault();
    const direction = event.key === "ArrowLeft" ? -1 : 1;
    choices[(index + direction + choices.length) % choices.length]?.focus();
  });
}

if (companion) {
  field("preferences").hidden = true;
  field("choice-board-link").hidden = true;
  field("home-link").href = "/companion";
  if (!session) status = companionInvite ? "Joining the conversation…" : "Ask the host for a partner link.";
}
saveSession(session);
render();
initSymbols().catch(() => showError("Symbols couldn’t load. You can still type."));
if (!companion && navigator.mediaDevices?.getUserMedia && window.AudioContext && window.AudioWorkletNode) {
  fetch("/api/health", { cache: "no-store" }).then((response) => response.json()).then((health) => {
    micAvailable = Boolean(health.model);
    render();
  }).catch(() => {});
}
if (companionInvite) {
  const invite = companionInvite;
  companionInvite = undefined;
  void run(async () => {
    try {
      const result = await api("join", { invite });
      saveSession({ token: result.token });
      applyState(result);
    } catch (error) {
      status = "Ask the host for a new partner link.";
      throw error;
    }
  });
} else {
  refresh();
}
setInterval(refresh, 450);
