# EMpath hackathon submission

**Track** · Use the title in the organizer’s submission form. The supplied brief uses Human Intelligence.  
**Project** · EMpath, Understanding the unspoken

**Devpost opens at 9:00 a.m. and closes at noon Singapore time on Sunday, 29 November 2026.** The team confirmed a ten-slide limit. Prelims allow five minutes including the demo, followed by two minutes of Q&A. The opening slides give finalists five minutes to present and two minutes for Q&A. Use the 2026 organizer announcement for the entry link. The public event page calls the track Human-Centered Intelligence. [SUTD event page](https://root.sutd.edu.sg/WhatTheHack2026)

## Judge evidence

| Criterion | What to show |
| --- | --- |
| **Innovation · 5** | Show both directions on one turtle. A student asks what “Let’s wrap up soon” means, then chooses how to ask for a quieter place. The teacher responds and the student says whether the change helped. |
| **Scalability & feasibility · 5** | Demonstrate a local session with two roles. The sensor-free Mac fallback shows that text, symbols and confirmed sharing work without the turtle. A shared host and replaceable interface give a path to smartphone, smartwatch, assistive toy and dedicated AAC ports. The same labeled synthetic pulse rise produces different check-in decisions in the classroom and play fixtures. |
| **Presentation & pitch · 5** | Show an unshared draft, then deliberate Share, a concrete accommodation, and the child’s feedback. If showing a usable reading, identify **Live G9 sensor**. Name **Synthetic replay** whenever showing the controlled comparison. [Runbook](DEMO.md) · [Stage script](PITCH.md) |

## Devpost draft

**Title**  
EMpath — Understanding the unspoken

**Tagline**  
A talking turtle helps students ask what a teacher means and say what would help.

**Inspiration**  
Imagine a noisy classroom. A teacher notices an autistic child cover their ears and has to decide what to ask. Speech can be hard to access when a child needs support. We built a way for the child to answer, and for the adult to follow up.

**What it does**  
**EMpath / Listen** keeps the teacher’s original words available. The student can review what was said, see a suggested question when something is unclear, then ask it aloud. **EMsense / Quick Words** lets the student speak a phrase with a tap. Activity, room sound, turtle movement and optional pulse can offer a private check-in. The student can also open the board at any time. Sharing a message to the caregiver screen takes a separate confirmation. The teacher can offer a quieter place and the student can say whether it helped.

**How we built it**  
An ESP32-S3-BOX-3 carries touch, speaker audio, relative room sound, accelerometer readings and optional optical pulse from Bread G9 over USB. Local Whisper transcribes deliberate turtle clips on the Mac, where audio analysis measures delivery. An optional LLM receives the transcript, acoustic measurements and available context. Raw audio stays on the Mac after USB transfer. Browser Listen provides live captions and local cues. EMsense uses a decision tree fitted on generated examples to approximate a written policy for check-ins and phrase suggestions. Pulse use requires opt-in and steady optical contact for the resting baseline. Python serves the browser views and keeps the shared session in memory.

**What we tested**  
Automated checks covered the two roles, private drafts, explicit sharing, caregiver responses, student feedback and revocation. Bench tests verified BOX-3 touch, audio, movement and G9 samples. A steady fingertip yielded usable bench readings. Mounted contact remains open. A labeled 70 to 100 BPM replay exercised the automatic invitation. In nine matched scripted Listen cases, adding acoustics left local meaning and questions unchanged. The hosted context condition received the highest clarification score in that run. The stage roles are played by adult teammates. Participant outcomes and post-mount fit checks are pending. [Listen results](LISTEN-ABLATION.md)

**What’s next**  
Co-design a pilot with autistic people and caregivers. Ask whether the caregiver understood the intended need, whether the response helped, and whether the child felt in control. Explore ports for smartphones, smartwatches, other assistive toys and dedicated AAC devices. Keep participants’ existing communication tools available.

## Assemble and hand off

| Item | Ready when |
| --- | --- |
| Presentation | Open the [ten-slide pitch PDF](empath-pitch-offline.pdf) and [paper choice board](emexpress-paper-board.pdf) locally. The owner can edit the [Canva deck](https://www.canva.com/design/DAHcP7-6Eh0/QobrozbIk01wpfgwBtuPrg/edit). Rehearse both slots with the [stage script](PITCH.md). |
| Software | Record the exact release, startup command and test results. Launch a clean local room and the text-only fallback on the stage Mac. Keep both role windows ready. [Runbook](DEMO.md) |
| Hardware | Pack the turtle and BOX‑3 with the G9 optical sensor, spare USB data cables, and paper choice board. Recheck touch, audio and both browser views after the rig is moved. [Staging and evidence](STAGE-CHECK.md) |
| Evaluation | State which evidence is scripted, which came from a physical bench check, and which is future participant work. Report collected outcomes only. |
| Public package | Use scripted messages and images of consenting adults. Keep credentials, rehearsal room links, draft messages and personal records out of the bundle. Open attachments locally and check link visibility in the submission environment. |

Confirm the current Devpost event link and required fields with the participant announcement. Fill in team member names, attendance, device and AV rules, and whether the form accepts a PDF or requires a hosted deck. Confirm rules about pre-event work and AI disclosures. The team already has timestamped earlier EMpath hardware, speech and caregiver-flow work. Record the later caregiver and two-way changes with their timestamps so the organizer can determine what qualifies.

The choice board uses unmodified [OpenMoji PNGs](../empath/web/care-icons/README.md) under CC BY-SA 4.0. The browser uses Atkinson Hyperlegible Next under the bundled [SIL Open Font License](../empath/web/care-font/OFL.txt). Credit Whisper and other reused dependencies and model assets according to the submission requirements. Record AI help with coding, review and slide preparation if the form asks for it.

Use the [current ten-slide PDF](empath-pitch-offline.pdf) if the form accepts a file. If a URL is required, have the team owner grant the required judge access and check the link while signed out. The Canva editor is private. The [configured source repository](https://github.com/saumilthecode/empath-hackathon) returned HTTP 404 in the earlier anonymous check. Confirm the approved source-sharing route before submitting.

The designated team member submits through the confirmed organizer channel and keeps the submission timestamp, confirmation and exact filenames in the release notes.
