# EMpath

**A touchscreen turtle for understanding and being understood.** Built for the Human Intelligence track at WHAT THE HACK 2026.

A teacher looks at a laptop and says, “That’s wonderful.” Did the assignment upload, or did the printer crash again? Either way, the caption is the same. A student might just want to ask, “Did the assignment go through?” Later, when the classroom gets louder, finding the words to ask for a quieter place can be the harder part.

We built EMpath for both moments. It gives autistic people two tools on the same touchscreen and gives their conversation partners a way to respond. We chose a soft turtle as the housing so someone could rest it on a desk or in their lap. The prototype uses an ESP32-S3-BOX-3 connected to a Mac over USB.

[Demo walkthrough](hackathon/DEMO.md) · [Ten-slide pitch](hackathon/empath-pitch-offline.pdf) · [Independent review brief](hackathon/REVIEW.md)

## What the turtle does

**Listen helps me understand what someone said.** Tap **Listen**, let the person speak, and tap **Done**. The review keeps their full words and shows a tentative tone. If there is something worth checking, it suggests a short question. The wearer can choose **Ask aloud**, ask in their own words, or move on. In the demo, “Let’s wrap up soon” gives the student a way to ask when they should stop.

**EMsense and Quick Words help me tell someone what I need.** Tap **Too loud** and the turtle says “It’s too loud for me.” If the wearer wants the message on the caregiver’s screen, they choose **Share to Mac → Share**. The teacher can offer a quieter table, and the student can say **That helped** or **Still need help**.

A sustained change in room sound, a usable pulse reading above 95 BPM, or a sustained rise from a resting baseline can offer a private check-in. **Not now** dismisses it and starts a 30-second pause on automatic prompts. Quick Words starts with fixed tile positions. The wearer can reach all phrases in **All words** and opt into **Use suggestions** for the short board.

![Turtle check-in screen with Too loud, Break, Somewhere quiet, Headphones, Not now and All words](hackathon/pitch-assets/check-in.png)

## Run the demo

| Setup | Command | Open on the Mac |
| --- | --- | --- |
| BOX-3 and local Listen | `EMPATH_LLM_ENABLED=0 make empath` | [Listen](http://127.0.0.1:8765/) · [Quick Words](http://127.0.0.1:8765/communicate) |
| Sensor-free browser | `python3 -E -S empath/server.py --communication-only --port 8767` | [Quick Words](http://127.0.0.1:8767/communicate) |

The communication-only app needs Python and a browser. For the full app, use Python 3.13 and FFmpeg. Whisper downloads its English model on the first uncached launch, so run it once before going offline. [Offline recovery instructions](hackathon/OFFLINE-RUNTIME.md)

```sh
python3 -m venv .build/empath-venv
. .build/empath-venv/bin/activate
python3 -m pip install -r empath/requirements.txt
```

On Quick Words, expand **Operator tools → Connect the turtle’s BOX-3 → Find USB ports** and pair the identified board. Use **Set up caregiver view** to open a separate window that waits for a confirmed share. The full browser app also offers live captions and local clarification. [BOX-3 build and wiring](firmware/box3_conversation/README.md) · [Stage preflight](hackathon/STAGE-CHECK.md)

## How it works

The BOX-3 handles the 320 × 240 touchscreen, microphone, speaker, motion and pulse sampling. The Mac runs the Python server, Whisper, speech synthesis and check-in rules. A single USB data cable powers the BOX-3 and carries audio, sensor values and screen updates. The wearer and caregiver have separate views. Sensor diagnostics and provider settings sit under **Operator tools**. [Hardware checklist](hackathon/HARDWARE.md) · [Plush assembly](hardware/plush-turtle/README.md)

### Listen

Listen captures up to eight seconds of 16 kHz mono audio. Local Whisper transcribes the clip. On the Mac, Praat tracks pitch and can measure jitter and shimmer on a clean voiced segment. The audio analysis also measures level, speaking rate, pauses, 13 mel-frequency cepstral coefficients (MFCCs) and spectral flux. The screen keeps the original words available alongside the brief review. For an unfamiliar line, the local fallback quotes a short excerpt. Tone, interpretation and the suggested question share a 30-word limit. A direct refusal can go through to a review without a follow-up question.

Local wording rules work offline. With hosted suggestions enabled, the default sends the transcript and available context, including up to four recent Listen turns. Acoustic-enhanced mode can also send derived audio measurements. Raw audio and pulse readings stay on the Mac and turtle. If the provider times out or a reply fails validation, the screen shows the local fallback. The wearer can cancel during capture or processing. The physical mute switch controls the microphone. [Listen benchmark and pitch investigation](hackathon/LISTEN-ABLATION.md)

### EMsense

The accelerometer measures movement of the turtle. The microphone reports relative room sound in dBFS between recordings and playback. An optional fingertip PulseSensor on **Bread G9** supplies optical pulse samples. Pulse check-ins start when the turtle connects, and the browser remembers if the wearer turns them off. The live turtle view shows estimated BPM, the waveform and the wait for a reading. The wearer can set a resting baseline while contact is steady. BPM clears when contact becomes unreliable.

EMsense applies rules to live sound, movement, optional pulse and the shared activity. A usable turtle reading that stays above 95 BPM can open a private check-in, including when the mic is muted. A check-in can outline a relevant fixed tile such as **Too loud**. In suggestions mode it can also offer context-specific choices such as **Headphones**. The wearer can decline or open the full board themselves. The caregiver sees a request after the wearer chooses to share it. [Live sensing and bench results](hackathon/EVIDENCE.md)

## Optional Listen settings

On a paired turtle, **Listen provider settings** accepts a compatible endpoint and model. To enable hosted feedback on startup, set `EMPATH_LLM_ENABLED=1`. The OpenAI default reads `OPENAI_API_KEY` or the ignored `api` entry in `.env`. Set `EMPATH_LISTEN_INFERENCE=acoustic-enhanced` or `EMPATH_LISTEN_PITCH=legacy` to restore either earlier setting. [Configuration and rollback](hackathon/LISTEN-ABLATION.md#pitch-investigation-and-context-first-rehearsal)

## What we tested

| Check | What it showed |
| --- | --- |
| BOX-3 bench | One-tap speech and a readable Listen review worked. Live G9 pulse was usable in 23 of 24 checks with a steady fingertip. BPM cleared on finger lift, and the same session recovered after a USB port change. |
| Listen comparison | Nine scripted exchanges held the Whisper transcript fixed across four combinations of context and acoustic evidence. The comparison found an octave error in the earlier tracker on deliberately flat speech. The current default uses Praat. |
| Software | 122 Python tests passed, including the pulse threshold, USB recovery after dismissal, recording refusals and offline references. Chrome verified Listen and Ask aloud. Chrome and WebKit exercised private drafts, deliberate sharing, caregiver replies, feedback, text reflow and revocation. Both embedded touch-controller fixtures matched 16 screen references, and the BOX-3 firmware compiled. |

The printer scene in the recording uses a preset interpretation for repeat takes. The bench results cover the connected prototype. Mounted audio, pulse contact during ordinary use and evaluation with autistic participants are still open. [Evidence and test commands](hackathon/REVIEW.md) · [Open checks](hackathon/FIX-LIST.md)

## What’s next

The first standalone target is an offline phone prototype that can transcribe a short clip, offer a clarification and speak a phrase. The same software could support a tablet, smartwatch, another assistive toy or a dedicated communication device. A paired pilot with autistic adults and their chosen conversation partners would compare EMpath with the tools they already use and ask what helped, what was intrusive and how much control they felt they had. [Evaluation plan](hackathon/EVALUATION.md) · [System comparison](hackathon/FEASIBILITY.md)

## Verify and rehearse

- `make check` runs the Python tests for USB recovery, consent, pulse quality and Listen fallback.
- `make empath-verify` exercises browser Listen with scripted speech. `make empath-verify-care` runs both caregiver exchange roles. Add `COMMUNICATION_ONLY=1` for the sensor-free backup and `WEBKIT=1` to use WebKit.
- `python3 firmware/box3_conversation/tests/run.py` checks both touchscreen controllers. `make box3-conversation` builds the BOX-3 firmware.

[Physical handoff](hackathon/SUTD-HANDOFF.md) · [Backup video](hackathon/empath-demo-backup.mp4) · [Paper choice board](hackathon/emexpress-paper-board.pdf)
