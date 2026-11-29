# EMpath SUTD handoff

[Original Canva template](https://www.canva.com/design/DAHcP7-6Eh0/QobrozbIk01wpfgwBtuPrg/edit) · [Offline projection PDF](empath-pitch-offline.pdf) · [Five-minute script](PITCH.md) · [Devpost draft](SUBMISSION.md)

## Start on the demo Mac

Run from the repository. The team-tested Python is 3.13, with the local Whisper model already cached. Start the service for the scene you want to rehearse.

| Scene | Command | Open |
| --- | --- | --- |
| Live turtle, offline suggestions | `EMPATH_LLM_ENABLED=0 make empath` | [Listen](http://127.0.0.1:8765/) · [Quick Words](http://127.0.0.1:8765/communicate) · [Operator tools](http://127.0.0.1:8765/communicate#operator) |
| No Whisper or USB | `python3 empath/server.py --communication-only --port 8767` | [Quick Words fallback](http://127.0.0.1:8767/communicate) |

For setup, use **Operator tools → Connect the turtle’s BOX-3 → Find USB ports**. Choose the identified device and connect. Open **Set up caregiver view** from Quick Words for the handoff. Keep the wearer’s screen private and project only the caregiver window. The [offline recovery kit](OFFLINE-RUNTIME.md) restores local Whisper on another compatible Mac.

The wearer uses the turtle’s touchscreen, microphone and speaker once it is paired. Keep the Mac running for transcription, check-ins and generated speech. Turtle Listen records a deliberate clip for richer acoustic analysis and optional AI feedback. Browser Listen uses live captions and local cue rules. Quick Words works as a browser fallback, and **Pulse check-ins** opens its optional controls.

The current build runs on the BOX‑3 turtle and local Mac. The demo Mac is serving the live build on [port 8785](http://127.0.0.1:8785/communicate). Planned interface targets include smartphones, smartwatches, other assistive toys and dedicated AAC devices.

## What changed

- Wearer navigation uses **Listen** and **Quick Words**. Operator tools hold USB, provider settings, calibration and live diagnostics. The caregiver window shows the words the wearer chose to share and lets the caregiver reply.
- Listen releases the serial dispatcher after cancellation or timeout. Reviews keep the transcript, label their source and put a useful question first when one is available. Clear wording can be reviewed without a question. Explicit refusals stay local.
- EMsense uses live readings and explicit rules. Operator tools show the raw pulse ADC window, relative room sound, device movement, signal quality and the current decision. BPM stays blank when the signal is unusable. Draft editing, capture and playback hold automatic invitations. The board remains available on demand.

## Evidence

| Check | Result |
| --- | --- |
| Python and firmware | 106 Python tests passed. The GT911 and TT21100 native fixtures each matched 16 screen references. The BOX-3 is running the previously verified native USB firmware. |
| Browser | Chrome and WebKit completed the manual exchange. Chrome also passed the communication-only run. Checks covered 320 px with enlarged text, keyboard use, private drafts, explicit sharing, replies and revocation. Chrome ran local caption and clarification with scripted microphone audio. The preceding shared browser design had zero axe findings for its six checked states. |
| Listen comparison | Nine cases used fixed transcripts across four evidence configurations. Acoustics changed zero of 18 matched local meaning and question outputs. In one optional GPT‑6.2 Sol run with masked ratings, context scored 16/18 for clarification and context plus acoustics scored 11/18. [Scores and examples](LISTEN-ABLATION.md) |
| Live EMsense | The paired BOX-3 supplied live mic and movement readings. G9 delivered all 360 raw samples in the latest display window. Without steady contact, the reading stayed in adjust state with BPM and baseline blank. |
| Stage assets | The offline deck keeps ten 16:9 pages. Slide 7 describes live sensing. The stage checker passed the PDF, one-page board, pilot cards, 25.1-second MP4 and package checks. |

The existing check-in decision thresholds were transferred from the previous stage build to device units. A comparison matched the previous policy across 173,720 engineering test inputs. This verifies continuity of the decision logic. Participant usefulness and the mounted turtle remain open. [Bench evidence](EVIDENCE.md) · [Pilot protocol](EVALUATION.md)

The demo Mac has the browser screenshots under `.build/empath-product-ui/before` and `.build/empath-product-ui/after`. The two embedded captures under `.build/empath-final-check` match on every reference screen.

To reproduce the software and stage file checks

```sh
python3 empath/evaluate_listen.py --model .build/hackathon/offline-runtime/cache/whisper/tiny.en.pt \
  --out .build/empath-listen-ablation/local.json
make empath-verify-care
python3 scripts/empath-stage.py --files-only
```

Local Listen covers common wording patterns. Some unfamiliar expressions yield the original transcript alone. A canceled inference can finish in the background and briefly keep the recognizer busy.

## Physical checks on the demo Mac

On 29 November, the BOX-3 paired to the cleaned build over USB. A tester confirmed one-tap Quick Words playback and a readable Listen review from a fresh microphone clip. With steady fingertip contact, 23 of 24 live G9 status polls carried a usable estimate. After the tester lifted their finger, BPM cleared while the device stayed paired. Moving the cable to another Mac port restored the same session and fresh G9 samples automatically.

## Physical acceptance at SUTD

- [ ] Check the mounted screen, thumb reach and cable strain. Speak and listen through the fabric with the BOX-3 at its intended position. Run safely on the table if the mount is unfinished.
- [ ] Identify the actual BOX-3 by its USB connection. If using the new firmware, build with `make box3-conversation` and follow the verified-port upload procedure. [Firmware setup](../firmware/box3_conversation/README.md)
- [ ] On the turtle, record a short line, cancel one recording, then complete a clip. Swipe to the exact words and play the question. Speak a Quick Words choice and verify the caregiver screen stays empty until **Share to Mac → Share**.
- [ ] With consent and the turtle held still, enable Pulse. Verify **Live G9 sensor**, a fresh stable estimate, baseline capture, blanking when the finger is lifted and recovery after contact resumes. Time a replug to a different data port while the spare ESP32 stays attached.
- [ ] Check **Check-in diagnostics** while an adult holds, carries and gently rocks the mounted turtle. Pause Listen and playback during these readings. Record the raw movement distribution by activity before tuning the check-in threshold.
- [ ] Show the live room sound and movement values. Verify **Not now**, a manual check-in, caregiver reply and wearer feedback.
- [ ] Run the five-minute talk on the venue projector. End the private sharing session, play the offline MP4 and confirm that the paper board is legible.

The bench pass above used the physical BOX-3. The venue checks cover mounted use, recovery beside a spare board and the actual display. The rollback commit before the live-only pass is `3418a6cc903b58308df5431c5c2803209f856853`. The known-good stage fallback is the communication-only command with the local PDF, MP4 and paper board.

The BOX‑3 reports a mean change across successive acceleration samples about once per second. The host displays that value directly in mg. For the current rule, 14 mg marks higher movement. [Firmware sampling](../firmware/box3_conversation/box3_conversation.ino) · [Check-in rules](../empath/turtle_checkin.py)
