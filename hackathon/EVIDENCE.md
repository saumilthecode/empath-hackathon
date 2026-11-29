# EMpath verification and release evidence

The [Listen evidence comparison](LISTEN-ABLATION.md) uses fixed transcripts across four conditions to measure what adding context and acoustics changes. The [SUTD handoff](SUTD-HANDOFF.md#physical-acceptance-at-sutd) has the pending live motion protocol.

## What pulse changes in the rehearsal policy

The production policy was run twice on each fixed preset with the pulse-rise flag off and on. All three inputs used scripted values.

| Preset | Without a pulse rise | With a pulse rise |
| --- | --- | --- |
| Quiet activity | No automatic invitation | General check-in |
| Noisy classroom | Sound check-in | Sound check-in |
| Active play | No automatic invitation | No automatic invitation |

The two-context stage comparison holds the pulse rise fixed and changes the sound, movement and activity. The quiet pair isolates the effect of pulse in the policy. These are expected software behaviors from the team's generated policy. The bench evidence below records when physical contact actually yielded a usable reading.

## Physical BOX-3 regression check

On 29 November, the release candidate on the Mac paired with the current BOX-3 firmware. A tester confirmed the speaker played a Quick Words phrase from one tap and the Listen screen showed the full recorded line. Live G9 readings were usable in 23 of 24 status polls with fingertip contact. When contact was lifted, the Mac read no BPM while the BOX-3 stayed paired. The tester moved it to another Mac port and the same session recovered, including fresh live G9 samples. These checks cover the connected prototype. Mounted fit and participant outcomes remain open.

## Caregiver-first build

The turtle build passed 54 Python tests and the Chrome caregiver flow with labeled synthetic pulse at a 70 BPM baseline. A serial emulator exercised calibrated sound, different movement at a fixed pulse, and microphone mute. It produced a private sound-related prompt for the classroom and no automatic prompt during active play. [Caregiver runbook](DEMO.md)

On the flashed BOX‑3, live sound and motion calibrated automatically after pairing. A physical tester confirmed that sustained sound alone opened the green choices, one tap spoke **Too loud**, and the full **Listen** transcript and question were reachable by swiping. The same wrapping helper preserved all characters in a separate native test with a long transcript, explicit line breaks and an unbroken 400-character token. Repeat the physical checks after mounting the BOX‑3 in the plush. [Turtle assembly and rehearsal](../hardware/plush-turtle/README.md)

With the external modules connected, Chrome displayed a valid HW‑507 temperature and humidity reading and flagged HW‑485 A0 at the ADC ceiling. The built-in microphone and motion readings continued to reach EMsense during the labeled replay. The firmware also reports sampled D0 changes on G11. The bench sound did not produce a D0 transition. [BOX‑3 module connections](../firmware/box3_conversation/README.md)

The new touchscreen dismissal and feedback firmware compiled and flashed. The updated physical unit completed the USB handshake and supplied live sound and motion while paired with a staged message and caregiver reply. The serial and session tests covered dismissal without a share and feedback bound to the current reply. A physical tap-through of the new buttons remains part of the mounted rehearsal. [Firmware protocol](../firmware/box3_conversation/README.md#usb-protocol)

The Listen feedback test fed a rehearsal PCM clip through Whisper and acoustic extraction into a local Chat Completions test endpoint. It verified the actual session history, selected activity, preference, private suggestion, and neutral question. A disparaging response used the local fallback. All 59 Python tests passed. The provider setup was visible in Chrome and the updated BOX‑3 paired successfully. A live provider completion requires a configured API key. [Listen setup](../README.md#optional-listen-settings)

The rebuilt turtle produced a stable live BPM from the PulseSensor on **BOX‑3 Bread G9** while the same USB connection carried sound, motion and touchscreen events. A physical tester confirmed one-tap speaker playback and swiped through the full Listen transcript and suggested question. Chrome switched to the labeled 70 BPM replay and back to live G9 while the BOX‑3 stayed paired. All 61 Python tests and the replay browser flow passed. [Integrated pulse wiring](../firmware/box3_conversation/README.md)

The latest BOX‑3 flash verified on the physical device. The fresh Mac session paired with it, received a live G9 waveform and switched to labeled replay and back to G9. This connection check did not establish a steady optical pulse. The native emulator verified 16 screen references on both touch controllers, including the first question, full transcript, optional tone, and green check-in. The 80 Python tests covered canceled audio, moved USB paths, and pulse isolation across child sessions. A scripted request to GPT‑6.2 Sol medium produced an accepted 19-word suggestion. Mounted reach, fit and audio, a physical port change, and usability with autistic participants still need to be evaluated. [Review checklist](FIX-LIST.md) · [Participant evaluation](EVALUATION.md)

The final shared browser design passed at 320, 390 and 1280 CSS pixels, including enlarged text at 320. Chrome and WebKit passed manual, communication-only and labeled 70 to 100 BPM replay exchanges. Quick Words kept its tile positions and focus. The check-in indicator was visible in Chrome forced colors. The same simulated pulse offered a quiet option in the classroom and suppressed the invitation during active play. An isolated G9 fixture displayed a steady reading, blanked it after contact loss and restored it when the signal recovered. [Browser and rehearsal checklist](FIX-LIST.md)

The paired final BOX‑3 sent 360-sample G9 buffers to the Mac in **adjust contact** state. That unattended check had no usable BPM. A scripted OpenAI request returned an accepted 19-word Listen display with one question in 4.91 seconds. The suite passed 88 Python tests. Both touch-controller fixtures matched 16 screen references, and the Arduino-ESP32 4.0.0 builds compiled. [Physical acceptance procedure](../hardware/plush-turtle/README.md#usb-recovery-and-mounted-pulse-checks)

| Check | Reproduce on the demo Mac | Result |
| --- | --- | --- |
| No sensor | `make empath-verify-care MANUAL=1` | Passed the manual invitation, dismissal, both activity contexts, private choice, deliberate share, caregiver action, written reply, feedback, and revocation. |
| Communication-only backup | `make empath-verify-care COMMUNICATION_ONLY=1` with `WEBKIT=1` for WebKit or `EMPATH_PYTHON=/usr/bin/python3` for the Mac’s built-in Python | Chrome and WebKit completed the exchange. The built-in Python 3.9.6 and Python 3.13.7 worked with site packages disabled. The child board, caregiver window and pilot form worked with no model or sensor. |
| Wired sensor | `make empath-verify-care USB=/dev/cu.usbmodemXXXX` with the verified EMband DevKit path | The DevKit-C streamed live samples. Both role windows completed the exchange using a manual check-in. The serial device path can change when devices move or reconnect. |
| Firmware recovery | Arduino ESP32 core 4.0.0, `esptool image-info` on the native USB build | The native USB 16 MiB and UART variants compiled. Esptool verified the native USB app header, checksum and validation hash. The UART emulator stalled in ADC calibration. The wired sensor test above used the actual board. |
| Labeled automatic trigger | `make empath-verify-care` | The current replay used a 70 BPM baseline and a 100 BPM estimate. The caregiver loop passed in both contexts. Earlier screenshots show the [labeled invitation](empath-pulse-rehearsal.png) and [two-context comparison](empath-same-pulse.png). |
| Role and display checks | Included in the browser runs | Separate browser contexts preserved private drafts and saved preferences. Hide and end revoked the appropriate information. In Chrome and WebKit, both views fit at 320 and 601 CSS px with enlarged text and spacing. Five states had zero axe findings for the selected WCAG A/AA rules that can be checked automatically. Keyboard focus and user-requested local draft speech were also checked. |
| Connection and restart recovery | Included in the browser runs and a stopped-server drill | An unsent caregiver reply survived an interruption only while the original child message remained current. Stopping the server cleared the projected text within 0.8 seconds in the drill. The child’s local draft survived, and the existing projection window accepted a new link and waited for an explicit share. |
| Real-time browser expiry | Two live Chrome role windows on an isolated communication-only server | The projection cleared after 74.9 seconds of child-window connection loss. The local draft survived and required a fresh share on reconnect. A separate open pair expired after 30 minutes and 1 second. Reloading the caregiver page cleared the expired tab link. |
| Concurrent session isolation | An isolated scripted server run | Forty simultaneous sessions could hold different messages and replies. An extra session got a clear capacity response. Feedback on superseded replies was rejected, and capacity returned after teardown. |
| Reader and session boundaries | `python3 -m unittest discover -s empath -p 'test_*.py' -v` | The suite covers serial fragments, signal loss, clipping, exclusive pulse attachment, owner leases, and replies tied to the correct message. A new attachment clears the previous calibration and discards any estimate in flight. The second owner in a synthetic rehearsal got a fresh stable estimate after 10.1 seconds and an invitation 16.0 seconds after recalibrating. A simulated firmware button produced an owner-only check-in. |
| Browser handoff timing | 20 scripted two-window Chrome exchanges sampled every 20 ms | Median share to caregiver display 397 ms, response to child display 184 ms, and feedback to caregiver display 225 ms. Their 95th percentiles were 405, 205 and 251 ms on the demo Mac. |
| Original caption flow | `make empath-verify` | Two generated microphone phrases appeared 667 and 662 ms after the last detected speech frame. The private draft, partner reply, and revocation also passed. |
| Offline runtime recovery | [Recovery steps](OFFLINE-RUNTIME.md) | A fresh arm64 CPython 3.13 environment installed 24 locked distributions with outbound requests denied. The full app warmed the bundled Whisper model on the demo Mac. |
| Print preparation | Open the [P1S plate](../hardware/hw502-case/hw502-cradle-p1s.3mf) in Bambu Studio | The STEP and STL passed geometry checks. The 3MF reopened and sliced on the saved PLA profile. The [bench card](empath-hardware-card.pdf) shows the exact CAD and the rear opening. Actual PCB fit is pending. |
| Offline projection and playback | Open the [ten-slide PDF](empath-pitch-offline.pdf), [classroom video](empath-demo-backup.mp4) and [paper choice board](emexpress-paper-board.pdf) | The Canva export rendered ten 16:9 pages. The silent 1080p H.264 recording runs 25.1 seconds and shows scripted sharing, response, feedback and revocation. The A4 paper board uses the same eight choices and feedback. Check playback on the venue display. |
| Adult pilot materials | Open the [role cards](empath-pilot-cards.pdf) and [facilitator form](http://127.0.0.1:8765/pilot) | Scripted Chrome trials exported outcome and optional timing CSVs. The scorer distinguished paired confirmations, timeouts and missing observations. The printed caregiver cards omit the private task answers. |

The tests use scripted inputs and generated speech where indicated. No participant outcomes are available. The [adult pilot](EVALUATION.md) records understanding, action, resolution and autonomy if the team recruits consenting participants. The [submission checklist](SUBMISSION.md) records remaining organizer and venue checks.

## Long-running verification

Isolated runs used scripted messages and synthetic pulse only. Each completed exercise checked deliberate sharing, a caregiver response, child feedback and revocation. The expiry checks used real elapsed time.

| Local server | Time under test | Completed exchanges | Sender lease expiries | 30-minute expiries |
| --- | ---: | ---: | ---: | ---: |
| Full runtime | 142 min | 90 | 9 | 4 |
| Communication-only backup with outbound networking denied | 131 min | 83 | 9 | 4 |

The continuously connected synthetic sensor completed **272 fresh-owner handoffs in 119 minutes**. An immediate baseline was rejected after every handoff. The fresh estimate took a median of 9.9 seconds (9.8–10.3), and the private invitation arrived a median of 16.0 seconds after calibration (15.9–16.4). The caregiver saw no invitation or numeric pulse. A qualitative rehearsal observation appeared only on explicit share.

## Independent readiness review

On 28 November 2026, the Astra Max judge passed the caregiver-first prototype and local presentation package. The judge ran the full exchange and communication-only backup in separate Chrome contexts with outbound requests blocked, checked WebKit, verified calibration between two owners, rebuilt the full offline runtime, and reviewed the deck, video, paper board, role cards and P1S toolpath. The venue display, team’s spoken timing, fingertip contact and printed fit still require hands-on checks.
