# EMband Bluetooth firmware

Wire the DevKit-C and HW-502 using the [USB EMband pinout](../emband/README.md). For a wireless bench test, power the board through its USB connector with a USB power bank. Bluetooth and the original 115200 baud serial protocol are both available with this firmware.

Build with the Arduino ESP32 4.0 core, which includes the BLE library. Use the default target for the USB-to-UART connector or add `:CDCOnBoot=cdc` for the native USB connector.

```sh
arduino-cli compile --fqbn esp32:esp32:esp32s3 firmware/emband_ble
```

Install `bleak==3.1.0` in the Python environment running EMpath. If macOS prompts, allow Bluetooth for the app used to start Python.

1. Power the board from the Mac. Disconnect the sensor connection in EMpath, then open the board in Arduino Serial Monitor at 115200 baud. While the board is running, hold its **BOOT** button for about one second and release it. Copy the six digits from `BLE PIN`. Sending uppercase `P` is an alternative. The first PIN request starts advertising for enrollment. Close Serial Monitor and keep the board powered so the PIN stays current.
2. Use **Find Bluetooth** in EMpath, select **EMband (Bluetooth)**, and choose **Connect**. Enter the PIN in the macOS pairing dialog. The board only sends samples to the authenticated, encrypted connection that starts the stream.
3. After the Mac has bonded with the board, try reconnecting with the board powered by the USB power bank. If the bond is missing or macOS asks for a new PIN, reconnect USB and repeat the pairing process. A reboot creates a fresh PIN for new pairings.

The service UUID ends in `6800`. The notification characteristic ends in `6801` and the authenticated read/write control characteristic ends in `6802`. A control read returns the protocol version and allows macOS to complete pairing. Subscribe to notifications and send `?` to begin streaming. The board sends `[03, 01]` as the version-one reply, `[02]` for a button press, and `[01, …]` with five little-endian 16-bit ADC values per sample batch. The board samples at about 100 Hz and advertises the service again after disconnect.
