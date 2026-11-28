# EMpath USB joystick

The spare DevKitC-1 can act as a keyboard for the browser conversation. Push up for previous focus (Shift+Tab), down for next focus (Tab), left and right for the corresponding arrow keys, and press the centered stick for Enter. Each deliberate motion produces one tap. Return to center and let go before the next action. The controls act on the focused window.

## Wire a passive joystick module

Gather a spare ESP32-S3 DevKitC-1, a passive five-pin joystick, a data USB cable, a breadboard, and four matching resistors. Start with 47 kΩ resistors when available. The layout below uses nine jumper wires. Split power rails need one extra jumper across each rail’s break. [Breadboard PDF](joystick-breadboard.pdf) · [PNG preview](joystick-breadboard.png)

Unplug the DevKit before wiring. This pin map assumes a passive module with two potentiometers and a switch, such as the usual five-pin module marked `GND`, `+5V` or `VCC`, `VRx`, `VRy` and `SW`. Power it at 3.3 V even if the module's supply pin is labeled `+5V`. If a module includes active circuitry or a power indicator, check its current and design before using this GPIO-powered circuit. [Espressif DevKitC-1 v1.1 pinout and USB ports](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html)

| Joystick | DevKitC-1 pin |
|---|---|
| `GND` | `G` |
| `VCC` or `+5V` | `7` (GPIO7, switched 3.3 V) |
| `VRx` | `4` (GPIO4, ADC1) |
| `VRy` | `5` (GPIO5, ADC1) |
| `SW` | `6` (GPIO6, internal pull-up) |

Connect one resistor from `4` to `7` and one from `4` to `G`. Repeat at `5`. Use four matching resistors from 10 to 100 kΩ. Keep them on the DevKit side so they still hold both inputs at idle if the joystick is unplugged. The firmware turns on the supply after reset to meet the ESP32-S3 ADC startup voltage requirement. [Espressif ADC hardware guidelines](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html#adc-functions)

## Build and try it

Run `make joystick-check` from the project root for the Arduino build, the host input test and the ngspice voltage model. The model assumes a passive 10 kΩ joystick and includes the tolerance of the pictured 47 kΩ, 1% resistors when the joystick is disconnected.

```sh
make joystick-navigation
```

For the alternate wiring with `VRy` on GPIO2, build with `make joystick-navigation JOYSTICK_Y_PIN=2`. Move both Y-axis resistor connections to the GPIO2 row if you install them.

Match the flash settings to the exact spare when uploading. Use its USB-to-UART connector to upload if the already-running sketch has no serial endpoint. Then move the cable to the DevKit port marked **USB** for keyboard input. On macOS, dismiss the keyboard identification dialog if it appears and focus the browser conversation page. Let the joystick rest unpressed for half a second before trying the four directions and click. If its orientation is reversed in an axis, set `reverseX` or `reverseY` in the sketch and rebuild. [Espressif Arduino USB documentation](https://docs.espressif.com/projects/arduino-esp32/en/latest/api/usb.html)

### Bench check

1. Focus the conversation page in Chrome. Verify the focus stays still with the stick centered or the module disconnected. Reinsert USB with the stick held, then release it and wait for the center to settle.
2. Push down to reach **Start a conversation**, then press the stick. Use down to reach a symbol, left or right to move between symbols, and a centered press to choose one. Hold a direction or the press and confirm it triggers just once.
3. Move to **Suggest a draft** and press. The preview appears in your editable draft field. Read it there, move one step down to **Share**, and use a separate centered press to send it. The partner sees the text after that press.

The Arduino build, state-machine tests, and the browser flow using the joystick's exact keys passed. USB enumeration and real joystick readings need the physical spare.

```sh
c++ -std=c++17 -Wall -Wextra -Werror firmware/joystick_navigation/tests/navigation_test.cpp \
  -o .build/joystick-navigation-test
.build/joystick-navigation-test
```
