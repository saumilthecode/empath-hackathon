# EMpath hackathon readiness

## What we’re delivering

A caregiver-first demonstration for autistic children who sometimes have difficulty using speech. An adult teammate plays each role during the hackathon. The child can express a need directly. A caregiver can check what would help, offer a concrete accommodation, and hear whether it worked. The optional optical sensor can invite a private check-in.

The go/no-go decision covers the working prototype and local presentation package. Keep the [verification results](EVIDENCE.md) with the stage materials.

| Area | Deliverable and completion check | Starting evidence or dependency |
| --- | --- | --- |
| Software | Child choice board, editable local preferences, caregiver display with context, confirmed need, suggested support, caregiver action and child feedback. [Open the child view](http://127.0.0.1:8765/communicate) | Verified with live USB, without a sensor, and with the labeled synthetic baseline trigger. Checked explicit sharing, both feedback choices, revocation and both views at 320 pixels. |
| Hardware | Pack the ESP32-S3 DevKit-C v1.1, HW-502, breadboard, short jumpers, and two known data cables. Rehearse contact and calibration with the [one-page bench card](empath-hardware-card.pdf). [Hardware package](HARDWARE.md) | USB sample streaming demonstrated. Keep the optical sensor optional and bring the manual path. |
| 3D print | STEP, STL and a sliced Bambu P1S plate. [Cradle files](../hardware/hw502-case/README.md) | CAD and mesh inspection passed. The saved 3MF reopened and sliced as 47 layers without supports. Fit and strain relief still need a physical check. |
| LCD | Identify the exact model and rear connector before choosing the wiring. A verified unit can display short wearer prompts. | Optional. Rear photo and pin labels are pending. |
| Demo | [Scripted offline recording](empath-demo-backup.mp4), [two-context synthetic comparison](empath-same-pulse.png), and [paper choice board](emexpress-paper-board.pdf). [Runbook](DEMO.md) | Browser rehearsal and offline clip verified. The team still needs to rehearse the physical handoff and projector setup. |
| Evaluation | Adult role-play protocol, [printable role cards](empath-pilot-cards.pdf), offline facilitator form and comparative scorer. Record whether the intended need was understood and whether the caregiver adapted. [Evaluation](EVALUATION.md) | Listener and paired scorers verified with fixtures. No participant outcomes collected. |
| Pitch and slides | Seven-slide editable deck, speaker notes, [offline PDF](empath-pitch-offline.pdf), a 2:40 script and judge Q&A. [Pitch](PITCH.md) | Deck and PDF reviewed. The team still needs to rehearse aloud and confirm the organizer’s time limit. |
| Submission | Stage the Devpost draft, deck, source package and fallback media. [Submission checklist](SUBMISSION.md) | The registration email gives Sunday, 29 November at 1:00 p.m. Singapore time for Devpost. Confirm the exact event link, pitch length and prior-work rules. |
| Final review | Independent Astra Max review of the caregiver-first workflow and local presentation materials. [Verification results](EVIDENCE.md) | **PASS** for the wired prototype and local stage package. Check venue projection, spoken timing, sensor contact, and organizer requirements before presenting or submitting. |

## Demo scope

Use the Mac microphone and wired pulse board. Keep pulse optional, and show a labeled synthetic rehearsal if a repeatable automatic trigger is needed. The caregiver view shows context, a child-confirmed request, and a suggested or accepted action. The wider proof will come from a comparative participant study.

Keep Bluetooth, unverified buttons or vibration, motion and skin conductance, and the unconfirmed LCD outside the stage-critical path. The demonstration can use the breadboard if the cradle fit is still pending.
