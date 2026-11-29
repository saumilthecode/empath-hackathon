# EMpath on the ESP32-S3-BOX-3

The BOX-3 uses its built-in touchscreen, dual microphones, speaker and motion sensor over one USB data cable. The Mac handles transcription and speech synthesis. The Bread dock exposes **G9** for the PulseSensor’s grey `S` wire. Connect purple `+` to `3V3` and blue `−` to `GND`.

Pair from **Operator tools → Connect the turtle’s BOX-3** in the Mac’s Quick Words view. On the turtle, tap **Listen** and **Done** to process a short clip. The first screen shows a tentative tone. Swipe for the transcript and details. **Ask aloud** plays a suggested question when one is available. **Quick Words** opens the board and each tile speaks a phrase through the built-in speaker. **All Words** keeps every phrase in a stable order. **Share to Mac** opens a separate confirmation. [Turtle assembly and rehearsal](../../hardware/plush-turtle/README.md)

After pairing, choose **Enlarge turtle view** to see the actual 320 × 240 screen on the Mac. The view includes private Listen reviews. Use the turtle to tap and scroll.

Sensing starts with the paired turtle. The device shows a single short highlight when an invitation opens the board. **Not now** dismisses it. The four main tiles start in fixed positions, and an invitation can outline a relevant tile. In **All words**, choose **Use suggestions** to opt into contextual choices. The turtle saves the selected order mode across restarts.

Choose **Enable pulse check-ins** in Quick Words, then open **Operator tools → Pulse setup and calibration** to see the source and waveform. Hold a fingertip lightly on the optical face and choose **Set resting baseline** when the estimate settles. The panel shows live ADC counts and the waveform before a steady estimate is available.

## Build and upload

Use Arduino-ESP32 4.0.0 and the pinned libraries below. Build from the workspace root.

```sh
arduino-cli lib install 'Adafruit GFX Library@1.12.6' 'ArduinoJson@7.4.2' 'DHT sensor library@1.4.6'
make box3-conversation
arduino-cli board list
arduino-cli upload --fqbn 'esp32:esp32:esp32s3box:USBMode=hwcdc' \
  --input-dir "$PWD/.build/box3-conversation" --port /dev/cu.usbmodemXXXX \
  firmware/box3_conversation
```

Use the data port on the handheld unit. Identify the specific BOX-3 port before uploading. The BOX-3 and a generic ESP32-S3 development board can both look like an ESP32-S3 to USB tools. The `esp32s3box` Arduino target supplies the native USB, 16 MB flash and octal PSRAM settings.

## On-device check

1. In Quick Words, open **Operator tools** and connect the BOX‑3 under **Connect the turtle’s BOX-3**. The touchscreen shows **Listen**, **Quick Words** and **Pulse**.
2. Tap **Listen** and briefly speak near the BOX‑3. Choose **Done** and check the tone beside the first review. Try **My words → Stop → Use clip** and check the tone above the private draft. A quiet or very short clip should open a review with a tone and retry guidance. **Cancel** during recording or processing returns Home. The BOX mute button gates the microphone.
3. Tap **Quick words** and a message to hear it. Open **All words** to reach both pages and select **Use suggestions** if you want the short board to follow context. To send the spoken phrase to the caregiver, choose **Share to Mac**, then **Share**.
4. Open **Pulse** and watch the live reading settle with steady fingertip contact. Lift your finger and check that the current BPM disappears. For the two-port recovery, spare-board and mounted checks, follow the [plush acceptance steps](../../hardware/plush-turtle/README.md#usb-recovery-and-mounted-pulse-checks).

The prototype BOX-3 passed the USB handshake, touchscreen clarification and sharing, and audible playback. The pin and controller mappings follow the [Espressif BOX-3 BSP](https://github.com/espressif/esp-bsp/tree/master/bsp/esp-box-3) and [BOX-3 mainboard schematic](https://github.com/espressif/esp-box/blob/master/hardware/SCH_ESP32-S3-BOX-3_V1.0/SCH_ESP32-S3-BOX-3-MB_V1.1_20230808.pdf).

## USB protocol

Newline-delimited JSON runs on native USB CDC at a nominal 115200. The host sends `{"state":"probe"}` and the BOX replies with `event:ready`, the touch I²C address, and I²S, codec and mute flags. After that handshake, the Mac can recover the same USB vendor, product, and serial number on a changed device path when the match is unique. The host sends `state:ready` with `incoming`, `draft`, `draft_id`, `transcript`, `explanation`, boolean `recorded`, `status` and `capture_revision`. A private review can have source words and an explanation with an empty `draft`. Its `draft_id`, when present, allows **Dismiss** to clear the review. The revision advances when the Mac finishes handling a clip. Send `state:keepalive` every two seconds and `state:idle` when disconnecting. The BOX clears the active view after eight seconds without a host heartbeat.

The Mac requests a confirmed screen with `state:screen_request`, a `view` number for this opening, and the last complete `after` revision. Firmware with `screen_text:true` sends `event:screen` with the screen words, controls and `content` revision, then ordered RGB565 runs for the same view and frame revision. The content revision changes when a full screen is redrawn. The frame revision also advances while a wearer scrolls. Each run contains a one-byte count and a two-byte little-endian colour. An unchanged screen gets a `current:true` confirmation. The browser waits for a frame for its current opening and clears an image when confirmations stop. **Full text** enlarges the same screen’s words and controls.

**Clarify** emits `event:clarify`. **Share** and **Discard draft** emit `event:share` and `event:discard` with the reviewed `draft_id`. **Hear aloud** emits `event:hear` with `target:incoming` or `target:draft`.

**Quick words** emits `event:phrase` with `key` set to `too_loud`, `more_time`, `break`, `water`, `help`, or `okay`. The host returns a private draft with a new `draft_id`.

For an active invitation, the host sends `checkin_id` and `checkin_text` in `state:ready`. **Not now** emits `event:care_dismiss` and the current `checkin_id`. For a reply awaiting feedback, the ready packet includes `feedback_id`. **That helped** and **Still need help** emit `event:care_feedback` with that ID as `response_id` and `feedback` set to `helped` or `more`.

After **Use clip**, the BOX sends `event:audio_begin` with `mode:compose` or `mode:clarify` and `rate:16000`. It follows with `event:audio_chunk` JSON messages containing base64 `pcm`, then `event:audio_end` with the total decoded `bytes`.

The host replies to requested playback with `audio:begin`, `audio:chunk`, and `audio:end`. Number the begin record `seq:0` and increment the number for each subsequent record. Wait for `event:audio_ack` with the matching `seq` before sending the next record. The BOX acknowledges a retry of its most recent record without using its data again. Each decoded chunk is at most 1024 bytes of 16-bit signed mono little-endian PCM. Host playback clips have a ten-second limit and are buffered in RAM before the speaker plays.

The host sets `care_mode: true` in its ready packet for the caregiver flow. In that mode a detected accelerometer sends one `event:motion` record per 50 collected samples, with `activity_mg` giving the sum of absolute axis changes per sample in milli-g. Firmware pauses these reads during recording, uploading and playback. The host forgets motion readings after two seconds. The readout tracks the device’s movement. [Espressif BSP](https://github.com/espressif/esp-bsp/tree/master/bsp/esp-box-3)

The firmware advertises `quick_words:true` in its ready record. The host includes the four ordered `quick_words` keys in each ready state. Tapping a tile emits `event:quick_speak` with its `key`. The Mac returns the spoken phrase as a private draft and starts the normal acknowledged playback stream. A Listen result carries `listen_review:true`, the transcript, measured delivery in `explanation`, and a proposed question in `draft`. The host sends the short suggestion as `listen_feedback` and the tentative display label as `listen_tone`. `feedback_source` is `ai`, `local`, or `fallback`. The updated `capture_revision` opens the scrollable result. [Mac API setup](../../README.md#optional-listen-settings)

The host sends `state:monitor_room` with `enabled:true` when the turtle pairs. The BOX‑3 sends approximately two `event:room` levels per second as `dbfs_x10`. It measures AC RMS from the microphone and sends only the level. The Mac renews sampling while paired, including when the browser is idle. An independent four-second timeout stops on-device room sampling if the Mac stops renewing it. The physical mute switch and intentional capture, upload and playback pause sampling. The Mac compares the live level with the quiet baseline.

The firmware advertises `pulse:true` and emits `event:pulse` in caregiver mode. Each batch has `last_ms` and a `samples` array of `[age_ms, adc_count]` pairs ordered oldest first, with a final age of zero. The Mac uses the device timestamps for pulse estimation. Recording, audio transfer and playback pause the feed briefly.

The optional HW‑507 uses `G12` and the HW‑485 A0 uses `G10` on the BOX‑3‑BREAD adapter. HW‑485 D0 can connect to `G11` as a separate threshold indicator. Use 3.3 V signals and a shared ground. The BOX‑3 reports available readings in `event:environment` as tenths of °C, tenths of percent relative humidity, analog activity in ADC counts, and sampled transitions on D0. The external sound channels use the room-monitor control and mute switch. The built-in mic still supplies speech clips and the main EMsense sound level, including when A0 clips. Find the module readouts under **Connect the turtle’s BOX‑3**.
