# EMpath hackathon pitch

One turtle helps autistic people ask what someone means and say what would help.

**Prelims** · Five minutes including the live demo, followed by two minutes for questions. **Finals** · Five minutes including the demo, followed by two minutes for questions. The stage deck has ten slides.

Open the [offline projection PDF](empath-pitch-offline.pdf) full-screen. The original editable template is in [Canva](https://www.canva.com/design/DAHcP7-6Eh0/QobrozbIk01wpfgwBtuPrg/edit).

## Short pitch

In a noisy classroom, a teacher says “Let’s wrap up soon.” The turtle shows the exact words and helps a student ask when they need to stop. If the student wants to finish somewhere quieter, they can share that through the same touchscreen. The teacher sees the student’s confirmed message and offers a change. An optional sensor check-in gives the student another way into the exchange.

## Five-minute preliminary pitch

Use two consenting adult teammates to play the student and teacher. Introduce the people on stage by name. Set up the BOX-3 and an extended display before the clock starts. Leave the projector on the deck until the handoff, then project only the caregiver window. The browser backup runs in a fresh sensor-free session. [Operator setup](DEMO.md)

| Clock | Screen | Speaker and operator |
| --- | --- | --- |
| 0:00–0:20 | 1 · EMpath | Introduce the team and hold up the prototype. “For some autistic students, access to speech changes during the day. EMpath gives a student and teacher another way to check what each person means and try an adjustment.” |
| 0:20–0:40 | 2 · A classroom, two questions | The teacher says, “Let’s wrap up soon.” The student wants a finish time and a quieter place to work. |
| 0:40–0:55 | 3 · One turtle, two tools | Point out Listen and Quick Words. Hold up the physical unit alongside the labeled plush design reference. |
| 0:55–1:38 | 4 · Listen | The student taps **Listen**, the teacher repeats the line, and the student taps **Done**. Review the question. Ask it aloud and have the teacher confirm, “You have two minutes.” |
| 1:38–1:50 | 5 · Listen on the turtle | “The Mac transcribes the turtle’s short clip and measures delivery. Browser Listen gives live captions and local cues.” |
| 1:50–3:15 | 6 · Quick Words and caregiver view | Teacher shares **Noisy classroom**. Show the caregiver window waiting. Tap **Quick Words → Too loud** on the BOX‑3. Open **All Words** if needed. After the phrase plays, choose **Share to Mac → Share**. The teacher offers a quieter place. The student chooses **Hear reply**, then **That helped**. End sharing. |
| 3:15–3:55 | 7 · A private check-in | “The turtle measures room sound and movement. A fingertip sensor can add pulse if the student opts in. EMsense can offer a choice privately. The student can dismiss it or open the board any time.” |
| 3:55–4:12 | 8 · What changes | Point out one difference from a caption or a sensor alert. The student gets a question they can ask or a check-in they control. |
| 4:12–4:45 | 9 · Where it can run | “Today we have one USB-connected BOX‑3 and a Mac. The browser board can send a request silently. On the turtle, Quick Words plays through the speaker. The caregiver screen shows the student's confirmed requests. We’ll compare the experience with the student’s usual tools.” |
| 4:45–5:00 | 10 · Back to the classroom | Repeat the student’s question about a quieter place and thank the judges. Open the two-minute Q&A. |

**Time cuts.** If Listen is still processing at 1:30, cancel and use slide 4. Begin the caregiver exchange by 1:50. If the physical handoff stalls for ten seconds, use **Check in → Choose a message** in the browser. If projection or the app fails, narrate the [25-second recorded rehearsal](empath-demo-backup.mp4) or use slide 6. Reach the sensor explanation on slide 7 by 3:15.

Slide 3 labels the plush as a design reference. Slides 4 and 6 show firmware and browser captures. Slide 7 explains the live sensor inputs and the wearer’s choices. The small timing figure on slide 9 measures browser propagation after Share on one Mac. [Bench and timing evidence](EVIDENCE.md)

For a short second exchange, show the student correcting an offer that missed what they needed. [When the first offer misses](DEMO.md#when-the-first-offer-misses)

### Final round

Use the same five-minute script and leave two minutes for Q&A. The organizer's opening slides list a seven-minute maximum for the booth and five minutes plus two for finals.

### Turtle speech and sensor comparison

1. Use the [controlled Listen comparison](LISTEN-ABLATION.md) before the talk. Follow one exact transcript across the four input configurations. “Okay” received a more specific question with the hall-practice offer in context. Adding acoustic measurements kept the local meaning and question the same. Use **Ask aloud** in the live classroom exchange to put the question to the speaker.
2. Use **Check-in diagnostics** to show the live microphone and movement measurements. If the wearer opts in and places a fingertip on G9, show the raw pulse waveform and signal quality. Use **Check in** if the room is already loud or if the automatic invitation takes too long. [Live demo sequence](DEMO.md#live-turtle-sensors)
3. Use **Quick words → Too loud** on the turtle. Let it speak the selected phrase. For the caregiver handoff, choose **Share to Mac**, confirm, and have the caregiver offer a quieter place. The student can hear the reply and give feedback on the turtle. [Turtle assembly and test](../hardware/plush-turtle/README.md)

### 90-second booth version

| Time | Speaker and operator |
| --- | --- |
| 0:00–0:15 | “A classroom gets loud. A student wants a quieter place but needs another way to tell their teacher. EMpath lets them choose a symbol or type a message.” |
| 0:15–0:55 | Start with the caregiver view waiting. The student selects **Too loud**, then shares it. The caregiver offers a quieter space and the student answers **That helped**. Pause briefly on the feedback. |
| 0:55–1:15 | “The child can open the board any time. The optional fingertip sensor can also offer a private check-in. With steady fingertip contact, we can check whether the sensor has a usable pulse estimate.” Show slide 7 if a display is available. |
| 1:15–1:30 | “We tested the exchange from both views. Next we’ll measure whether it helped adult role-play pairs get the intended need across and offer the right support.” |

## Judge Q&A

**How does this compare with a symbol board or a wearable alert?**

TD Snap already offers symbol-based AAC and text-to-speech. Apple Watch can notify its wearer when their heart rate stays beyond a chosen threshold. In EMpath’s classroom exchange, a private check-in offers phrases, the student chooses one and confirms before it reaches the caregiver screen, and the caregiver can offer a change that the student evaluates. The proposed paired pilot would test whether that exchange helps people get the support they asked for. [TD Snap](https://www.tobiidynavox.com/pages/td-snap) · [Apple Watch heart rate notifications](https://support.apple.com/en-us/120276) · [Pilot protocol](EVALUATION.md)

**What does Listen send off the Mac?**

Browser Listen uses local Whisper and cue rules for live captions. Turtle Listen records a deliberate clip and extracts richer delivery measurements on the Mac. An enabled LLM provider can receive the transcript and available context, including up to four recent Listen turns, a caregiver reply, activity and preference. The optional acoustic-enhanced mode also sends delivery measurements. Raw audio stays local. Provider rejection or timeout uses local rules. A suggestion about tone is tentative.

**Does acoustic information improve the interpretation?**

The local comparison kept each Whisper transcript fixed across nine scripted cases. Acoustics changed none of the 18 matched meaning and question comparisons. In one GPT‑6.2 Sol pass, context alone scored 16/18 for clarification, and adding acoustics brought it to 11/18. For example, adding acoustics led the model to treat an undecided “Okay” as agreement. These are engineering results from scripted examples. [Results and reproduction](LISTEN-ABLATION.md)

**How does the word board choose its suggestions?**

The current prototype applies explicit rules to live room sound level, device movement, activity and optional optical pulse with a usable signal. It can offer a private check-in with four phrases. **All words** and a fixed-order setting remain available. How often its prompts are useful to people is an open pilot question. [Live sensing](DEMO.md#live-turtle-sensors)

**What exactly does the pulse signal tell you?**  
With usable contact, EMsense can compare the current pulse estimate with a resting measurement after opt-in. A sustained rise can offer a private check-in. Sound, movement and the current activity affect the next choice. The child decides what to share about their experience. [Bench evidence](EVIDENCE.md#physical-box-3-regression-check)

**What if a child does not want to wear it, or cannot read the labels?**  
The manual path and choice board work independently of the sensor. Large symbols and short labels offer multiple ways to navigate the board. Keep the child’s established communication methods available. Validate symbol comprehension and access preferences with intended users during later evaluation.

**Who sees the information?**  
The caregiver view shows the current activity, any cue the caregiver entered, and the exact message the student chose to share. The student decides whether to attach a preference or pulse observation. The student can hide their message and its attachments or end the session.

**How will you know if this helps?**  
In a paired adult pilot, counterbalance the order of two communication tasks. Ask whether the caregiver understood the intended need and chose an appropriate action. Also record time to confirmed understanding and the participant’s sense of control. A separate check-in pilot measures whether the invitation was welcome. The current automated checks and scripted rehearsal show the system works through the demo steps. Work with children would require its own consent, assent and accessibility process.

**Which hardware is on the table?**  
The turtle’s ESP32‑S3‑BOX‑3 supplies the touchscreen, microphone and speaker. A PulseSensor.com optical sensor connects to G9 on its Bread dock. One data cable links the BOX‑3 to the Mac. The spare DevKit is available for the optional joystick.

**How could this work on other devices?**

The Mac hosts processing and the communication session. The BOX‑3 is the current hardware interface, and the sensor-free browser path already runs the same phrase selection, confirmation and caregiver exchange. Smartphones, smartwatches, other assistive toys and dedicated AAC devices are future ports. Each needs input and output adapted to its form.

**How does this fit the challenge?**  
The Human Intelligence prompt asks for technology that improves everyday life and bridges communication gaps. This demo focuses on a common home or school interaction with a concrete test of whether the need was understood and acted on. Use the questions underneath each rubric heading when discussing problem definition, differentiation and technical execution.
