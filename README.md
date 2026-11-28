# EMpath

**Understanding the unspoken**

EMpath helps autistic children whose access to speech varies communicate what they need, and helps caregivers check what would help. **EMexpress** lets the child choose a symbol, type, or review words captured from a short recording. **EMsense** brings together what the caregiver noticed, what is happening, and what the child chose to share. **EMband** can offer the child a private check-in after a sustained change from their pulse baseline. The child decides what to share and can tell the caregiver whether the response helped. [Project brief](EMPATH-BRIEF.md)

## Is heart rate included?

**Yes.** The turtle’s **PulseSensor.com analog PulseSensor** connects to **G9 on the BOX‑3 Bread dock**. The same USB cable carries the pulse waveform, live movement, room sound levels and communication events to the Mac. On **Quick Words**, turn on **Pulse** to see contact guidance, the waveform and a steady pulse estimate. After you set a resting baseline, a sustained rise can offer a private check-in with a shortcut to the message tiles. **Check in** also works on demand. [BOX‑3 wiring](firmware/box3_conversation/README.md) · [Pulse test evidence](hackathon/EVIDENCE.md)

The wearer can enable private pulse check-ins and choose whether to share that a change was noticed. The automatic baseline-triggered invitation was rehearsed with the labeled synthetic waveform. The live sensor uses light, steady fingertip contact. The DevKit and Bluetooth firmware are available as separate bench setups. [DevKit wiring](firmware/emband/README.md) · [Bluetooth firmware](firmware/emband_ble/README.md)

## What works now

| Area | Demo capability |
| --- | --- |
| EMexpress choice board | Choose a symbol, type, or make a private editable draft from an intentional recording on the Mac. Choose whether to share a communication preference with the message. |
| EMsense caregiver view | Share the current activity, record an observable cue in the caregiver view, and see a suggested way to check in. The child’s confirmed words appear when they share. Send an accommodation and see whether it helped. |
| Two-way conversation | Either person can type, choose symbols, or record a short clip on the Mac. They can edit a private draft before sharing. A clarification can carry the exact original when shared. **I got it** acknowledges a specific message. Drafts survive mode changes and short interruptions. |
| Partner view | Two browser windows on one Mac can run the whole demo. An expiring QR link can also open a partner browser on trusted Wi-Fi. The QR flow was tested in two browser contexts through the Mac’s Wi-Fi address. |
| ESP32‑S3‑BOX‑3 | The touchscreen offers quick words, private review, sharing, and optional read-aloud. Short recordings are processed on the Mac. Touch, sharing, playback, and one short microphone capture passed physical bench checks. [BOX‑3 setup](firmware/box3_conversation/README.md) |
| USB joystick | The spare ESP32‑S3 DevKit acts as a keyboard. Moving the stick changes focus, and pressing the centered stick selects. The tested wiring uses GPIO2 for Y. [Joystick wiring and firmware](firmware/joystick_navigation/README.md) |

The IKEA BLÅVINGAD turtle carries the BOX‑3 in its original case, with the touchscreen exposed and the built-in mic and speaker clear. The joystick remains a separate optional input. Assembly and fit are pending. [Plush turtle build plan](hardware/plush-turtle/README.md)

Prior two-way checks cover the paired exchange, QR flow, and retry after a dropped Share response. [Feasibility evidence](hackathon/FEASIBILITY.md)

## Run the demo

On the demo Mac, open [EMpath rehearsal](http://127.0.0.1:8784/). The top bar links **Captions**, **Quick Words** and **Conversation**. In **Quick Words**, choose **Set up caregiver view** when demonstrating the two-person handoff. The wearer can also speak a choice directly through the turtle. [Caregiver demo runbook](hackathon/DEMO.md)

Expand **Connect the turtle’s BOX-3**, scan for USB ports and connect the board. On the turtle, tap **Listen**, then **Done** after the other person speaks. Swipe through the transcript, delivery notes and clarification question. Tap **Ask aloud** to speak the question. Tap any tile in **Quick words** to speak the chosen phrase. **All words** lists every option in a fixed order. **Share to Mac** opens a separate confirmation.

The BOX‑3 establishes its room-sound baseline after pairing. Keep it still and the room quiet for a few seconds. A sustained cue can open the green word board with one short border highlight. **Not now** dismisses it on the turtle. In the rehearsal app, enable Pulse and choose **Use pulse replay** to demonstrate the labeled 70 BPM reference. [Live demo sequence](hackathon/DEMO.md#live-turtle-with-pulse-replay)

For a fresh start with live USB, run `make empath` and open **Quick Words**. Pair the turtle, choose **Enable pulse check-ins**, then **Set resting baseline** once the reading is steady. Tap **Pulse** on the turtle for its status. The active wearer session keeps its raw readings private. `make empath-rehearsal` enables synthetic replay. `make empath-communication` starts the text-and-symbol fallback. [Quick Words on port 8765](http://127.0.0.1:8765/communicate)

### Listen feedback API

1. Pair the turtle and expand **Listen feedback** on the Mac. The default is `https://api.openai.com/v1/responses` with `gpt-6.2-sol` at medium reasoning. The panel also accepts a compatible Chat Completions endpoint. [Responses API reference](https://developers.openai.com/api/reference/resources/responses/methods/create) · [GPT-6.2 settings](https://developers.openai.com/api/docs/guides/latest-model)
2. Enter a key in **Provider API key**, enable **Use AI suggestions for Listen**, and save. The OpenAI setup also reads `OPENAI_API_KEY` or the `api` entry in the project’s ignored `.env`. A loaded key can be left blank in the form. To start with suggestions enabled, run `EMPATH_LLM_ENABLED=1 make empath-rehearsal`. `EMPATH_LLM_ENDPOINT`, `EMPATH_LLM_MODEL`, and `EMPATH_LLM_API_KEY` can override launch settings. [OpenAI API keys](https://platform.openai.com/api-keys)
3. Save a style under **My communication preference**. The AI uses that style, the current transcript, up to four recent Listen turns, the latest caregiver reply and shared activity when present, and the measured acoustic features. The provider receives no PCM or pulse data. Provider errors, timeouts and rejected responses use a local suggestion.

Listen measures F0 mean, spread and slope, RMS, speaking rate, pauses, 13 MFCC summaries, spectral flux, and local jitter and shimmer from usable voiced sections. Praat-based jitter and shimmer measurements are optional in the offline recovery runtime. [Praat jitter](https://praat.org/manual/Voice_2__Jitter.html) · [Praat shimmer](https://praat.org/manual/Voice_3__Shimmer.html)

The turtle shows a tentative tone and puts the clarification question first. The tone label, AI suggestion and question together fit within 30 words. Swipe to read the original transcript and delivery notes. A **Possible sarcasm** result requires two distinct quoted cues that the host can find in the current words or context.

For the optional BOX‑3 exchange, open [Conversation](http://127.0.0.1:8774/conversation). To start it from scratch, use `make empath-conversation` and open [Conversation on port 8770](http://127.0.0.1:8770/conversation). Choose **Start a conversation**, expand **Use an ESP32-S3-BOX-3**, and select the verified USB port. Keep the Mac server running for touchscreen conversation, transcription, and playback. [BOX‑3 setup](firmware/box3_conversation/README.md) · [Two-way runbook and QR setup](hackathon/CONVERSATION.md)

## What’s left

**Before presenting**

- Rehearse the classroom scene on the projector with the final cables and BOX‑3. Check touch and speaker output after pairing it to EMexpress.
- Fit the BOX‑3 in the turtle and verify thumb reach, audibility and cable strain during a full rehearsal.
- Test one actual phone on the venue Wi-Fi if using QR. Keep two browser windows ready for the same-Mac fallback.

**Later development**

- Co-design a pilot with autistic people and caregivers. Measure whether caregivers understood the stated need, whether the support helped, and whether the child felt in control of sharing.
- Check more off-script language and recordings in noisy rooms. Keep exact words available when a useful suggestion is uncertain.
- Stabilize live pulse readings with repeatable finger placement and signal checks. Verify Bluetooth reconnect if the separate EMband setup is needed. Skin conductance and motion sensing on EMband remain proposed.

## Presentation materials

[Caregiver pitch deck](hackathon/empath-pitch-offline.pdf) · [Stage script](hackathon/PITCH.md) · [Submission draft](hackathon/SUBMISSION.md) · [Paper choice board](hackathon/emexpress-paper-board.pdf)

[Two-way pitch deck](output/pdf/EMpath-two-way-pitch.pdf) · [Two-way poster](output/pdf/EMpath-two-way-poster.pdf) · [Two-way stage cues](hackathon/TWO-WAY-DEMO-CUES.md)

[Gemini rubric review](hackathon/reviews/gemini-initial.md) · [Gemini re-score](hackathon/reviews/gemini-follow-up.md) · [Opus demo review](hackathon/reviews/opus-demo.md)

The packaged offline kit, firmware builds, and demo outputs are available from [GitHub Releases](https://github.com/saumilthecode/empath-hackathon/releases).

<details>
<summary>Read-aloud setup</summary>

EMpath uses the locally installed Kokoro voice when available, with the Mac system voice as a fallback. The voice and its model stay on the Mac during synthesis. To install it on another Mac with `uv`, run the following in the project root. [Kokoro ONNX and model release](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0)

```sh
voice_dir=.build/empath/voice
uv venv --python 3.13 "$voice_dir/venv"
uv pip install --python "$voice_dir/venv/bin/python" 'kokoro-onnx==0.6.1'
release=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
curl -fL "$release/kokoro-v1.0.int8.onnx" -o "$voice_dir/kokoro-v1.0.int8.onnx"
curl -fL "$release/voices-v1.0.bin" -o "$voice_dir/voices-v1.0.bin"
```

The default is the tested American English voice. Open **Voice settings** to choose an English voice or the French SIWIS voice reading English. The choice applies to that browser view and the BOX-3 paired to it. Set `EMPATH_KOKORO_VOICE` when launching to override the server default. [Kokoro voice list and SIWIS attribution](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md#french)

</details>

<details>
<summary>Earlier caption and caregiver prototype</summary>

The caregiver flow starts from [EMexpress on port 8765](http://127.0.0.1:8765/communicate). Choose **Set up caregiver view** and **Open caregiver view**. The caregiver shares the current activity. The child chooses a message, reviews the private draft and shares it explicitly. The caregiver can offer a matching accommodation, and the child can indicate whether it helped. [Stage preflight](hackathon/STAGE-CHECK.md) · [Readiness checklist](hackathon/READINESS.md) · [Offline recovery](hackathon/OFFLINE-RUNTIME.md)

Start the local caption app with `make empath` and open [EMpath on this Mac](http://127.0.0.1:8765). Select a microphone, choose **Start listening**, and wait for **Listening**. Captions appear after a short pause in speech. Open **Text-only comparison** on the latest cue to see what the same transcript and conversation history suggest without the audio. The microphone stream and inference stay on this Mac.

Install the dependency first if Whisper is unavailable on your Python installation.

```sh
python3 -m venv .build/empath-env
.build/empath-env/bin/python -m pip install -r empath/requirements.txt
.build/empath-env/bin/python empath/server.py
```

The first run downloads the English `tiny.en` checkpoint. Subsequent runs use the cached model. The cue rules combine measured pitch and pace with literal wording and recent captions. The caption-delay measurement starts at the last audio frame that crossed the speech threshold and includes the end-of-phrase pause. Use the comparison to evaluate the rules on conversations from the demo. [EMpath build brief](EMPATH-BRIEF.md)

Open **Express** to prepare a private message or add a request for what would help. Choose **Set up partner view**, open the companion tab on the same Mac, and choose **Share with partner** when you are ready. The partner can acknowledge or ask for clarification. Choose **Hide message** or **End sharing** at any time. The view expires after 30 minutes and clears the shared message if it loses contact with the wearer’s tab for 75 seconds. [Express](http://127.0.0.1:8765/express)

For the pulse bench, use the Mac microphone for captions and the PulseSensor wired to the ESP32-S3 DevKit-C. Select the DevKit's USB port in the app and choose **Connect**. For the caregiver demo, choose **Enable pulse check-ins** on the child’s screen first. A fresh attachment clears the earlier estimate and baseline. Rest a fingertip lightly on the lit side until the estimate settles, then choose **Set baseline**. **Request a pause** on the caption bench opens a private draft there. Choose **Disconnect** before opening Arduino Serial Plotter or uploading firmware.

For a separate USB EMband, build the DevKit-C sketch with `make emband` for the USB-to-UART connector or `make emband EMBAND_FQBN=esp32:esp32:esp32s3:CDCOnBoot=cdc` for native USB. The firmware README has the sensor, button, LED, and soldered pigtail wiring. Check the waveform on a breadboard before soldering. [EMband firmware and wiring](firmware/emband/README.md)

The printed fingertip cradle keeps the optics accessible and has a tie-down for a soldered pigtail. Check the sensor against the pocket dimensions before printing. [HW-502 cradle files and print notes](hardware/hw502-case/README.md)

For wireless use, install `bleak==3.1.0` in the server’s Python environment, build the Bluetooth firmware with `make emband-ble`, and choose **Find Bluetooth** in the sensor panel. The Bluetooth firmware also streams over USB. [Bluetooth build and pairing instructions](firmware/emband_ble/README.md)

### Evaluate a recorded conversation

Save clips up to nine seconds long and label each clip with the reference transcript, the expected cue, and up to three previous utterances if needed. Use one row per clip in a JSONL file. Paths are relative to the manifest.

```json
{"audio":"recordings/great.wav","reference":"That's great.","expected_interpretation":"Possible ambiguity","history":["The demo crashed."]}
```

With the server running and FFmpeg installed, run `python3 empath/evaluate.py labels.jsonl --details`. It reports word error rate, cue accuracy for both modes, sarcasm precision and recall, and inference and HTTP timings. In the live app, **Save session** exports transcripts, cue labels, acoustic features, and browser caption delays as JSON. Keep your labeled audio clips separately if you want to run the evaluation again.

### Test with listeners

Open [Listener study](http://127.0.0.1:8765/study) for a practice run. Supply a locally prepared pack when running the pilot. The study rotates plain captions, text-only cues and audio-enhanced cues across groups, hides answer keys during sessions, and exports responses to JSON. [Study setup and scoring](empath/STUDY.md) · [Demo runbook](empath/DEMO.md)

Run the paired conversation pilot to measure whether an intended need gets through and the partner makes an appropriate change. Use the separate check-in pilot to assess whether a baseline invitation arrived when it was useful. [Paired conversation pilot](empath/STUDY.md#paired-conversation-pilot) · [Check-in pilot](empath/STUDY.md#check-in-pilot)

### Rehearse and verify the demo

Run `make empath-rehearsal` for a separate, labeled synthetic pulse session on port 8766. The rehearsal uses the same pulse reader and invitation threshold. [Rehearsal steps](empath/DEMO.md#rehearse-the-automatic-invitation)

On the Mac, use `make empath-verify` with Chrome, FFmpeg, and uv installed. It runs scripted speech through the microphone and a synthetic waveform through the pulse reader before exercising a private draft and both replies. Set `USB=/dev/cu.usbmodem…` to verify the same flow with a physical USB device and manual pause. If your EMpath dependencies are in a virtual environment, set `EMPATH_PYTHON=/path/to/venv/bin/python`. Logs and a companion screenshot are saved under `.build/empath-verify`.

Run `make empath-verify-care MANUAL=1` for the sensor-free caregiver test, `make empath-verify-care USB=/dev/cu.usbmodem…` for live USB, or `make empath-verify-care` for the labeled synthetic automatic invitation. For a standard-library launch of the caregiver view, use `python3 empath/server.py --communication-only --port 8767` and open [EMexpress on port 8767](http://127.0.0.1:8767/communicate).

</details>

<details>
<summary>Hardware lab and development tools</summary>

## Run the hardware lab

The organizers listed an ESP32-S3-DevKit-C for the 2026 kit. This practice project uses the ESP32-S3 with a serial-controlled LED. Use the organizers' rules and participant guide for submission work.

```sh
cd ~/what-the-hack
make check
```

This builds the ESP32-S3 sketch, boots it in Espressif QEMU, verifies its serial replies, lints the Wokwi diagram, and runs an RC transient in ngspice. The offline checks need no account or API token. The RC example reports about 2.086 V at one time constant and 3.278 V near five time constants.

## Bring up the event board

1. Read the board revision and the ESP32-S3 module marking when picking up the kit. The `make check` build uses `esp32:esp32:esp32s3` (ESP32S3 Dev Module) with the Arduino core's defaults for simulation. Confirm flash size, flash mode, and PSRAM options for the real module with `arduino-cli board details --fqbn esp32:esp32:esp32s3`. [Espressif DevKitC-1 guide](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html)
2. Connect your Mac with a data-capable USB‑C to USB‑C cable. If the board has two USB ports, use the USB-to-UART port for this sketch. The practice sketch uses `Serial0` at 115200 baud. Find the new port with `arduino-cli board list`. If Arduino CLI only shows a generic USB bridge, `esptool --chip esp32s3 --port "$PORT" flash-id` can confirm the chip and flash once `PORT` is set.
3. With `FQBN` set to the confirmed board target and options, run `make build FQBN="$FQBN"`. To load that build onto the event board, run `arduino-cli upload --fqbn "$FQBN" --port "$PORT" --input-dir .build/esp32s3 firmware/bringup`. Then use `arduino-cli monitor --port "$PORT" --config baudrate=115200`. Send `?` and look for `WTH PONG`.
4. To test GPIO, connect **GPIO 4 → 330 Ω resistor → LED anode**, and connect the LED cathode to **GND**. Send `1` and `0` to turn it on and off. This uses a breadboard LED. Espressif's initial and v1.1 DevKitC-1 revisions use different GPIOs for the onboard RGB LED.

## Work with the kit

- **Bench supplies.** The organizers listed breadboards, resistors, and all three jumper-wire combinations (male–male, male–female, and female–female).
- **Quick inputs and outputs.** The available rotary encoders, buttons, LEDs, and buzzers suit a first bench test. Cytron also lists a joystick, light sensor, IR tracking and obstacle sensors, Hall and reed sensors, and a temperature and humidity module. Identify the exact module and pin labels before using any example code. [Cytron kit inventory](https://sg.cytron.io/p-37-in-1-sensors-kit-for-arduino)
- **Electrical checks.** Treat the ESP32-S3 signals as 3.3 V logic. Check both the module's supply range and its output level, including analog outputs and pull-ups. Level-shift any 5 V signals before connecting them to the ESP32-S3. For a servo, choose the supply from its voltage and stall-current ratings, take motor power from that supply, and connect its ground to the ESP32 ground.
- **Mechanical fit.** The organizers listed PLA, acrylic, and plywood. Measure the board in hand or use the drawing for its exact revision before locating mounting holes and USB openings. In Shapr3D, keep the lid and base separate. Test a small PLA coupon for a fit-critical feature before slicing the full part in Bambu Studio.

## Other practice targets

| Practice target | Command |
| --- | --- |
| ESP32-S3 | `make qemu` |
| Generic ESP32 | `make qemu FQBN=esp32:esp32:esp32` |
| Generic ESP32-C3 | `make qemu FQBN=esp32:esp32:esp32c3` |
| Arduino Uno R3 | `make build FQBN=arduino:avr:uno` |

## Wokwi virtual hardware

`make wokwi` runs a scenario that sends `?`, `1`, and `0`, checks serial replies, and reads the virtual GPIO after the LED switches. Wokwi requires a [CLI token](https://wokwi.com/dashboard/ci) in the environment as `WOKWI_CLI_TOKEN`. Keep the token outside project files. The Wokwi MCP server is configured for this project and disabled until a token is available. From the project in a terminal that has the token, run `codex -c mcp_servers.wokwi.enabled=true` in a trusted project session to enable it. CLI scenarios work independently of MCP.

Use QEMU for boot and firmware logic, Wokwi for supported virtual peripheral behavior, ngspice for modeled analog behavior, and the physical board to confirm voltage, current, timing, and actual wiring.

</details>
