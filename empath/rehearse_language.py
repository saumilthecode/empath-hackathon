"""Fixed synthetic holdout for the local wording engine and repair loop.

Run python3 empath/rehearse_language.py. These prompts were separate from the
rule-editing examples for this revision. They measure behavior on this set.
"""

from conversation import TEXT_LIMIT, assist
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


if __name__ == "__main__":
    raise SystemExit(main())
