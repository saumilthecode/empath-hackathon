# EMpath hackathon pitch

**Understanding the unspoken**  
A communication bridge for autistic children with limited or unreliable access to speech and the people who support them.

**Working stage length**  
About 2 minutes 40 seconds with the manual check-in. Keep the automatic rehearsal and the comparison with active play available for questions. Confirm the event’s time limit before the final rehearsal.

The [editable pitch slides](https://chatgpt.com/space/page_ee2c5fe6597081918f709a58b7175d1b) include speaker notes. The [offline projection PDF](empath-pitch-offline.pdf) includes the actual caregiver screen from the scripted role-play. Open it full-screen on the presentation laptop before the event. If the organizer requires PowerPoint, the deck viewer offers an export.

## Short pitch

In a noisy classroom, a student may want a quieter place and have no reliable way to tell the adult next to them. EMpath gives the student a way to share that need using a symbol or their own words. The caregiver sees the confirmed message, gets one practical suggestion, and asks whether it helped. An optional pulse sensor can offer a private check-in. The student decides what to share.

## Stage script

Use adult teammates to play the student and caregiver. Set up the two views and USB waveform before starting. If showing the baseline, enable pulse check-ins in the student view before collecting it. Leave **Noisy classroom** selected and ready to share. Project the caregiver view during message sharing. Keep the student’s draft private between demonstrations.

| Time | Slide | Speaker and operator |
| --- | --- | --- |
| 0:00–0:15 | 1 · EMpath | **Speaker:** “A child in a busy classroom needs a quieter place. Their teacher notices a change and has to decide what to ask. EMpath gives them a way to figure it out together.” |
| 0:15–0:35 | 2 · Classroom scenario | **Speaker:** “For some autistic children, speech can be hard to access at the moment they need support. A pause or a change in behavior can mean many things. The caregiver needs a way to ask, and the child needs a way to answer.” |
| 0:35–1:00 | 3 · Communication loop | **Speaker:** “A child can always open EMexpress, choose a symbol or type a message. EMsense uses the activity to suggest something the caregiver could ask. If the child turns on EMband, a pulse change can invite a private check-in. The child decides what to share and whether the caregiver’s response helped.” |
| 1:00–1:50 | 4 · Live demo | **Operator:** Show the real USB waveform and its baseline briefly. In the prepared session, share **Noisy classroom** with **Share activity**. Use **Request a check-in** for timing. **Speaker:** “The line here is the real sensor. I’ll open the check-in manually so we can show the exchange on time.” **Student:** Select **Too loud**, review it, then choose **Share my message**. **Caregiver:** See the confirmed message in the caregiver view, choose **Offer a quieter space**, and send that response. **Student:** Choose **That helped** to complete the role-play. **Speaker:** “The caregiver received the student’s words and offered something the student could evaluate.” |
| 1:50–2:10 | 5 · Pulse and context | **Speaker:** “A pulse rise can also happen during play. In class, ask whether the child wants a quieter space. During play, ask if they want to keep going. The child can answer, dismiss the prompt or ask for something else.” |
| 2:10–2:30 | 6 · Evaluation | **Speaker:** “We’ll compare everyday tasks with and without the full exchange. We’ll ask whether the caregiver understood the need, offered appropriate support, and respected the child’s choices. Today’s demonstration uses adult role-play. Participant results are pending.” |
| 2:30–2:40 | 7 · Close | **Speaker:** “EMpath makes it easier for a child to say what helps, and for the adult beside them to act on it.” |

### Demo recovery

- If the waveform drops, reseat the USB data cable and adjust the fingertip. Continue with the manual check-in to finish the communication exchange.
- If showing the automatic trigger, switch to the labeled synthetic rehearsal. Tell the audience the signal is simulated and give the trigger time to appear.
- If the browser blocks the caregiver view or the projector mirrors the private window, use the prepared companion-window setup or page 4 of the offline projection PDF. The capture on that page is from the scripted rehearsal.
- Only report observed engineering checks and participant results you can show. Prefer the primary wired setup when the venue network is unreliable.

### 90-second booth version

| Time | Speaker and operator |
| --- | --- |
| 0:00–0:15 | “A classroom gets loud. A student wants a quieter place but needs another way to tell their teacher. EMpath lets them choose a symbol or type a message.” |
| 0:15–0:55 | Start with the caregiver view waiting. The student selects **Too loud**, then shares it. The caregiver offers a quieter space and the student answers **That helped**. Pause briefly on the feedback. |
| 0:55–1:15 | “The child can open the board any time. The optional fingertip sensor can also offer a private check-in. We replayed the same simulated signal during class and play, and the student shared different answers.” Show the [two-context image](empath-same-pulse.png) if the display is available. |
| 1:15–1:30 | “We tested the exchange from both views. Next we’ll measure whether it helped adult role-play pairs get the intended need across and offer the right support.” |

## Judge Q&A

**What makes this different from a symbol board?**  
A symbol board can already help a child communicate. EMpath adds a way for the caregiver to propose a concrete change and ask the child if it helped. The optional check-in gives the child another way into that exchange. Keep the child’s everyday communication aids available and compare the full exchange in the pilot. [ASHA classroom AAC guidance](https://www.asha.org/news/2026/back-to-school-aac-classroom-tips/)

**What exactly does the pulse signal tell you?**  
The prototype checks whether a usable pulse estimate stays above the wearer’s resting baseline. Activity and contact quality matter. When the child enables pulse on their communication board, the observation can offer a private check-in. The child decides what to share about their experience. [Synthetic two-context example](empath-same-pulse.png)

**What if a child does not want to wear it, or cannot read the labels?**  
The manual path and choice board work independently of the sensor. Large symbols and short labels offer multiple ways to navigate the board. Keep the child’s established communication methods available. Validate symbol comprehension and access preferences with intended users during later evaluation.

**Who sees the information?**  
The caregiver view shows activity context intentionally shared for the session and the student’s explicitly shared message, plus any preference or check-in observation they choose to include. The wearer can hide the message, its attached observations, and the reply. The caregiver’s shared activity remains visible until the wearer ends the local session.

**How will you know if this helps?**  
In a paired adult pilot, counterbalance the order of two communication tasks. Ask whether the caregiver understood the intended need and chose an appropriate action. Also record time to confirmed understanding and the participant’s sense of control. A separate check-in pilot measures whether the invitation was welcome. The current automated checks and scripted rehearsal show the system works through the demo steps. Work with children would require its own consent, assent and accessibility process.

**Which hardware is on the table?**  
An ESP32-S3 DevKit-C, HW-502 optical sensor, data USB cable and Mac are the primary hardware. The team has printable fingertip-cradle files. Report physical fit, optional button and Bluetooth pairing only once each is verified.

**How does this fit the challenge?**  
The Human Intelligence prompt asks for technology that improves everyday life and bridges communication gaps. This demo focuses on a common home or school interaction with a concrete test of whether the need was understood and acted on. The rubric headings and point values were supplied in the project conversation. The organizer’s current submission and pre-existing-work rules still need confirmation. [Source conversation](https://chatgpt.com/c/6b0971ec-6c20-83ec-9bda-cdac2b9c91c3)
