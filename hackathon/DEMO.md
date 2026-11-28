# Caregiver-first live demo

In a classroom, an adult can notice that something changed and still be unsure what a student needs. EMpath gives the student a way to share the need and tell the adult whether the response helped. Use consenting adult teammates as role-players. The classroom and playtime scenes are scripted, so nobody needs to recreate overload or distress.

## People, screens and setup

| Role | Job |
| --- | --- |
| Presenter | Narrate the scene, watch the clock and introduce the live or recorded evidence. |
| Student role, played by an adult | Open the private check-in, select a symbol, choose when to share and respond after the caregiver acts. |
| Caregiver role, played by an adult | Share the activity context, read the confirmed need, offer an accommodation and follow up. |
| Demo operator | Set up the USB sensor and projector, keep the companion link private and switch to the fallback if needed. The presenter can also do this. |

1. Start the local server with `make empath`. Open [EMband setup](http://127.0.0.1:8765), [the student interface](http://127.0.0.1:8765/communicate) and the offline slide deck on the demo Mac. If the microphone is part of the demo, grant Chrome access and verify the cached model starts while offline. [Setup](../README.md#run-empath)
2. Connect the wired EMband in the browser and verify the USB port belongs to the labeled DevKit-C. The live waveform can demonstrate the hardware even when the scene uses the manual check-in. [Wiring](../firmware/emband/README.md)
3. On the student interface, choose **Set up caregiver view**, then **Open caregiver view** in a separate Chrome window. Put that window on the projector in extended display mode. Keep the student window on the Mac. Capture or mirror a student screen only for a planned view with a consenting adult and scripted text. Use a fresh session for the final run so no old reply is visible.
4. To show the resting baseline or automatic invitation, choose **Enable pulse check-ins** in the student view first. Have the adult role-player obtain a steady signal, then choose **Set baseline** on the bench page. A new student attachment clears the previous estimate and baseline. For the manual scene, the live waveform alone can illustrate EMband.
5. Run the [stage preflight](STAGE-CHECK.md), then try the live flow once with USB and once with the sensor disconnected. Put the backup video and projection PDF on the desktop. Print the [paper choice board](emexpress-paper-board.pdf) on A4. Turn off notifications, stop background apps using the serial port, and confirm the projector displays the intended window.

## Main scene · noisy classroom

Times are relative to the start of the demo scene. For the tighter full-deck version, use the live-demo slot in the [pitch script](PITCH.md), have the activity and USB waveform ready, and move the playtime comparison to the next slide or questions. Adjust both to the organizer’s confirmed pitch slot.

| Time | Stage action | What the audience sees |
| --- | --- | --- |
| 0:00–0:20 | The caregiver shares **Noisy classroom** using **Share activity** and asks the student to get their materials ready. The presenter explains that the adult knows the situation but still needs to check what would help. | Known activity on the caregiver view. |
| 0:20–0:40 | Show the live optical waveform briefly. Say “The band can offer a private check-in after a sustained change from this person’s baseline. For this scene, we’re opening the check-in ourselves.” The student chooses **Request a check-in**. | Physical sensor, then a private check-in with an option to dismiss. |
| 0:40–1:05 | The student selects **Too loud**. First leave the choice unshared so the caregiver window still waits. The student chooses **Share my message** when ready. If the automatic prompt made the pulse observation checkbox available, leave it unchecked for this scene. | The caregiver window receives the child’s confirmed need on share. |
| 1:05–1:25 | The caregiver reads the suggested accommodation, selects **Offer a quieter space**, and asks “Would you like to work at the quieter table?” The role-players move or point to a designated quiet place. The student selects **That helped**. | A concrete response followed by feedback from the student. |
| 1:25–1:45 | Move to the playtime contrast or keep it on a single backup slide if the slot is short. | The same kind of pulse change can have a different explanation. |

If the student chooses **I still need help** in rehearsal, the caregiver can ask what would help or choose **Reply in my own words**. The student can give feedback on the new response. Practice that path as well as **That helped**. Finish the scene by ending sharing and confirming the public window clears.

## Contrast scene · playtime

Open a fresh session and have the caregiver share **Playtime**. Use the same labeled synthetic waveform as in the classroom rehearsal, or show the [two-context comparison](empath-same-pulse.png). The student can dismiss the private prompt or explicitly share that they are okay. The caregiver can acknowledge that response and allow play to continue. With dismissal alone, the caregiver sees no new confirmed need. This is a scripted comparison of context and confirmation.

To show the actual automatic timing, launch `make empath-rehearsal`. In the [student rehearsal view](http://127.0.0.1:8766/communicate), choose **Set up caregiver view** and **Enable pulse check-ins**. In the [synthetic pulse instance](http://127.0.0.1:8766), connect the rehearsal source, wait for a stable estimate and choose **Set baseline**. Return to the student view and allow about 20 seconds for the private invitation. The synthetic waveform goes through the real threshold. Start a new sensor connection to repeat it. For a short pitch, show the [labeled automatic prompt screenshot](empath-pulse-rehearsal.png) and keep the main exchange live. [Automatic rehearsal setup](../empath/DEMO.md#rehearse-the-automatic-invitation)

## Fallbacks

| Failure | Continue with |
| --- | --- |
| No reliable sensor contact, serial conflict, or USB disconnect | Try the spare data cable and close the competing serial app before the pitch. On stage, show the physical assembly, refer to the [USB stream verification](EVIDENCE.md), and finish with the sensor-free **Request a check-in**. |
| Automatic check-in takes too long | Use manual check-in for the live scene and show the [labeled synthetic prompt screenshot](empath-pulse-rehearsal.png) if useful. |
| Projector mirrors the student’s screen | Stop mirroring before opening the student flow. Use the PDF or a prerecorded demo with entirely scripted adult role-play data if extended display is unavailable. |
| Caregiver view closes or expires | Create a fresh caregiver view from the student interface. Open its link in a new window or paste it into the existing projection window. If reconnecting would use the remaining pitch time, switch to the recording. |
| Whisper or the Python dependencies are unavailable | Start the communication-only app with `python3 empath/server.py --communication-only --port 8767`, open the [student board on port 8767](http://127.0.0.1:8767/communicate), and create a fresh caregiver link. Leave out the bench portion. [Offline setup](OFFLINE-RUNTIME.md) |
| Local server or browser fails | Use a short MP4 of the completed exchange and a PDF deck saved on the Mac, then show the physical assembly. Introduce the recording as a rehearsal. |
| Screen or power unavailable | Use the [paper choice board](emexpress-paper-board.pdf). The student points or uses their usual way to choose, the caregiver checks the choice and offers support, and the student can point to either feedback option. |

## Capture for the backup and rehearsal gate

- The [classroom backup](empath-demo-backup.mp4) is a silent capture of the actual app. Both sides show scripted choices and use the manual check-in. The [offline PDF](empath-pitch-offline.pdf) contains the deck and a caregiver screenshot. Use `make empath-record-care` on the demo Mac to regenerate the clip with Playwright’s FFmpeg component and system FFmpeg installed.
- Run one complete rehearsal with adult teammates, including the caregiver window waiting, the confirmed share, the accommodation, and the student’s feedback. The team can capture additional bench or synthetic clips if needed for the confirmed event format. Keep window titles and session links outside the frame.
- Play the MP4 and open the PDF on the demo Mac with Wi-Fi off. Check that the care reply and student feedback are readable from across the room. Keep both files together with the deck.
- If the student uses **Hear my draft** during rehearsal, use headphones for the private preview.
- Repeat the timed demo after closing both role windows. Pass when two people can run the whole exchange from a fresh session, the short role-play fits the confirmed time, and the fallback plays without a network.

The caregiver verification covers activity context, symbols, accommodation feedback and revocation. It passed with live USB, without a sensor, and with the labeled synthetic automatic invitation. [Release evidence](EVIDENCE.md)
