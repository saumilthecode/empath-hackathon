const field = (id) => document.getElementById(id);
const starterPhrases = [
  "I need more time to process what you said.",
  "My tone may sound flat, but I'm genuinely interested.",
  "I'm having difficulty finding the words.",
  "I need a short break.",
  "I'm feeling overwhelmed and need a break.",
  "Could you speak more slowly?",
  "Could you explain that more directly?",
];
const storageKey = "empath-my-phrases-1";
const draft = field("draft");
const guidance = field("guidance");
const status = field("partner-status");
const error = field("express-error");
let phrases = loadPhrases();
let connection;
let message;
let reply;
let busy = false;
let version = 0;

function loadPhrases() {
  try {
    const value = JSON.parse(localStorage.getItem(storageKey));
    return Array.isArray(value) ? value.filter((text) => typeof text === "string" && text.trim() && text.length <= 280).slice(0, 8) : [];
  } catch {
    return [];
  }
}

function showError(text = "") {
  error.textContent = text;
  error.hidden = !text;
}

function usePhrase(text) {
  draft.value = text;
  draft.focus();
  render();
}

function phraseButton(text) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "secondary-button phrase-button";
  button.textContent = text;
  button.addEventListener("click", () => usePhrase(text));
  return button;
}

function savePhrases(next) {
  try {
    localStorage.setItem(storageKey, JSON.stringify(next));
    phrases = next;
    renderPhrases();
    render();
    showError();
  } catch {
    showError("This browser could not save the phrase locally.");
  }
}

function renderPhrases() {
  const list = field("phrase-list");
  list.replaceChildren();
  if (!phrases.length) {
    const empty = document.createElement("p");
    empty.textContent = "No saved phrases.";
    list.append(empty);
  }
  for (const [index, text] of phrases.entries()) {
    const row = document.createElement("div");
    row.className = "card-actions";
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "quiet";
    remove.textContent = "Remove";
    remove.setAttribute("aria-label", `Remove saved phrase ${index + 1}`);
    remove.addEventListener("click", () => {
      savePhrases(phrases.filter((_, position) => position !== index));
      field("saved-phrases").querySelector("summary").focus();
    });
    row.append(phraseButton(text), remove);
    list.append(row);
  }
}

function render() {
  const text = draft.value.trim();
  field("share-message").disabled = busy || !connection || !text;
  field("save-phrase").disabled = !text || phrases.includes(text) || phrases.length >= 8;
  field("start-partner").hidden = Boolean(connection);
  field("start-partner").disabled = busy;
  field("partner-link").hidden = !connection;
  field("end-partner").hidden = !connection;
  field("end-partner").disabled = busy;
  field("clear-message").hidden = !message;
  field("clear-message").disabled = busy;
  field("shared-message").hidden = !message;
  field("shared-message").textContent = message?.guidance ? `${message.text}\n\nWhat would help: ${message.guidance}` : message?.text || "";
  const response = field("partner-response");
  const replyText = reply === "understood" ? "Your partner confirmed they understood." :
    reply === "clarify" ? "Your partner asked for clarification." : "";
  if (response.textContent !== replyText) response.textContent = replyText;
  response.hidden = !replyText;
  if (connection) {
    field("partner-link").href = `/partner#${connection.viewer}`;
  } else {
    field("partner-link").removeAttribute("href");
  }
  const textStatus = message ? "Your message is visible in the partner view." : connection ?
    "Partner view is ready. It will wait for a message." : "Set up a view on this Mac to show your message.";
  if (status.textContent !== textStatus) status.textContent = textStatus;
}

async function request(action, body) {
  const response = await fetch(`/api/express/${action}`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body), signal: AbortSignal.timeout(5000),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}

function updateConnection(data) {
  message = data.message;
  reply = data.response;
  if (!data.active) connection = undefined;
}

async function partnerAction(action, text) {
  if (busy) return;
  version++;
  busy = true;
  showError();
  render();
  try {
    const body = connection ? { owner: connection.owner } : {};
    if (action === "share") {
      body.text = text;
      body.guidance = guidance.value.trim();
    }
    const data = await request(action, body);
    if (action === "start") {
      connection = data;
    } else {
      updateConnection(data);
      if (!data.active && action !== "close") showError("The partner view expired. Set up a new view to share again.");
    }
  } catch (failure) {
    showError(failure.message || "Could not update the partner view.");
  } finally {
    busy = false;
    render();
  }
  if (document.activeElement === document.body) {
    if (action === "start" && connection) field("partner-link").focus();
    if (action === "share" && connection) field("share-message").focus();
    if (action === "clear" && !message) draft.focus();
    if (action === "close" && !connection) field("start-partner").focus();
  }
}

async function readResponse() {
  if (connection && !busy) {
    const before = version;
    try {
      const data = await request("status", { owner: connection.owner });
      if (before === version) {
        updateConnection(data);
        if (!data.active) showError("The partner view expired. Set up a new view to share again.");
        render();
      }
    } catch {
      // An explicit action will surface connection errors. The next poll can recover.
    }
  }
  setTimeout(readResponse, 1000);
}

draft.addEventListener("input", render);
field("suggestions").replaceChildren(...starterPhrases.map(phraseButton));
field("save-phrase").addEventListener("click", () => savePhrases([...phrases, draft.value.trim()]));
field("start-partner").addEventListener("click", () => partnerAction("start"));
field("clear-message").addEventListener("click", () => partnerAction("clear"));
field("end-partner").addEventListener("click", () => partnerAction("close"));
field("express-form").addEventListener("submit", (event) => event.preventDefault());
field("share-message").addEventListener("click", () => {
  if (connection && draft.value.trim()) partnerAction("share", draft.value.trim());
});

const checkin = location.hash.slice(1);
const checkinMessages = new Map([
  ["baseline", "Your pulse changed from its baseline. Would you like help communicating something?"],
  ["manual", "What would help right now?"],
  ["rehearsal", "The synthetic pulse changed from its baseline. Practice asking for what would help."],
]);
if (checkinMessages.has(checkin)) {
  field("private-checkin").hidden = false;
  field("private-checkin-text").textContent = checkinMessages.get(checkin);
  field("no-assistance").addEventListener("click", () => {
    field("private-checkin").hidden = true;
    history.replaceState(null, "", "/express");
    draft.focus();
    fetch("/api/pulse/dismiss", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }).catch(() => {});
  });
}
window.addEventListener("pagehide", () => {
  if (connection) fetch("/api/express/close", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ owner: connection.owner }), keepalive: true,
  }).catch(() => {});
});

renderPhrases();
render();
readResponse();
