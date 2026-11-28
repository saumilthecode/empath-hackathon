# EMpath live demo

The teacher says “Let’s wrap up soon.” The student uses **Listen** to ask when to stop, then uses **Quick Words** to request a quieter place to finish. Use consenting adult teammates as role-players. Keep the classroom and playtime demonstrations scripted.

## People, screens and setup

| Role | Job |
| --- | --- |
| Presenter | Narrate the scene, watch the clock and introduce the live or recorded evidence. |
| Student role, played by an adult | Open the private check-in, select a symbol, choose when to share and respond after the caregiver acts. |
| Caregiver role, played by an adult | Share the activity, record what they observed, read the child’s confirmed words, then offer an accommodation and follow up. |
| Demo operator | Set up the USB sensor and projector, keep the companion link private and switch to the fallback if needed. The presenter can also do this. |

1. Start the local server with `make empath`. Open **Quick Words** and the offline slide deck on the demo Mac. If demonstrating **Record my words**, grant Chrome access and verify the cached model starts offline. Rehearse with the turtle’s BOX‑3 or the browser choice board. [Quick Words](http://127.0.0.1:8765/communicate) · [Setup](../README.md#run-the-demo)
2. Connect the turtle’s USB data cable. The PulseSensor’s signal goes to G9 on the BOX‑3 Bread dock. [Wiring](../firmware/box3_conversation/README.md) · [Plush turtle plan](../hardware/plush-turtle/README.md)
3. In [Operator tools](http://127.0.0.1:8765/communicate#operator), expand **Connect the turtle’s BOX-3**, choose **Find USB ports**, select the BOX‑3 and connect. For the handoff, choose **Set up caregiver view** and **Open caregiver view**. Use extended display mode and project only the caregiver window. Start the final run in a fresh session.

The student can choose **Quick words → Too loud** to speak through the turtle. If the short board offers other phrases, open **All words** for the fixed choices. To show the handoff, choose **Share to Mac → Share** after playback. The caregiver’s reply goes back to the BOX‑3. Under **Feedback**, choose **Hear reply** and then say whether the support helped. The child’s browser also offers feedback. Capture or mirror a student screen only for a planned view with a consenting adult and scripted text.

4. For the optional sensor segment, open **Pulse check-ins → Enable pulse check-ins** on Quick Words, then open **Operator tools → Pulse setup and calibration**. The adult role-player rests a fingertip lightly on the sensor. Choose **Set resting baseline** when the estimate is steady. Pulse works before a caregiver view is opened. **Check in → Choose a message** opens the board on demand. A new wearer session starts with a fresh estimate and baseline.
5. Run the [stage preflight](STAGE-CHECK.md), then try the live flow once with USB and once with the sensor disconnected. Put the backup video and projection PDF on the desktop. Print the [paper choice board](emexpress-paper-board.pdf) on A4. Turn off notifications, stop background apps using the serial port, and confirm the projector displays the intended window.

## Primary stage exchange on the turtle

1. The teacher says “Let’s wrap up soon.” The student taps **Listen**, asks them to repeat it, and taps **Done**. Read the first question. Swipe through the full transcript and optional tone. The student can choose **Ask aloud** or leave the review. The teacher answers “You have two minutes.” If the clip takes too long, cancel and show slide 3.
2. The teacher shares **Noisy classroom** on the caregiver screen. The student selects **Quick words → Too loud** on the turtle, using **All words** if needed. Listeners nearby can hear the chosen phrase. Pause with the caregiver browser still waiting. The student selects **Share to Mac → Share**.
3. The teacher reads the shared message, selects **Offer a quieter space**, and invites the student to the quieter table. The student chooses **Feedback → Hear reply → That helped**. The browser’s **End sharing** clears the projection. The student can also ask for more help.
4. Show slide 5 to explain a replayed 70 to 100 BPM comparison. Use a live waveform only with the visible **Live G9 sensor** label and usable contact. If contact is uncertain, leave the reading out and continue. The comparison is explicitly synthetic even when a physical turtle is on the table.

The BOX-3 measures relative room sound with its built-in mic and movement of the turtle with its accelerometer. Only a deliberate Listen recording supplies speech audio for local Whisper. The optional configured LLM uses text, acoustic features and session context. The source label identifies an AI suggestion or local fallback. Keep the local path available when offline.

## Main scene · noisy classroom

Times are relative to the start of the demo scene. The five-minute [pitch](PITCH.md) uses the physical Listen and Quick Words exchange first. Use the browser scene below if the USB connection is unavailable, or for the ten-minute final.

| Time | Stage action | What the audience sees |
| --- | --- | --- |
| 0:00–0:20 | The caregiver chooses **Noisy classroom**, records **Covered their ears**, then selects **Share activity**. The caregiver asks if the student would like a quieter option. | The activity and caregiver observation appear while the child’s message area still waits. |
| 0:20–0:40 | Show the live optical waveform briefly. Say “The turtle can offer a private check-in after a sustained change from this person’s baseline. For this scene, we’re opening the check-in ourselves.” The student chooses **Check in → Choose a message**. | Physical sensor, then a private check-in with an option to dismiss. |
| 0:40–1:05 | The student selects **Too loud**. Pause while the draft is private. The student chooses **Share my message** when ready and may include a preference such as **Ask one question at a time**. | The caregiver receives the child’s exact words and any preference they choose to include. |
| 1:05–1:25 | The caregiver reads the suggested accommodation, selects **Offer a quieter space**, and asks “Would you like to work at the quieter table?” The role-players move or point to a designated quiet place. The student selects **That helped**. | A concrete response followed by feedback from the student. |
| 1:25–1:45 | Move to the playtime contrast or keep it on a single backup slide if the slot is short. | The same kind of pulse change can have a different explanation. |

If the student chooses **I still need help** in rehearsal, the caregiver can ask what would help or choose **Reply in my own words**. The student can give feedback on the new response. Practice that path as well as **That helped**. Finish the scene by ending sharing and confirming the public window clears.

To show the speech path, the student can choose **Record my words**, say “Can I have more time?”, then choose **Stop recording** and **Use clip**. They can edit the transcription before sharing. For the tight stage slot, use the symbol board.

## Contrast scene · playtime

On the rehearsal server, open **Operator tools → Sensor replay rehearsal**. Choose **Noisy classroom** and use the replayed rise. The fitted tree uses the synthetic pulse, sound and turtle movement to offer a private sound-related check-in. At the same pulse, choose **Active play**. The automatic invitation clears and the wearer can still open a manual check-in. Read the three source labels under **Check-in diagnostics**. The training labels represent the team’s proposed prompt policy. [Training script](../scripts/train-turtle-checkin.py)

Open a fresh session and have the caregiver share **Playtime**. Use the same labeled synthetic waveform as in the classroom rehearsal, or show the [two-context comparison](empath-same-pulse.png). The student can dismiss the private prompt or explicitly share that they are okay. The caregiver can acknowledge that response and allow play to continue. With dismissal alone, the caregiver sees no new confirmed need. This is a scripted comparison of context and confirmation.

To show the automatic timing, launch `make empath-rehearsal`. In [Quick Words](http://127.0.0.1:8766/communicate#turtle-pulse), choose **Enable pulse check-ins**, then open **Operator tools** and choose **Use pulse replay**. Wait for a stable estimate and select **Play rise from 70 BPM**. Allow about 20 seconds for the private invitation. To repeat, stop and restart the replay. For the preliminary pitch, use slide 7 and keep the main communication exchange live.

## Live turtle with pulse replay

For this sequence, start the replay-enabled server with `make empath-rehearsal` and use port 8766.

1. Pair the turtle from **Operator tools** in Quick Words. On the turtle, tap **Listen**, have the teacher speak, then tap **Done**. Swipe for the full result and choose **Ask aloud**. Return to Home.
2. Open **Check-in diagnostics**. Live sensing starts automatically once the BOX‑3 is paired. Leave the turtle still in a quiet room while the baseline settles. Use **Reset quiet baseline** if pairing happened in a noisy room.
3. For the sound-only scene, leave the pulse replay off. Introduce a few seconds of room sound near the still turtle. It briefly highlights the green **What do you need?** board. Tap **Too loud** to speak or **Not now** to dismiss. **All words** remains available.
4. To show the pulse comparison, choose **Pulse check-ins → Enable pulse check-ins**. In **Pulse setup and calibration**, choose **Use pulse replay**, then **Play rise from 70 BPM** once available. The replay goes to about **100 BPM**. Set **Noisy classroom** in the caregiver view. Introduce sound near the turtle at rest and show which words it offers first.
5. Stop the room sound, choose **Playtime**, and gently move the turtle. Check the model decision and its explanation under **Check-in diagnostics**. Keep the **Synthetic replay** label visible for pulse and check that the sound and movement rows show live sources. Then choose **Use live G9 pulse**.

Use the simulated sound and movement presets if the venue makes the live comparison difficult. The presets remain labeled in the sensor panel and use the same fitted decision tree. Manual **Check in** is available throughout.

The built-in BOX‑3 mic supplies the live sound level if HW‑485 A0 clips. The module readouts can still show HW‑507 temperature and humidity and any detected changes on HW‑485 D0.

## Fallbacks

| Failure | Continue with |
| --- | --- |
| No reliable sensor contact, serial conflict, or USB disconnect | Try the spare data cable and close the competing serial app before the pitch. On stage, show the physical assembly, refer to the [USB stream verification](EVIDENCE.md), and finish with the sensor-free **Check in**. |
| Automatic check-in takes too long | Use manual check-in for the live scene and show the [labeled synthetic prompt screenshot](empath-pulse-rehearsal.png) if useful. |
| Projector mirrors the student’s screen | Stop mirroring before opening the student flow. Use the PDF or a prerecorded demo with entirely scripted adult role-play data if extended display is unavailable. |
| Caregiver view closes or expires | Create a fresh caregiver view from the student interface. Open its link in a new window or paste it into the existing projection window. If reconnecting would use the remaining pitch time, switch to the recording. |
| Whisper or the Python dependencies are unavailable | Start the communication-only app with `python3 empath/server.py --communication-only --port 8767`, open the [student board on port 8767](http://127.0.0.1:8767/communicate), and create a fresh caregiver link. Leave out the bench portion. [Offline setup](OFFLINE-RUNTIME.md) |
| Local server or browser fails | Use a short MP4 of the completed exchange and a PDF deck saved on the Mac, then show the physical assembly. Introduce the recording as a rehearsal. |
| Screen or power unavailable | Use the [paper choice board](emexpress-paper-board.pdf). The student points or uses their usual way to choose, the caregiver checks the choice and offers support, and the student can point to either feedback option. |

## Capture for the backup and rehearsal gate

- The [25-second classroom backup](empath-demo-backup.mp4) is a silent capture of a scripted manual check-in. The [ten-slide offline PDF](empath-pitch-offline.pdf) includes firmware renders, the caregiver handoff and the labeled replay. Use `make empath-record-care` on the demo Mac to regenerate the clip with Playwright’s FFmpeg component and system FFmpeg installed.
- Run one complete rehearsal with adult teammates, including Listen, the caregiver window waiting, the confirmed share, the accommodation, and the student’s feedback. The team can capture additional bench or synthetic clips for the longer finals slot. Keep window titles and session links outside the frame.
- Play the MP4 and open the PDF on the demo Mac with Wi-Fi off. Check that the care reply and student feedback are readable from across the room. Keep both files together with the deck.
- If the student uses **Hear my draft** during rehearsal, use headphones for the private preview.
- Repeat the timed demo after closing both role windows. Pass when two people can run the whole exchange from a fresh session, the short role-play fits the five-minute preliminary slot, and the fallback plays without a network.

The caregiver verification covers activity context, symbols, accommodation feedback and revocation. It passed with live USB, without a sensor, and with the labeled synthetic automatic invitation. [Release evidence](EVIDENCE.md)
