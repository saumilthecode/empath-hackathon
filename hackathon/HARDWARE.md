# EMpath hardware checklist

The primary stage hardware is the ESP32-S3-BOX-3 with a PulseSensor on **G9 of the BOX‑3 Bread dock**. One USB data cable powers the BOX‑3 and carries touch, speech, motion, room sound and pulse to the demo Mac. The BOX‑3 keeps its original case inside the plush turtle once the mounting and audio checks pass. Use the built-in mic and speaker for the stage run. [Board setup](../firmware/box3_conversation/README.md) · [Plush assembly and checks](../hardware/plush-turtle/README.md)

## Pack for the event

| Quantity | Item | Purpose |
| --- | --- | --- |
| 1 | Demo Mac and charger | Run the local app and power the BOX‑3. |
| 1 | ESP32-S3-BOX-3 and Bread dock | Run Listen, Quick Words, and the live sensors over one USB connection. |
| 1 | Analog PulseSensor and three leads | Connect the optical input to G9 and leave the sensor face accessible. |
| 1 | IKEA BLÅVINGAD plush turtle and removable mount | Carry the cased BOX‑3 with the touchscreen and audio openings clear. |
| 1 + 1 spare | Known data-capable USB cables | Use the BOX‑3 data port and keep a tested spare for the Mac. |
| 1 | Multimeter | Check wiring continuity and the 3.3 V rail. |
| 1 each if available | External display and tested adapter | Show the caregiver view separately from the child’s screen. |
| Optional | Spare ESP32-S3 | Check that USB recovery selects the original BOX-3 when another board is connected. |

## Wire and rehearse the BOX‑3

Unplug USB before wiring. On the tested analog PulseSensor, connect grey `S` to Bread `G9`, purple `+` to `3V3`, and blue `−` to `GND`. Verify the labels on the module in hand. Secure the wires so the fingertip can rest lightly on the exposed optical face.

1. Pair the BOX‑3 from **Connect the turtle’s BOX-3** in Quick Words. Confirm that **Live G9 sensor** appears in **Pulse** after enabling private pulse check-ins. Let the fingertip signal settle before choosing **Set resting baseline**.
2. Check a fresh **Listen** clip and play a **Quick words** phrase. Repeat with the board in the plush pocket. If the mounted sound or sensor contact is unreliable, use the bare BOX‑3 for hands-on checks and the browser’s **Request a check-in** for the demo.
3. Complete the two-port USB change with the same demo tab open. Repeat with a spare ESP32 plugged in. Confirm the BOX‑3 resumes Listen, Quick Words and the fresh live G9 waveform. [Physical acceptance steps](../hardware/plush-turtle/README.md#usb-recovery-and-mounted-pulse-checks) · [Stage runbook](DEMO.md)

A previous bare BOX‑3 check produced a steady estimate through G9. The paired bench run confirmed waveform transport, contact loss and recovery on a different USB port. Stable contact after mounting, fit and mounted audio still need hands-on checks. [Verification evidence](EVIDENCE.md)

## Optional room diagnostics

The BOX-3's built-in microphone and accelerometer supply the live EMsense sound and movement inputs. The optional HW‑507 and HW‑485 supply extra temperature, humidity and external sound readings for the operator. The bench saw a valid HW‑507 reading and flagged the HW‑485 analog input at the ADC ceiling. [Connections and units](../firmware/box3_conversation/README.md#usb-protocol)
