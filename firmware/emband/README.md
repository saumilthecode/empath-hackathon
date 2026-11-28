# EMband DevKit-C bench firmware

Use an ESP32-S3 DevKit-C and an HW-502 optical sensor. With the sensor components facing you and the header pointing down, `S`, `+`, and `−` run from left to right.

| From | To |
| --- | --- |
| HW-502 `S` | `GPIO1` (`ADC1_CH0`) |
| HW-502 `+` | `3V3` |
| HW-502 `−` | `GND` |
| Optional normally open pushbutton | `GPIO6` and `GND` |
| Optional external LED | `GPIO4` → 330 Ω resistor → LED anode, then LED cathode → `GND` |

Unplug USB before wiring or soldering. Use a 3-pin socket or soldered pigtail for the sensor and a pin header or screw terminal for the connections to the DevKit-C. Give the wires a tie-down so movement does not pull on the joints. Check continuity end to end and check for a short between `3V3` and `GND` before reconnecting USB. Keep the optical face exposed.

Use **ESP32S3 Dev Module** with **USB CDC On Boot** disabled for the USB-to-UART connector, or set it to **Enabled** for the ESP32-S3's native USB connector. The matching Arduino CLI FQBNs are `esp32:esp32:esp32s3` and `esp32:esp32:esp32s3:CDCOnBoot=cdc`.

The serial stream uses 115200 baud and one LF-terminated line per record. Samples are raw 12-bit decimal counts at approximately 100 Hz. The board announces `EMPATH EMBAND 1` every two seconds and replies with the same line on `?`. A debounced button press emits `BUTTON PRESS` and lights the external LED while held. Releasing the button turns the LED off.
