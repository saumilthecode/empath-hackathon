# Local BOX‑3 touchscreen checks

From the repository root, run `python3 firmware/box3_conversation/tests/run.py`. It uses a C++17 compiler, Arduino CLI, and the Adafruit GFX and ArduinoJson versions pinned in the [firmware setup](../README.md). The test runs locally without a board, network, or API key.

The runner compiles the turtle sketch with the installed Adafruit GFX renderer and ArduinoJson parser. The host fixtures supply USB messages, clock ticks, microphone samples, and I²C touch reports. The runner replays the same taps and swipes through the GT911 and TT21100 parser paths and checks that they produce identical pixels.

- Home renders in its paired and disconnected states.
- Listen reaches recording and processing. A canceled result stays out of the next review.
- Tone and the first question appear on the landing screen. Short clips and My Words recordings also show a tone. Swiping reveals every transcript line and stops at the upper and lower bounds.
- The Pulse screen labels live G9 and clears the BPM when contact needs attention or samples stop.
- A green check-in can be dismissed. A context update during a held touch preserves the selected Quick Words tile. Fixed ordering survives a context change and reopening the board. Both All Words pages fit the screen, including the long **Somewhere quiet** label.

The PNGs are written under `.build/box3-ui/gt911` and `.build/box3-ui/tt21100`. `screenshots.sha256` stores hashes of the uncompressed RGB pixels. For an intended visual change, inspect the generated frames before running `python3 firmware/box3_conversation/tests/run.py --update-snapshots`.

Use a physical device for the panel orientation, touch accuracy, optical contact, microphone and speaker quality. Use the server and serial tests for the 30-word budget, USB reconnect and playback transfer.
