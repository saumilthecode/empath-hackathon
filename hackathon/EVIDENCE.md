# EMpath verification and release evidence

The [Listen evidence comparison](LISTEN-ABLATION.md) uses fixed transcripts across four conditions to measure what adding context and acoustics changes. The [SUTD handoff](SUTD-HANDOFF.md#physical-acceptance-at-sutd) has the pending live motion protocol.

## Live-only build

The paired BOX-3 supplied current microphone level and movement in the operator view. Eight of eight initial G9 polls contained live raw ADC data, with 360 samples in the latest window. The sensor requested steadier contact during that check. A later fingertip check produced a displayed reading after the signal settled.

The previous check-in policy and the explicit rules returned the same profile for 173,720 engineering inputs covering mic changes, movement and activity. This comparison checks software behavior. The operating app uses physical sensor readings.

The current checkout passed 122 Python tests, Chrome Listen, caregiver and communication-only exchanges in Chrome and WebKit, and 16 embedded screen references per touch controller. The Chrome Listen test checked exact question playback with a voice stub and a recording refusal with scripted microphone input. The 95 BPM boundary, unusable contact, and dismissal across USB recovery were exercised with scripted inputs. The updated BOX-3 firmware compiled with Arduino-ESP32 4.0.0. The stage checker read the ten-slide backup deck, backup video, paper board and pilot cards.

## Physical BOX-3 regression check

On 29 November, the release candidate on the Mac paired with the current BOX-3 firmware. A tester confirmed the speaker played a Quick Words phrase from one tap and the Listen screen showed the full recorded line. Live G9 readings were usable in 23 of 24 status polls with fingertip contact. When contact was lifted, the Mac read no BPM while the BOX-3 stayed paired. The tester moved it to another Mac port and the same session recovered, including fresh live G9 samples. These checks cover the connected prototype. Mounted fit and participant outcomes remain open.

## Earlier bench and software evidence

On the flashed BOX‑3, live sound and motion calibrated automatically after pairing. A physical tester confirmed that sustained sound alone opened the green choices, one tap spoke **Too loud**, and the full **Listen** transcript and question were reachable by swiping. The same wrapping helper preserved all characters in a separate native test with a long transcript, explicit line breaks and an unbroken 400-character token. Repeat the physical checks after mounting the BOX‑3 in the plush. [Turtle assembly and rehearsal](../hardware/plush-turtle/README.md)

With the external modules connected, Chrome displayed a valid HW‑507 temperature and humidity reading and flagged HW‑485 A0 at the ADC ceiling. The built-in microphone and motion readings reached EMsense over the same link. The firmware also reports sampled D0 changes on G11. The bench sound did not produce a D0 transition. [BOX‑3 module connections](../firmware/box3_conversation/README.md)

The new touchscreen dismissal and feedback firmware compiled and flashed. The updated physical unit completed the USB handshake and supplied live sound and motion while paired with a staged message and caregiver reply. The serial and session tests covered dismissal without a share and feedback bound to the current reply. A physical tap-through of the new buttons remains part of the mounted rehearsal. [Firmware protocol](../firmware/box3_conversation/README.md#usb-protocol)

The Listen feedback test fed a rehearsal PCM clip through Whisper and acoustic extraction into a local Chat Completions test endpoint. It verified the actual session history, selected activity, preference, private suggestion, and neutral question. A disparaging response used the local fallback. The provider setup was visible in Chrome and the updated BOX‑3 paired successfully. A live provider completion requires a configured API key. [Listen setup](../README.md#optional-listen-settings)

The paired final BOX‑3 sent 360-sample G9 buffers to the Mac in **adjust contact** state. That unattended check had no usable BPM. A scripted OpenAI request returned an accepted 19-word Listen display with one question in 4.91 seconds. [Physical acceptance procedure](../hardware/plush-turtle/README.md#usb-recovery-and-mounted-pulse-checks)

| Check | Reproduce on the demo Mac | Result |
| --- | --- | --- |
| No sensor | `make empath-verify-care` | Passed the manual invitation, dismissal, both activity contexts, private choice, deliberate share, caregiver action, written reply, feedback, and revocation. |
| Communication-only backup | `make empath-verify-care COMMUNICATION_ONLY=1` with `WEBKIT=1` for WebKit or `EMPATH_PYTHON=/usr/bin/python3` for the Mac’s built-in Python | Chrome and WebKit completed the exchange. The built-in Python 3.9.6 and Python 3.13.7 worked with site packages disabled. The child board, caregiver window and pilot form worked with no model or sensor. |
| Role and display checks | Included in the browser runs | Separate browser contexts preserved private drafts and saved preferences. Hide and end revoked the appropriate information. In Chrome and WebKit, both views fit at 320 and 601 CSS px with enlarged text and spacing. Five states had zero axe findings for the selected WCAG A/AA rules that can be checked automatically. Keyboard focus and user-requested local draft speech were also checked. |
| Connection and restart recovery | Included in the browser runs and a stopped-server drill | An unsent caregiver reply survived an interruption only while the original child message remained current. Stopping the server cleared the projected text within 0.8 seconds in the drill. The child’s local draft survived, and the existing projection window accepted a new link and waited for an explicit share. |
| Real-time browser expiry | Two live Chrome role windows on an isolated communication-only server | The projection cleared after 74.9 seconds of child-window connection loss. The local draft survived and required a fresh share on reconnect. A separate open pair expired after 30 minutes and 1 second. Reloading the caregiver page cleared the expired tab link. |
| Concurrent session isolation | An isolated scripted server run | Forty simultaneous sessions could hold different messages and replies. An extra session got a clear capacity response. Feedback on superseded replies was rejected, and capacity returned after teardown. |
| Reader and session boundaries | `python3 -m unittest discover -s empath -p 'test_*.py' -v` | The suite covers turtle serial reconnect, signal loss, clipping, exclusive pulse attachment, owner leases, and replies tied to the correct message. A new attachment clears the previous calibration and discards any estimate in flight. |
| Browser handoff timing | 20 scripted two-window Chrome exchanges sampled every 20 ms | Median share to caregiver display 397 ms, response to child display 184 ms, and feedback to caregiver display 225 ms. Their 95th percentiles were 405, 205 and 251 ms on the demo Mac. |
| Original caption flow | `make empath-verify` | Two generated microphone phrases appeared 667 and 662 ms after the last detected speech frame. The check-in link opened a private Quick Words draft. |
| Offline runtime recovery | [Recovery steps](OFFLINE-RUNTIME.md) | A fresh arm64 CPython 3.13 environment installed 24 locked distributions with outbound requests denied. The full app warmed the bundled Whisper model on the demo Mac. |
| Offline projection and playback | Open the [ten-slide PDF](empath-pitch-offline.pdf), [classroom video](empath-demo-backup.mp4) and [paper choice board](emexpress-paper-board.pdf) | The offline deck renders ten 16:9 pages. The silent 1080p H.264 recording runs 25.1 seconds and shows scripted sharing, response, feedback and revocation. The A4 paper board uses the same eight choices and feedback. Check playback on the venue display. |
| Adult pilot materials | Open the [role cards](empath-pilot-cards.pdf) and [facilitator form](http://127.0.0.1:8765/pilot) | Scripted Chrome trials exported outcome and optional timing CSVs. The scorer distinguished paired confirmations, timeouts and missing observations. The printed caregiver cards omit the private task answers. |

The tests use scripted inputs and generated speech where indicated. No participant outcomes are available. The [adult pilot](EVALUATION.md) records understanding, action, resolution and autonomy if the team recruits consenting participants. The [submission checklist](SUBMISSION.md) records remaining organizer and venue checks.

## Long-running verification

An earlier build ran isolated scripted exchanges. Each completed exercise checked deliberate sharing, a caregiver response, child feedback and revocation. The expiry checks used real elapsed time.

| Local server | Time under test | Completed exchanges | Sender lease expiries | 30-minute expiries |
| --- | ---: | ---: | ---: | ---: |
| Full runtime | 142 min | 90 | 9 | 4 |
| Communication-only backup with outbound networking denied | 131 min | 83 | 9 | 4 |
