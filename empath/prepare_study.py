"""Prepare a listener-study pack from locally recorded, labeled clips."""

import argparse
import base64
import json
from pathlib import Path
import sys

from evaluate import local_request, read_pcm


def require_text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} needs text.")
    return value.strip()


def read_trials(path):
    source = json.loads(path.read_text(encoding="utf-8-sig"))
    pack_id = require_text(source["pack_id"], "pack_id")
    entries = source["trials"]
    if not isinstance(entries, list) or not 3 <= len(entries) <= 90 or len(entries) % 3:
        raise ValueError("Use 3–90 trials in multiples of three to balance the conditions.")
    seen = set()
    trials = []
    for index, entry in enumerate(entries, 1):
        clip_id = require_text(entry["clip_id"], f"Trial {index} clip_id")
        if clip_id in seen:
            raise ValueError(f"Duplicate clip_id {clip_id}.")
        seen.add(clip_id)
        answers = entry["answers"]
        if not isinstance(answers, dict) or not 2 <= len(answers) <= 6:
            raise ValueError(f"{clip_id} needs 2–6 answer options.")
        options = [{"id": require_text(key, "Answer ID"), "text": require_text(text, "Answer text")}
                   for key, text in answers.items()]
        option_ids = {option["id"] for option in options}
        if len(option_ids) != len(options):
            raise ValueError(f"{clip_id} has duplicate answer IDs.")
        expected = require_text(entry["expected_answer_id"], f"{clip_id} expected answer ID")
        if expected not in option_ids:
            raise ValueError(f"{clip_id} has an unknown expected answer ID.")
        history = entry.get("history", [])
        if not isinstance(history, list) or len(history) > 3:
            raise ValueError(f"{clip_id} history must contain up to three previous turns.")
        audio = path.parent / require_text(entry["audio"], f"{clip_id} audio path")
        if not audio.is_file():
            raise ValueError(f"Missing local recording for {clip_id}.")
        trials.append({
            "clip_id": clip_id, "audio": audio,
            "question": require_text(entry["question"], f"{clip_id} question"),
            "answers": options,
            "expected_answer_id": expected,
            "history": [require_text(turn, f"{clip_id} prior turn") for turn in history],
        })
    return pack_id, trials


def prepare(manifest, port):
    pack_id, trials = read_trials(manifest)
    health, _ = local_request(port, "/api/health")
    for trial in trials:
        audio = read_pcm(trial.pop("audio"))
        body = {"pcm": base64.b64encode(audio).decode("ascii"), "history": trial["history"]}
        prediction, _ = local_request(port, "/api/analyze", json.dumps(body))
        text_cue = prediction.get("text_only")
        if not prediction.get("transcript") or not text_cue:
            raise ValueError(f"No caption or cues for {trial['clip_id']}. Check the recording and retry.")
        trial["transcript"] = prediction["transcript"]
        trial["text"] = text_cue
        trial["multimodal"] = {key: prediction.get(key) for key in
                               ("interpretation", "explanation", "clarification", "vocal_tone")}
        trial["processing_ms"] = prediction.get("processing_ms")
    return {"schema": "empath-study-pack", "schema_version": 1, "pack_id": pack_id,
            "practice": False, "model": health["model"], "trials": trials}


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog="See empath/STUDY.md for the manifest format.")
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    try:
        if args.output.exists():
            raise ValueError("Choose a new filename for the pack.")
        pack = prepare(args.manifest, args.port)
        with args.output.open("x", encoding="utf-8") as destination:
            json.dump(pack, destination, ensure_ascii=False, indent=2)
            destination.write("\n")
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Could not prepare study: {error}", file=sys.stderr)
        return 1
    print(f"Prepared {len(pack['trials'])} trials with {pack['model']} in {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
