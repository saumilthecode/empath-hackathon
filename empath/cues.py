import re

import numpy as np

from conversation import TEXT_LIMIT, UNMATCHED_CLARIFICATION, assist


SAMPLE_RATE = 16_000
POSITIVE = set("awesome best excellent excited fantastic glad good great happy love nice perfect wonderful amazing".split())
NEGATIVE = set("awful bad broke broken crashed delayed disappointed failed failure frustrating horrible missed problem ruined terrible upset wrong".split())
NEGATIONS = {"never", "no", "not", "wasn't", "isn't", "aren't", "don't", "didn't"}
AMBIGUOUS = {"fine", "maybe", "okay", "ok", "sure", "whatever"}


def words(text):
    return re.findall(r"[a-z]+(?:'[a-z]+)?", text.lower().replace("’", "'"))


def pitch_label(span):
    if span is None:
        return None
    if span < 2.5:
        return "Even pitch"
    if span >= 5:
        return "Varied pitch"
    return "Some pitch variation"


def literal_sentiment(text, *, negative_words=NEGATIVE):
    tokens = words(text)
    scores = []
    for index, token in enumerate(tokens):
        score = int(token in POSITIVE) - int(token in negative_words)
        if NEGATIONS.intersection(tokens[max(0, index - 2):index]):
            score = -score
        scores.append(score)
    if sum(scores) > 0:
        return "Positive"
    if sum(scores) < 0:
        return "Negative"
    return "Mixed" if any(scores) else "Neutral"


def estimate_pitch(frame, sample_rate):
    frame = frame - frame.mean()
    min_lag = sample_rate // 450
    max_lag = sample_rate // 75
    lags = np.arange(min_lag, max_lag + 1)
    energy = np.r_[0, np.cumsum(frame**2)]
    overlap = np.sqrt(energy[len(frame) - lags] * (energy[-1] - energy[lags]))
    if overlap.max() < 1e-7:
        return None
    correlation = np.correlate(frame, frame, mode="full")[len(frame) - 1 + lags]
    normalized = correlation / np.maximum(overlap, 1e-8)
    peaks = np.where((normalized[1:-1] >= normalized[:-2]) & (normalized[1:-1] > normalized[2:]))[0] + 1
    if not len(peaks):
        return None
    strong = peaks[normalized[peaks] >= max(0.68, normalized[peaks].max() * 0.93)]
    return sample_rate / lags[strong[0]] if len(strong) else None


def audio_features(samples, word_count, *, recorded_rms=None):
    rms = float(np.sqrt(np.mean(samples**2))) if recorded_rms is None and len(samples) else (recorded_rms or 0)
    samples = samples[:len(samples) - len(samples) % 4].reshape(-1, 4).mean(axis=1)
    frame_size, step = 160, 80
    frames = [samples[i:i + frame_size] for i in range(0, len(samples) - frame_size + 1, step)]
    levels = np.array([np.sqrt(np.mean(frame**2)) for frame in frames])
    active = levels >= max(0.004, np.percentile(levels, 85) * 0.12) if len(levels) else []
    estimates = [(index, estimate_pitch(frames[index], SAMPLE_RATE // 4)) for index in np.flatnonzero(active)]
    voiced = [(index, pitch) for index, pitch in estimates if pitch is not None]
    active_indices = np.flatnonzero(active)
    active_seconds = (active_indices[-1] - active_indices[0] + 2) / 50 if len(active_indices) else 0
    gaps = np.diff(active_indices)
    pause_ms = np.maximum(0, gaps - 2) * 20
    pitch_values = dict(pitch_span=None, f0_mean_hz=None, f0_sd_hz=None, f0_slope_hz_per_second=None)
    if len(voiced) >= 10 and len(voiced) >= len(active_indices) * 0.35:
        indices, pitches = np.asarray(voiced).T
        low, high = np.percentile(pitches, [15, 85])
        centered_time = (indices - indices.mean()) / 50
        slope = np.dot(centered_time, pitches - pitches.mean()) / np.dot(centered_time, centered_time)
        pitch_values = {"pitch_span": round(float(12 * np.log2(high / low)), 1),
                        "f0_mean_hz": round(float(pitches.mean()), 1),
                        "f0_sd_hz": round(float(pitches.std()), 1),
                        "f0_slope_hz_per_second": round(float(slope), 1)}
    return {
        **pitch_values,
        "rms_full_scale": round(rms, 6),
        "level_dbfs": round(float(20 * np.log10(max(rms, 1e-6)))),
        "words_per_second": round(float(word_count / active_seconds), 1) if active_seconds else None,
        "longest_pause_ms": int(pause_ms.max()) if len(pause_ms) else 0,
        "pauses_ms": [int(pause) for pause in pause_ms if pause >= 120],
    }


def analyze_cues(transcript, samples, history):
    tokens = words(transcript)
    sentiment = literal_sentiment(transcript)
    features = audio_features(samples, len(tokens))
    span = features["pitch_span"]
    pace = features["words_per_second"]
    negative_context = any(literal_sentiment(turn) == "Negative" for turn in history[-2:])
    context_mismatch = sentiment == "Positive" and negative_context
    short_reply = bool(set(tokens) & AMBIGUOUS) and len(tokens) <= 5
    irony_wording = bool(re.search(r"\b(?:yeah right|as if|just what we needed)\b", " ".join(tokens)))
    clarification = "Could you say a little more about what you mean?"

    text_only = {"interpretation": "No clear mismatch", "explanation": "The wording and recent turns give no clear reason to flag this."}
    if negative_context and irony_wording:
        text_only = {"interpretation": "Possible sarcasm", "explanation": "The wording can be ironic, and a recent turn mentioned a problem."}
    elif context_mismatch:
        text_only = {"interpretation": "Possible ambiguity", "explanation": "Positive wording followed a recent turn that mentioned a problem."}
    elif short_reply:
        text_only = {"interpretation": "Possible ambiguity", "explanation": "This short reply leaves details open."}

    tone = pitch_label(span) or "Pitch unclear"

    interpretation = text_only["interpretation"]
    explanation = text_only["explanation"]
    suggestion = clarification if text_only["interpretation"] != "No clear mismatch" else None
    text_only["clarification"] = suggestion
    if context_mismatch and span is not None and span < 2.5:
        interpretation = "Possible sarcasm"
        explanation = "The wording was positive, the previous exchange mentioned a problem, and this delivery had little pitch variation."
        suggestion = "Are you happy with how that went, or did something go wrong?"
    elif sentiment == "Positive" and span is not None and span >= 5 and not context_mismatch:
        interpretation = "Possible enthusiasm"
        explanation = "The positive wording came with a relatively wide pitch range."
    elif sentiment == "Positive" and span is not None and span < 2.5 and pace is not None and pace < 2.5:
        interpretation = "Delivery unclear"
        explanation = "The wording was positive and the delivery was slow with little pitch variation."
        suggestion = clarification
    elif span is None and suggestion is None:
        interpretation = "Delivery unclear"
        explanation = "There was too little consistent pitch to characterize the delivery."

    # Reuse the wording review when it recognizes a specific request or uncertainty.
    try:
        wording = assist("clarify", transcript[:TEXT_LIMIT], history[-1][:TEXT_LIMIT] if history else "")
    except ValueError:
        wording = None
    if wording and wording["explanation"] != UNMATCHED_CLARIFICATION:
        suggestion = wording["draft"] or None
        interpretation = "Possible ambiguity" if suggestion else "No clear mismatch"
        explanation = wording["explanation"]
        text_only = {"interpretation": interpretation, "explanation": explanation, "clarification": suggestion}

    return {
        "literal_sentiment": sentiment,
        "vocal_tone": tone,
        "interpretation": interpretation,
        "explanation": explanation,
        "clarification": suggestion,
        "features": features,
        "text_only": text_only,
    }
