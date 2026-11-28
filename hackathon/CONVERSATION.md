# EMpath two-way demo runbook

EMpath is a local conversation aid for autistic people who want support expressing what they mean or checking what someone else said. Two people share one conversation and each controls their private drafts. Stage the example with two adults and scripted words.

[90-second speaker cues](TWO-WAY-DEMO-CUES.md) · [Pitch PDF](../output/pdf/EMpath-two-way-pitch.pdf) · [Project poster](../output/pdf/EMpath-two-way-poster.pdf)

## Set up and assign roles

| Owner | Check before the judges arrive |
| --- | --- |
| Host | Start `make empath-conversation` from the project folder. Open [Conversation](http://127.0.0.1:8770/conversation), start a room, and open the partner view. Test one share in each direction. End that rehearsal room and start a fresh one. |
| Participant | Put the participant view on the projector. Connect the joystick through the DevKit’s port marked **USB**. Focus the page, move down once, return to center, then press on a harmless control. Leave the stick centered for startup. |
| Partner | Keep the partner view in a separate window. Prefill “Let’s wrap up soon.” using **Use my words** and hold it at private review. Keep “You have two minutes.” handy for the reply. |
| Hardware lead | If showing the BOX-3, connect it with a data cable, pair it in **Use an ESP32-S3-BOX-3** on the participant view, and check the first incoming line. Confirm **Quick words** and optional **Hear aloud**. Keep it paired to the fresh stage room. |
| Host | Start the text-only fallback with `make empath-conversation COMMUNICATION_ONLY=1 CONVERSATION_PORT=8771`. On [the fallback view](http://127.0.0.1:8771/conversation), open two fresh browser views ready for the same scripted exchange. |

Keep the live and fallback windows separate so both people know which room they are using. Two browser views can complete the exchange with keyboard or touch if either physical device stops responding.

## Partner on another device

For the QR version, open the [running demo on the Mac](http://127.0.0.1:8774/conversation). Connect the Mac and the partner device to the same trusted Wi-Fi. For a fresh launch, use free ports and the Mac’s active interface. On the bench Mac that interface is `en0`.

```sh
make empath-conversation COMPANION_BIND="$(ipconfig getifaddr en0)"
```

Start a fresh conversation in the Mac view and choose **Invite another device**. The partner can scan the QR or open the copied link once within two minutes. Once they join, do the same staged exchange. Keep the BOX-3 and optional speech on the Mac. The partner browser uses typing and symbols. A clarification shared from an incoming message includes its original wording in the transcript. Either person can acknowledge a specific reply with **I got it**.

Use scripted words over this local HTTP connection. If the venue Wi-Fi blocks the QR route or the partner device cannot reach the Mac, **Revoke link** and use **Open partner view** in the same room. After a partner has already joined, use the prepared fallback room for both people if the device drops out.

The browser check decoded the actual on-screen QR and joined a separate 390 px browser context through the Mac’s Wi-Fi address. It verified privacy before Share, exact linked wording, targeted acknowledgement, refresh and End. Simulating a lost response and pressing Share again delivered one message. Both browser contexts ran on one physical Mac. The venue network and a separate handset still need a rehearsal.

## Set the hardware on the table

- Place the BOX-3 in its stock enclosure with display facing the participant. Keep the Mac behind the devices. Place the joystick where the participant’s resting hand can reach it.
- Fit the joystick and DevKit into the removable turtle insert before putting it on the table. Check stick travel and press while someone holds the turtle. The secured breadboard on a rigid, nonconductive base can carry the demo while the insert is being assembled. [Turtle housing plan](../hardware/plush-turtle/README.md)
- Route both USB cables toward the back of the base. Tape each cable to the base behind its connector to take the pull off the board. Label the Mac ends **BOX** and **STICK**. Keep the keyboard reachable and a spare data cable on the table.
- Keep read-aloud off during the timed exchange unless the participant chooses it. The projector carries the text. For a voice sample, use a short phrase at conversational volume.

## Physical checks and evidence

The joystick bench build uses GPIO4 for X, GPIO2 for Y, GPIO6 for the switch and GPIO7 for switched power. The Mac enumerated the DevKit as USB HID. Live readings showed separate directions and a centered press. The browser operator confirmed that moving the stick changed focus and pressing selected a control. Recheck the stick after moving the rig to the stage. [Joystick wiring and GPIO2 build](../firmware/joystick_navigation/README.md)

Physical BOX-3 checks covered touch, clarification and sharing, Quick words, and audible speaker playback. One short mic probe succeeded after the codec fix. The browser rehearsal exercised reciprocal messages, draft review, acknowledgement and the fallback keyboard path. The hardware and browser results come from bench checks and scripted rehearsals. Participant testing is planned. [BOX-3 setup](../firmware/box3_conversation/README.md)

## Recovery

- **Joystick issue** — use Tab, Shift+Tab and Enter in the same participant view.
- **BOX-3 issue** — continue using the two browser views and the same staged lines.
- **Audio issue** — use text and symbols in the current room.
- **Session or runtime issue** — switch both people to the prepared text-only fallback. If the Mac becomes unavailable, show the deck’s scripted exchange and use the [printed choice board](emexpress-paper-board.pdf) to illustrate the expression step.

## Show the evidence the rubric asks for

| Criterion | What the judge should be able to see |
| --- | --- |
| **Innovation** | One phrase with missing timing and one unmet need. Both people can see the same original and take an active part in resolving it. |
| **Scalability & feasibility** | The exact-original, private-question and shared-reply workflow. The USB joystick reuses keyboard navigation. A short-lived QR takes a partner into the same exchange from a browser on trusted Wi-Fi. The two-window fallback can carry the exchange on the Mac. |
| **Presentation & pitch** | A finished exchange, two acknowledgements and one verified hardware action. If asked about architecture, trace one input through local draft generation, private review and explicit Share to the other view. |

[Submission draft and rubric crosscheck](SUBMISSION.md)
