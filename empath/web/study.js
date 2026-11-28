const field = (id) => document.getElementById(id);
const modes = ["captions", "text", "audio"];
const file = field("pack-file");
const progress = field("study-progress");
const error = field("study-error");

let pack;
let session;
let current;
let startedAt;
let fileVersion = 0;

function hasText(value) {
  return typeof value === "string" && value.trim().length > 0;
}

function isCue(value) {
  return value && hasText(value.interpretation) && hasText(value.explanation) &&
    (value.clarification == null || hasText(value.clarification));
}

function validatePack(value) {
  if (!value || value.schema !== "empath-study-pack" || value.schema_version !== 1 ||
      !hasText(value.pack_id) || typeof value.practice !== "boolean" || !Array.isArray(value.trials) ||
      value.trials.length < 3 || value.trials.length > 90 || value.trials.length % 3) {
    throw new Error("Choose an EMpath study pack with 3–90 conversations in multiples of three.");
  }
  const clipIds = new Set();
  for (const trial of value.trials) {
    if (!trial || !hasText(trial.clip_id) || clipIds.has(trial.clip_id) ||
        !hasText(trial.transcript) || !hasText(trial.question) || !Array.isArray(trial.history) ||
        trial.history.length > 3 || !trial.history.every(hasText) || !isCue(trial.text) ||
        !isCue(trial.multimodal) || !Array.isArray(trial.answers) ||
        trial.answers.length < 2 || trial.answers.length > 6 ||
        !trial.answers.every((answer) => answer && hasText(answer.id) && hasText(answer.text)) ||
        new Set(trial.answers.map((answer) => answer.id)).size !== trial.answers.length ||
        !trial.answers.some((answer) => answer.id === trial.expected_answer_id)) {
      throw new Error("The pack has an incomplete trial, an invalid answer key, or duplicate IDs.");
    }
    clipIds.add(trial.clip_id);
  }
  return value;
}

function shuffler(seed) {
  let state = 2166136261;
  for (const character of seed) state = Math.imul(state ^ character.codePointAt(0), 16777619);
  return (items) => {
    const shuffled = [...items];
    for (let i = shuffled.length - 1; i > 0; i--) {
      state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
      const j = Math.floor(state / 4294967296 * (i + 1));
      [shuffled[i], shuffled[j]] = [shuffled[j], shuffled[i]];
    }
    return shuffled;
  };
}

function showError(message = "") {
  error.hidden = !message;
  error.textContent = message;
}

async function loadPractice() {
  const response = await fetch("/study-practice.json", { signal: AbortSignal.timeout(5000) });
  if (!response.ok) throw new Error("The practice pack could not be loaded.");
  return validatePack(await response.json());
}

file.addEventListener("change", async () => {
  const version = ++fileVersion;
  pack = null;
  showError();
  const chosen = file.files[0];
  const start = field("start-study");
  start.disabled = true;
  try {
    if (chosen?.size > 2_000_000) throw new Error("Choose a study pack under 2 MB.");
    const loaded = chosen ? validatePack(JSON.parse(await chosen.text())) : null;
    if (version !== fileVersion) return;
    pack = loaded;
    field("pack-status").textContent = pack ? `${pack.trials.length} conversations loaded.` : "A practice pack is available with example cues.";
    start.textContent = pack && !pack.practice ? "Start session" : "Start practice";
    start.disabled = false;
  } catch (failure) {
    if (version !== fileVersion) return;
    field("pack-status").textContent = "Choose another file or clear the selection to practice.";
    showError(failure.message);
  }
});

field("setup-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const start = field("start-study");
  if (start.disabled) return;
  const participant = field("participant").value.trim();
  if (!/^[a-z0-9_-]{1,48}$/i.test(participant)) {
    showError("Enter a participant code using letters, digits, hyphens, or underscores.");
    return;
  }
  start.disabled = true;
  file.disabled = true;
  showError();
  try {
    const selectedPack = pack || await loadPractice();
    const group = Number(field("group").value);
    const shuffle = shuffler(`${selectedPack.pack_id}/${participant}/${group}`);
    const trials = selectedPack.trials.map((trial, index) => ({
      ...trial, mode: modes[(index + group) % 3], answers: shuffle(trial.answers),
    }));
    session = { pack: selectedPack, participant, group, trials: shuffle(trials), results: [] };
    field("setup").hidden = true;
    showTrial();
  } catch (failure) {
    showError(failure.message);
  } finally {
    file.disabled = false;
    start.disabled = false;
  }
});

function showTrial() {
  current = session.trials[session.results.length];
  if (!current) {
    field("trial").hidden = true;
    field("complete").hidden = false;
    field("study-summary").textContent = `${session.results.length} conversations completed. Save the response file for the facilitator.`;
    field("complete-title").focus();
    return;
  }
  field("trial").hidden = false;
  field("trial-form").reset();
  progress.textContent = `${session.results.length + 1} of ${session.trials.length}`;
  const context = field("trial-context");
  context.replaceChildren(...current.history.map((turn) => {
    const paragraph = document.createElement("p");
    paragraph.textContent = turn;
    return paragraph;
  }));
  context.hidden = !current.history.length;
  field("trial-transcript").textContent = current.transcript;
  field("trial-question").textContent = current.question;

  const cue = current.mode === "text" ? current.text : current.mode === "audio" ? current.multimodal : null;
  field("trial-cue").hidden = !cue;
  field("trial-interpretation").textContent = cue?.interpretation || "";
  field("trial-explanation").textContent = cue?.explanation || "";
  const tone = field("trial-tone");
  tone.hidden = !hasText(cue?.vocal_tone);
  tone.textContent = tone.hidden ? "" : `Vocal cue: ${cue.vocal_tone}`;
  const suggestion = field("trial-suggestion");
  suggestion.hidden = !cue?.clarification;
  suggestion.textContent = cue?.clarification ? `Suggested clarification: ${cue.clarification}` : "";
  field("helpfulness-row").hidden = suggestion.hidden;

  field("trial-answers").replaceChildren(...current.answers.map((answer) => {
    const label = document.createElement("label");
    const input = document.createElement("input");
    input.type = "radio";
    input.name = "answer";
    input.value = answer.id;
    input.required = true;
    label.append(input, answer.text);
    return label;
  }));
  field("trial-title").focus();
  startedAt = performance.now();
}

field("trial-form").addEventListener("submit", (event) => {
  event.preventDefault();
  session.results.push({
    clip_id: current.clip_id,
    mode: current.mode,
    answer_id: new FormData(event.currentTarget).get("answer"),
    expected_answer_id: current.expected_answer_id,
    confidence: Number(field("confidence").value),
    clarification_helpfulness: field("helpfulness-row").hidden ? null : Number(field("helpfulness").value) || null,
    response_ms: Math.round(performance.now() - startedAt),
  });
  showTrial();
});

field("download-study").addEventListener("click", () => {
  const report = {
    schema: "empath-listener-study", schema_version: 1,
    participant_id: session.participant, pack_id: session.pack.pack_id, practice: session.pack.practice,
    group: session.group + 1, results: session.results,
  };
  const blob = new Blob([`${JSON.stringify(report, null, 2)}\n`], { type: "application/json" });
  const href = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = href;
  link.download = `empath-study-${session.participant}.json`;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(href), 1000);
});

field("new-study").addEventListener("click", () => {
  session = null;
  field("complete").hidden = true;
  field("setup").hidden = false;
  field("participant").value = "";
  field("participant").focus();
});
