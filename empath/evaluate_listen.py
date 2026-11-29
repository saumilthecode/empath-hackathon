"""Run the same captured Listen turn with four combinations of evidence."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from subprocess import check_output, run
from tempfile import TemporaryDirectory
from threading import Lock
import wave

from conversation import assist, clear_reply, is_ambiguous_short_reply
from cues import words
from server import SAMPLE_RATE, load_caption_model, transcribe_box
from talk_box import ACOUSTIC_ENHANCED, CONTEXT_FIRST, describe_delivery, listen_review, listen_semantic_features


CASES = Path(__file__).with_name("listen-ablation-cases.json")
CONDITIONS = (
    ("transcript_only", False, False),
    ("transcript_context", True, False),
    ("transcript_acoustics", False, True),
    ("transcript_context_acoustics", True, True),
)


def flatten_pitch(pcm):
    import numpy as np
    from parselmouth import Sound
    from parselmouth.praat import call

    sound = Sound(np.frombuffer(pcm, dtype="<i2") / 32768, sampling_frequency=SAMPLE_RATE)
    pitch = sound.to_pitch(pitch_floor=75, pitch_ceiling=450).selected_array["frequency"]
    voiced = pitch[pitch > 0]
    if not voiced.size:
        raise ValueError("The synthesized clip had no voiced samples to flatten.")
    target = float(np.mean(voiced))
    manipulation = call(sound, "To Manipulation", 0.01, 75, 450)
    tier = call(manipulation, "Extract pitch tier")
    call(tier, "Remove points between", 0, sound.duration)
    call(tier, "Add point", sound.duration / 2, target)
    call([tier, manipulation], "Replace pitch tier")
    samples = call(manipulation, "Get resynthesis (overlap-add)").values[0]
    return np.rint(samples * 32768).clip(-32768, 32767).astype("<i2").tobytes()


def capture(model, lock, clip, source, rate, flattened, *, pitch_method):
    with TemporaryDirectory() as folder:
        aiff = Path(folder) / "synthetic.aiff"
        run(["say", "-v", "Samantha", "-r", str(rate), "-o", aiff, source], check=True)
        pcm = check_output(["ffmpeg", "-v", "error", "-i", aiff, "-ac", "1", "-ar", str(SAMPLE_RATE),
                            "-f", "s16le", "-"])
    if flattened:
        pcm = flatten_pitch(pcm)
    with wave.open(str(clip), "wb") as recording:
        recording.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        recording.writeframes(pcm)
    transcript, signal = transcribe_box(model, lock, pcm, analyze_delivery=True, pitch_method=pitch_method)
    return {"transcript": transcript, "script_words_match": words(transcript) == words(source),
            "audio": str(clip), "pcm_sha256": sha256(pcm).hexdigest(), "synthetic_rate_wpm": rate,
            "pitch_flattened": flattened, "signal": signal}


def local_results(transcript, prior, features):
    outputs = {}
    for name, include_prior, include_audio in CONDITIONS:
        mode = ACOUSTIC_ENHANCED if include_audio else CONTEXT_FIRST
        evidence = {"transcript": transcript, "prior_transcript": prior if include_prior else "",
                    "features": listen_semantic_features(features, mode)}
        summary = question = None
        if transcript:
            wording = assist("clarify", transcript, evidence["prior_transcript"])
            summary, question = listen_review(wording, evidence["features"], evidence["prior_transcript"])
        outputs[name] = {"evidence": evidence, "listen_inference": mode,
                         "source": "Local review" if transcript else "ASR empty",
                         "summary": summary, "question": question or None,
                         "delivery_description": describe_delivery(features) if features else None}
    return outputs


def local_run(model_path, output, *, pitch_method):
    fixture = CASES.read_bytes()
    spec = json.loads(fixture)
    model = load_caption_model(str(model_path.resolve(strict=True)))
    clips = output.parent / "clips"
    clips.mkdir(parents=True, exist_ok=True)
    lock = Lock()
    recordings = {}

    def recorded(name, words, rate, flattened=False):
        key = (words, rate, flattened)
        if key not in recordings:
            recordings[key] = capture(model, lock, clips / f"{name}.wav", words, rate, flattened,
                                      pitch_method=pitch_method)
        return recordings[key]

    rows = []
    for case in spec["cases"]:
        speech = recorded(case["id"], case["words"], case["rate"], case.get("flatten_pitch", False))
        prior = recorded(case["id"] + "_prior", case["prior_words"], 165)
        outputs = local_results(speech["transcript"], prior["transcript"], speech["signal"].get("delivery", {}))
        rows.append({"case": case, "speech": speech, "prior": prior, "conditions": outputs})
    return {"schema": "empath-listen-ablation-v1", "fixture_sha256": sha256(fixture).hexdigest(),
            "stimulus": spec["stimulus"], "engine": "Local Whisper and EMpath rules",
            "model_path": str(model_path), "pitch_method": pitch_method, "provider": "Disabled",
            "scoring": spec["scoring"], "rows": rows}


def hosted_run(path):
    from listen_feedback import ListenSettings, request_feedback

    report = json.loads(path.read_text())
    if (report.get("schema") != "empath-listen-ablation-v1" or report.get("provider") != "Disabled" or
            report.get("fixture_sha256") != sha256(CASES.read_bytes()).hexdigest()):
        raise ValueError("Use a local report generated with the current scripted fixture.")
    settings = ListenSettings.from_environment()
    if not settings.enabled:
        raise ValueError("Opt in with EMPATH_LLM_ENABLED=1 and configure the server's authorized provider key.")
    for row in report["rows"]:
        for condition in row["conditions"].values():
            evidence = condition["evidence"]
            transcript = evidence["transcript"]
            if not transcript or clear_reply(transcript) or is_ambiguous_short_reply(transcript):
                condition["hosted"] = {"source": "Skipped: ASR empty" if not transcript else "Skipped: local reply rule"}
                continue
            prior = evidence["prior_transcript"]
            answer = request_feedback(settings, transcript=transcript, features=evidence["features"],
                                      history=(prior,) if prior else (), reply="", activity=None, preference="")
            condition["hosted"] = ({"source": "Accepted hosted suggestion", "summary": answer.feedback,
                                    "question": answer.question or None, "tone": answer.tone}
                                   if answer else {"source": "No accepted hosted suggestion; local fallback",
                                                   "summary": condition["summary"], "question": condition["question"]})
    return {**report, "provider": "Opt-in hosted replay of the frozen local evidence", "provider_model": settings.model}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--model", type=Path, help="Local Whisper model file for offline processing.")
    source.add_argument("--hosted-from", type=Path, help="Opt in to send the existing scripted evidence to the configured provider.")
    parser.add_argument("--pitch-method", choices=("legacy", "praat"), default="legacy",
                        help="Pitch estimator for local recording analysis.")
    parser.add_argument("--out", type=Path, required=True, help="Destination for the complete JSON report.")
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    report = local_run(args.model, args.out, pitch_method=args.pitch_method) if args.model else hosted_run(args.hosted_from)
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    print(f"Wrote {len(report['rows'])} cases and {len(CONDITIONS)} conditions to {args.out}")


if __name__ == "__main__":
    main()
