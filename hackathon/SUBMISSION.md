# EMpath hackathon submission

**Track** · Use the title in the organizer’s submission form. The supplied brief uses Human Intelligence.  
**Project** · EMpath, a two-way conversation aid

The organizer’s 17 November registration confirmation gave a **Devpost deadline of Sunday, 29 November 2026 at 1:00 p.m. Singapore time**, with judging from 2:30 to 5:00 p.m. and top-five presentations from 5:30 to 6:30 p.m. Check the participant announcements and confirmed submission link before uploading. [SUTD event page](https://root.sutd.edu.sg/WhatTheHack2026)

## Judge evidence

This is a team crosscheck against the supplied judging slide. Judges assign the actual scores.

| Criterion | What to show | Evidence and boundary |
| --- | --- | --- |
| **Innovation · 5** | Name the problem clearly. In a work session, “Let’s wrap up soon” leaves the timing open. The listener wants the exact time and then a quieter place to finish. Both people contribute to the resolution. | The example covers understanding and expression in the same exchange. It illustrates a concrete communication barrier for people who want this kind of support. The team has scripted evidence. Co-design and participant testing are planned. |
| **Scalability & feasibility · 5** | Explain the distinctive workflow and the constraints it handles. Keep the exact original beside a private editable question, then show the partner’s reply and a message-specific acknowledgement. Reuse the Mac, touch device and USB stick as alternate ways into that exchange. | Apple Live Speech offers typed and saved phrases. TD Snap offers symbols, speech, repair phrases and alternate access. EMpath demonstrates a paired clarification and reply workflow with those approaches as useful complements. Its local two-view setup can run with typed text and symbols if either device or speech processing is unavailable. [Apple Live Speech](https://support.apple.com/en-au/105018) · [TD Snap](https://www.tobiidynavox.com/pages/td-snap) · [Observed plain-text comparison](FEASIBILITY.md) |
| **Presentation & pitch · 5** | Finish the exchange live. Show the unchanged original, edit the proposal, share deliberately, receive and acknowledge the answer, and express a need. Explain one data path from input through private review to the other person’s screen. | Fresh browser contexts completed the staged exchange and protected both drafts before Share. The physical joystick moved focus and selected a control. BOX-3 touch, sharing and playback worked in bench checks, with one successful short mic probe. The credit and test notes below identify the limits of the prototype. [Runbook](CONVERSATION.md) · [Stage cues](TWO-WAY-DEMO-CUES.md) |

## Devpost draft

**Title**  
EMpath — A two-way conversation aid

**Tagline**  
Help each person say what they mean and ask what they heard.

**Inspiration**  
At the end of a work session, “Let’s wrap up soon” can leave a person unsure when they have to stop. They may also want to ask for more time or a quieter place and have difficulty finding the words. We built EMpath for autistic people who want optional support with either direction of that exchange and for the people speaking with them.

**What it does**  
Two people join one local conversation. Either can open an incoming message, see the exact words and review an editable clarification question. The speaker supplies the answer. For expression, a person can type, choose symbols or record a short clip, then review or edit the draft and choose Share. A message-specific **I got it** lets the other person acknowledge the words. A clear refusal stays in a private, read-only review.

**How we built it**  
A Python server hosts two browser views and an in-memory conversation. The language assistant drafts bounded suggestions. The browser holds drafts privately until Share. The Mac transcribes deliberate clips locally with Whisper and plays optional speech. A paired ESP32-S3-BOX-3 adds touch, Quick words, microphone and speaker. A second ESP32-S3 presents as a USB keyboard so a joystick can move focus or select a control. Two browser windows offer the exchange using ordinary keyboard input.

**What we tested**  
An automated two-view rehearsal checked the visible original, private edits, explicit sharing, the partner’s answer, two acknowledgements, and a request to finish somewhere quieter. Browser checks also covered preserving private drafts while changing modes and a synthetic short recording. The physical joystick changed browser focus and selected a control. Bench checks exercised BOX-3 touch, draft sharing, and audible playback. A short microphone probe succeeded after the codec fix. These are prototype checks. Participant testing is planned.

**What’s next**  
Co-design a paired evaluation with autistic participants and their conversation partners. Let people choose their preferred communication tools and compare short exchanges with and without EMpath support. Check whether each person can state the intended meaning, how many clarification turns it takes, and how much effort each person reports.

## Assemble and hand off

| Item | Ready when |
| --- | --- |
| Presentation | Open the [pitch PDF](../output/pdf/EMpath-two-way-pitch.pdf) and [project poster](../output/pdf/EMpath-two-way-poster.pdf) locally. Match timing to the organizer’s confirmed slot and rehearse with [stage cues](TWO-WAY-DEMO-CUES.md). |
| Software | Record the exact release, startup command and test results. Launch a clean local room and the text-only fallback on the stage Mac. Keep both role windows ready. [Runbook](CONVERSATION.md) |
| Hardware | Pack the stocked BOX-3, joystick rig, data and spare USB cables, and paper choice board. Recheck the joystick and both views after the rig is moved. [Staging and evidence](CONVERSATION.md) |
| Evaluation | State which evidence is scripted, which came from a physical bench check, and which is future participant work. Report collected outcomes only. |
| Public package | Use scripted messages and images of consenting adults. Keep credentials, rehearsal room links, draft messages and personal records out of the bundle. Open attachments locally and check link visibility in the submission environment. |

Confirm exact submission fields, attendance, device and AV rules, the pitch and Q&A lengths, and whether backups are allowed. Confirm rules about pre-event work and AI disclosures. The team already has timestamped earlier EMpath hardware, speech and caregiver-flow work. Record the later two-way changes with their timestamps so the organizer can determine what qualifies.

The choice board uses unmodified [OpenMoji PNGs](../empath/web/care-icons/README.md) under CC BY-SA 4.0. The browser uses Atkinson Hyperlegible Next under the bundled [SIL Open Font License](../empath/web/care-font/OFL.txt). Credit Whisper and other reused dependencies and model assets according to the submission requirements. Record AI help with coding, review and slide preparation if the form asks for it.

The designated team member submits through the confirmed organizer channel and keeps the submission timestamp, confirmation and exact filenames in the release notes.
