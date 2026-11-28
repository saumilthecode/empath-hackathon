const maxCaptions = 120;
const captions = [];
let omittedCaptions = 0;

function label(value) {
  return typeof value === "string" && value.trim() ? value : null;
}

function measurement(value) {
  return Number.isFinite(value) ? value : null;
}

export function recordCaption(cue, delayMs) {
  const transcript = label(cue?.transcript);
  if (!transcript) return;

  // Select individual fields so changes to the live payload cannot expand the export.
  captions.push({
    captured_at: new Date().toISOString(),
    transcript,
    text_only_label: label(cue.text_only?.interpretation),
    multimodal_label: label(cue.interpretation),
    acoustic_features: cue.features ? {
      pitch_span_semitones: measurement(cue.features.pitch_span),
      level_dbfs: measurement(cue.features.level_dbfs),
      words_per_second: measurement(cue.features.words_per_second),
    } : null,
    caption_delay_ms: Number.isFinite(delayMs) && delayMs >= 0 ? Math.round(delayMs) : null,
  });
  if (captions.length > maxCaptions) {
    captions.shift();
    omittedCaptions++;
  }
}

export function captionCount() {
  return captions.length;
}

export function clearSession() {
  captions.length = 0;
  omittedCaptions = 0;
}

export function downloadSession() {
  if (!captions.length) return false;

  const exportedAt = new Date().toISOString();
  const report = {
    schema: "empath-session",
    schema_version: 1,
    exported_at: exportedAt,
    omitted_captions: omittedCaptions,
    evaluation_note: "Supply audio clips, reference transcripts, and human interpretation labels separately in a manifest for empath/evaluate.py.",
    captions,
  };
  const file = new Blob([`${JSON.stringify(report, null, 2)}\n`], { type: "application/json" });
  const url = URL.createObjectURL(file);
  const link = document.createElement("a");
  link.href = url;
  link.download = `empath-session-${exportedAt.replace(/[:.]/g, "-")}.json`;
  document.body.append(link);
  try {
    link.click();
  } finally {
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  return true;
}
