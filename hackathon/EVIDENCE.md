# EMpath verification and release evidence

## Caregiver-first build

| Check | Reproduce on the demo Mac | Result |
| --- | --- | --- |
| No sensor | `make empath-verify-care MANUAL=1` | Passed the manual invitation, dismissal, both activity contexts, private choice, deliberate share, caregiver action, written reply, feedback, and revocation. |
| Communication-only backup | `make empath-verify-care COMMUNICATION_ONLY=1` with `WEBKIT=1` for WebKit or `EMPATH_PYTHON=/usr/bin/python3` for the Mac’s built-in Python | Chrome and WebKit completed the exchange. The built-in Python 3.9.6 and Python 3.13.7 worked with site packages disabled. The child board, caregiver window and pilot form worked with no model or sensor. |
| Wired sensor | `make empath-verify-care USB=/dev/cu.usbmodem1101` | The DevKit-C streamed live samples. Both role windows completed the exchange using a manual check-in. The serial device path can differ on another Mac. |
| Firmware recovery | Arduino ESP32 core 4.0.0, `esptool image-info` on the native USB build | The native USB 16 MiB and UART variants compiled. Esptool verified the native USB app header, checksum and validation hash. The UART emulator stalled in ADC calibration. The wired sensor test above used the actual board. |
| Labeled automatic trigger | `make empath-verify-care` | A synthetic waveform moved from 75 to 100 BPM and triggered a [labeled private check-in](empath-pulse-rehearsal.png) after about 16 seconds. The [same waveform replayed in two contexts](empath-same-pulse.png). Only the student could choose to share its qualitative observation. |
| Role and display checks | Included in the browser runs | Separate browser contexts preserved private drafts and saved preferences. Hide and end revoked the appropriate information. In Chrome and WebKit, both views fit at 320 and 601 CSS px with enlarged text and spacing. Five states had zero axe findings for the selected WCAG A/AA rules that can be checked automatically. Keyboard focus and user-requested local draft speech were also checked. |
| Connection and restart recovery | Included in the browser runs and a stopped-server drill | An unsent caregiver reply survived an interruption only while the original child message remained current. Stopping the server cleared the projected text within 0.8 seconds in the drill. The child’s local draft survived, and the existing projection window accepted a new link and waited for an explicit share. |
| Real-time browser expiry | Two live Chrome role windows on an isolated communication-only server | The projection cleared after 74.9 seconds of child-window connection loss. The local draft survived and required a fresh share on reconnect. A separate open pair expired after 30 minutes and 1 second. Reloading the caregiver page cleared the expired tab link. |
| Concurrent session isolation | An isolated scripted server run | Forty simultaneous sessions could hold different messages and replies. An extra session got a clear capacity response. Feedback on superseded replies was rejected, and capacity returned after teardown. |
| Reader and session boundaries | `python3 -m unittest discover -s empath -p 'test_*.py' -v` | All 15 tests passed. They cover serial fragments, signal loss, clipping, exclusive pulse attachment, owner leases, and replies tied to the correct message. A new attachment clears the previous calibration and discards any estimate in flight. The second owner in a synthetic rehearsal got a fresh stable estimate after 10.1 seconds and an invitation 16.0 seconds after recalibrating. A simulated firmware button produced an owner-only check-in. |
| Browser handoff timing | 20 scripted two-window Chrome exchanges sampled every 20 ms | Median share to caregiver display 397 ms, response to child display 184 ms, and feedback to caregiver display 225 ms. Their 95th percentiles were 405, 205 and 251 ms on the demo Mac. |
| Original caption flow | `make empath-verify` | Two generated microphone phrases appeared 667 and 662 ms after the last detected speech frame. The private draft, partner reply, and revocation also passed. |
| Offline runtime recovery | [Recovery steps](OFFLINE-RUNTIME.md) | A fresh arm64 CPython 3.13 environment installed 24 locked distributions with outbound requests denied. The full app warmed the bundled Whisper model on the demo Mac. |
| Print preparation | Open the [P1S plate](../hardware/hw502-case/hw502-cradle-p1s.3mf) in Bambu Studio | The STEP and STL passed geometry checks. The 3MF reopened and sliced on the saved PLA profile. The [bench card](empath-hardware-card.pdf) shows the exact CAD and the rear opening. Actual PCB fit is pending. |
| Offline projection and playback | Open the [seven-slide PDF](empath-pitch-offline.pdf), [classroom video](empath-demo-backup.mp4) and [paper choice board](emexpress-paper-board.pdf) | The deck rendered seven 16:9 pages. The silent 1080p H.264 file decoded through all 27.4 seconds. It shows scripted sharing, response, feedback and revocation. The A4 paper board uses the same eight choices and feedback. Check playback on the venue display. |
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
