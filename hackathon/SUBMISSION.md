# EMpath hackathon submission

**Track** · Use the title in the organizer’s submission form. The supplied brief uses Human Intelligence.  
**Project** · EMpath, Understanding the unspoken

**Devpost opens at 9:00 a.m. and closes at noon Singapore time on Sunday, 29 November 2026.** The team confirmed a ten-slide limit. Prelims allow five minutes including the demo, followed by two minutes of Q&A. Finals allow ten minutes and five minutes of Q&A. Use the 2026 organizer announcement for the entry link. The public event page calls the track Human-Centered Intelligence. [SUTD event page](https://root.sutd.edu.sg/WhatTheHack2026)

## Judge evidence

| Criterion | What to show |
| --- | --- |
| **Innovation · 5** | Show both directions on one turtle. A student asks what “Let’s wrap up soon” means, then chooses how to ask for a quieter place. The teacher responds and the student says whether the change helped. |
| **Scalability & feasibility · 5** | Demonstrate one local session with two roles. A caregiver can share the activity and record an observed cue. The child controls what they share, including a saved communication preference. Symbols and text work without microphone, pulse hardware or venue Wi-Fi. The same labeled synthetic pulse rise can prompt a private offer during a noisy class or leave play uninterrupted. The manual board stays available in both. |
| **Presentation & pitch · 5** | Show an unshared draft, then deliberate Share, a concrete accommodation, and the child’s feedback. If showing a usable reading, identify **Live G9 sensor**. Name **Synthetic replay** whenever showing the controlled comparison. [Runbook](DEMO.md) · [Stage script](PITCH.md) |

## Devpost draft

**Title**  
EMpath — Understanding the unspoken

**Tagline**  
A talking turtle helps students ask what a teacher means and say what would help.

**Inspiration**  
Imagine a noisy classroom. A teacher notices an autistic child cover their ears and has to decide what to ask. Speech can be hard to access when a child needs support. We built a way for the child to answer, and for the adult to follow up.

**What it does**  
Tap Listen while a teacher speaks and the turtle offers a question the student can review privately or ask aloud. Quick Words lets the student speak a phrase with a tap. Sharing it to the caregiver screen takes a separate confirmation. The teacher can offer a quieter place and the student can say whether it helped. The EMexpress browser also supports symbols, typing and reviewed speech. EMsense can offer a private check-in using activity, room sound, movement of the turtle and optional pulse. The student can choose **Check in** at any time.

**How we built it**  
An ESP32-S3-BOX-3 carries touch, speaker audio, relative room sound, accelerometer readings and optional optical pulse from Bread G9 over one USB data cable. Local Whisper on the Mac transcribes intentional clips. Acoustic DSP extracts cues about pitch, pauses and pace. Listen can use local rules or an enabled LLM provider that receives the transcript, acoustic measurements and available context. Audio stays on the Mac after USB transfer. EMsense uses a decision tree fitted to 8,000 generated examples to decide whether to invite the wearer to check in and which phrases to suggest. A wearable pulse baseline requires opt-in and steady optical contact. Python serves the two browser views and keeps the shared session in memory.

**What we tested**  
Automated checks covered the two roles, private drafts, explicit sharing, caregiver responses, student feedback and revocation. Twenty scripted two-window exchanges had a median of 397 ms from Share to caregiver display on the demo Mac. Bench tests verified BOX-3 touch, audio, movement and live G9 samples. A separate labeled 70 to 100 BPM replay exercised the automatic invitation. The stage roles are played by adult teammates. Participant outcomes and post-mount fit checks are pending.

**What’s next**  
Co-design a pilot with autistic people and caregivers. Ask whether the caregiver understood the intended need, whether the response helped, and whether the child felt in control. Keep participants’ existing communication tools available.

## Assemble and hand off

| Item | Ready when |
| --- | --- |
| Presentation | Open the [caregiver pitch PDF](empath-pitch-offline.pdf) and [paper choice board](emexpress-paper-board.pdf) locally. Rehearse the five-minute preliminary and ten-minute final using [stage script](PITCH.md). |
| Software | Record the exact release, startup command and test results. Launch a clean local room and the text-only fallback on the stage Mac. Keep both role windows ready. [Runbook](DEMO.md) |
| Hardware | Pack the turtle and BOX‑3 with the G9 optical sensor, spare USB data cables, and paper choice board. Recheck touch, audio and both browser views after the rig is moved. [Staging and evidence](STAGE-CHECK.md) |
| Evaluation | State which evidence is scripted, which came from a physical bench check, and which is future participant work. Report collected outcomes only. |
| Public package | Use scripted messages and images of consenting adults. Keep credentials, rehearsal room links, draft messages and personal records out of the bundle. Open attachments locally and check link visibility in the submission environment. |

Confirm the current Devpost event link and required fields with the participant announcement. Fill in team member names, attendance, device and AV rules, and whether the form accepts a PDF or requires a hosted deck. Confirm rules about pre-event work and AI disclosures. The team already has timestamped earlier EMpath hardware, speech and caregiver-flow work. Record the later caregiver and two-way changes with their timestamps so the organizer can determine what qualifies.

The choice board uses unmodified [OpenMoji PNGs](../empath/web/care-icons/README.md) under CC BY-SA 4.0. The browser uses Atkinson Hyperlegible Next under the bundled [SIL Open Font License](../empath/web/care-font/OFL.txt). Credit Whisper and other reused dependencies and model assets according to the submission requirements. Record AI help with coding, review and slide preparation if the form asks for it.

**Link check, 29 November.** The [team Google Slides draft](https://docs.google.com/presentation/d/1dI4jIujyuXwmvyhtrsfEwGyTzmJ0ZG0vQAsxVxsjnFI/edit) exported a PDF without credentials. Its ten slides use older caregiver-flow copy. Use the [current seven-slide PDF](empath-pitch-offline.pdf) when the form accepts a file. If it requires a URL, have the team owner host the current version and check it while signed out. The [configured source repository](https://github.com/saumilthecode/empath-hackathon) returned HTTP 404 to an anonymous request. Arrange the required judge access or attach an approved source snapshot, then verify access again.

The designated team member submits through the confirmed organizer channel and keeps the submission timestamp, confirmation and exact filenames in the release notes.
