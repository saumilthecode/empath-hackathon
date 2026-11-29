# EMpath independent review

Review the current local checkout provided with this brief. Record its identity before reading or testing.

```sh
git rev-parse --show-toplevel
git rev-parse HEAD
git status --short --branch
git ls-files
```

Use the tracked files at that commit. The project is reviewable without API keys or private recordings. Keep local credentials, build caches and other worktrees outside the review. The [README](../README.md) describes startup. [The demo runbook](DEMO.md) and [the offline deck](empath-pitch-offline.pdf) show what judges see.

## Trace the two demo flows

| Flow | Start here | Check |
| --- | --- | --- |
| Turtle Listen | [Host entry point](../empath/server.py), [serial review flow](../empath/talk_box.py), [pitch and delivery](../empath/listen_acoustics.py), [optional AI](../empath/listen_feedback.py) | Intentional capture, original words, tentative tone, a useful question when needed, cancellation and local fallback. Context-first and Praat are the startup defaults. Browser Listen uses the separate live caption and cue pipeline in [cues.py](../empath/cues.py). |
| Turtle Quick Words | [Pulse reader](../empath/pulse.py), [live check-in rules](../empath/turtle_checkin.py), [caregiver session](../empath/express.py), [firmware](../firmware/box3_conversation/box3_conversation.ino) | Live G9 pulse, relative room sound and movement. Trace unavailable input, a sustained change, private dismissal, one-tap speech and explicit sharing. Check that a caregiver only sees the confirmed request and can respond. |
| Browser fallback | [Wearer and caregiver code](../empath/web/care.js), [choice labels](../empath/web/care-options.json) | Check the exchange on keyboard and at 320 px with enlarged text. Try a mismatched offer, a revised request and revocation. |

The exact printer example has a preset interpretation. `--printer-demo` also allows repeat takes of its reply without the preceding turn. Test general Listen behavior with other phrases, including a clear refusal and an unfamiliar indirect request. [Evidence and limitations](LISTEN-ABLATION.md)

## Run what the environment supports

```sh
make check
make empath-verify
make empath-verify-care
make empath-verify-care COMMUNICATION_ONLY=1 WEBKIT=1
python3 firmware/box3_conversation/tests/run.py
python3 scripts/empath-stage.py --files-only
```

Use Python 3.13 with [the pinned requirements](../empath/requirements.txt) for the full app. The browser tests use Playwright through `uv`, with Chrome and the installed Playwright WebKit engine. The caption test also needs macOS `say` and FFmpeg. Cache the Whisper model for offline runs. Embedded tests need Arduino CLI, the pinned libraries and a host C++ compiler. The [firmware instructions](../firmware/box3_conversation/README.md#build-and-upload) list the versions. Run tests on their own ports. Keep the running demo and any attached serial device available to the operator.

## Return a review

Score the checked-out demo against the organizer's three 5-point categories. **Innovation** covers clarity, understanding and relevance of the problem. **Scalability & feasibility** covers novelty, comparison with alternatives and handling constraints. **Presentation & pitch** covers technical soundness, MVP completeness and architecture.

For each actionable finding, give the observed behavior, the expected behavior, the shortest reproduction and the source file or demo step. State which commands passed, failed or were unavailable. A static source finding, a scripted check, a physical bench observation and participant evidence each support different conclusions. [Bench record](EVIDENCE.md) · [Physical checklist](FIX-LIST.md) · [Participant evaluation](EVALUATION.md)
