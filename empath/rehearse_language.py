"""Fixed synthetic holdout for the local wording engine and repair loop.

Run python3 empath/rehearse_language.py for the fixed wording checks. Add
--listen-audio with a local Whisper model file to compare scripted recordings.
"""

from conversation import TEXT_LIMIT, assist, clear_reply
from talk_sessions import TalkSessions


REPAIRS = (
    ("timing", "Could you show me the revised sketch in a bit?", "", "in a bit", "What time",
     "Should I bring it at 2:10?", "Yes, please bring it at 2:10."),
    ("reference", "Bring me the other one.", "", "refers", "show me",
     "Do you mean the small blue marker?", "The small green marker."),
    ("specific change", "Could you tighten it up?", "", "first step", "specific change",
     "Which part would you like shortened?", "Shorten the last paragraph."),
    ("idiom", "I think we’re on the same page.", "", "understanding", "agreed",
     "Can I check whether we both agreed to start at 3?", "Yes, we agreed to start at 3."),
    ("choice", "Okay.", "Do you want to practice in the hall?", "offer", "skip it",
     "Do you want to skip the hall and stay here?", "Yes, let’s stay here."),
)
READ_ONLY = (
    ("decline", "No thanks, I’d like to stay where I am.", "opened with"),
    ("boundary", "Don’t open my notebook.", "stop or be avoided"),
    ("literal request", "Could you write your initials here?", "action"),
    ("literal offer", "Should we try the quiet room?", "asking"),
    ("specific time", "I’ll come by later, at 16:25.", "original words"),
    ("quoted phrase", "The sign says “take a rain check”.", "original words"),
    ("multilingual fallback", "  Tu peux vérifier maintenant ?  ", "original words"),
)
EXPRESS = (
    ("mixed fragments", "More time\nToo bright.\nNeed 2.75 meters of tape", "",
     "I need more time. It's too bright. I need 2.75 meters of tape."),
    ("unexpanded boundary", "No music. Want to finish.", "", "No music. Want to finish."),
    ("author wording", "Break\nQuieter place", "Can I work in the smaller room for five minutes?",
     "Can I work in the smaller room for five minutes?"),
    ("multilingual exact text", "zu leise bitte\nもう少しだけ", "", "zu leise bitte\nもう少しだけ"),
)
EXPLORATORY = (
    "Could we have this in good shape by EOD?",
    "Give me five and then we can go.",
    "We’ll cross that bridge when we get to it.",
)


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def wording(mode, source, context=""):
    result = assist(mode, source, context)
    require(result["source"] == source, "source changed")
    require(len(result["draft"]) <= TEXT_LIMIT, "draft too long to share")
    return result


def rehearsal(source, context, explanation, cue, edit, reply):
    rooms = TalkSessions()
    room = rooms.start()
    speaker, listener = room["token"], room["partner"]
    if context:
        rooms.action(listener, "send", text=context)
    rooms.action(speaker, "send", text=source)
    before = rooms.action(speaker, "status")
    result = wording("clarify", source, context)
    require(explanation in result["explanation"].casefold(), "explanation misses the wording cue")
    draft = result["draft"]
    require(cue.casefold() in draft.casefold() and draft.count("?") == 1,
            "draft misses the check or asks more than one question")
    require(rooms.action(speaker, "status") == before, "preview changed the shared thread")
    rooms.action(listener, "send", text=edit)
    shared = rooms.action(speaker, "status")["messages"][-1]
    require(shared["text"] == edit and not shared["mine"], "explicit share lost the author’s edit")
    rooms.action(speaker, "send", text=reply)
    received = rooms.action(listener, "status")["messages"][-1]
    require(received["text"] == reply and not received["confirmed"], "reply wasn’t received verbatim")
    rooms.action(listener, "confirm", message_id=received["id"])
    require(rooms.action(speaker, "status")["messages"][-1]["confirmed"], "acknowledgement wasn’t shared")


def read_only(source, explanation):
    result = wording("clarify", source)
    require(result["draft"] == "", "read-only wording exposed a draft")
    require(explanation in result["explanation"].casefold(), "read-only explanation missed its cue")


def express(source, context, expected):
    require(wording("express", source, context)["draft"] == expected, "draft changed an author detail")


def rejected(mode, source):
    try:
        assist(mode, source)
    except ValueError:
        return
    raise AssertionError("invalid input was accepted")


def main():
    negative = (("oversize", "express", "a" * (TEXT_LIMIT + 1)),
                ("embedded control", "clarify", "ready\x00now"),
                ("empty input", "express", "   "))
    total, failures = 0, []
    for name, cases, check in (("repair", REPAIRS, rehearsal), ("read-only", READ_ONLY, read_only),
                               ("express", EXPRESS, express), ("invalid input", negative, rejected)):
        passed = 0
        total += len(cases)
        for label, *args in cases:
            try:
                check(*args)
                passed += 1
            except (AssertionError, ValueError) as error:
                failures.append(f"{name}/{label} — {error}")
        print(f"{name}: {passed}/{len(cases)}")
    for failure in failures:
        print(f"FAIL {failure}")
    print(f"Required cases: {total - len(failures)}/{total}. Passing requires every case.")
    outputs = [assist("clarify", source) for source in EXPLORATORY]
    print(f"Exploratory wording with a draft: {sum(bool(row['draft']) for row in outputs)}/{len(outputs)}.")
    print(f"Exploratory sources kept verbatim: "
          f"{sum(row['source'] == source for row, source in zip(outputs, EXPLORATORY))}/{len(outputs)}.")
    return int(bool(failures))


def rehearse_listen(model_file):
    import json
    from pathlib import Path
    from subprocess import check_output, run
    from tempfile import TemporaryDirectory
    from threading import Lock

    import numpy as np

    from server import SAMPLE_RATE, load_caption_model, transcribe_box
    from talk_box import describe_delivery, listen_review

    path = Path(model_file).expanduser()
    require(path.is_file(), "Use a local Whisper model file.")
    model = load_caption_model(str(path))
    lock = Lock()
    approval = "That's great."
    with TemporaryDirectory() as folder:
        def record(words, rate):
            audio = Path(folder) / "rehearsal.aiff"
            audio.unlink(missing_ok=True)
            run(["say", "-v", "Samantha", "-r", str(rate), "-o", audio, words], check=True)
            pcm = check_output(["ffmpeg", "-v", "error", "-i", audio, "-ac", "1", "-ar", str(SAMPLE_RATE),
                                "-f", "s16le", "-"])
            return transcribe_box(model, lock, pcm, analyze_delivery=True)

        slower, slow_signal = record(approval, 100)
        faster, fast_signal = record(approval, 250)
        prior, _ = record("The demo crashed again.", 165)
        wrap, _ = record("Let's wrap up soon.", 165)
        indirect, _ = record("This paragraph could use another pass.", 155)
        refusal, _ = record("Please stop.", 155)
    require(slower.casefold() == faster.casefold() == approval.casefold(), "The recorded transcripts differ.")
    require("crashed" in prior.casefold(), "Whisper missed the scripted context.")
    require(assist("clarify", wrap)["draft"] == "Should I stop now or finish this part?", "Wrap-up question missing.")
    require(assist("clarify", indirect)["draft"] == "What change would help?", "Indirect request question missing.")
    require(clear_reply(refusal) and not assist("clarify", refusal)["draft"], "Refusal produced an extra question.")
    silent, silence = transcribe_box(model, lock, bytes(SAMPLE_RATE * 2), analyze_delivery=True)
    require(not silent and silence["reason"] == "low activity", "Silence produced a transcript.")
    rng = np.random.default_rng(21)
    quiet = (rng.normal(0, 0.001, size=35_200) * 32767).astype("<i2").tobytes()
    noise = (rng.normal(0, 0.12, size=35_200) * 32767).astype("<i2").tobytes()
    require(not transcribe_box(model, lock, quiet, analyze_delivery=True)[0], "Quiet noise produced a transcript.")
    require(not transcribe_box(model, lock, noise, analyze_delivery=True)[0], "White noise produced a transcript.")

    def review(label, features, context=""):
        feedback, question = listen_review(assist("clarify", slower, context), features, context)
        return {"source": label, "transcript": slower, "prior_transcript": context or None,
                "summary": feedback, "question": question or None,
                "measured_delivery": describe_delivery(features) if features else None,
                "speech_rate_wps": features.get("words_per_second"), "pitch_span_semitones": features.get("pitch_span")}

    slow = slow_signal["delivery"]
    fast = fast_signal["delivery"]
    require(slow["words_per_second"] < fast["words_per_second"], "The scripted delivery rates did not separate.")
    rows = [review("Local wording only", {}), review("Local wording + slower synthesized speech", slow),
            review("Local wording + faster synthesized speech", fast),
            review("Local wording + transcribed prior turn", {}, prior),
            review("Local wording + slower synthesized speech + transcribed prior turn", slow, prior)]
    require(rows[-1]["question"] != rows[0]["question"], "The conflicting prior turn did not affect the question.")
    print(json.dumps({"recordings": "Scripted macOS synthesized speech", "asr": "Local Whisper",
                      "provider": "Disabled", "conditions": rows,
                      "additional_checks": {"idiom": wrap, "indirect_request": indirect, "refusal": refusal,
                                            "silence_and_two_noisy_clips": "No transcript"}}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--listen-audio", metavar="MODEL_FILE", help="Run the Listen comparison using a local Whisper model.")
    args = parser.parse_args()
    if args.listen_audio:
        rehearse_listen(args.listen_audio)
    else:
        raise SystemExit(main())
