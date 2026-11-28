# EMpath hackathon pitch

**Understanding the unspoken**  
One turtle that helps autistic children understand what someone said and communicate what would help them.

**Prelims** · Five minutes including the live demo, followed by two minutes for questions. **Finals** · Ten minutes including the demo, followed by five minutes for questions. The slide limit is ten. This stage deck uses seven.

Open the [local projection PDF](empath-pitch-offline.pdf) full-screen. The [editable local source](empath-pitch.html) uses the project font and bundled images. The [team Google Slides draft](https://docs.google.com/presentation/d/1dI4jIujyuXwmvyhtrsfEwGyTzmJ0ZG0vQAsxVxsjnFI/edit) has a different ten-slide sequence and describes the working caregiver handoff as future work. The timing below follows the local PDF.

## Short pitch

In a noisy classroom, a teacher says “Let’s wrap up soon.” The turtle shows the exact words and helps a student ask when they need to stop. If the student wants to finish somewhere quieter, they can share that through the same touchscreen. The teacher sees the student’s confirmed message and offers a change. An optional sensor check-in gives the student another way into the exchange.

## Five-minute preliminary pitch

Use two consenting adult teammates to play the student and teacher. Introduce the people on stage by name. Set up the BOX-3 and an extended display before the clock starts. Leave the projector on the deck until the handoff, then project only the caregiver window. The browser backup runs in a fresh sensor-free session. [Operator setup](DEMO.md)

| Clock | Screen | Speaker and operator |
| --- | --- | --- |
| 0:00–0:25 | 1 · EMpath | Introduce the team. Hold up the actual prototype. “Some autistic students can talk comfortably at one moment and want another way to communicate the next. Our turtle helps a student ask what someone means, then tell them what would help. Two of us will act out the exchange.” |
| 0:25–0:55 | 2 · Classroom | Teacher says, “Let’s wrap up soon.” Pause. “Does that mean pencils down now, or do I have time for one more line? At the same time, my teacher may see me cover my ears and wonder what I want. There are two people here with questions. Each can ask the other.” |
| 0:55–1:50 | 3 · Listen, then the physical turtle | The student taps **Listen**, the teacher repeats the line and the student taps **Done**. Read the question actually shown, or ask in the student’s own words. The teacher answers, “You have two minutes.” “Whisper transcribes that short clip on the Mac. Acoustic signal processing measures delivery, such as pace and pauses. The suggested question is private until I choose **Ask aloud**. Only the teacher knows how much time I have.” |
| 1:50–3:15 | 4 · Quick Words, then caregiver projection | Teacher shares **Noisy classroom**. Show the caregiver window waiting. The student taps **Quick words → Too loud** on the BOX-3. If the tile is absent, open **All words**. Let the turtle speak, then pause on the still-waiting caregiver screen. Choose **Share to Mac → Share**. The teacher reads the confirmed request, selects **Offer a quieter space** and points to a quieter table. Student opens **Feedback**, chooses **Hear reply**, then **That helped**. Read the received feedback aloud. End sharing. |
| 3:15–3:55 | 5 · Optional check-in | “Here’s the optical sensor on the table. We wired it to G9. The wearer can enable Pulse and set a resting baseline with steady contact. Now consider a *synthetic replay* from 70 to 100. In a noisy class, with the turtle still, it can offer quieter words. During active play, with the turtle moving, the same pulse can leave the board alone. The microphone measures room level, and the accelerometer measures the turtle. The student can dismiss the invitation.” |
| 3:55–4:30 | 6 · Feasibility | “The same Mac runs both views. In 20 scripted exchanges, the shared message appeared on the caregiver screen in a median 397 milliseconds. The browser can also handle the whole handoff with symbols and text. That lets us try the workflow on an existing computer before asking a school to take on special hardware.” |
| 4:30–4:55 | 7 · Pilot and close | “We want to know whether the student got the change they asked for. We’ll invite adult pairs to use their usual communication methods and then try EMpath, varying the order. We’ll record what the teacher understood, what they actually offered, and whether the student felt in control. We have engineering checks today. Testing with participants comes next.” |
| 4:55–5:00 | Hold slide 7 | Thank the judges and open the two-minute Q&A. |

**Time cuts.** If Listen is still processing at 1:30, cancel and use the labeled firmware screen on slide 3. Begin the caregiver exchange by 1:50. If the physical handoff stalls for ten seconds, switch immediately to **Check in → Choose a message** in the browser. If the browser or projection is unavailable, narrate the [25-second recorded software rehearsal](empath-demo-backup.mp4) or use the two screenshots on slide 4. Start slide 5 at 3:15. The source label stays visible whenever a replay is shown.

The slides use a plush reference from the team’s deck, a team photograph of the optical sensor, a production firmware render from the locally transcribed classroom clip, and captured browser states. The slide 5 frames came from the same 100 BPM replay while switching between the two simulated sound and movement presets. On slide 6, the median applies to browser propagation from Share to display. [Bench and timing evidence](EVIDENCE.md)

### Ten-minute final

Use the same seven slides. Spend 0:00–1:00 on the classroom scene, 1:00–3:00 on Listen including the same words in a second context, 3:00–5:00 on the live caregiver exchange, and 5:00–7:00 on the labeled pulse comparison below. At 7:00–8:30 show the sensor-free board and explain one-Mac deployment. Use 8:30–9:50 for the pilot and its outcome criteria. Close by 10:00 and take the five-minute Q&A.

### Turtle speech and sensor comparison

1. On the turtle, choose **Listen**. Record “The poster printed correctly. Yeah, that’s great.” In a second clip, record “The printer jammed. Yeah, that’s great.” Deliver the last line the same way in both clips. Compare the suggestions and use **Ask aloud** to check with the speaker.
2. Keep **Synthetic replay** visible in the **Pulse** panel after the pulse rises. With **Noisy classroom** selected, introduce sound near the still turtle and show the private invitation. Then make the room quiet, switch the caregiver activity to **Playtime**, and gently move the turtle. Compare the decision at the same pulse with live sound and motion. [Live demo sequence](DEMO.md#live-turtle-with-pulse-replay)
3. Use **Quick words → Too loud** on the turtle. Let it speak the selected phrase. For the caregiver handoff, choose **Share to Mac**, confirm, and have the caregiver offer a quieter place. The student can hear the reply and give feedback on the turtle. [Turtle assembly and test](../hardware/plush-turtle/README.md)

### 90-second booth version

| Time | Speaker and operator |
| --- | --- |
| 0:00–0:15 | “A classroom gets loud. A student wants a quieter place but needs another way to tell their teacher. EMpath lets them choose a symbol or type a message.” |
| 0:15–0:55 | Start with the caregiver view waiting. The student selects **Too loud**, then shares it. The caregiver offers a quieter space and the student answers **That helped**. Pause briefly on the feedback. |
| 0:55–1:15 | “The child can open the board any time. The optional fingertip sensor can also offer a private check-in. We replayed the same simulated signal during class and play, and the student shared different answers.” Show the [two-context image](empath-same-pulse.png) if the display is available. |
| 1:15–1:30 | “We tested the exchange from both views. Next we’ll measure whether it helped adult role-play pairs get the intended need across and offer the right support.” |

## Judge Q&A

**How does this compare with a symbol board or a wearable alert?**

TD Snap already offers symbol-based AAC and text-to-speech. Apple Watch can notify its wearer when their heart rate stays beyond a chosen threshold. In EMpath’s classroom exchange, a private check-in offers phrases, the student chooses one and confirms before it reaches the caregiver screen, and the caregiver can offer a change that the student evaluates. The proposed paired pilot would test whether that exchange helps people get the support they asked for. [TD Snap](https://www.tobiidynavox.com/pages/td-snap) · [Apple Watch heart rate notifications](https://support.apple.com/en-us/120276) · [Pilot protocol](EVALUATION.md)

**What does Listen send off the Mac?**

Raw audio and Whisper transcription run locally. If the team enables a configured LLM provider, the transcript, acoustic measurements and available context can leave the Mac. Context can include up to four recent Listen turns, a caregiver reply, activity and preference. Use the displayed source label. Provider rejection or timeout falls back to local rules. A suggestion about tone is tentative. Ask the speaker to clarify.

**Where does the adaptive word board learn its suggestions?**

A decision tree was fitted to 8,000 generated examples of a proposed prompt policy. It combines room sound level, device movement, activity and optional quality-gated optical pulse to offer a private check-in and rank four phrases. **All words** and a fixed-order setting remain available. Its training data and stage replay are synthetic. How often its prompts are useful to people is an open pilot question. [Training script](../scripts/train-turtle-checkin.py)

**What exactly does the pulse signal tell you?**  
The prototype checks whether a usable pulse estimate stays above the wearer’s resting baseline. Activity and contact quality matter. When the child enables pulse on their communication board, the observation can offer a private check-in. The child decides what to share about their experience. [Synthetic two-context example](empath-same-pulse.png)

**What if a child does not want to wear it, or cannot read the labels?**  
The manual path and choice board work independently of the sensor. Large symbols and short labels offer multiple ways to navigate the board. Keep the child’s established communication methods available. Validate symbol comprehension and access preferences with intended users during later evaluation.

**Who sees the information?**  
The caregiver view shows the current activity, any cue the caregiver entered, and the exact message the student chose to share. The student decides whether to attach a preference or pulse observation. The student can hide their message and its attachments or end the session.

**How will you know if this helps?**  
In a paired adult pilot, counterbalance the order of two communication tasks. Ask whether the caregiver understood the intended need and chose an appropriate action. Also record time to confirmed understanding and the participant’s sense of control. A separate check-in pilot measures whether the invitation was welcome. The current automated checks and scripted rehearsal show the system works through the demo steps. Work with children would require its own consent, assent and accessibility process.

**Which hardware is on the table?**  
The turtle’s ESP32‑S3‑BOX‑3 supplies the touchscreen, microphone and speaker. A PulseSensor.com optical sensor connects to G9 on its Bread dock. One data cable links the BOX‑3 to the Mac. The spare DevKit is available for the optional joystick.

**How does this fit the challenge?**  
The Human Intelligence prompt asks for technology that improves everyday life and bridges communication gaps. This demo focuses on a common home or school interaction with a concrete test of whether the need was understood and acted on. The rubric headings and point values were supplied in the project conversation. The organizer’s current submission and pre-existing-work rules still need confirmation. [Source conversation](https://chatgpt.com/c/6b0971ec-6c20-83ec-9bda-cdac2b9c91c3)
