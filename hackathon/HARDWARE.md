# EMpath hardware and print checklist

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
| Optional | ESP32-S3 DevKitC-1 v1.1, HW-502 sensor, breadboard, and optical cradle | Run the separate EMband bench or supply a spare ESP32 for the USB recovery test. |

## Wire and rehearse the BOX‑3

Unplug USB before wiring. On the tested analog PulseSensor, connect grey `S` to Bread `G9`, purple `+` to `3V3`, and blue `−` to `GND`. Verify the labels on the module in hand. Secure the wires so the fingertip can rest lightly on the exposed optical face.

1. Pair the BOX‑3 from **Connect the turtle’s BOX-3** in Quick Words. Confirm that **Live G9 sensor** appears in **Pulse** after enabling private pulse check-ins. Let the fingertip signal settle before choosing **Set resting baseline**.
2. Check a fresh **Listen** clip and play a **Quick words** phrase. Repeat with the board in the plush pocket. If the mounted sound or sensor contact is unreliable, use the bare BOX‑3 for hands-on checks and the browser’s **Request a check-in** for the demo. Use the labeled **Synthetic replay** when demonstrating a reproducible pulse rise.
3. Complete the two-port USB change with the same demo tab open. Repeat with a spare ESP32 plugged in. Confirm the BOX‑3 resumes Listen, Quick Words and the fresh live G9 waveform. [Physical acceptance steps](../hardware/plush-turtle/README.md#usb-recovery-and-mounted-pulse-checks) · [Stage runbook](DEMO.md)

A previous bare BOX‑3 check produced a steady estimate through G9. The later paired run confirmed waveform transport and a round trip between live and replay. Stable contact after mounting, fit, audio and the physical two-port recovery still need hands-on checks. [Verification evidence](EVIDENCE.md)

## Separate EMband bench

The earlier DevKitC-1 v1.1 and HW-502 setup uses its own USB connection. The [one-page EMband bench card](empath-hardware-card.pdf) records that setup with GPIO1 and the fingertip cradle. Pack the three tested jumper leads, spares and a cable with the breadboard when bringing this setup. The current EMband sketch defaults to GPIO9. Build the recorded GPIO1, native USB and 16 MiB configuration with the following command.

```sh
make emband EMBAND_PULSE_PIN=1 \
  EMBAND_FQBN=esp32:esp32:esp32s3:USBMode=hwcdc,CDCOnBoot=cdc,FlashSize=16M,PartitionScheme=app3M_fat9M_16MB
```

Disconnect USB before attaching or moving the wires. With the HW-502 components facing you and the three header pins pointing down, the pins read `S`, `+`, and `−` from left to right. Verify the labels on the module in hand. Use GPIO numbers printed on the board, since header position numbers can differ. [Firmware wiring](../firmware/emband/README.md) · [Espressif DevKitC-1 v1.1 header reference](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html)

| HW-502 label | ESP32-S3 label | Function |
| --- | --- | --- |
| `S` | `GPIO1` | Optical analog signal to ADC1 channel 0 |
| `+` | `3V3` | Sensor supply |
| `−` | `GND` | Common ground |

1. With USB disconnected, trace the three connections and check continuity from each labelled sensor pin to its board pin. Check for shorts between `3V3` and `GND`, and inspect for adjacent solder bridges if using the pigtail.
2. With the sensor supply disconnected, power the board from USB and measure approximately 3.3 V from `3V3` to `GND`. Unplug USB, reconnect the supply, power the assembled circuit and check the rail again at the module.
3. Check that moving the USB connector or cable gently leaves the board and sensor fixed. Route wires away from the sensor face so a finger can rest over both optical parts.

The firmware also supports a normally open pushbutton from `GPIO6` to `GND`. It can light an external LED at `GPIO4` through a 330 Ω resistor. Keep the browser’s manual check-in as the demo control until button and LED behavior are confirmed on the actual board. The on-board BOOT button is reserved for mode entry and optional Bluetooth enrollment. [Firmware and pin options](../firmware/emband/README.md) · [Bluetooth enrollment notes](../firmware/emband_ble/README.md)

### Recheck the EMband bench

1. Connect the known cable to the DevKit-C’s native USB port. Close any serial monitor before selecting the device in EMpath. Hardware enumeration for the last successful test was `/dev/cu.usbmodem1101`. The path can change after reconnecting.
2. Connect EMband in the app. For a caregiver session, choose **Enable pulse check-ins** in the student view before measuring a baseline. Have an adult teammate rest a fingertip lightly across both optical parts and keep still until the waveform repeats and the estimate settles, typically 10–15 seconds with a steady signal. Set the personal baseline on the bench page. Check that lifting the finger makes the app stop reporting a stable pulse.
3. Reposition the sensor in the room’s lighting and repeat if the waveform is noisy. Avoid a bright light shining directly on the optics. Stabilize the cable if slight movement changes the trace.
4. Test a software manual check-in with the sensor disconnected. If USB fails onstage, switch to the manual check-in. Use the separate, labeled synthetic rehearsal when showing a reproducible automatic invitation. [Demo runbook](DEMO.md)
5. For the automated check in a separate browser, disconnect the sensor in any other app tab first. Run `make empath-verify USB=/dev/cu.usbmodem1101`, substituting the current device if needed. The command opens the physical board and checks receipt of samples. Human fit and usable signal are checked on the table.

The DevKit caregiver rehearsal received live USB pulse records and completed the sharing, accommodation and feedback exchange. A separate run passed without the sensor. The P1S project was sliced and reopened offline. The optional GPIO button has a software path into the learner's private prompt when their board is attached. The physical button still needs a bench check. A new opt-in attachment clears the previous estimate and asks for a fresh baseline when the sensor changes hands. [Verification evidence](EVIDENCE.md)

The tested DevKit was built with native USB CDC, 16 MiB flash and the `app3M_fat9M_16MB` partition scheme. The verified application-only recovery archive stays with the operator’s private bench files. The standard Arduino build and upload steps use the settings for the actual board. [Firmware source and configuration](../firmware/emband/README.md)

## Print and fit

Use the [P1S project](../hardware/hw502-case/hw502-cradle-p1s.3mf) for a P1S with a 0.4 mm nozzle, textured PEI plate, and Bambu PLA Basic. The [STL](../hardware/hw502-case/hw502-cradle.stl) and [STEP](../hardware/hw502-case/hw502-cradle.step) support other compatible setups. Confirm the actual nozzle, plate and loaded filament before re-slicing. Orient the 32 × 31.85 × 9.4 mm part flat, open side up. The saved profile uses 0.20 mm layers, three walls, a 2.2 mm solid floor, and no supports. Bambu Studio estimates 8 minutes 32 seconds and 4.57 g PLA for the saved slice. [Print notes and fit checks](../hardware/hw502-case/README.md)

Measure the PCB before printing if possible. The part was designed around a photo-estimated 15.5 × 19.0 × 1.6 mm PCB. The 16.7 × 20.3 mm pocket leaves room for modest measurement and print variation. Dry-fit the loose board with its optics facing up. Confirm it rests on all four guides and the rear opening clears the connector. Secure the cable only after the fit check.

## Hardware extensions

| Item | Current state and dependency |
| --- | --- |
| 16×2 LCD | Candidate for a short local prompt or acknowledgment. Photograph the rear, model mark and connector labels. A bare 16-pin parallel board and a module with an I²C adapter require different wiring. Confirm supply and logic levels from the identified module before choosing pins. [Example 5 V I²C module](https://wiki.dfrobot.com/dfr0063) |
| Bluetooth | Firmware builds and the board was discovered. Complete macOS pairing and reconnect testing before using it for a demo. |
| GSR and haptics | Future additions. The current BOX‑3 supplies motion alongside its optical pulse input. |
