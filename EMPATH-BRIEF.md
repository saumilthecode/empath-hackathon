# EMpath build brief

**Understanding the unspoken**

A teacher says “Let’s wrap up soon.” An autistic student needs to know when to stop and wants a quieter place to finish. EMpath gives the student a way to ask both questions and lets the teacher reply. The demo takes place in a familiar classroom routine. [Original project conversation](https://chatgpt.com/c/6b0971ec-6c20-83ec-9bda-cdac2b9c91c3)

Both directions are available on the same turtle. **EMpath / Listen** helps the student understand what someone said. **EMsense / Quick Words** helps the student say what would help. [Two-mode design conversation](https://chatgpt.com/c/6b0a7138-68ec-83ec-aa07-04f507a7eb98)

## Current hackathon demo

| Part | What to show |
| --- | --- |
| **Listen** | The wearer chooses to record a short clip. Whisper transcribes on the Mac. The review keeps the words, describes measured delivery and can offer a neutral question. An enabled model can use recent turns and the wearer’s communication preference. |
| **Quick Words** | The wearer can bring up the word board or respond to a private invitation. Tap a phrase to speak it. The wearer chooses what to share and can say whether the reply helped. Room sound, turtle movement, shared activity and optional G9 pulse help prioritise suggestions on the short board. |

Use consenting adult teammates to play a child and caregiver in a noisy classroom. The caregiver shares **Noisy classroom** and records **Covered their ears**. The child chooses **Too loud** and shares it when ready. The caregiver offers a quieter space. The child says whether it helped. For a second example, replay the same pulse during **Playtime**. The child can dismiss it, say they are okay, or ask for help. The caregiver’s response follows the child’s words. [Demo runbook](hackathon/DEMO.md) · [Stage script](hackathon/PITCH.md)

The BOX‑3 is the touchscreen and audio interface for the plush turtle. The child can dismiss a private check-in, share a reviewed message, read the caregiver’s reply aloud and say whether it helped. The joystick is a separate alternate input. [Plush turtle build](hardware/plush-turtle/README.md) · [Two-way runbook](hackathon/CONVERSATION.md)

The decision tree was fitted to 8,000 generated windows of a proposed prompt policy. It selects a private invitation and ranks four Quick Words using room sound, movement, shared activity and optional pulse. The accelerometer measures movement of the device, and the microphone sends relative sound levels for EMsense. Room measurement pauses during deliberate recording or playback. The browser labels the 70 BPM synthetic pulse reference and offers simulated sound and movement presets. [Training script](scripts/train-turtle-checkin.py) · [Bench and rehearsal checks](hackathon/EVIDENCE.md)

## How the build compares with the design

| Capability | Current demo | Gap from the proposed design |
| --- | --- | --- |
| **Listen** | Intentional capture, original transcript, measurable delivery, context and optional AI feedback. Local suggestions work offline. | Recheck speech and playback in the mounted turtle. Measure whether questions help people understand the speaker. |
| **Quick Words** | Live relative sound and movement, optional G9 pulse and labeled replay, fixed full board, speech and deliberate caregiver sharing. | Recheck optical contact and the full handoff after mounting. Ask intended users whether suggested check-ins are welcome. |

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
| Pulse bench | The separate EMband firmware remains available for DevKit USB and Bluetooth tests. The stage turtle uses the BOX‑3 Bread dock at G9. |
| Partner prototype | The earlier Express route supports typing and symbols, a private draft, a companion tab, a reply and revocation. |

In the separate caption demonstration, a caption helps the wearer check what the partner meant. The wearer opens a private check-in, prepares a request, and shares it by choice. The partner reads it, confirms, and adjusts the conversation. An example is “I need more time to process what you said” with “Give me 30 seconds, then repeat the first step.” [Caption runbook](empath/DEMO.md)

## Sensor bench and print files

- **Turtle wiring.** The PulseSensor’s grey `S` goes to BOX‑3 Bread dock `G9`, purple `+` to `3V3`, and blue `−` to `GND`. One USB cable carries touch events, speech, relative room sound, movement and pulse to the Mac. The optical contact, thumb reach and audio need a fit check in the plush. [BOX‑3 wiring and signal check](firmware/box3_conversation/README.md) · [Plush assembly](hardware/plush-turtle/README.md)
- **Separate bench.** The ESP32‑S3 DevKit‑C and printable HW-502 cradle remain available for a standalone signal check. [DevKit wiring](firmware/emband/README.md) · [Cradle model and print notes](hardware/hw502-case/README.md)
- **For the wearable iteration.** Secure Bluetooth firmware is present on the bench board. Pair and check reconnect on the actual Mac before relying on it. A small push button, status LED and resistor can be fitted from the kit. Haptics and a self-contained power arrangement need parts and bench checks. Skin conductance and motion sensing are later additions. Reliable beat intervals would need validation before adding HRV. [Bluetooth pairing](firmware/emband_ble/README.md)

## Earlier pilot measures

1. **Understanding the partner.** Compare plain captions, text-only suggestions and audio-enhanced suggestions. Measure intended-meaning accuracy, confident errors and clarification helpfulness. [Listener study](empath/STUDY.md)
2. **Check-in relevance.** Ask the wearer whether a baseline-triggered check-in arrived when help was useful. Record poor contact and missed opportunities separately. Use the wearer’s own account when interpreting the signal. [Check-in pilot](empath/STUDY.md#check-in-pilot)
3. **Mutual understanding.** Have the same two adults try one task with common activity context and one with the full communication loop. Measure whether the intended need got through, the partner adapted, and the communicator felt in control. This is the primary product outcome. [Caregiver-first pilot](hackathon/EVALUATION.md)
