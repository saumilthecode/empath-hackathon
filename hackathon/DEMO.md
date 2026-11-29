# EMpath live demo

The teacher says “Let’s wrap up soon.” The student uses **Listen** to ask when to stop, then uses **Quick Words** to request a quieter place to finish. Use consenting adult teammates as role-players. Keep the classroom and playtime demonstrations scripted.

## People, screens and setup

| Role | Job |
| --- | --- |
| Presenter | Narrate the scene, watch the clock and introduce the live or recorded evidence. |
| Student role, played by an adult | Open the private check-in, select a symbol, choose when to share and respond after the caregiver acts. |
| Caregiver role, played by an adult | Share the activity, record what they observed, read the child’s confirmed words, then offer an accommodation and follow up. |
| Demo operator | Set up the USB sensor and projector, keep the caregiver link private and switch to the fallback if needed. The presenter can also do this. |

1. Start the local server with `make empath`. Open **Quick Words** and the offline slide deck on the demo Mac. If demonstrating **Record my words**, grant Chrome access and verify the cached model starts offline. Rehearse with the turtle’s BOX‑3 or the browser choice board. [Quick Words](http://127.0.0.1:8765/communicate) · [Setup](../README.md#run-the-demo)
2. Connect the turtle’s USB data cable. The PulseSensor’s signal goes to G9 on the BOX‑3 Bread dock. [Wiring](../firmware/box3_conversation/README.md) · [Plush turtle plan](../hardware/plush-turtle/README.md)
3. In [Operator tools](http://127.0.0.1:8765/communicate#operator), expand **Connect the turtle’s BOX-3**, choose **Find USB ports**, select the BOX‑3 and connect. For the handoff, choose **Set up caregiver view** and **Open caregiver view**. Use extended display mode and project only the caregiver window. Start the final run in a fresh session.

The student can choose **Quick words → Too loud** to speak through the turtle. If the short board offers other phrases, open **All words** for the fixed choices. To show the handoff, choose **Share to Mac → Share** after playback. The caregiver’s reply goes back to the BOX‑3. Under **Feedback**, choose **Hear reply** and then say whether the support helped. The child’s browser also offers feedback. Capture or mirror a student screen only for a planned view with a consenting adult and scripted text.

On the Mac’s Quick Words page, **Enlarge turtle view** fits the whole live touchscreen alongside heart rate, room sound, movement, temperature and humidity when available. **Full text** shows the current screen’s labels and buttons, including text below the fold in a Listen review.

4. Pulse check-ins start when the BOX-3 connects. With the adult role-player’s consent, have them rest a fingertip lightly on the sensor. Use **Operator tools → Pulse setup and calibration → Set resting baseline** when the estimate is steady. The wearer can turn off pulse check-ins on Quick Words. **Check in → Choose a message** opens the board on demand. A new wearer session starts with a fresh estimate and baseline.
5. Run the [stage preflight](STAGE-CHECK.md), then try the live flow once with USB and once with the sensor disconnected. Put the backup video and projection PDF on the desktop. Print the [paper choice board](emexpress-paper-board.pdf) on A4. Turn off notifications, stop background apps using the serial port, and confirm the projector displays the intended window.

## Primary stage exchange on the turtle

1. The teacher says “Let’s wrap up soon.” The student taps **Listen**, asks them to repeat it, and taps **Done**. The tone suggestion appears at the top. Swipe for the full transcript and the question. The student can choose **Ask aloud** or leave the review. The teacher answers “You have two minutes.” If the clip takes too long, cancel and show the earlier screen render on slide 4.
2. The teacher shares **Noisy classroom** on the caregiver screen. The student selects **Quick words → Too loud** on the turtle, using **All words** if needed. Listeners nearby can hear the chosen phrase. Pause with the caregiver browser still waiting. The student selects **Share to Mac → Share**.
3. The teacher reads the shared message, selects **Offer a quieter space**, and invites the student to the quieter table. The student chooses **Feedback → Hear reply → That helped**. The browser’s **End sharing** clears the projection. The student can also ask for more help.
4. Use slide 7 for the sensor explanation. With the adult role-player’s consent, show the live raw G9 waveform and the signal-quality status. If the contact is unsteady, the plot remains useful for setup and the BPM stays blank. Continue with **Check in** if the automatic invitation takes too long.

The BOX-3 measures relative room sound with its built-in mic and movement with its accelerometer. Local Whisper processes deliberately submitted Listen and My Words clips. The optional configured LLM uses text and session context, with delivery measurements depending on the mode. Listen provider settings in Operator tools reports the latest review’s source.

Use the standard server for judge-chosen dialogue. Offline Listen covers recognizable wording patterns such as open-ended timing and can carry over a single clear object from the preceding turn. The printer video uses the opt-in `--printer-demo` preset for the two-turn printer exchange. On the Mac’s Listen page, **Expand Listen** gives captions and the question more room. **Ask aloud** reads the displayed question through a local voice when one is available.

## Main scene · noisy classroom

Times are relative to the start of the demo scene. The five-minute [pitch](PITCH.md) uses the physical Listen and Quick Words exchange first. Use the browser scene below if the USB connection is unavailable.

| Time | Stage action | What the audience sees |
| --- | --- | --- |
| 0:00–0:20 | The caregiver chooses **Noisy classroom**, records **Covered their ears**, then selects **Share activity**. The caregiver asks if the student would like a quieter option. | The activity and caregiver observation appear while the child’s message area still waits. |
| 0:20–0:40 | Show the live optical waveform briefly. Say “The turtle can offer a private check-in after a sustained change from this person’s baseline. For this scene, we’re opening the check-in ourselves.” The student chooses **Check in → Choose a message**. | Physical sensor, then a private check-in with an option to dismiss. |
| 0:40–1:05 | The student selects **Too loud**. Pause while the draft is private. The student chooses **Share my message** when ready and may include a preference such as **Ask one question at a time**. | The caregiver receives the child’s exact words and any preference they choose to include. |
| 1:05–1:25 | The caregiver reads the suggested accommodation, selects **Offer a quieter space**, and asks “Would you like to work at the quieter table?” The role-players move or point to a designated quiet place. The student selects **That helped**. | A concrete response followed by feedback from the student. |
| 1:25–1:45 | Open the diagnostics if time allows. | The latest readings and the reason for the current decision. |

If the student chooses **I still need help** in rehearsal, the caregiver can ask what would help or choose **Reply in my own words**. The student can give feedback on the new response. Practice that path as well as **That helped**. Finish the scene by ending sharing and confirming the public window clears.

To show the speech path, the student can choose **Record my words**, say “Can I have more time?”, then choose **Stop recording** and **Use clip**. They can edit the transcription before sharing. For the tight stage slot, use the symbol board.

## When the first offer misses

Give the student role-player a private goal of staying in the room and receiving one instruction at a time. Use the browser board for a silent exchange.

1. The student shares **Need help**. The teacher uses **Reply in my own words** to offer a quieter place.
2. The student chooses **I still need help**, then opens **Something else**. They type “I want to stay here. Please give me one instruction at a time.” The teacher receives those words after **Share revised message**.
3. The teacher replies “We can stay here. First, put your book on the desk.” The student chooses **That helped** if the response meets their need.

Use this role-play to show how a student can correct an accommodation. Use the paired pilot to compare the experience with the participant’s preferred tool. [Evaluation plan](EVALUATION.md)

## Live turtle sensors

1. Pair the turtle from **Operator tools**. Open **Check-in diagnostics** and rest it in a quiet room while the baseline settles. If the first readings were taken in a noisy room, choose **Reset quiet baseline** under **Live room sensors**.
2. Speak normally near the still turtle for several seconds. Show the change in relative mic level in dBFS. If it offers the green **What do you need?** board, choose a phrase or dismiss with **Not now**. In venue noise, open **Check in** manually if the system stays quiet.
3. Move the turtle gently and observe its measurement in mg. The wearer can open **All words** regardless of the readings.
4. With consent, place a fingertip lightly on the sensor. In **Pulse setup and calibration**, verify that the waveform and ADC counts respond. A steady estimate enables **Set resting baseline**. Lift the finger and verify that the BPM clears. The stage example can use sound and movement while Pulse is off.

The readings and the reason for the current recommendation appear in the local operator view. Project only the caregiver window during the handoff.

The built-in BOX‑3 mic supplies the live sound level if HW‑485 A0 clips. The module readouts can still show HW‑507 temperature and humidity and any detected changes on HW‑485 D0.

## Fallbacks

| Failure | Continue with |
| --- | --- |
| No reliable sensor contact, serial conflict, or USB disconnect | Try the spare data cable and close the competing serial app before the pitch. On stage, show the physical assembly, refer to the [USB stream verification](EVIDENCE.md), and finish with the sensor-free **Check in**. |
| Automatic check-in takes too long | Use **Check in → Choose a message**. |
| Projector mirrors the student’s screen | Stop mirroring before opening the student flow. Use the PDF or a prerecorded demo with entirely scripted adult role-play data if extended display is unavailable. |
| Caregiver view closes or expires | Create a fresh caregiver view from the student interface. Open its link in a new window or paste it into the existing projection window. If reconnecting would use the remaining pitch time, switch to the recording. |
| Whisper or the Python dependencies are unavailable | Start the communication-only app with `python3 empath/server.py --communication-only --port 8767`, open the [student board on port 8767](http://127.0.0.1:8767/communicate), and create a fresh caregiver link. Leave out the bench portion. [Offline setup](OFFLINE-RUNTIME.md) |
| Local server or browser fails | Use a short MP4 of the completed exchange and a PDF deck saved on the Mac, then show the physical assembly. Introduce the recording as a rehearsal. |
| Screen or power unavailable | Use the [paper choice board](emexpress-paper-board.pdf). The student points or uses their usual way to choose, the caregiver checks the choice and offers support, and the student can point to either feedback option. |

## Capture for the backup and rehearsal gate

- The [25-second classroom backup](empath-demo-backup.mp4) is a silent capture of a scripted manual check-in. The [ten-slide offline PDF](empath-pitch-offline.pdf) includes firmware renders, the caregiver handoff and the live sensing explanation. Use `make empath-record-care` on the demo Mac to regenerate the clip with Playwright’s FFmpeg component and system FFmpeg installed.
- Run one complete rehearsal with adult teammates, including Listen, the caregiver window waiting, the confirmed share, the accommodation, and the student’s feedback. Keep the bench notes available for questions. Keep window titles and session links outside the frame.
- Play the MP4 and open the PDF on the demo Mac with Wi-Fi off. Check that the care reply and student feedback are readable from across the room. Keep both files together with the deck.
- If the student uses **Hear my draft** during rehearsal, use headphones for the private preview.
- Repeat the timed demo after closing both role windows. Pass when two people can run the whole exchange from a fresh session, the short role-play fits the five-minute preliminary slot, and the fallback plays without a network.

The caregiver verification covers activity context, symbols, accommodation feedback and revocation. It passed with a manual check-in on Chrome and WebKit. The physical BOX-3 has its own bench checks. [Release evidence](EVIDENCE.md)
