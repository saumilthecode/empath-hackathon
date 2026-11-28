# Stage preflight

Run this from the EMpath directory on the demo Mac after starting the local app with `make empath`.

```sh
python3 scripts/empath-stage.py
```

The checker requests the loaded-model status and the local child and caregiver pages. It lists USB candidates through the app and checks the stage files, including the offline slides, demo video and paper board. It uses a loopback connection and leaves the microphone, USB port, browser windows and printer untouched. A listed USB port still needs the correct board, cable and fingertip contact at the venue. Run `make empath-verify-care MANUAL=1` for a scripted browser exchange and follow the operator steps for the live rehearsal.

| Setup | Command |
| --- | --- |
| Confirm a specific board when several USB ports appear | `python3 scripts/empath-stage.py --usb /dev/cu.usbmodem1101` using the path shown on this Mac |
| Check a sensor-free stage setup | `python3 scripts/empath-stage.py --mode manual` |
| Check the communication-only backup on port 8767 | `python3 scripts/empath-stage.py --mode manual --port 8767` after starting it with `python3 empath/server.py --communication-only --port 8767` |
| Verify the labeled synthetic source after `make empath-rehearsal` | `python3 scripts/empath-stage.py --mode rehearsal` |
| Inspect only the offline files in this checkout | `python3 scripts/empath-stage.py --files-only` |
| Inspect the files in an extracted handoff | `python3 scripts/empath-stage.py --files-only --root /path/to/extracted/EMpath` |

The app starts on port 8765 and the rehearsal on 8766. Pass `--port` when using a different local port. The script exits with a nonzero status when a required check fails. It uses Python’s standard library. With `pdfinfo` it verifies PDF page counts, including the separate pilot cards. With `ffprobe` it reports video metadata. Without one of those tools it checks the affected file signature and prints a warning. If the extracted package includes `SHA256SUMS.txt`, the checker verifies the stage assets against that manifest.

## On the venue Mac

1. Open the [offline slides](empath-pitch-offline.pdf) and play the [backup recording](empath-demo-backup.mp4) all the way through. The recording is silent, so time your narration alongside it. Put the [A4 paper choice board](emexpress-paper-board.pdf) with the stage kit.
2. With the projector in extended display mode, open [the child view](http://127.0.0.1:8765/communicate) on the Mac and create a caregiver view. Project only the caregiver window. Select a child choice privately, confirm the caregiver view is still waiting, then share it. After two-person feedback, end the session and confirm the projected message disappears.
3. Set the BOX-3 in reach and check that the plush leaves the screen, mic, speaker and cable clear. If the mount is unfinished, use the bare BOX-3 on the table. In **Quick Words**, expand **Connect the turtle’s BOX-3**, find the USB port and pair. If the adult role-player opts in, choose **Enable pulse check-ins** in the **Pulse** panel to see the live G9 waveform. Once the adult role-player has a steady reading, choose **Set resting baseline**. Keep the spare data cable at hand. **Check in** works on the board if the signal becomes unavailable. For **Listen**, confirm an intentional clip through the built-in mic and a spoken question through the speaker. A browser-recorded clip separately needs microphone permission.
4. When pulse replay is selected on the rehearsal server, the source reads **Synthetic replay**. A wired waveform reads **Live G9 sensor**. Independently identify whether sound and motion are live or preset. Time the spoken script with both people and the actual projector. Use a new session for the presentation. [Runbook](DEMO.md) · [Pitch script](PITCH.md)

## Three rehearsal passes

Use separate fresh sessions. Record the elapsed pitch time, the fallback used and any failed action. A prerecorded browser run or a firmware emulator cannot establish that the mounted unit passed these physical checks.

| Pass | How to run it | Pass condition |
| --- | --- | --- |
| 1 · Wired | Use the BOX-3 and a consenting adult wearer. Complete Listen, Quick Words, explicit share, caregiver reply and wearer feedback. If Pulse is enabled, check the source and a fresh steady estimate before setting the baseline. | The audience hears the chosen words. The caregiver waits for Share, receives the reply confirmation and clears at End sharing. The full pitch ends within five minutes. |
| 2 · USB interruption | Leave the same browser tab open, unplug the BOX-3, and leave a spare ESP32 attached. Observe reconnection status. Replug the BOX-3 on a different Mac port and time its return. Repeat the Listen, Quick Words and live G9 checks. | The app returns to the original BOX-3. Record the recovery time. On stage the browser handoff can continue immediately if USB is delayed. |
| 3 · Offline and sensor-free | With venue internet unavailable, open the PDF. Start the communication-only server, create a fresh caregiver link and use **Check in → Choose a message**. Share **Too loud**, offer a quieter space and answer **That helped**. Play the MP4 locally. | The projector shows the caregiver window, then the labeled recording. Both people can complete the handoff and use the paper board if the display fails. |

For the final round, repeat the [ten-minute sequence](PITCH.md#ten-minute-final) including the two-context comparison. The prelim and final Q&A allocations are two and five minutes respectively.
