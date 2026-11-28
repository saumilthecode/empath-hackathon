# EMpath on the ESP32-S3-BOX-3

The BOX-3 uses its built-in touchscreen, dual microphones and speaker over one USB data cable. The Mac hosts the conversation and handles transcription and speech synthesis. The firmware does not use the expansion dock or Wi-Fi.

## Build and upload

Use Arduino-ESP32 4.0.0, Adafruit GFX Library 1.12.6, and ArduinoJson 7.4.2. Build from the workspace root.

```sh
arduino-cli lib install 'Adafruit GFX Library@1.12.6' 'ArduinoJson@7.4.2'
make box3-conversation
arduino-cli board list
arduino-cli upload --fqbn 'esp32:esp32:esp32s3box:USBMode=hwcdc' \
  --input-dir "$PWD/.build/box3-conversation" --port /dev/cu.usbmodemXXXX \
  firmware/box3_conversation
```

Use the data port on the handheld unit. Identify the specific BOX-3 port before uploading. The BOX-3 and a generic ESP32-S3 development board can both look like an ESP32-S3 to USB tools. The `esp32s3box` Arduino target supplies the native USB, 16 MB flash and octal PSRAM settings.

## On-device check

1. Open the Mac conversation page and connect its BOX-3 control to the same port. The screen should switch from **Connect EMpath on the Mac** to conversation controls.
2. Send a phrase from the other participant. **Read words** shows the original wording. **Clarify** asks the Mac to prepare a private question.
3. Use **Review draft** to page through the proposed message. **Original** opens the source words, and **Explanation** appears when there is a language note. If a clip supplied the words, the screen says **Recorded words** and asks you to check the transcript. A result with no proposed message opens under **Review words**. For a draft, choose **Review & send**, then **Share** to send it. A changed draft must be reviewed again. For text the BOX font cannot display, use the Mac to review the exact wording.
4. Open **Use mic**. **My words** requests help composing. **Their words** requests help clarifying. Record for up to eight seconds. **Stop** holds the clip on the BOX, **Use clip** sends it to the Mac, and **Discard** clears the local clip. The BOX mute button gates the microphone.
5. Tap **Hear aloud** to hear the selected original or draft through the BOX speaker. For a private draft, tap **Play** on the confirmation screen. The selected words are visible during playback. **Stop** interrupts playback. Disconnect or close the session and check that the screen clears.
6. Open **Quick words** and choose **Too loud**, **More time**, **Break**, **Water**, **Help**, or **I'm okay**. This prepares a private draft. Follow the review and share steps to send it.

The prototype BOX-3 passed the USB handshake, touchscreen clarification and sharing, and audible playback. Test speech recognition in the room where you will demo. The pin and controller mappings follow the [Espressif BOX-3 BSP](https://github.com/espressif/esp-bsp/tree/master/bsp/esp-box-3) and [BOX-3 mainboard schematic](https://github.com/espressif/esp-box/blob/master/hardware/SCH_ESP32-S3-BOX-3_V1.0/SCH_ESP32-S3-BOX-3-MB_V1.1_20230808.pdf).

## USB protocol

Newline-delimited JSON runs on native USB CDC at a nominal 115200. The host sends `{"state":"probe"}` and the BOX replies with `event:ready`, the touch I²C address, and I²S, codec and mute flags. The host sends `state:ready` with `incoming`, `draft`, `draft_id`, `transcript`, `explanation`, boolean `recorded`, `status` and `capture_revision`. A private review can have source words and an explanation with an empty `draft`. Its `draft_id`, when present, allows **Dismiss** to clear the review. The revision advances when the Mac finishes handling a clip. Send `state:keepalive` every two seconds and `state:idle` when disconnecting. The BOX clears the active view after eight seconds without a host heartbeat.

**Clarify** emits `event:clarify`. **Share** and **Discard draft** emit `event:share` and `event:discard` with the reviewed `draft_id`. **Hear aloud** emits `event:hear` with `target:incoming` or `target:draft`.

**Quick words** emits `event:phrase` with `key` set to `too_loud`, `more_time`, `break`, `water`, `help`, or `okay`. The host returns a private draft with a new `draft_id`.

After **Use clip**, the BOX sends `event:audio_begin` with `mode:compose` or `mode:clarify` and `rate:16000`. It follows with `event:audio_chunk` JSON messages containing base64 `pcm`, then `event:audio_end` with the total decoded `bytes`.

The host replies to requested playback with `audio:begin`, `audio:chunk`, and `audio:end`. Number the begin record `seq:0` and increment the number for each subsequent record. Wait for `event:audio_ack` with the matching `seq` before sending the next record. The BOX acknowledges a retry of its most recent record without using its data again. Each decoded chunk is at most 1024 bytes of 16-bit signed mono little-endian PCM. Host playback clips have a ten-second limit and are buffered in RAM before the speaker plays.
