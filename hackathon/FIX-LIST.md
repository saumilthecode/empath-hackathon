# EMpath fix and review checklist

> **Keep working when replies are pending.** If nobody replies, continue implementing and verifying every in-scope item you can complete. Keep working on other items while a required decision, approval, or hands-on check is pending. Record what is blocked and what would unblock it.
>
> **Final review gates.** Run independent reviews against the judging rubric with GLM 5.3 Flash, Claude Opus 5.5 in Claude Code, Gemini Neon in `agy`, GPT-6.2 Astra, and GPT-6.2 Sol. Use high reasoning or higher where supported. If a reviewer finds an actionable flaw, fix it, rerun the relevant checks, and repeat the review. Keep any blocked gate open and record what it needs. The checklist is complete when the implementation checks pass, all five review gates clear, and all actionable findings are resolved.

The software demo uses the live communication exchange and labeled pulse replay. The paired BOX‑3 supplied live G9 samples. The earlier fingertip bench check reached a steady estimate. The final contact, mounting and port-change checks need a hands-on operator. [Bench evidence](EVIDENCE.md)

## SUTD software pass

- [x] Use Listen and Quick Words as the two wearer-facing capabilities. Move USB, model configuration, calibration and replay under Operator tools.
- [x] Keep recognition cancellation responsive. Exercise refusals, unfamiliar indirect requests, the same transcript with different delivery and context, and noisy or empty clips.
- [x] Use the fitted decision tree for live and replay evidence. Label pulse, sound and movement sources independently. Pause automatic invitations around audio and private drafts.
- [x] Check Chrome and WebKit in all three demo modes, both touchscreen fixtures, and the ten-slide stage files. [Commands and acceptance checklist](SUTD-HANDOFF.md)

## Fix before the next rehearsal

- [x] **Unify the browser app.** Captions, Quick Words and Conversation share Atkinson Next, the green-and-white palette, navigation and control styles. Text draft and Listener Study use the same styles. The main pages reflow at 320 CSS pixels with enlarged text. Switching tools retains the active unsent Quick Words draft in the wearer’s tab and closes the old caregiver view. [Browser styles](../empath/web/style.css)
- [x] **Make Pulse useful in Quick Words.** The wearer can enable Pulse before opening a caregiver view, see contact guidance and set a resting baseline. A sustained rise can offer a private check-in with a shortcut to the same message tiles. The browser test reached 100 BPM from the labeled 70 BPM replay without moving the tiles or keyboard focus. The mounted contact check stays on the physical fit list. [Pulse reader](../empath/pulse.py)
- [x] **Verify USB recovery in software.** The moved-port fixture reconnects the same identity beside a spare ESP32 and recovers Listen, Quick Words and fresh pulse samples. Duplicate USB identities leave the bridge waiting. The physical port-change drill is below. [USB bridge](../empath/box3.py)
- [x] **Finish the 320 × 240 touchscreen emulation.** GT911 and TT21100 matched 16 reference screens. The first Listen question is visible on arrival. The fixtures check the 30-word AI limit, full transcript and optional tone, long words, both scroll bounds, and fixed choices across changing context. [Firmware checks](../firmware/box3_conversation/tests/README.md)
- [x] **Make slow Listen requests easy to leave.** A blocked provider produced a local suggestion after 9.50 seconds in the local test. Cancel returns to Home and an old reply cannot reopen the canceled review. [Listen handling](../empath/talk_box.py)

## Review before judging

- [x] **Tone and Listen privacy checks.** Mocked feedback covers the same phrase in approving, conflicting and missing context, warm, playful, urgent, serious, frustrated and unclear delivery, explicit refusal, negation, quiet and noisy inputs, the 30-word limit and cancellation. The caregiver payload stays empty during review and discard. Explicit share sends the selected question as message text. [Listen tests](../empath/test_listen_feedback.py) · [Private share test](../empath/test_listen_transcript.py)
- [ ] **Physical recovery and mounted fit.** With the demo tab open and a spare ESP32 attached, move the BOX‑3 to another data port and time recovery of Listen, Quick Words and G9 samples. Hold a fingertip on the optical sensor until the estimate steadies. Lift it and check the estimate clears, then verify recovery. Repeat after fitting the board in the plush. Check thumb reach, fabric noise, mic and speaker. The built-in mic is the stage input because HW‑485 A0 clipped. [Physical acceptance procedure](../hardware/plush-turtle/README.md#usb-recovery-and-mounted-pulse-checks)
- [ ] **Profile live movement before tuning.** Capture raw readings and the fraction that reach 100 while holding, walking, gently rocking and deliberately moving the turtle. The present scale reaches 100 at 25 mg. [SUTD checklist](SUTD-HANDOFF.md#physical-acceptance-at-sutd)
- [ ] **Venue rehearsal.** Run the five-minute talk and two-person exchange on the actual projector. Verify the wearer’s private screen stays off the projector. Try a hardware interruption and run the offline backup. Use the labeled replay for the timed pulse scene. [Demo runbook](DEMO.md)
- [x] **Remake the ten-slide pitch.** The editable Canva deck follows Taty Studio’s Green Monochromatic template. The offline PDF includes actual firmware renders, browser captures and labeled replay. The five-minute script includes the sensor-free fallback, a ten-second USB cutoff, and a short offline recording. [Canva](https://www.canva.com/design/DAHcP7-6Eh0/QobrozbIk01wpfgwBtuPrg/edit) · [Projection deck](empath-pitch-offline.pdf) · [Pitch script](PITCH.md)
  - **Story.** Connect the Human Intelligence theme to one classroom exchange. Name the target audience, show how Listen and Quick Words work on the same turtle, then cover what the MVP does today, its potential impact, and what the team would test next. Introduce the team aloud and list members in Devpost.
  - **Visuals.** Use the template’s restrained palette and type. Label the plush reference, team bench photo, actual review screens and synthetic replay.
  - **Technical language.** Use local Whisper ASR, acoustic DSP and prosody, context-aware LLM feedback, adaptive AAC, multimodal sensor fusion, PPG signal-quality gating, and a decision tree trained on synthetic data where they describe the implementation. Tie each term to something the audience can see in the demo.
- [ ] **Confirm Devpost and judge access.** Confirm the current entry link, eligibility, team names and accessibility of the submitted links. Use the ten-slide PDF when attachments are accepted. Devpost opens at **9 a.m.** and closes at **noon SGT on 29 November**. Prelims are **5 minutes including demo + 2 minutes Q&A**. Finals are **10 minutes + 5 minutes Q&A**. [Submission handoff](SUBMISSION.md)

## Local test and emulation plan

| Surface | Verified now | Add next |
| --- | --- | --- |
| Server and serial | `python3 -m unittest discover -s empath` passed **88 tests**, including moved-port recovery beside a spare, optical signal quality, cancellation and pulse/Listen privacy. | Time a physical replug to a different Mac port next to the spare. |
| Browser and replay | Chrome and WebKit passed the labeled **70→100 BPM** replay, manual and communication-only exchanges, keyboard sharing and 320px enlarged-text reflow. A fixture verified stable G9 display, contact-loss blanking and recovery. | Rehearse a timed handoff with a caregiver window and a wearer using the real turtle. |
| Embedded UI | Sixteen 320 × 240 screen references passed on GT911 and TT21100 fixtures. This includes Listen, scroll bounds, live and replay pulse, check-in, and both All Words pages. | Check reach, voice and optical contact on the mounted BOX‑3. |

## Rubric review

- **Innovation.** Show the same words in two contexts and let the wearer choose what to ask or say next.
- **Scalability and feasibility.** Show one BOX‑3 USB connection, the Mac inference path, and the labeled replay or manual fallback.
- **Presentation and pitch.** Run the live exchange from a fresh session. Record the recovery time and any failed step for the next review.

| Reviewer | Initial to follow-up | Local findings resolved |
| --- | --- | --- |
| GLM 5.3 Flash Max via ZCode | 10 → **11/15** | Exact caregiver payload checks closed the Listen disclosure finding. The rendered deck, labeled replay and timed fallback cleared the local stage package. |
| Claude Opus 5.5 High via Claude Code | 11 → **12/15** | Reviews covered invitation visibility, scoped disclosure, draft navigation, contact-loss feedback, the AAC and wearable comparison, and stage labels. |
| Gemini 4 Neon XHigh via `agy` | 10 → **11/15** | The replay-led package cleared after the browser and deck checks. The final review accepted the product comparison and the ten-second cutoff. |
| GPT‑6.2 Astra Max | 12.5 → **13/15** | Independently reran both browsers, checked the visible invitation marker in forced colors, confirmed both native fixtures and rendered the matching Listen and replay slides. |
| GPT‑6.2 Sol High | 13 → **13.25/15** | Independently verified fixed tile positions at enlarged text and private draft recovery without restoring an old caregiver link or previously shared text. |

The reviews cleared the local demo. Final mounted pulse, physical USB recovery, projector timing, participant outcomes and organizer access are still open. The BOX‑3 was paired and supplying samples when the operator stepped away. The judged pulse sequence uses the labeled replay.
