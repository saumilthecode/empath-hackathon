# EMpath build brief

**Understanding the unspoken**

EMpath is a two-way conversation aid for autistic people who want support finding words or checking what someone means. Either participant can type, use symbols or record a short clip. The hackathon demo uses consenting adult teammates in the two roles. [Product conversation](https://chatgpt.com/c/6b0971ec-6c20-83ec-9bda-cdac2b9c91c3)

## Current hackathon demo

**Make it clearer** keeps the original words and offers a question to check with the speaker. **Help me say it** lets the author review or edit a private draft before sharing. Switching between them keeps each draft. Either person can acknowledge an exact shared message with **I got it**. The BOX‑3 has a touchscreen, short intentional recording, and optional read-aloud. The Mac provides the partner view and processes speech locally. A spare ESP32-S3 DevKit and joystick moved focus and selected controls in the browser. The tested joystick uses GPIO2 for its Y axis. [Demo runbook](hackathon/CONVERSATION.md) · [Joystick wiring and build options](firmware/joystick_navigation/README.md)

The live pitch uses “Let’s wrap up soon” to show how the listener can ask for an exact time. The shared question links back to the original message. The partner answers directly and can then understand a request for more time or a quieter place. The Mac can show both views or invite a partner browser over trusted Wi-Fi using an expiring QR. The next evaluation asks whether each person understood the intended meaning, how much effort it took and how many turns the exchange needed. The current evidence comes from scripted rehearsals and bench checks. [Pitch](output/pdf/EMpath-two-way-pitch.pdf) · [Poster](output/pdf/EMpath-two-way-poster.pdf)

## Judging evidence

| Criterion | Evidence to show |
| --- | --- |
| Innovation · 5 points | In a shared task, “soon” gives the listener no exact stopping point. Show how the listener can ask for that detail and then communicate a need of their own. Frame this as a specific breakdown both people can help resolve. |
| Scalability & Feasibility · 5 points | Combine established inputs such as symbols, typing and speech with an exact original, a private editable question and a message-specific acknowledgement. The joystick acts as a USB keyboard, and both sides can use the browser when the BOX‑3 or speech input is unavailable. |
| Presentation & Pitch · 5 points | Run the exchange between two separate views. Show that a draft stays private, a clear refusal produces no shareable reply, and a short connection interruption leaves the draft and transcript in view. The Mac handles the local conversation state and speech processing, while the BOX‑3 and joystick handle touch, audio and tactile input. |

Apple Live Speech speaks typed or saved phrases. TD Snap includes symbol and text pages, alternate access and conversation repair phrases. EMpath puts communication repair into a shared two-person exchange, with the original wording beside a private proposed question and a receipt attached to the exact message. [Apple Live Speech](https://support.apple.com/en-au/105018) · [TD Snap](https://www.tobiidynavox.com/pages/td-snap) · [TD Snap user manual](https://download.mytobiidynavox.com/Snap/documents/TD_Snap_UsersManual_en-US.pdf)

An adult story-retelling study found lower detail retention in mixed autistic and non-autistic chains. A larger replication found no significant transfer difference. EMpath addresses a specific kind of wording problem in its demonstration. Its effect on real conversations still needs testing with autistic participants and their communication partners. [2020 study](https://journals.sagepub.com/doi/10.1177/1362361320919286) · [2025 replication](https://www.nature.com/articles/s41562-025-02163-z)

## Caregiver and sensor prototype

The original caregiver proposal focuses on autistic children with limited or unreliable access to speech and the people who support them. The pictured architecture has three inputs to a caregiver assistance dashboard. **EMband** supplies optional physiological observations. **EMsense** brings voice, context and individual communication preferences together to suggest a way to check in. **EMexpress** gives the child ways to communicate a need directly, including symbol choices, text and the option to dismiss a check-in. The caregiver responds and the child can confirm or correct the result. [Caregiver proposal](https://chatgpt.com/c/6b0971ec-6c20-83ec-9bda-cdac2b9c91c3)

The caregiver view distinguishes what was observed, how the caregiver could check or help, and what the child confirmed. It shows confirmed needs, suggests an accommodation, and accepts a suggested or written response. The child can review what was shared, hide it, and say whether the caregiver’s response helped. The optical sensor is optional and requires the wearer to enable pulse check-ins for that session. A sustained change from the personal baseline can offer a private invitation. The child can choose to share a qualitative observation alongside their own message. GSR and motion in the diagram are proposed hardware. [Release evidence](hackathon/EVIDENCE.md)

For the revised demonstration, adult teammates can role-play a noisy classroom. A pulse change or a manual pause offers a check-in. The child role chooses **Too loud** and explicitly shares it. The caregiver sees the confirmed message, offers a quieter place, and asks if it helped. A second, clearly labeled rehearsal during play can illustrate how a similar pulse change calls for a different check-in. Measure whether the caregiver understood the intended need and made an appropriate accommodation.

## Additional conversation and caption tools

| Part | What happens in the prototype |
| --- | --- |
| EMsense | The Mac microphone captures speech. Local Whisper transcribes completed phrases. Optional cues use the transcript, acoustic measurements and recent conversation. When an exchange is unclear, the listener can use a neutral question to check. Large captions are available for a simpler reading experience. |
| EMband | A fingertip optical sensor on the ESP32-S3 DevKit-C streams pulse and signal quality. The wearer can set a resting baseline. A sustained change can offer a private check-in. The wearer can also request support directly or dismiss the check-in. |
| EMexpress | The wearer can choose or edit a phrase, write their own, add what would help, and explicitly share. A companion tab on the same Mac shows the confirmed wording and optional request. The partner can acknowledge or ask for clarification. The wearer can hide the message or end the view. |

In the separate caption demonstration, a caption helps the wearer check what the partner meant. The wearer opens a private check-in, prepares a request, and shares it by choice. The partner reads it, confirms, and adjusts the conversation. An example is “I need more time to process what you said” with “Give me 30 seconds, then repeat the first step.” [Caption runbook](empath/DEMO.md)

## Sensor bench and print files

- **Wired optical sensor bench.** Use the Mac, USB data cable, ESP32-S3 DevKit-C v1.1, HW-502 module, three jumpers and a breadboard. With the sensor components facing you and the pins down, wire left `S` to `GPIO1`, middle `+` to `3V3`, and right `−` to `GND`. The Mac microphone supplies EMsense audio. [Wiring and signal check](firmware/emband/README.md)
- **For a sturdier demo.** Use PLA for the fingertip cradle and three short soldered leads with strain relief if the breadboard wiring moves. The model is ready for a fit check on the actual PCB. [Cradle model and print notes](hardware/hw502-case/README.md)
- **For the wearable iteration.** Secure Bluetooth firmware is present on the bench board. Pair and check reconnect on the actual Mac before relying on it. A small push button, status LED and resistor can be fitted from the kit. Haptics and a self-contained power arrangement need parts and bench checks. Skin conductance and motion sensing are later additions. Reliable beat intervals would need validation before adding HRV. [Bluetooth pairing](firmware/emband_ble/README.md)

## Earlier pilot measures

1. **Understanding the partner.** Compare plain captions, text-only suggestions and audio-enhanced suggestions. Measure intended-meaning accuracy, confident errors and clarification helpfulness. [Listener study](empath/STUDY.md)
2. **Check-in relevance.** Ask the wearer whether a baseline-triggered check-in arrived when help was useful. Record poor contact and missed opportunities separately. Use the wearer’s own account when interpreting the signal. [Check-in pilot](empath/STUDY.md#check-in-pilot)
3. **Mutual understanding.** Have the same two adults try one task with common activity context and one with the full communication loop. Measure whether the intended need got through, the partner adapted, and the communicator felt in control. This is the primary product outcome. [Caregiver-first pilot](hackathon/EVALUATION.md)
