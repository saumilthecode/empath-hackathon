const field = (id) => document.getElementById(id);
const child = document.body.dataset.careRole === "child";
const profileKey = "empath-communication-preference-1";
const caregiverKey = "empath-caregiver-link";
const viewToken = child ? null : caregiverToken();
const synth = window.speechSynthesis;
const refreshInterval = 400;
let options;
let connection;
let state;
let selected;
let shownMessage;
let preference = "";
let manualCheckin = false;
let reachable = true;
let pulseAvailable = false;
let editedContext = false;
let utterance;
let busy = false;
let generation = 0;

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

function observationText(kind) {
  return kind === "rehearsal" ? "The child shared a change in the synthetic rehearsal pulse." :
    "The child shared that EMband noticed a pulse change.";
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

function hasPulseObservation() {
  return state?.pulse_notice === "pulse" || state?.pulse_notice === "rehearsal";
}

function sameAsShared(text, message) {
  if (!message || !selected || message.need !== selected || message.text !== text) return false;
  const included = field("include-preference").checked ? preference : null;
  const includeObservation = hasPulseObservation() ? field("include-observation").checked : Boolean(message.observation);
  return included === message.preference && includeObservation === Boolean(message.observation);
}

function localVoice() {
  return synth?.getVoices().find((voice) => voice.localService && /^en(?:-|_|$)/i.test(voice.lang));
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
    write("hear-draft", "Hear my draft");
  };
  spoken.addEventListener("end", done, { once: true });
  spoken.addEventListener("error", done, { once: true });
  utterance = spoken;
  write("hear-draft", "Stop reading");
  synth.speak(spoken);
}

function renderChild() {
  const pulseCheckin = Boolean(state?.pulse_notice);
  const observationAvailable = hasPulseObservation();
  const activePrompt = manualCheckin || pulseCheckin;
  field("checkin").hidden = !activePrompt;
  field("request-checkin").dataset.invited = String(activePrompt);
  write("request-checkin", activePrompt ? "Open check-in" : "Request a check-in");
  const invitation = {
    button: "You pressed the EMband button. Would you like to share what would help?",
    pulse: "Your pulse changed. Would you like to share anything?",
    rehearsal: "The rehearsal pulse changed. Would you like to share anything?",
  };
  const prompt = invitation[state?.pulse_notice] || "Would you like to share what would help?";
  write("checkin-text", prompt);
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
  const input = draftText();
  field("selection").dataset.empty = String(!input);
  write("selection", input || "Choose a message from the board.");
  field("hear-draft").hidden = !input || !localVoice() || !window.SpeechSynthesisUtterance;
  field("clear-draft").hidden = !selected;
  field("clear-draft").disabled = busy;
  write("activity", state?.context && state.context !== "unknown" ? `Activity: ${options.contexts[state.context].label}` : "No activity shared");

  const current = state?.message;
  const unchanged = sameAsShared(input, current);
  const share = field("share");
  share.disabled = busy || !connection || !reachable || !selected || unchanged;
  write("share", unchanged ? "Message shared" : current ? "Share revised message" : "Share my message");
  write("share-hint", !connection ? "Set up the caregiver view to share." : !reachable ?
    "Reconnecting. You can keep working on your draft." : unchanged ? "Your caregiver can see the message in What I shared." :
    "Your caregiver only sees what you choose to share.");

  field("start").hidden = Boolean(connection);
  field("open-caregiver").hidden = !connection;
  field("end").hidden = !connection;
  field("hide").disabled = busy || !reachable;
  field("pulse-toggle").hidden = !connection || !pulseAvailable;
  field("pulse-toggle").disabled = busy || !reachable;
  write("pulse-toggle", state?.pulse_enabled ? "Turn off pulse check-ins" : "Enable pulse check-ins");
  for (const id of ["start", "end"]) field(id).disabled = busy;
  if (connection) field("open-caregiver").href = `/caregiver#${connection.viewer}`;
  else field("open-caregiver").removeAttribute("href");
  write("connection-status", connection && !reachable ? "Caregiver connection interrupted." :
    connection ? "Caregiver link is ready on this Mac." : "");

  field("published").hidden = !current;
  write("shared-message", current?.text || "");
  field("shared-preference").hidden = !current?.preference;
  write("shared-preference", current?.preference ? preferenceText(current.preference) : "");
  field("shared-observation").hidden = !current?.observation;
  write("shared-observation", current?.observation ? observationText(current.observation) : "");
  field("caregiver-reply").hidden = !state?.response;
  write("reply", state?.response?.text ? `Your caregiver says: ${responseText()}` :
    state?.response ? `Your caregiver chose: ${responseText()}.` : "");
  write("feedback-result", state?.feedback ? `You shared: ${options.feedback[state.feedback]}.` : "");
  for (const button of field("feedback-options").children) {
    button.disabled = busy || !reachable;
    button.setAttribute("aria-pressed", String(button.dataset.feedback === state?.feedback));
  }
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
  write("observation", current?.observation ? observationText(current.observation) : "");
  field("waiting").hidden = Boolean(current);
  field("confirmed").hidden = !current;
  write("response-result", state?.response ? `You sent: ${responseText()}` : "");
  field("child-feedback").hidden = !state?.feedback;
  write("child-feedback", state?.feedback ? `Child said: ${options.feedback[state.feedback]}.` : "");
  if (!state?.active) {
    if (focusedInSession) field("connection-status").focus();
    return;
  }
  if (messageChanged && focusedResponse) field("confirmed-title").focus();

  const context = options.contexts[state.context];
  const select = field("context");
  if (!editedContext) select.value = state.context;
  write("connection-status", "Caregiver view connected");
  write("activity", `Shared activity: ${context.label}`);
  write("checkin-suggestion", context.prompt);
  field("save-context").disabled = busy || select.value === state.context;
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
    const identity = child ? (connection ? { owner: connection.owner } : {}) : { viewer: viewToken };
    const result = await api(action, { ...identity, ...data });
    if (action === "start") {
      connection = result;
      reachable = true;
    } else {
      state = result;
      if (child && !state.active) connection = null;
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
}

async function refreshChild() {
  if (!connection) return;
  const current = generation;
  try {
    const result = await api("status", { owner: connection.owner });
    if (generation !== current || busy) return;
    reachable = true;
    state = result;
    if (!state.active) connection = null;
  } catch {
    if (generation !== current || busy) return;
    reachable = false;
    if (state?.pulse_notice) state = { ...state, pulse_notice: null };
  }
  renderChild();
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
    } catch {
      error("This browser could not save your preference.");
    }
  });
  field("request-checkin").addEventListener("click", () => {
    if (!state?.pulse_notice && !manualCheckin) {
      manualCheckin = true;
      renderChild();
      field("choices-title").focus({ preventScroll: true });
    } else {
      field("checkin-text").focus();
    }
  });
  field("dismiss-checkin").addEventListener("click", () => {
    manualCheckin = false;
    renderChild();
    field("request-checkin").focus();
    if (state?.pulse_notice) mutation("dismiss-pulse");
  });
  field("custom-message").addEventListener("input", () => {
    stopSpeaking();
    renderChild();
  });
  for (const id of ["include-observation", "include-preference"]) field(id).addEventListener("change", renderChild);
  field("hear-draft").addEventListener("click", speakDraft);
  field("clear-draft").addEventListener("click", () => {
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
  field("start").addEventListener("click", () => mutation("start"));
  field("pulse-toggle").addEventListener("click", () => mutation("pulse", { enabled: !state?.pulse_enabled }));
  field("share").addEventListener("click", () => {
    if (!selected || sameAsShared(draftText(), state?.message)) return;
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
    stopSpeaking();
    if (connection) fetch("/api/care/close", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ owner: connection.owner }), keepalive: true,
    }).catch(() => {});
  });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) stopSpeaking();
  });
  renderChild();
}

function initCaregiver() {
  if (!/^[0-9a-f]{48}$/.test(viewToken)) {
    write("connection-status", "Open the link from the child’s communication screen.");
    return false;
  }
  for (const [key, choice] of Object.entries(options.contexts)) field("context").add(new Option(choice.label, key));
  field("context").addEventListener("change", () => {
    editedContext = true;
    renderCaregiver();
  });
  field("save-context").addEventListener("click", () => mutation("context", { context: field("context").value }));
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
          field("bench-link").hidden = !pulseAvailable;
          renderChild();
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
