# Stage preflight

Run this from the EMpath directory on the demo Mac after starting the local app with `make empath`.

```sh
python3 scripts/empath-stage.py
```

The checker requests the loaded-model status and the local child and caregiver pages. It lists USB candidates through the app and checks the offline slides, demo video, paper board and sliced cradle. It uses a loopback connection and leaves the microphone, USB port, browser windows and printer untouched. A listed USB port still needs the correct board, cable and fingertip contact at the venue. Run `make empath-verify-care MANUAL=1` for a scripted browser exchange and follow the operator steps for the live rehearsal.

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
3. If using EMband, find the same port under **Sensor device**. Connect and confirm a steady waveform on the adult role-player. For the automatic path, choose **Enable pulse check-ins** in the student view before calibrating. Keep the spare data cable at hand. Use **Request a check-in** if the board or signal becomes unavailable. If presenting the microphone demonstration, verify browser permission and a caption while offline.
4. Time the spoken script with both people and the actual projector. Use a new session for the presentation. [Runbook](DEMO.md) · [Pitch script](PITCH.md)
