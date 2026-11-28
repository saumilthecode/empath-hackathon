const columns = [
  "pair_id", "task_id", "order", "mode", "need_communicated", "need_understood",
  "accommodation", "task_resolved", "autonomy", "helpfulness",
];
const timingColumns = ["pair_id", "order", "seconds", "status"];
const identityFields = columns.slice(0, 4);
const limitSeconds = 180;
const pairPattern = /^[A-Z0-9][A-Z0-9_-]{0,23}$/;
const tasks = { classroom: "Noisy classroom", quiet: "Quiet activity" };
const conditions = { emsense: "Comparison", full: "Full EMpath" };
const records = { practice: [], participants: [] };
const byId = (id) => document.getElementById(id);
const form = byId("trial-entry");
const pairCode = byId("pair_id");
const trialList = byId("trial-list");
const title = byId("recorded-title");
const addTrial = byId("add-trial");
const downloads = byId("download-controls");
const download = byId("download-trials");
const downloadTiming = byId("download-timing");
const errorMessage = byId("trial-error");
const modeInputs = document.querySelectorAll('input[name="pilot-mode"]');
let mode = "practice";
let timer = null;
let clockInterval;
let outcomeExport = "";
let timingExport = "";

function showError(message = "") {
  errorMessage.hidden = !message;
  errorMessage.textContent = message;
}

function describe(row) {
  return `${row.pair_id} · Trial ${row.order} · ${tasks[row.task_id]} · ${conditions[row.mode]}`;
}

function pairId() {
  return pairCode.value.trim().toUpperCase();
}

function canStartTimer() {
  return !timer && pairPattern.test(pairId()) && identityFields.every((field) => byId(field).value);
}

function trialConflict(row) {
  const saved = records[mode].find((entry) => entry.pair_id === row.pair_id && (
    entry.order === row.order || entry.task_id === row.task_id || entry.mode === row.mode
  ));
  if (!saved) return false;
  showError(`Already recorded: ${describe(saved)}. Use a different task, order and condition for the same pair.`);
  return true;
}

function elapsedSeconds() {
  if (!timer) return 0;
  return timer.result ? Number(timer.result.seconds) : Math.min((performance.now() - timer.started) / 1000, limitSeconds);
}

function finishTiming(status, seconds) {
  clearInterval(clockInterval);
  timer.result = { status, seconds: seconds.toFixed(1) };
}

function renderTimer() {
  const seconds = elapsedSeconds();
  if (timer && !timer.result && seconds >= limitSeconds) finishTiming("timed_out", limitSeconds);
  const displaySeconds = Math.floor(seconds);
  const display = byId("timer-elapsed");
  const elapsed = `${Math.floor(displaySeconds / 60)}:${String(displaySeconds % 60).padStart(2, "0")}`;
  if (display.value !== elapsed) display.value = elapsed;

  const result = timer?.result;
  const status = byId("timer-status");
  let message = "No timing recorded.";
  if (result?.status === "timed_out") message = "Time limit reached without confirmation.";
  else if (result) message = `Understanding confirmed at ${result.seconds} seconds.`;
  else if (timer) message = "Timer running.";
  if (status.textContent !== message) status.textContent = message;

  byId("start-timer").disabled = !canStartTimer();
  byId("confirm-timer").disabled = !timer || Boolean(result);
  byId("reset-timer").disabled = !timer;
  for (const field of identityFields) byId(field).disabled = Boolean(timer);
  for (const input of modeInputs) input.disabled = Boolean(timer);
}

function resetTimer() {
  clearInterval(clockInterval);
  timer = null;
  renderTimer();
}

function timedParticipantRows() {
  return records.participants.filter((row) => row.timing).map(({ pair_id, order, timing }) => ({ pair_id, order, ...timing }));
}

function confirmLeave(event) {
  event.preventDefault();
  event.returnValue = true;
}

function updateDownloadReminder() {
  const outcomes = records.participants;
  const timing = timedParticipantRows();
  const pendingOutcomes = outcomes.length && csvText(columns, outcomes) !== outcomeExport;
  const pendingTiming = timing.length && csvText(timingColumns, timing) !== timingExport;
  window.removeEventListener("beforeunload", confirmLeave);
  if (pendingOutcomes || pendingTiming) window.addEventListener("beforeunload", confirmLeave);
}

function render() {
  const isPractice = mode === "practice";
  const trials = records[mode];
  const pairCount = new Set(trials.map((row) => row.pair_id)).size;
  const complete = trials.length - pairCount;
  const incomplete = pairCount - complete;
  const note = byId("mode-note");
  const modeText = isPractice
    ? "Practice trials stay separate from participant collection."
    : "For consenting adult pairs. Entries stay in this tab. Download a CSV before leaving.";
  if (note.textContent !== modeText) note.textContent = modeText;
  addTrial.textContent = isPractice ? "Add practice trial" : "Add participant trial";
  title.textContent = isPractice ? "Practice trials" : "Participant trials";
  byId("recorded-count").textContent = trials.length
    ? `Trials recorded ${trials.length}. Complete pairs ${complete}. Incomplete pairs ${incomplete}.`
    : "No trials recorded.";
  downloads.hidden = isPractice;
  download.disabled = trials.length === 0;
  downloadTiming.disabled = !trials.some((row) => row.timing);
  updateDownloadReminder();

  trialList.replaceChildren(...trials.map((row, index) => {
    const item = document.createElement("li");
    item.className = "card-actions";
    const description = document.createElement("span");
    description.textContent = describe(row);
    if (row.timing?.status === "confirmed") description.textContent += ` · Understood in ${row.timing.seconds} s`;
    else if (row.timing) description.textContent += " · Timed out";
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "secondary-button";
    remove.textContent = "Remove";
    remove.setAttribute("aria-label", `Remove ${row.pair_id}, trial ${row.order}`);
    remove.addEventListener("click", () => {
      trials.splice(index, 1);
      render();
      (trialList.children[index]?.querySelector("button") || title).focus();
    });
    item.append(description, remove);
    return item;
  }));
}

function record() {
  showError();
  renderTimer();
  if (timer && !timer.result) {
    showError("Confirm understanding or wait for the three-minute limit. Reset the timer to record without timing.");
    return;
  }
  if (!form.reportValidity()) return;
  const row = Object.fromEntries(columns.map((field) => [field, byId(field).value]));
  row.pair_id = pairId();
  if (!pairPattern.test(row.pair_id)) {
    showError("Enter an anonymous pair code such as P014.");
    pairCode.focus();
    return;
  }

  if (trialConflict(row)) return;

  records[mode].push({ ...row, timing: timer?.result || null });
  form.reset();
  resetTimer();
  render();
  pairCode.focus();
}

function csvText(header, entries) {
  const rows = entries.map((row) => header.map((field) => row[field]).join(","));
  return `${[header.join(","), ...rows].join("\r\n")}\r\n`;
}

function exportCsv(filename, header, entries) {
  if (mode !== "participants" || !entries.length) return "";
  const csv = csvText(header, entries);
  const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  return csv;
}

modeInputs.forEach((input) => {
  input.addEventListener("change", () => {
    mode = input.value;
    form.reset();
    resetTimer();
    showError();
    render();
  });
});
form.addEventListener("submit", (event) => event.preventDefault());
form.addEventListener("input", renderTimer);
byId("start-timer").addEventListener("click", () => {
  if (!canStartTimer()) return;
  showError();
  const details = Object.fromEntries(identityFields.map((field) => [field, byId(field).value]));
  details.pair_id = pairId();
  if (trialConflict(details)) return;
  timer = { started: performance.now(), result: null };
  clockInterval = setInterval(renderTimer, 250);
  renderTimer();
});
byId("confirm-timer").addEventListener("click", () => {
  if (!timer || timer.result) return;
  const seconds = elapsedSeconds();
  finishTiming(seconds >= limitSeconds ? "timed_out" : "confirmed", seconds);
  renderTimer();
});
byId("reset-timer").addEventListener("click", () => {
  showError();
  resetTimer();
});
addTrial.addEventListener("click", record);
download.addEventListener("click", () => {
  outcomeExport = exportCsv("adult-paired-results.csv", columns, records.participants);
  updateDownloadReminder();
});
downloadTiming.addEventListener("click", () => {
  timingExport = exportCsv("adult-paired-timing.csv", timingColumns, timedParticipantRows());
  updateDownloadReminder();
});
addTrial.disabled = false;
renderTimer();
render();
fetch("/api/health", { cache: "no-store" }).then((response) => response.json()).then((health) => {
  byId("bench-link").hidden = !health.model;
}).catch(() => {});
