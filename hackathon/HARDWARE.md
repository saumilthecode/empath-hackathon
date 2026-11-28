# EMpath hardware and print checklist

The live demo uses the ESP32-S3 DevKitC-1 v1.1 and HW-502 optical module on a table, powered and connected through the Mac’s USB port. The cradle is a bench fixture for the fingertip sensor. A manual check-in is available in EMpath whenever a sensor is unavailable or the reading is unstable.

Print the [one-page EMband bench card](empath-hardware-card.pdf) for the three pin connections, fingertip contact check and cradle orientation.

## Pack for the event

| Quantity | Item | Purpose |
| --- | --- | --- |
| 1 | Demo Mac and its charger | Run the local app, use the Mac microphone, and power EMband. |
| 1 | ESP32-S3 DevKitC-1 v1.1 | Use the board and USB connector already tested with the app. |
| 1 | HW-502 optical pulse sensor | Place both optical parts under a fingertip. |
| 1 + 1 spare | Known data-capable USB cable in the board’s connector size | Use the same cable and native USB connector from rehearsal. |
| 1 | Small breadboard | Keep the working board and three sensor connections together for transport. |
| 3 + 3 spares | Jumper leads that fit the ESP32 and HW-502 headers | Carry spares in the same connector type as the tested leads. |
| 1 | Multimeter | Check wiring continuity and the 3.3 V rail. |
| 1 each if available | External display and tested adapter | Show the caregiver view separately from the child’s screen. |
| Optional | Opaque PLA cradle, removable adhesive dots, mini cable tie and a three-wire insulated pigtail | Removable sensor holder and strain relief after a fit check. |

Pack the spare leads and USB cable with the breadboard. If the cradle is unavailable, secure the sensor PCB to a nonconductive backing, keep the optical face exposed, and retain the three proven jumper connections.

## Wiring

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

## Rehearse on the demo table

1. Connect the known cable to the DevKit-C’s native USB port. Close any serial monitor before selecting the device in EMpath. Hardware enumeration for the last successful test was `/dev/cu.usbmodem1101`. The path can change after reconnecting.
2. Connect EMband in the app. For a caregiver session, choose **Enable pulse check-ins** in the student view before measuring a baseline. Have an adult teammate rest a fingertip lightly across both optical parts and keep still until the waveform repeats and the estimate settles, typically 10–15 seconds with a steady signal. Set the personal baseline on the bench page. Check that lifting the finger makes the app stop reporting a stable pulse.
3. Reposition the sensor in the room’s lighting and repeat if the waveform is noisy. Avoid a bright light shining directly on the optics. Stabilize the cable if slight movement changes the trace.
4. Test a software manual check-in with the sensor disconnected. If USB fails onstage, switch to the manual check-in. Use the separate, labelled synthetic rehearsal when showing a reproducible automatic invitation. [Demo runbook](../empath/DEMO.md)
5. For the automated check in a separate browser, disconnect the sensor in any other app tab first. Run `make empath-verify USB=/dev/cu.usbmodem1101`, substituting the current device if needed. The command opens the physical board and checks receipt of samples. Human fit and usable signal are checked on the table.

The current caregiver build received live USB pulse records and completed the sharing, accommodation and feedback exchange. A separate run passed without the sensor. The P1S project was sliced and reopened offline. The optional GPIO button has a software path into the learner's private prompt when their board is attached. The physical button still needs a bench check. A new opt-in attachment clears the previous estimate and asks for a fresh baseline when the sensor changes hands. [Verification evidence](EVIDENCE.md)

The tested DevKit was built with native USB CDC, 16 MiB flash and the `app3M_fat9M_16MB` partition scheme. The verified application-only recovery archive stays with the operator’s private bench files. The standard Arduino build and upload steps use the settings for the actual board. [Firmware source and configuration](../firmware/emband/README.md)

## Print and fit

Use the [P1S project](../hardware/hw502-case/hw502-cradle-p1s.3mf) for a P1S with a 0.4 mm nozzle, textured PEI plate, and Bambu PLA Basic. The [STL](../hardware/hw502-case/hw502-cradle.stl) and [STEP](../hardware/hw502-case/hw502-cradle.step) support other compatible setups. Confirm the actual nozzle, plate and loaded filament before re-slicing. Orient the 32 × 31.85 × 9.4 mm part flat, open side up. The saved profile uses 0.20 mm layers, three walls, a 2.2 mm solid floor, and no supports. Bambu Studio estimates 8 minutes 32 seconds and 4.57 g PLA for the saved slice. [Print notes and fit checks](../hardware/hw502-case/README.md)

Measure the PCB before printing if possible. The part was designed around a photo-estimated 15.5 × 19.0 × 1.6 mm PCB. The 16.7 × 20.3 mm pocket leaves room for modest measurement and print variation. Dry-fit the loose board with its optics facing up. Confirm it rests on all four guides and the rear opening clears the connector. Secure the cable only after the fit check.

## Hardware extensions

| Item | Current state and dependency |
| --- | --- |
| 16×2 LCD | Candidate for a short local prompt or acknowledgment. Photograph the rear, model mark and connector labels. A bare 16-pin parallel board and a module with an I²C adapter require different wiring. Confirm supply and logic levels from the identified module before choosing pins. [Example 5 V I²C module](https://wiki.dfrobot.com/dfr0063) |
| Bluetooth | Firmware builds and the board was discovered. Complete macOS pairing and reconnect testing before using it for a demo. |
| GSR, motion and haptics | Future additions. The current board supplies the optical pulse input. |
