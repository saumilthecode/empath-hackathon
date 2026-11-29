# EMpath

EMpath is a communication aid for autistic people whose access to speech can vary. In the classroom demo, a student checks what the teacher meant, then asks for a quieter place to work. The same ESP32-S3-BOX-3 runs both tools, with a Mac handling speech and the local caregiver view.

- **Listen** transcribes a short clip the wearer chooses to capture. It keeps the original words and can suggest a neutral question. The wearer can read it, ask it aloud or dismiss it.
- **Quick Words** speaks a selected phrase through the turtle's speaker. Sharing a message on the caregiver screen takes a separate confirmation. The caregiver can offer a change, and the wearer can say whether it helped.

## Run the demo

| Setup | Command | Open on the Mac |
| --- | --- | --- |
| BOX-3 and local Listen | `EMPATH_LLM_ENABLED=0 make empath` | [Listen](http://127.0.0.1:8765/) · [Quick Words](http://127.0.0.1:8765/communicate) |
| Labeled pulse replay | `EMPATH_LLM_ENABLED=0 make empath-rehearsal` | [Quick Words](http://127.0.0.1:8766/communicate) |
| Sensor-free browser | `python3 -E -S empath/server.py --communication-only --port 8767` | [Quick Words](http://127.0.0.1:8767/communicate) |

The full app uses Python 3.13, FFmpeg and the dependencies in `empath/requirements.txt`. Whisper downloads its English model on the first uncached run. The communication-only mode needs only Python and a browser. [Offline recovery instructions](hackathon/OFFLINE-RUNTIME.md)

Use a virtual environment for a fresh full-app install.

```sh
python3 -m venv .build/empath-venv
. .build/empath-venv/bin/activate
python3 -m pip install -r empath/requirements.txt
```

On Quick Words, expand **Operator tools → Connect the turtle’s BOX-3 → Find USB ports** and pair the identified board. Use **Set up caregiver view** to leave a separate window waiting for a confirmed message. Browser Listen provides live captions and local clarification. The turtle records an intentional clip on **Listen → Done**. [Demo walkthrough](hackathon/DEMO.md) · [BOX-3 build and wiring](firmware/box3_conversation/README.md)

## Pulse and sensing

The optional PulseSensor connects to G9 on the BOX-3 Bread dock. A steady fingertip gave usable readings on the bench. The mounted sensor still needs a fit and contact check. Pulse is opt-in, and a usable change from baseline can offer a private check-in alongside room sound and movement. The wearer can also open Quick Words directly. [Bench results](hackathon/EVIDENCE.md) · [Turtle assembly](hardware/plush-turtle/README.md)

The check-in tree approximates an explicit team-written policy using generated examples. The classroom and play presets show how room sound, movement and activity change the recommendation at the same **synthetic** pulse. A quiet preset can show the contribution of a pulse rise. Participant usefulness and the frequency of unwanted prompts are pilot questions.

## Optional Listen settings

On a paired turtle, **Listen provider settings** accepts a compatible endpoint and model. Enable it at startup with `EMPATH_LLM_ENABLED=1`. The OpenAI default reads the key from `OPENAI_API_KEY` or the ignored `api` entry in `.env`. Use `EMPATH_LISTEN_INFERENCE=context-first` to use words and recent context for interpretation while retaining local delivery notes. Use `EMPATH_LISTEN_PITCH=praat` to try the Praat-based pitch tracker. Both settings are independent. [Setup and rollback](hackathon/LISTEN-ABLATION.md#pitch-investigation-and-context-first-rehearsal)

The scripted benchmark and its hosted replay document where additional inputs changed an answer and where they did not. Local wording rules cover common situations and can offer a generic question on unfamiliar wording. [Listen benchmark](hackathon/LISTEN-ABLATION.md)

## Verify and rehearse

- `make check` runs the Python suite, including USB recovery, consent, pulse quality and Listen fallback.
- `make empath-verify` exercises browser Listen and its Quick Words link with scripted audio. `make empath-verify-care` exercises the two roles with labeled replay. Add `MANUAL=1` or `COMMUNICATION_ONLY=1` for the other demo setups.
- `python3 firmware/box3_conversation/tests/run.py` checks both touchscreen controllers. `make box3-conversation` builds the BOX-3 image. The stage checklist records the hardware checks that still require the mounted prototype.

[Stage handoff and physical checks](hackathon/SUTD-HANDOFF.md) · [Evaluation plan](hackathon/EVALUATION.md) · [System comparison](hackathon/FEASIBILITY.md) · [Ten-slide pitch](hackathon/empath-pitch-offline.pdf) · [Paper choice board](hackathon/emexpress-paper-board.pdf)
