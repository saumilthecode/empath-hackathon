"""Evaluate labeled speech clips against a running local EMpath server."""

import argparse
import base64
import http.client
import json
import math
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import time
import unicodedata

from cues import SAMPLE_RATE


MAX_CLIP_SECONDS = 9
SARCASM = "possible sarcasm"


def read_manifest(path):
    content = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() in {".jsonl", ".ndjson"}:
        entries = [json.loads(line) for line in content.splitlines() if line.strip()]
    else:
        entries = json.loads(content)
    if not isinstance(entries, list) or not entries:
        raise ValueError("Supply a nonempty JSON array or JSONL file of clip objects.")
    for index, entry in enumerate(entries, 1):
        if not isinstance(entry, dict) or not all(
            isinstance(entry.get(key), str) for key in ("audio", "reference", "expected_interpretation")
        ):
            raise ValueError(f"Clip {index} needs audio, reference, and expected_interpretation strings.")
        if not entry["audio"].strip() or not entry["expected_interpretation"].strip():
            raise ValueError(f"Clip {index} needs an audio path and a nonempty interpretation label.")
        history = entry.setdefault("history", [])
        if not isinstance(history, list) or len(history) > 3 or any(not isinstance(turn, str) for turn in history):
            raise ValueError(f"Clip {index} history must contain up to three prior captions, oldest first.")
        if not (path.parent / entry["audio"]).is_file():
            raise ValueError(f"Clip {index} audio file does not exist: {entry['audio']}")
    return entries


def read_pcm(path):
    result = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe", "-i", str(path),
         "-map", "0:a:0", "-t", str(MAX_CLIP_SECONDS + 0.01), "-ac", "1", "-ar", str(SAMPLE_RATE),
         "-f", "s16le", "pipe:1"],
        capture_output=True, timeout=30,
    )
    if result.returncode or not result.stdout:
        raise ValueError(f"Could not decode audio in {path.name}: {result.stderr.decode(errors='replace').strip()}")
    if len(result.stdout) > MAX_CLIP_SECONDS * SAMPLE_RATE * 2:
        raise ValueError(f"{path.name} exceeds {MAX_CLIP_SECONDS} seconds. Trim it to one utterance.")
    return result.stdout


def local_request(port, path, body=None):
    # A literal loopback address prevents proxy use and external redirects.
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    started = time.perf_counter()
    try:
        if body is None:
            connection.request("GET", path)
        else:
            connection.request("POST", path, body, {"Content-Type": "application/json"})
        response = connection.getresponse()
        data = response.read()
        elapsed = (time.perf_counter() - started) * 1000
        if response.status != 200:
            detail = json.loads(data).get("error", "") if response.headers.get_content_type() == "application/json" else ""
            raise ValueError(f"EMpath returned HTTP {response.status} for {path}. {detail}".strip())
        payload = json.loads(data)
        if not isinstance(payload, dict):
            raise ValueError(f"Unexpected EMpath response at {path}.")
        return payload, round(elapsed, 1)
    finally:
        connection.close()


def transcript_words(text):
    normalized = unicodedata.normalize("NFKC", text).casefold().replace("’", "'")
    return re.findall(r"[^\W_]+(?:'[^\W_]+)*", normalized)


def word_edits(reference, hypothesis):
    previous = list(range(len(hypothesis) + 1))
    for row, expected in enumerate(reference, 1):
        current = [row]
        for column, observed in enumerate(hypothesis, 1):
            current.append(min(current[-1] + 1, previous[column] + 1, previous[column - 1] + (expected != observed)))
        previous = current
    return previous[-1]


def normalized_label(label):
    return " ".join(label.casefold().split()) if isinstance(label, str) else ""


def fraction(numerator, denominator):
    return round(numerator / denominator, 4) if denominator else None


def cue_metrics(rows, mode):
    expected = [normalized_label(row["expected_interpretation"]) for row in rows]
    predicted = [normalized_label(row[mode]) for row in rows]
    true_sarcasm = expected.count(SARCASM)
    predicted_sarcasm = predicted.count(SARCASM)
    matched_sarcasm = sum(a == b == SARCASM for a, b in zip(expected, predicted))
    return {
        "accuracy": fraction(sum(a == b for a, b in zip(expected, predicted)), len(rows)),
        "missing_predictions": predicted.count(""),
        "sarcasm": {
            "reference_count": true_sarcasm,
            "predicted_count": predicted_sarcasm,
            "precision": fraction(matched_sarcasm, predicted_sarcasm),
            "recall": fraction(matched_sarcasm, true_sarcasm),
        },
    }


def latency_metrics(values):
    values = sorted(value for value in values if value is not None)
    if not values:
        return {"count": 0, "median_ms": None, "p95_ms": None}
    return {"count": len(values), "median_ms": round(statistics.median(values), 1),
            "p95_ms": values[math.ceil(0.95 * len(values)) - 1]}


def evaluate(manifest, port, include_details):
    entries = read_manifest(manifest)
    health, _ = local_request(port, "/api/health")
    rows = []
    for entry in entries:
        pcm = read_pcm(manifest.parent / entry["audio"])
        body = json.dumps({"pcm": base64.b64encode(pcm).decode("ascii"), "history": entry["history"]})
        result, elapsed = local_request(port, "/api/analyze", body)
        transcript = result.get("transcript")
        if not isinstance(transcript, str):
            raise ValueError(f"EMpath did not return a transcript for {entry['audio']}.")
        reference = transcript_words(entry["reference"])
        rows.append({
            "audio": entry["audio"],
            "reference": entry["reference"],
            "transcript": transcript,
            "reference_words": len(reference),
            "word_edits": word_edits(reference, transcript_words(transcript)),
            "expected_interpretation": entry["expected_interpretation"],
            "text_only": (result.get("text_only") or {}).get("interpretation"),
            "multimodal": result.get("interpretation"),
            "processing_ms": result.get("processing_ms"),
            "http_round_trip_ms": elapsed,
        })
    reference_words = sum(row["reference_words"] for row in rows)
    edits = sum(row["word_edits"] for row in rows)
    report = {
        "model": health.get("model"),
        "clips": len(rows),
        "transcription": {"reference_words": reference_words, "word_edits": edits,
                          "word_error_rate": fraction(edits, reference_words)},
        "text_only": cue_metrics(rows, "text_only"),
        "multimodal": cue_metrics(rows, "multimodal"),
        "latency": {name: latency_metrics(row[field] for row in rows)
                    for name, field in (("server_processing", "processing_ms"), ("http_round_trip", "http_round_trip_ms"))},
    }
    if include_details:
        report["details"] = rows
    return report


def main():
    parser = argparse.ArgumentParser(
        description="Compare the local EMpath caption and cue modes on labeled speech clips.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Start empath/server.py first. Supply a JSON array or one clip object per line in a .jsonl file:
  {"audio":"clips/great.wav","reference":"That's great.","expected_interpretation":"Possible ambiguity",
   "history":["The demo crashed."]}

Audio paths are relative to the manifest. FFmpeg decodes clips up to 9 seconds.
Use the app's exact cue labels. Both modes share one transcript and the supplied history.
Word error rate ignores case and surrounding punctuation. Written numbers count as words.
Rates are fractions. Null marks metrics with no denominator.
HTTP timing excludes microphone capture, phrase detection, and browser rendering.""",
    )
    parser.add_argument("manifest", type=Path, help="JSON array or JSONL manifest of labeled clips")
    parser.add_argument("--port", type=int, default=8765, help="local EMpath port (default: 8765)")
    parser.add_argument("--details", action="store_true", help="include per-clip transcripts, labels, and timings")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    if not shutil.which("ffmpeg"):
        parser.exit(1, "Evaluation failed: FFmpeg must be on PATH.\n")
    try:
        report = evaluate(args.manifest.resolve(), args.port, args.details)
    except (OSError, ValueError, http.client.HTTPException, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"Evaluation failed: {error}\n")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
