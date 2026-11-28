# EMband DevKit-C bench firmware

Use the ESP32-S3 DevKit-C with a three-wire analog PulseSensor. Follow the `+`, `−`, and `S` markings on the connected sensor. The wired build samples GPIO9. Set `EMBAND_PULSE_PIN` for another ADC-capable pin from GPIO1 through GPIO20. [PulseSensor electrical specs](https://pulsesensor.com/pages/open-hardware) · [Espressif ADC pin table](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html#adc)

| From | To |
| --- | --- |
| Grey `S` | `GPIO9` (`ADC1_CH8`) |
| Purple `+` | `3V3` |
| Blue `−` | `GND` |
| Optional normally open pushbutton | `GPIO6` and `GND` |
| Optional external LED | `GPIO4` → 330 Ω resistor → LED anode, then LED cathode → `GND` |

Unplug USB before wiring or soldering. Use a 3-pin socket or soldered pigtail for the sensor and a pin header or screw terminal for the connections to the DevKit-C. Give the wires a tie-down so movement does not pull on the joints. Check continuity end to end and check for a short between `3V3` and `GND` before reconnecting USB. Keep the optical face exposed.

Use **ESP32S3 Dev Module** with **USB CDC On Boot** disabled for the USB-to-UART connector, or set it to **Enabled** for the ESP32-S3's native USB connector. The matching Arduino CLI FQBNs are `esp32:esp32:esp32s3` and `esp32:esp32:esp32s3:CDCOnBoot=cdc`.

The serial stream uses 115200 baud and one LF-terminated line per record. Samples are raw 12-bit decimal counts at approximately 100 Hz. The board announces `EMPATH EMBAND 1` every two seconds and replies with the same line on `?`. A debounced button press emits `BUTTON PRESS` and lights the external LED while held. Releasing the button turns the LED off.

On the Mac, open **Captions and sensor**, choose the DevKit's USB port, and connect. Rest a fingertip on the lit face until the pulse estimate settles, then select **Set baseline**. The live sensor uses its measured baseline. The separately listed **Synthetic rehearsal pulse** uses the 70 BPM demo reference.

For a flat waveform, measure `+` to `−` for the supply and `S` to `−` for the signal. At 3.3 V supply, the published PulseSensor design idles near half the supply, about 1.65 V. [PulseSensor analog output](https://pulsesensor.com/pages/open-hardware)
