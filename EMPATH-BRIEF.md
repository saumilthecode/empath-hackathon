# EMpath build brief

**Understanding the unspoken**

A child covers their ears during class. Their caregiver can see the change and still needs to ask what would help. EMpath gives autistic children whose access to speech varies a way to answer, and gives the caregiver a way to offer support and check whether it helped. The first setting is a familiar school or home routine with a known caregiver. [Original project conversation](https://chatgpt.com/c/6b0971ec-6c20-83ec-9bda-cdac2b9c91c3)

Both directions are available on the same turtle. **EMpath** uses local Whisper and acoustic measurements to help explain a short recording. With a configured API provider, Listen also uses recent conversation and the person's chosen communication preference to give a direct suggestion and a question when clarification would help. **EMsense** uses context to decide whether to offer a private check-in. **EMexpress** gives the child a way to answer and choose what to share. [Two-mode design conversation](https://chatgpt.com/c/6b0a7138-68ec-83ec-aa07-04f507a7eb98)

## Current hackathon demo

| Part | What to show |
| --- | --- |
| **EMexpress** | The child can request or dismiss a private check-in, choose a symbol, type, or record a short clip for local transcription. The child reviews the draft, decides whether to include a communication preference, and chooses when to share. They can hide the message and give feedback after the caregiver offers help. |
| **EMsense** | The caregiver chooses the current activity and can privately record an observable cue. On the rehearsal server, a fitted demonstration tree uses live BOX‑3 room sound and movement with labeled synthetic pulse. The caregiver sees the child’s exact confirmed words after Share, then can offer an accommodation or write a reply. |
| **EMband** | The PulseSensor connects to the DevKit's analog input for a live waveform, quality and pulse estimate. After opt-in and a usable live baseline, a sustained change can open a private check-in. The labeled replay remains available on the same Mac. |

Use consenting adult teammates to play a child and caregiver in a noisy classroom. The caregiver shares **Noisy classroom** and records **Covered their ears**. The child chooses **Too loud** and shares it when ready. The caregiver offers a quieter space. The child says whether it helped. For a second example, replay the same pulse during **Playtime**. The child can dismiss it, say they are okay, or ask for help. The caregiver’s response follows the child’s words. [Demo runbook](hackathon/DEMO.md) · [Stage script](hackathon/PITCH.md)

The BOX‑3 is the touchscreen and audio interface for the plush turtle. The child can dismiss a private check-in, share a reviewed message, read the caregiver’s reply aloud and say whether it helped. The joystick is a separate alternate input. [Plush turtle build](hardware/plush-turtle/README.md) · [Two-way runbook](hackathon/CONVERSATION.md)

The decision tree was fitted to 8,000 generated windows of a proposed prompt policy. It selects a private invitation and ranks four Quick Words using room sound, movement, shared activity and optional pulse. The accelerometer measures movement of the device, and the microphone sends relative sound levels for EMsense. Room measurement pauses during deliberate recording or playback. The browser labels the 70 BPM synthetic pulse reference and offers simulated sound and movement presets. [Training script](scripts/train-turtle-checkin.py) · [Bench and rehearsal checks](hackathon/EVIDENCE.md)

## How the build compares with the design

| Capability | Current demo | Gap from the proposed design |
| --- | --- | --- |
| **EMpath · Understand others** | **Listen** records an intentional clip of up to eight seconds. The review keeps the transcript, describes measured delivery, and presents a private suggestion. With an API key, the model can consider F0, RMS, pace, pauses, MFCC, spectral flux, jitter, shimmer, and session context. | Continuous segmentation and broader participant evaluation remain open. Rehearse the same sentence in two deliveries on the mounted turtle. |
| **EMsense · Offer a private check-in** | While paired, the BOX‑3 monitors room sound and movement. A sustained sound change can open Quick Words. The optical PulseSensor supplies live readings through G9 on the BOX‑3 Bread dock. Labeled replay uses a 70 BPM reference. | Repeat the live pulse fit check in the plush. Real interaction training and long-term personal baselines remain open. |
| **EMexpress · Help others understand me** | Tap a word to speak it through the turtle. **All words** stays in a fixed order and offers an option to keep the short board fixed too. **Share to Mac** is an explicit action. **Not now** dismisses an invitation, and **Feedback** records whether a reply helped. | The Mac retains draft editing and communication preferences. Run the full handoff after mounting. |

The stage sequence is a short speech clarification, followed by the noisy classroom and active play comparisons at the same replayed pulse. Finish with the student's explicit choice and feedback. The classifier demonstrates a prompt policy fitted to generated examples. Evaluating whether prompts help the intended users requires separate co-designed testing. [Demo runbook](hackathon/DEMO.md)

## Judging evidence

| Criterion | Evidence to show |
| --- | --- |
| Innovation · 5 points | Use a specific classroom exchange. A cue gives the adult a reason to ask. The child supplies the answer and can say whether the proposed help worked. |
| Scalability & Feasibility · 5 points | The same loop works with ordinary keyboard input, symbols, or optional speech recognition. Caregivers can share different activities and use a communication preference chosen by the child. Pulse is optional, and all core interaction runs on one Mac. |
| Presentation & Pitch · 5 points | Show the caregiver waiting before Share, the exact words appearing, a specific accommodation, and the child’s feedback. Use the replay to demonstrate the pulse threshold and the manual path for a tight live slot. |

The current evidence is a scripted prototype rehearsal and physical bench checks. In a co-designed pilot, measure whether the caregiver understood the stated need, whether the proposed support helped, and whether the child felt in control. [Evaluation plan](hackathon/EVALUATION.md) · [Bench and rehearsal evidence](hackathon/EVIDENCE.md)

## Additional conversation and caption tools

| Part | What happens in the prototype |
| --- | --- |
| Mac captions | The Mac microphone captures speech. Local Whisper transcribes completed phrases. Optional cues use the transcript, acoustic measurements and recent conversation. When an exchange is unclear, the listener can use a neutral question to check. Large captions are available for a simpler reading experience. |
| EMband | The turtle’s fingertip optical sensor connects to the BOX‑3 Bread dock at G9. The wearer can enable private pulse check-ins and set a resting baseline. A sustained change can offer a check-in. The wearer can ask for support directly or dismiss the invitation. |
| EMexpress | The wearer can choose or edit a phrase, write their own, add what would help, and explicitly share. A companion tab on the same Mac shows the confirmed wording and optional request. The partner can acknowledge or ask for clarification. The wearer can hide the message or end the view. |

In the separate caption demonstration, a caption helps the wearer check what the partner meant. The wearer opens a private check-in, prepares a request, and shares it by choice. The partner reads it, confirms, and adjusts the conversation. An example is “I need more time to process what you said” with “Give me 30 seconds, then repeat the first step.” [Caption runbook](empath/DEMO.md)

## Sensor bench and print files

- **Turtle wiring.** The PulseSensor’s grey `S` goes to BOX‑3 Bread dock `G9`, purple `+` to `3V3`, and blue `−` to `GND`. One USB cable carries touch events, speech, relative room sound, movement and pulse to the Mac. The optical contact, thumb reach and audio need a fit check in the plush. [BOX‑3 wiring and signal check](firmware/box3_conversation/README.md) · [Plush assembly](hardware/plush-turtle/README.md)
- **Separate bench.** The ESP32‑S3 DevKit‑C and printable HW-502 cradle remain available for a standalone signal check. [DevKit wiring](firmware/emband/README.md) · [Cradle model and print notes](hardware/hw502-case/README.md)
- **For the wearable iteration.** Secure Bluetooth firmware is present on the bench board. Pair and check reconnect on the actual Mac before relying on it. A small push button, status LED and resistor can be fitted from the kit. Haptics and a self-contained power arrangement need parts and bench checks. Skin conductance and motion sensing are later additions. Reliable beat intervals would need validation before adding HRV. [Bluetooth pairing](firmware/emband_ble/README.md)

## Earlier pilot measures

1. **Understanding the partner.** Compare plain captions, text-only suggestions and audio-enhanced suggestions. Measure intended-meaning accuracy, confident errors and clarification helpfulness. [Listener study](empath/STUDY.md)
2. **Check-in relevance.** Ask the wearer whether a baseline-triggered check-in arrived when help was useful. Record poor contact and missed opportunities separately. Use the wearer’s own account when interpreting the signal. [Check-in pilot](empath/STUDY.md#check-in-pilot)
3. **Mutual understanding.** Have the same two adults try one task with common activity context and one with the full communication loop. Measure whether the intended need got through, the partner adapted, and the communicator felt in control. This is the primary product outcome. [Caregiver-first pilot](hackathon/EVALUATION.md)
